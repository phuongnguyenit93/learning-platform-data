# Phân biệt cập nhật mã, cập nhật tài nguyên và thay đổi cấu hình

Một trò chơi Unity đã phát hành có ba yêu cầu rất khác nhau: **sửa lỗi logic điều khiển nhân vật**, **thêm một bộ trang phục/scene được thiết kế sẵn**, và **tạm tắt một sự kiện cuối tuần**. Nếu xử lý cả ba bằng một cách “đẩy bản cập nhật lên server”, nhóm dễ tạo ra trạng thái Player thiếu mã để đọc prefab mới, người chơi tải lại hàng trăm MB chỉ vì đổi một hệ số UI, hoặc một cờ cấu hình đã tắt nhưng giao dịch sai vẫn được backend chấp nhận.

Bài thuộc chương **Phát hành và vận hành** của module **GAME_UNITY**: phát triển và phát hành game Unity với scene, GameObject/prefab, C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **chọn đúng kênh thay đổi**, thiết kế hợp đồng tương thích, kiểm thử và rollback khi một phần người dùng vẫn chạy bản cũ.

**Tình huống xuyên suốt:** game giả định *Island Quest* có Player build **412**, quy ước nội bộ **content contract 3**, hệ thống Addressables cung cấp nội dung theo revision và một dịch vụ cấu hình từ xa bật/tắt banner sự kiện. Muốn ra mắt sự kiện, nhóm phải chắc chắn client đã có logic để hiển thị, tài nguyên tải thành công và cấu hình chỉ bật sau khi đủ điều kiện. Các số này chỉ là **dữ kiện bài học**, không phải thông tin của project thực.

**Sau bài học, bạn có thể:**

- Phân biệt chính xác **code/binary update**, **content/asset update** và **runtime configuration update**.
- Chọn cách phát hành khi sửa gameplay C#, thay prefab/texture/audio/scene hoặc đổi feature flag/tham số hợp lệ.
- Nêu giới hạn của AssetBundles/Addressables: **tải prefab mới không tự bổ sung C# implementation chưa có trong Player**.
- Thiết kế các định danh **client build, content revision, content contract, config revision** và ma trận tương thích.
- Xây cơ chế tải cấu hình có **schema validation, thời hạn, giá trị an toàn và fallback khi offline**.
- Phân biệt **bật cờ tính năng** với **đã có và đã tải tài nguyên cần thiết**.
- Lập quy trình staged rollout, giám sát lỗi/tải xuống, rollback và kiểm thử Player trên thiết bị thật.
- Xử lý các trường hợp nhạy cảm: lưu tiến trình, backend API, bảo mật nội dung và người chơi chưa cập nhật ứng dụng.

## 1. Ba lớp thay đổi, ba lời hứa khác nhau

| Lớp | Thường chứa | Kênh phân phối điển hình | Điều thực sự thay đổi |
| --- | --- | --- | --- |
| **Mã/Player** | C# đã biên dịch, MonoBehaviour implementation, shaders/native plugins, engine/runtime, player build settings. | App Store/Google Play, launcher/Steam, website hoặc kênh cập nhật app được hỗ trợ. | Khả năng và hành vi chương trình được cài trên thiết bị. |
| **Tài nguyên/content** | Texture, audio, mesh, prefab, animation, material, một số scene, content catalog. | Addressables remote bundles, AssetBundles/CDN, patch data theo nền tảng. | Dữ liệu game có thể được code hiện tại đọc/khởi tạo. |
| **Cấu hình/runtime config** | Feature flag, phân nhóm rollout, giới hạn UI, chọn content revision đã hợp lệ, lịch sự kiện. | API/remote config service, file cấu hình được phân phối có kiểm soát. | Giá trị điều khiển **mã đã tồn tại**, không tạo khả năng thực thi mới. |

**Ví dụ nhanh:**

1. Một lỗi `FixedUpdate` làm nhân vật đi sai tốc độ khi giảm `Time.timeScale`: phải sửa **C#** và phát Player mới; đổi flag chỉ có thể **tắt tạm tính năng** nếu client đã có đường tắt an toàn.
2. Một icon vật phẩm sai hình, texture quá lớn hoặc audio clip thu âm sai: thường phù hợp **content update**, nếu asset có thể nạp từ kênh content và không đòi script/shader chưa phát.
3. Tắt banner sự kiện trong một giờ: có thể là **config update** khi UI và cơ chế đọc flag đã có; không cần build lại app chỉ để đổi `true → false`.

Điểm quyết định không phải file thuộc đuôi nào, mà là **thay đổi có cần mã/khả năng mới, dữ liệu mới hay chỉ một lựa chọn trong khả năng cũ?** Một prefab có nhiều components đã có sẵn có thể là content; prefab tham chiếu script mới chưa có trong Player lại đòi **code update trước**.

## 2. Đường đi từ ý tưởng tới thay đổi trên thiết bị

```mermaid
flowchart TD
    A["Yêu cầu thay đổi"] --> B{"Cần logic/SDK/engine/shader capability mới?"}
    B -->|Có| C["Code update: build + kiểm thử + phân phối Player"]
    B -->|Không| D{"Cần asset/scene/audio/prefab mới?"}
    D -->|Có| E["Content update: build bundles/catalog + host + kiểm tra"]
    D -->|Không| F{"Chỉ điều chỉnh hành vi đã có?"}
    F -->|Có| G["Config update: validate schema + rollout flag"]
    F -->|Không| H["Làm rõ yêu cầu"]
    C --> I["Kiểm tra compatibility và staged rollout"]
    E --> I
    G --> I
    I --> J["Player dùng đúng code + content + config"]
```

**Quy tắc thực tế:** một yêu cầu có thể cần **nhiều lớp phối hợp**. Sự kiện lớn vừa có UI code mới, bundle boss mới và flag bật theo lịch. Khi đó **thứ tự phát hành** quan trọng hơn tên file: đưa code có thể đọc content mới tới người chơi, phân phối asset tương thích, xác minh readiness rồi mới bật flag.

### Những thay đổi thường bị phân loại sai

| Yêu cầu | Phân loại chính | Cẩn trọng |
| --- | --- | --- |
| Sửa thuật toán damage trong MonoBehaviour | **Code** | Config chỉ có thể giảm/disable chức năng nếu game được thiết kế hỗ trợ. |
| Thêm một model vũ khí đã có code xử lý | **Content** | Collider/prefab/script references, texture import, shader và balance phải tương thích. |
| Thêm kiểu vũ khí với script/ability class chưa có | **Code + Content** | Bundle không đưa code C# mới vào Player theo cơ chế AssetBundle thông thường. |
| Đổi số lượng event tickets hiển thị trên UI | **Config** nếu UI đã hỗ trợ. | Server phải xác thực số lượng/chi tiêu; client không quyết định tài sản thật. |
| Đổi Addressables label/catalog key | **Content + integration contract** | Mã load key cũ có thể lỗi; cần alias/migration. |
| Đổi API login hoặc native SDK | **Code/build** | Backend/session compatibility, store permissions, IL2CPP và native toolchain. |
| Đổi lịch bật/tắt banner | **Config** | Dùng thời gian server đáng tin; hỗ trợ offline/fallback và time zone. |
| Chuyển scene mới có MonoBehaviour đã compile sẵn | **Content có điều kiện** | Scene/bundle phải tương thích platform, script GUID, content/catalog và code đã phát. |

## 3. Cập nhật mã: quyền hạn và giới hạn của một Player mới

**Code update** là phát hành một bản game có mã và/hoặc runtime/platform build mới. Nó có thể thay:

- Class C#, MonoBehaviour, systems, thuật toán AI, physics, save migration, UI logic.
- Managed/native libraries, SDK, platform integration, IL2CPP/stripping, scripting defines.
- Shaders hoặc variant/code được Player build đóng gói theo pipeline; shader/content update chỉ an toàn trong giới hạn code/pipeline mà Player hỗ trợ.
- Player Settings, permissions, entitlements, manifest, API/architecture và build number.

Với Android/iOS, nhóm thường phải phân phối Player qua kênh phát hành nền tảng phù hợp; người dùng có thể **chưa cài bản mới ngay**, tùy chính sách store, auto-update, dung lượng và kết nối. Với desktop có launcher, patch code có thể được phân phối nhanh hơn, nhưng vẫn là **một bản application update được build/kiểm thử**, không phải “cấu hình từ xa”.

**Không khẳng định có thể phát mã thực thi tùy ý từ CDN trên mọi nền tảng.** Cơ chế tải script/hot-update code và chính sách cửa hàng khác nhau theo platform; AssetBundle/Addressables thông thường không phải hệ thống phát C# assembly mới được hỗ trợ phổ quát. Đối với một game phát hành công khai, hãy xác minh tài liệu Unity, SDK/platform và điều khoản phân phối của kênh đích trước khi thiết kế bất kỳ cơ chế cập nhật mã động nào.

### Hợp đồng khi phát Player mới

- **Client build number** tăng đơn điệu theo chính sách phát hành (ví dụ 412 → 413).
- **Backend API** duy trì khoảng tương thích với client cũ hoặc có thông báo minimum supported build và đường nâng cấp.
- **Save schema** có migration và test đọc dữ liệu cũ; một rollback app không tự đảo ngược save trên cloud.
- **Content contract** cho biết tập prefab/scripts/keys/shaders mà Player có thể tiêu thụ an toàn.
- **Config parser** có schema/version và defaults; client cũ gặp field mới phải xử lý theo luật rõ ràng.

Nếu cần nâng bắt buộc để sửa lỗi nghiêm trọng, UI/launcher/backend có thể từ chối một số thao tác trên bản quá cũ **theo chính sách**; nhưng không nên khóa người chơi ngoại tuyến vào màn hình trắng chỉ vì server config tạm mất.

## 4. Cập nhật tài nguyên: bundle/catalog là dữ liệu có phiên bản

Unity hỗ trợ nhiều cách đưa tài nguyên vào Player: scene và assets nằm trực tiếp trong build, `Resources`, AssetBundles, Addressables hoặc cơ chế phân phối nội dung riêng. **Addressables** giúp quản lý địa chỉ asset, nhóm, dependencies, tải và giải phóng handles; với remote content, thường có **catalog + bundles** được host ở CDN.

```text
Unity Editor + Addressables Groups
     │ content build cho platform cụ thể
     ▼
Remote catalog / hash + AssetBundles
     │ upload tới CDN, giữ các revision tương thích
     ▼
Player (Addressables runtime đã có trong binary)
     │ update/check catalog khi được phép
     ├── xác định size / tải dependencies
     ├── load prefab, material, audio, scene
     └── instantiate / release handles đúng vòng đời
```

**Các thuộc tính sống còn của content update:**

1. **Đúng platform:** AssetBundle cho Android không mặc định tương thích với iOS, Windows hoặc graphics API khác.
2. **Đúng Unity/content pipeline:** build content với Editor/package settings tương thích và theo quy trình của Addressables version dự án.
3. **Code type đã tồn tại:** component trên remote prefab có thể tham chiếu tới MonoBehaviour **đã compile** vào Player; nếu class còn chưa có, phải nâng Player.
4. **Shader/material readiness:** shader variants, render pipeline, texture formats và dependencies phải tương thích; không giả định thay shader code mới qua bundle luôn hợp lệ.
5. **Catalog/asset lifecycle:** update catalog ảnh hưởng đến **những lần load tiếp theo**; object đã instantiate từ content cũ không tự trở thành prefab mới.
6. **Giữ đường rollback:** không xóa tất cả bundles cũ ngay khi upload revision mới; client đang dùng old catalog/cached content có thể vẫn cần chúng.

### Addressables không phải “copy file prefab lên CDN”

Workflow content update cần xây **bundle dependency graph**, catalog và các file hash/metadata theo phiên bản Addressables, rồi publish đúng remote load path. Tùy package version, quy trình có thể dùng **Build New Player Content**, **Update a Previous Build**, content state file và đánh dấu nhóm/asset có thể hoặc không nên thay đổi hậu phát hành. **Không tự gán một API hay quy tắc build cho mọi Addressables version**; hãy đọc hướng dẫn của package đang cài.

Điểm quan trọng khi nhóm đang vận hành là **định danh bộ content**: ví dụ `contentRevision = island-2.3.4` và **content contract 3**. Mỗi revision phải có manifest, hash và CI checks riêng; catalog mới không được lặng lẽ trỏ tới bundles chưa upload.

## 5. Vòng đời tải tài nguyên: tải xong chưa có nghĩa đã áp dụng

Một Player có thể cập nhật catalog hoặc tải bundles khi đang chơi, nhưng **không nên thay cả scene/prefab đang được sử dụng giữa frame** mà không kiểm soát. Các bước xử lý:

1. **Kiểm tra compatibility:** build 412 có chấp nhận content contract 3 và revision được yêu cầu không?
2. **Chọn môi trường:** đúng catalog theo platform/channel, HTTPS và host được tin cậy.
3. **Tính dung lượng:** khi có API phù hợp, cho người chơi biết số bytes cần tải, chính sách Wi-Fi/cellular và dung lượng trống.
4. **Tải và xác thực:** quản lý retries, timeout, integrity/caching; không đánh dấu sẵn sàng trước khi dependencies cần thiết được tải thành công.
5. **Chuyển trạng thái tại điểm an toàn:** ví dụ khi quay về menu, trước khi vào level mới hoặc sau màn hình loading.
6. **Giữ content đang sống:** prefab đang active, AnimationClip/texture/material/AudioClip chưa giải phóng cho tới khi các owner giải phóng đúng. Addressables handles phải có ownership rõ.
7. **Ghi kết quả:** revision, platform, thời gian tải, lỗi, bytes, failure rate; không ghi URL có token hoặc dữ liệu nhạy cảm vào log.

### Minh họa code Addressables, không khóa phiên bản

Ví dụ cấu trúc **ý tưởng** sau dùng những API phổ biến nhưng cần kiểm tra chữ ký ở Addressables version của dự án. Nó không thay thế quy trình update catalog/CDN:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class RemoteDecorationLoader : MonoBehaviour
{
    [SerializeField] private string assetKey = "decor/island-lamp";
    private AsyncOperationHandle<GameObject> prefabHandle;
    private bool hasHandle;
    private GameObject instance;

    public IEnumerator LoadAndPlace()
    {
        if (hasHandle)
            yield break;

        prefabHandle = Addressables.LoadAssetAsync<GameObject>(assetKey);
        hasHandle = true;
        yield return prefabHandle;

        if (prefabHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Addressables.Release(prefabHandle);
            hasHandle = false;
            yield break;
        }

        // Không instantiate nếu một flow khác đã tạo instance.
        instance = Instantiate(prefabHandle.Result, Vector3.zero,
            Quaternion.identity);
    }

    private void OnDestroy()
    {
        if (instance != null)
            Destroy(instance);

        if (hasHandle)
        {
            Addressables.Release(prefabHandle);
            hasHandle = false;
        }
    }
}
```

Mã minh họa **đọc key và giữ một handle tải**, không khởi tạo remote catalog, không xử lý việc player đổi scene giữa request, không chứng minh dependencies đã được prefetch và chưa có UI báo lỗi. Khi dùng production, phải điều phối lifecycle của async operation/owner, kiểm soát số lần gọi, catalog update và release cả instantiated object/handle theo phương thức được package khuyến nghị. Khi scene bị unload, coroutine/handle có thể còn liên quan tải dở; tách owner có vòng đời rõ.

**Không suy “asset tải xong = feature hoạt động”.** Một prefab cần shader variant chưa có hoặc script reference bị Missing Script vẫn có thể hiển thị sai. Content validation phải kiểm tra cả **Load, Instantiate, behavior, sound, lighting, animation và performance trên Player**.

## 6. Thay đổi cấu hình: điều chỉnh mã đã tồn tại

**Runtime configuration** thường gồm giá trị đơn giản và chính sách mà game đã có logic để đọc: bật một banner, chọn event content revision, nhân một hệ số hiệu ứng đồ họa trong phạm vi an toàn hoặc bật tính năng cho một nhóm người chơi đã có build hỗ trợ.

```json
{
  "schemaVersion": 1,
  "revision": "cfg-087",
  "minClientBuild": 410,
  "maxClientBuild": 0,
  "contentContract": 3,
  "contentRevision": "island-2.3.4",
  "issuedAtUnixSeconds": 1800000000,
  "expiresAtUnixSeconds": 1800003600,
  "seasonBannerEnabled": true,
  "optionalFxScale": 0.25
}
```

Đây là **dữ liệu minh họa**; thời điểm Unix chỉ phục vụ ví dụ, không phải config hiện hành. Ý nghĩa:

- `schemaVersion`: định dạng cấu hình mà parser hiểu.
- `revision`: ID cho audit, rollout và rollback, **không phải Player version**.
- `minClientBuild`, `maxClientBuild`: dải build được phép nhận cấu hình; quy ước `maxClientBuild = 0` nghĩa là không đặt giới hạn trên.
- `contentContract`: mã hợp đồng nội dung mà Player đã biết; không đồng nghĩa content revision đã tải.
- `contentRevision`: ID của bộ tài nguyên, **không phải URL tùy ý để client thực thi**.
- `issuedAtUnixSeconds`, `expiresAtUnixSeconds`: thời gian phát hành/hết hạn giúp chặn một cached config dùng mãi.
- `seasonBannerEnabled`: chỉ yêu cầu hiển thị khi code và assets đã sẵn sàng.
- `optionalFxScale`: hệ số trang trí 0–1; không được sử dụng cho quyền sở hữu vật phẩm hay thanh toán.

**Config không nên là “remote code dưới dạng JSON”.** Không gửi biểu thức cần eval, tên class tùy ý hay lời gọi API mà client tự thực thi. Feature flag chỉ nên chọn giữa những đường code đã được build và kiểm thử.

### Config từ xa không phải nguồn có thẩm quyền cho mọi dữ liệu

**Không dùng client-side config để quyết định** tiền tệ ảo có giá trị, kết quả mua hàng, quyền dùng item trả phí, xác thực tài khoản hay anti-cheat. Player có thể bị chỉnh sửa, cache giả, clock sai hoặc nhận response bị replay. Quyền hạn phải nằm ở **backend có xác thực/kiểm tra chính sách**; UI config chỉ giúp hiển thị và cải thiện trải nghiệm.

### Giá trị mặc định và offline

Khi mất mạng, người chơi không nên mất menu hoặc kẹt vào vòng lặp loading vô hạn. Một chính sách đơn giản:

1. Game khởi động bằng **safe defaults** đã đóng gói (ví dụ banner OFF, optional VFX scale 0).
2. Nếu có **last-known-good config** còn hạn và tương thích đúng client, dùng tạm.
3. Tải config mới bằng HTTPS với timeout/giới hạn retry.
4. **Validate** schema, build window, content contract, timestamp và giá trị.
5. Chỉ apply config mới nếu hợp lệ; ghi cache sau khi chấp nhận.
6. Khi timeout hoặc config sai: giữ trạng thái an toàn hiện có, ghi mã lỗi phù hợp, không mở khóa tính năng chưa sẵn sàng.

Đây là một policy minh họa: game vận hành offline dài ngày có thể cần chế độ khác, nhưng phải thiết kế rõ **cái gì vẫn hoạt động**, **cái gì chỉ dùng khi online** và **khi nào cache hết hạn**.

## 7. Hợp đồng tương thích giữa code, content và config

Đừng chỉ so ba chuỗi version bằng mắt. Xác định **điều kiện có thể kiểm tra bằng mã**:

| Dấu hiệu | Ví dụ | Được định nghĩa ở đâu? | Sử dụng để |
| --- | --- | --- | --- |
| **Client build** | `412` | Build pipeline/Player version metadata. | Xác định binary và dải config/API tương thích. |
| **Player code/content contract** | `3` | Hợp đồng do game định nghĩa, khóa trong Player. | Chặn remote content cần scripts/schema mới. |
| **Content revision** | `island-2.3.4` | Build content/CDN catalog. | Audit và phân phối bundle cụ thể. |
| **Config revision** | `cfg-087` | Config publication service. | Rollout, rollback và telemetry. |
| **Save schema** | `2` | Data model/migration của game. | Đọc/ghi tiến trình đúng qua các bản. |
| **Backend API compatibility** | `api-v2` | Backend/client contract. | Cũ/mới cùng gọi dịch vụ đúng. |

**Quy tắc chỉ bật một feature:**

\[
\text{Enabled}_{\mathrm{effective}} =
\text{ConfigEnabled} \land
\text{CodeSupportsFeature} \land
\text{ContentReady} \land
\text{UserEligible}.
\]

Nếu event flag = true nhưng Player 412 chưa có màn event, **không bật**. Nếu code có nhưng CDN đang lỗi download, cũng **không bật**. Nếu event đòi kết quả server, điều kiện cuối còn cần **server có thẩm quyền và phiên hợp lệ**.

### Một ma trận tương thích minh họa

| Client | Contract | Content | Config | Kết luận |
| --- | --- | --- | --- | --- |
| Build 412 | 3 | `island-2.3.4`, contract 3 | `cfg-087`, min build 410 | Có thể dùng **sau khi content ready**. |
| Build 409 | 2 | `island-2.3.4`, contract 3 | `cfg-087`, min build 410 | Từ chối config/content mới; dùng fallback phù hợp. |
| Build 412 | 3 | Download revision mới thất bại | `cfg-087` bật banner | Giữ feature OFF, báo content chưa sẵn sàng. |
| Build 413 | 4 | Content contract 3 | Config yêu cầu contract 3 | Không tự suy tương thích; cần adapter/compatibility policy đã test. |
| Build 412 | 3 | Content contract 3 | Config sai schema hoặc hết hạn | Không apply; dùng config cũ còn hợp lệ hoặc bundled defaults. |

**Không dùng so sánh string tùy tiện** cho các version như `"2.10" > "2.9"` bằng lexicographical order. Trong bài, `clientBuild` và `contentContract` là số nguyên có định nghĩa rõ; `contentRevision` chỉ là **identifier** được tra cứu theo manifest có thẩm quyền, không làm toán với tên revision.

## 8. C# — DTO cấu hình có schema và chính sách kiểm tra

Ví dụ này dùng một **data contract do game sở hữu**, không gắn với API cụ thể của dịch vụ config. Các giá trị runtime từ server **không được áp dụng thẳng vào gameplay** nếu chưa qua validation.

Tạo file runtime **`ReleaseConfig.cs`**:

```csharp
using System;

[Serializable]
public sealed class ReleaseConfig
{
    public int schemaVersion;
    public string revision;
    public int minClientBuild;
    public int maxClientBuild; // 0: không giới hạn trên.
    public int contentContract;
    public string contentRevision;
    public long issuedAtUnixSeconds;
    public long expiresAtUnixSeconds;

    public bool seasonBannerEnabled;
    public float optionalFxScale;
}

public static class ReleasePolicy
{
    private const long MaximumLifetimeSeconds = 7 * 24 * 60 * 60;

    public static ReleaseConfig SafeDefaults(int supportedContract)
    {
        // Fallback này do client đã build quyết định,
        // không phải một "remote config" cần cấp quyền.
        return new ReleaseConfig
        {
            schemaVersion = 1,
            revision = "bundled-safe",
            minClientBuild = 1,
            maxClientBuild = 0,
            contentContract = supportedContract,
            contentRevision = "bundled",
            seasonBannerEnabled = false,
            optionalFxScale = 0f
        };
    }

    public static bool TryValidate(
        ReleaseConfig candidate,
        int clientBuild,
        int supportedContentContract,
        long nowUnixSeconds,
        out string reason)
    {
        if (candidate == null || candidate.schemaVersion != 1)
        {
            reason = "Unsupported config schema.";
            return false;
        }

        if (!IsSafeId(candidate.revision) ||
            !IsSafeId(candidate.contentRevision))
        {
            reason = "Missing or invalid revision ID.";
            return false;
        }

        if (candidate.minClientBuild < 1 ||
            clientBuild < candidate.minClientBuild ||
            (candidate.maxClientBuild != 0 &&
             (candidate.maxClientBuild < candidate.minClientBuild ||
              clientBuild > candidate.maxClientBuild)))
        {
            reason = "Client outside supported build window.";
            return false;
        }

        // Trong lab dùng equality để tránh đoán compatibility.
        if (supportedContentContract < 1 ||
            candidate.contentContract != supportedContentContract)
        {
            reason = "Content contract incompatible.";
            return false;
        }

        if (candidate.issuedAtUnixSeconds <= 0 ||
            candidate.issuedAtUnixSeconds > nowUnixSeconds + 300 ||
            candidate.expiresAtUnixSeconds <= nowUnixSeconds ||
            candidate.expiresAtUnixSeconds <= candidate.issuedAtUnixSeconds ||
            candidate.expiresAtUnixSeconds -
                candidate.issuedAtUnixSeconds > MaximumLifetimeSeconds)
        {
            reason = "Config expired or invalid time window.";
            return false;
        }

        if (float.IsNaN(candidate.optionalFxScale) ||
            float.IsInfinity(candidate.optionalFxScale) ||
            candidate.optionalFxScale < 0f ||
            candidate.optionalFxScale > 1f)
        {
            reason = "optionalFxScale outside allowed range.";
            return false;
        }

        reason = null;
        return true;
    }

    // Điều kiện bật feature: config đúng không đồng nghĩa asset sẵn.
    public static bool CanShowSeasonBanner(
        ReleaseConfig config,
        string readyContentRevision,
        bool codeSupportsBanner,
        bool userEligible)
    {
        return config != null &&
            config.seasonBannerEnabled &&
            codeSupportsBanner &&
            userEligible &&
            string.Equals(
                config.contentRevision,
                readyContentRevision,
                StringComparison.Ordinal);
    }

    private static bool IsSafeId(string value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > 48)
            return false;

        foreach (char c in value)
        {
            // ID chỉ gồm những ký tự đã cho phép, không làm URL/path.
            if (!(c >= 'a' && c <= 'z') &&
                !(c >= 'A' && c <= 'Z') &&
                !(c >= '0' && c <= '9') &&
                c != '-' && c != '_' && c != '.')
                return false;
        }

        return true;
    }
}
```

### Ý nghĩa các rào chắn

- **Schema check:** client chỉ hiểu `schemaVersion = 1`; thay schema không được lặng lẽ thêm field mang nghĩa khác rồi hy vọng bản cũ diễn giải đúng.
- **Build window:** config mới không đi xuống client đã quá cũ. `maxClientBuild=0` nghĩa không giới hạn trên; game khác có thể chọn range chặt hơn.
- **Exact content contract:** bài lab yêu cầu bằng nhau. Trong production có thể hỗ trợ nhiều contract nếu **đã có ma trận và test tương thích**, không đơn giản thay `==` bằng `>=` cho tiện.
- **ID hợp lệ:** không cho remote config gửi URL/path tùy ý qua field revision. Trong production còn phải xác thực revision có trong **trusted manifest** của hệ content.
- **Thời hạn:** tránh một cache quá cũ bật nhầm sự kiện. Đồng hồ thiết bị có thể lệch hoặc bị chỉnh, nên **không dùng client clock làm nguồn bảo mật/quyền truy cập**; backend vẫn quyết định các quyền thực tế.
- **Giới hạn hệ số:** giữ cường độ hiệu ứng trong khoảng thiết kế 0–1. Không cho JSON bất kỳ thay physics damage, economy hoặc thanh toán.
- **CanShowSeasonBanner:** code hỗ trợ và **ready content revision khớp chính xác** trước khi bật UI. Biến `readyContentRevision` chỉ được đặt sau khi loader/content validator xác nhận tải/khởi tạo thành công, không lấy trực tiếp từ JSON.

Ví dụ này là **policy nhỏ mang tính bài học**. Một bản thương mại còn có signature/integrity, audience rollout, authentication, sequence chống replay và backend policy tương ứng nếu cần. **Config được cache bằng PlayerPrefs không có bảo đảm chống chỉnh sửa**.

## 9. C# — tải cấu hình bằng HTTPS và fallback khi không có mạng

Game có thể đọc config ở Bootstrap, trước khi vào scene chính. Tạo file runtime **`ReleaseConfigLoader.cs`**; ví dụ dùng UnityWebRequest và `JsonUtility` sẵn có trong Unity, tránh phụ thuộc một vendor SDK cụ thể. Đưa component vào một GameObject có vòng đời được quản lý rõ trong scene Bootstrap.

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public sealed class ReleaseConfigLoader : MonoBehaviour
{
    [Header("Build identity - demo only")]
    [SerializeField, Min(1)] private int clientBuild = 412;
    [SerializeField, Min(1)] private int supportedContract = 3;

    [Header("Configuration endpoint (HTTPS)")]
    [SerializeField] private string configUrl =
        "https://example.invalid/islandquest/config.json";

    private const string CachedConfigKey =
        "release.last_good_config.v1";

    public ReleaseConfig Current { get; private set; }
    public event Action<ReleaseConfig> Changed;

    private IEnumerator Start()
    {
        // Luôn có trạng thái an toàn dù server không truy cập được.
        Apply(ReleasePolicy.SafeDefaults(supportedContract));

        if (TryParseValidated(
            PlayerPrefs.GetString(CachedConfigKey, ""),
            out ReleaseConfig cached))
        {
            Apply(cached);
        }

        // URL được cấu hình ở build, không nhận từ JSON bên ngoài.
        if (!Uri.TryCreate(configUrl, UriKind.Absolute, out Uri uri) ||
            uri.Scheme != Uri.UriSchemeHttps)
        {
            Debug.LogWarning("[CONFIG] HTTPS URL missing/invalid.");
            yield break;
        }

        using (UnityWebRequest request =
            UnityWebRequest.Get(configUrl))
        {
            request.timeout = 8;
            yield return request.SendWebRequest();

            if (!this || !isActiveAndEnabled)
                yield break;

            if (request.result != UnityWebRequest.Result.Success)
            {
                Debug.LogWarning("[CONFIG] Network unavailable.");
                yield break;
            }

            string json = request.downloadHandler.text;
            if (!TryParseValidated(json, out ReleaseConfig next))
            {
                Debug.LogWarning("[CONFIG] Rejected invalid config.");
                yield break;
            }

            Apply(next);
            PlayerPrefs.SetString(CachedConfigKey, json);
            PlayerPrefs.Save(); // Một lần sau accepted update.
        }
    }

    private bool TryParseValidated(
        string json, out ReleaseConfig result)
    {
        result = null;
        if (string.IsNullOrWhiteSpace(json))
            return false;

        try
        {
            ReleaseConfig parsed =
                JsonUtility.FromJson<ReleaseConfig>(json);

            long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (!ReleasePolicy.TryValidate(
                parsed, clientBuild, supportedContract, now,
                out string reason))
            {
                Debug.LogWarning("[CONFIG] " + reason);
                return false;
            }

            result = parsed;
            return true;
        }
        catch (Exception)
        {
            // Không hiển thị response/raw credential trong log.
            return false;
        }
    }

    private void Apply(ReleaseConfig config)
    {
        Current = config;
        Changed?.Invoke(config);
    }
}
```

### Kết nối scene và các giới hạn thực tế

1. Gắn `ReleaseConfigLoader` lên Bootstrap, cấu hình HTTPS endpoint **thuộc domain được tin cậy**. `example.invalid` là địa chỉ cố ý không hoạt động; **không có yêu cầu kết nối thật** trong bài học.
2. **Client build/contract không nên nhập tay trong production.** Đọc từ metadata build do CI đóng gói, hoặc một asset generated theo phiên bản build có test. Hai field Inspector chỉ giúp workshop tái tạo ca build 412.
3. UI scene mới đọc `Current` khi `OnEnable`, đồng thời subscribe/unsubscribe `Changed` để không mất config được apply trước khi scene load. Nếu loader bị destroy khi chuyển scene, phải có composition root/state lifetime thay thế.
4. Trong ví dụ, response download được parse trên Unity main thread; với JSON rất lớn, cần đo allocations/latency và thiết kế parsing phù hợp. **Config nên nhỏ**, không phải container cho asset hoặc blob save.
5. `PlayerPrefs` chỉ là **cache tiện dụng, không chống giả mạo**. Khi cache hỏng/hết hạn, code tự về bundled defaults. Thiết kế production có thể lưu checksum/signature và chính sách server.
6. HTTPS cần dùng certificate validation mặc định, tránh tự viết handler **bỏ kiểm tra TLS**. Đảm bảo API endpoint không cho attacker redirect tới host không được tin cậy hoặc gửi nội dung sai scope.
7. Request timeout là 8 giây **dữ kiện minh họa**; muốn giảm thời gian chờ vào menu, có thể tải config không chặn gameplay hoặc có retry/backoff ngắn khi kết nối phục hồi.
8. Khi app pause/scene unload, operation bị hủy dở có thể không hoàn tất; production cần quản lý owner và cancellation/timeouts tập trung, tránh áp callback vào scene đã bị hủy.

**Quan trọng:** việc `Apply(next)` chỉ cập nhật **data state**, không tự tải bundle và không cấp quyền game economy. Một presenter muốn hiển thị seasonal banner vẫn phải gọi `CanShowSeasonBanner(Current, readyRevision, codeSupportsBanner, eligible)`. Nếu chưa tải content, flag true vẫn không đủ.

## 10. NUnit EditMode tests cho hợp đồng cấu hình

Vì policy là C# thuần, có thể kiểm thử bằng **Unity Test Framework/NUnit** trong EditMode mà không cần gọi mạng. Thời gian hiện tại được truyền vào dưới dạng số Unix giả, giúp test có thể lặp lại.

Tạo **`ReleasePolicyTests.cs`** trong test assembly phù hợp với Unity version:

```csharp
using NUnit.Framework;

public sealed class ReleasePolicyTests
{
    private const long Now = 1800000300;

    private static ReleaseConfig Valid()
    {
        return new ReleaseConfig
        {
            schemaVersion = 1,
            revision = "cfg-087",
            minClientBuild = 410,
            maxClientBuild = 0,
            contentContract = 3,
            contentRevision = "island-2.3.4",
            issuedAtUnixSeconds = Now - 60,
            expiresAtUnixSeconds = Now + 1200,
            seasonBannerEnabled = true,
            optionalFxScale = 0.25f
        };
    }

    [Test]
    public void CompatibleClientAcceptsValidConfig()
    {
        Assert.IsTrue(ReleasePolicy.TryValidate(
            Valid(), 412, 3, Now, out string reason),
            reason);
    }

    [Test]
    public void OlderBuildRejectsConfig()
    {
        Assert.IsFalse(ReleasePolicy.TryValidate(
            Valid(), 409, 3, Now, out _));
    }

    [Test]
    public void WrongContentContractRejected()
    {
        Assert.IsFalse(ReleasePolicy.TryValidate(
            Valid(), 412, 4, Now, out _));
    }

    [Test]
    public void ExpiredConfigRejected()
    {
        var config = Valid();
        config.expiresAtUnixSeconds = Now - 1;
        Assert.IsFalse(ReleasePolicy.TryValidate(
            config, 412, 3, Now, out _));
    }

    [Test]
    public void OutOfRangeOptionalFxRejected()
    {
        var config = Valid();
        config.optionalFxScale = 4f;
        Assert.IsFalse(ReleasePolicy.TryValidate(
            config, 412, 3, Now, out _));
    }

    [Test]
    public void BannerRequiresMatchingReadyContent()
    {
        var config = Valid();
        Assert.IsFalse(ReleasePolicy.CanShowSeasonBanner(
            config, "island-2.3.3", true, true));

        Assert.IsTrue(ReleasePolicy.CanShowSeasonBanner(
            config, "island-2.3.4", true, true));

        Assert.IsFalse(ReleasePolicy.CanShowSeasonBanner(
            config, "island-2.3.4", false, true));
    }

    [Test]
    public void BundledFallbackDisablesOptionalFeature()
    {
        var defaults = ReleasePolicy.SafeDefaults(3);
        Assert.IsFalse(defaults.seasonBannerEnabled);
        Assert.AreEqual(0f, defaults.optionalFxScale);
    }
}
```

**Giới hạn chứng cứ:** các test này chứng minh logic `ReleasePolicy` ở dữ liệu đã tạo, **không chứng minh CDN cập nhật catalog đúng**, không chứng minh UnityWebRequest được chạy trên Android/iOS, không chứng minh backend có authorization và không đo frame time. Cần thêm PlayMode/Player tests và sandbox server khi tích hợp thật.

**Một lỗi test nên bắt:** server gửi `contentContract=4` trong khi client 412 chỉ biết 3. Nếu implementation chỉ kiểm tra `minClientBuild` rồi bật flag, game có thể load prefab chứa component mới chưa compile trong Player. Test `WrongContentContractRejected` làm rõ lỗi logic trước khi phát hành.

## 11. Thứ tự rollout khi một tính năng cần cả ba lớp

Một sự kiện **Season Island** có logic code mới, prefab boss, hiệu ứng âm thanh và cờ bật. Đừng publish config `seasonBannerEnabled=true` ngay khi nghệ sĩ upload bundle. Quy trình có thể kiểm chứng:

```mermaid
flowchart TD
    A["1. Build client với code hỗ trợ event, flag OFF"] --> B["2. QA Player trên Android/iOS/desktop theo scope"]
    B --> C["3. Phát Player có hỗ trợ, theo dõi adoption"]
    C --> D["4. Build và upload content revision + dependencies"]
    D --> E["5. Verify catalog/hash + download/instantiate trên các client hợp lệ"]
    E --> F["6. Rollout config cho cohort nhỏ"]
    F --> G{"Crash, content errors, latency đạt ngưỡng?"}
    G -->|Có| H["Mở rộng cohort + theo dõi"]
    G -->|Không| I["Tắt flag / chọn revision an toàn"]
```

**Các bước vận hành cụ thể:**

1. **Code “dark launch”:** Player mới có code/UI xử lý event, nhưng flag mặc định **OFF**. Code cũ phải tiếp tục xử lý những phần gameplay không liên quan.
2. **Kiểm thử Player:** logic event, prefab script references, savegame, network, memory và frame pacing phải đạt trên target được hỗ trợ.
3. **Phát Player:** không giả định 100% thiết bị cập nhật tức thì. Dùng thống kê **active client build distribution** (không cần thu dữ liệu cá nhân quá mức).
4. **Content upload:** đưa đủ catalog + bundles + dependencies tới CDN, có manifest/hash và đúng platform. **Không đổi con trỏ active catalog khi bundles chưa có**.
5. **Prefetch và xác minh:** canary device tải content, kiểm tra kích thước, checksum/transport, load scene/prefab, component, animation/audio và tính năng hoạt động.
6. **Config rollout:** phát một revision config theo client window và cohort, flag true **chỉ cho client có code, content và eligibility**.
7. **Mở rộng dần:** theo dõi crash-free sessions, load failure, network timeouts, FPS, retention và các chỉ báo gameplay. Có ngưỡng dừng rollout.
8. **Dừng an toàn:** khi có hồi quy, tắt feature flag trước, sau đó điều tra content/code; không tiếp tục phục vụ catalog lỗi cho client mới.

### Lệnh bật flag không thay thế xác minh bundle

Một dòng config có `contentRevision="island-2.3.4"` chỉ nói **muốn dùng revision đó**. Trạng thái `ContentReady` phải đến từ hệ tải thực tế: danh sách dependencies cần thiết đã tải/verify, prefab có thể load/instantiate và nội dung tương thích. Khi content còn tải, có thể hiển thị progress UI và giữ tính năng ở **Pending**, không đánh thành **Enabled**.

### Tránh tạo hai bộ nội dung bất nhất

Giả sử catalog mới được cập nhật giữa một scene chiến đấu; character prefab cũ còn sống, nhưng skill VFX được load từ bundle mới. Nếu hai phiên bản thay đổi model/animation contract, scene có thể gặp state bất thường. **Chọn điểm chuyển revision an toàn** (ví dụ menu hoặc sau khi thoát level) hoặc giữ một snapshot content/manifest cho vòng chơi đang hoạt động.

**Với Addressables:** handles và reference counts phải được release theo quy tắc SDK. Cập nhật catalog không xóa tức thì GameObject đã Instantiate; nhóm cần flow riêng cho khi nào object cũ rời game và khi nào những lần load mới lấy revision khác. Không cố “ép thay prefab trực tiếp trong thế giới” bằng cách release dependency khi instance vẫn cần nó.

### Thời gian rollout và cache

Config/CDN có **cache TTL, edge propagation, retry** và client offline. Lúc server publish revision mới không đồng nghĩa mọi máy thấy ngay. Cần đo **thời điểm client nhận/đã áp dụng revision**, không chỉ thời điểm admin nhấn Publish. Nếu một phiên chơi cần hành vi nhất quán, có thể **chốt config snapshot cho session**, chỉ áp revision mới khi an toàn.

## 12. Rollback: ba lớp có khả năng hoàn tác khác nhau

“Rollback” không phải một nút dùng được cho mọi loại thay đổi. Hãy phân loại **đã phát hành tới đâu, có thể đảo ngược những gì, dữ liệu nào đã bị ghi**.

| Lớp | Cách giảm tác động nhanh | Những gì không tự khôi phục |
| --- | --- | --- |
| **Config** | Tắt flag, trả về revision hợp lệ trước, chuyển traffic/cohort về policy an toàn. | Side effects đã thực hiện: mua hàng, phần thưởng, save/server writes. Client offline/cached có thể chưa nhận lệnh tắt. |
| **Content** | Đưa catalog pointer về revision cũ tương thích, giữ bundles cũ trên CDN, ngừng phân phối bundle lỗi. | Instances đã load trong RAM, asset cache trên client, nội dung save tham chiếu item mới. |
| **Code/Player** | Dừng rollout, phát hotfix build mới, tắt feature nếu có kill switch, cung cấp fallback/maintenance. | Không dễ ép mọi người dùng hạ app trên mobile; schema/backend đã migrate có thể không tương thích. |
| **Backend/API** | Feature gate phía server, rollback endpoint hoặc deploy bản server tương thích. | Transaction đã commit; dữ liệu đã migrate hoặc third-party side effects. |

### Quy tắc rollback content

- **Giữ bundles/catalogs cũ** trong thời hạn tương thích cần thiết, đặc biệt khi có client chưa cập nhật. URL phải vẫn khả dụng cho client đã ghi catalog cũ.
- Gắn content với **revision bất biến**, tránh sửa bytes phía sau cùng URL nếu caching/canonical hash phụ thuộc nội dung. Phát mới bằng revision/hash mới, rồi thay **con trỏ lựa chọn**.
- Khi rollback, cập nhật con trỏ để client **mới tải** bản phù hợp, không coi đó là lệnh xóa mọi bundle mà client đang dùng.
- Kiểm tra việc **re-enable** event hoặc sử dụng save đã phát sinh item mới sau rollback. Nếu item type chỉ tồn tại trong code/content mới, client cũ có thể không render được inventory.
- Thử rollback trên staging **với dữ liệu giả** trước release; không dùng save của người chơi thật như test fixture.

### Quy tắc rollback config

Nếu config có hiệu lực tức thời, một kill switch tốt phải có thể **giảm chức năng trang trí** mà không khiến client thiếu dependencies. Đừng dùng config để gọi các mã chưa có hoặc xóa schema save. Một game offline lâu có thể tiếp tục dùng last-known-good cho tới hết TTL; do đó kill switch phía client không có bảo đảm dừng tức thì trên mọi thiết bị. Với sự kiện có giá trị kinh tế/bảo mật, backend phải tự ngăn thao tác bị cấm.

### Quy tắc rollback code

Trên desktop launcher, nhóm có thể cung cấp bản rollback tùy nền tảng. Trên mobile store, không mặc định “nhấn rollback sẽ hạ mọi client”. Tác vụ thực tế thường là **dừng phân phối bản lỗi, tắt tính năng nếu có, xây hotfix** và giữ backend/content tương thích với nhiều client đang lưu hành.

## 13. Tiến trình người chơi và backend API là lớp trạng thái thứ tư

Code, content và config thay đổi thế nào cũng có thể ảnh hưởng dữ liệu **đã ghi**. Ví dụ bản 413 tạo `ItemType=EventRelic` vào cloud save. Khi người chơi quay về client 412 chưa biết item đó, việc rollback catalog **không tự làm cho save cũ hiểu item mới**.

### Nguyên tắc tương thích dữ liệu

| Trường hợp | Cách bảo vệ |
| --- | --- |
| Client cũ đọc save mới | Versioned data contract, skip unknown fields khi có thể, migration/compatibility tests và fallback UI cho item chưa biết. |
| Client mới đọc save cũ | Migration có test trên golden saves, backup/version hoặc quá trình upgrade an toàn. |
| Hai thiết bị chạy hai build khác nhau | Backend xác minh revision/concurrency, không cho một thiết bị cũ im lặng ghi đè tiến trình mới. |
| Event bị tắt sau khi đã trả phần thưởng | Không xóa phần thưởng hợp lệ bằng config; có chính sách server-side và audit nếu cần điều chỉnh. |
| Người chơi offline trong lúc content update | Giữ bản local usable hoặc thông báo yêu cầu mạng trước khi vào mode cần nội dung mới. |
| Backend đổi API | Duy trì dải client supported, có capability negotiation hoặc minimum version policy được kiểm thử. |

**Không để client tự quyết quyền nhận vật phẩm trả phí từ `seasonBannerEnabled`.** Server phải kiểm tra danh tính, điều kiện sự kiện, transaction và idempotency. Config UI có thể ẩn/hiện nút nhưng **không bảo vệ một endpoint thanh toán**.

### Khả năng đọc ngược và ghi thuận

Một chiến lược đáng cân nhắc là **read-old/write-new** sau migration, nhưng “write-new” có thể làm bản client cũ không đọc được. Nếu còn nhiều người dùng ở client cũ, nhóm phải quyết định **dual-read, dual-write, compatibility schema, rolling migration** hoặc yêu cầu nâng app có thông báo rõ. Các lựa chọn này cần dựa trên product requirements, không tự gộp vào content catalog.

### Backend feature flag không giống client feature flag

Nếu server bật/tắt event, client có thể hiển thị trạng thái tương ứng, nhưng **server là nguồn sự thật** cho thao tác có giá trị. Với feature không nhạy cảm (banner hoặc optional VFX), local config hợp lệ có thể đủ. Với tiền tệ, leaderboard, purchase, multiplayer authority hoặc cloud progression, cần kiểm tra quyền và trạng thái trên backend.

## 14. Quan sát sau phát hành: đo cả ba kênh

Một rollout tốt cần **thông tin có thể chẩn đoán**, không chỉ số lượt tải app. Phân đoạn theo **client build × content revision × config revision × platform**, vì cùng một bug có thể chỉ xảy ra ở một tổ hợp:

| Metric | Ý nghĩa | Nên gắn nhãn |
| --- | --- | --- |
| **App version adoption** | Bao nhiêu phiên chạy bản cũ/mới? | Build/channel/OS. |
| **Crash-free sessions** | Code/native/plugin có gây crash? | Build/backend/OS/device class. |
| **Content download failure** | Bundle/catalog CDN lỗi, timeout, disk full, checksum mismatch. | Platform/content revision/region mức tổng hợp. |
| **Asset load/instantiate failure** | Key sai, dependency/script/shader không tương thích. | Content key dạng an toàn, contract/revision/build. |
| **Config validation rejection** | Schema/build window/TTL/field không hợp lệ. | Config revision/build/reason code. |
| **Feature effective readiness** | Flag true nhưng asset/code/eligibility chưa đạt. | Desired vs effective feature state. |
| **Startup/load duration p50/p95/p99** | Download/unpack/asset initialization gây chậm? | Thiết bị/quality/content revision. |
| **Main Thread/GPU p95/p99** | Content mới có làm frame vượt budget? | Build/content/scene/device. |
| **Memory and disk usage** | Cached bundles/loaded textures hoặc materials tích tụ. | Revision, peak RAM, cache size. |
| **Save/API errors** | New content/config có làm backend conflict? | Build/API/schema, mã lỗi đã chuẩn hóa. |

### Theo dõi lỗi có khả năng hành động

Một dashboard chỉ hiển thị “crash tăng” thiếu khả năng khoanh vùng. Kịch bản thực:

1. Build 412 và 413 đều ổn trước rollout.
2. Sau khi bật `cfg-087` cho 5% cohort, **Addressables load failure** tăng trên một tập thiết bị Android.
3. Log có content revision và key. Nhóm so **Android bundles** với manifest, không vội rollback Player code.
4. Đặt flag OFF hoặc chọn content revision đã ổn định cho cohort bị ảnh hưởng; kiểm tra cache, CDN và shader/asset import.
5. Chỉ mở lại rollout sau khi Player smoke và device-specific tests đạt.

**Đừng ghi raw player token, URL có query secret, location data hoặc full save JSON vào analytics.** Báo cáo chỉ cần revision, build, status code, timing và loại lỗi đủ để quyết định.

### Đo hiệu năng đúng kênh

- **Code build:** so CPU frame time, GC alloc, network calls, scene init và crash rates trên cùng thiết bị/kịch bản.
- **Content:** so texture/memory size, draw calls, shader variants, AudioClip streaming, asset load duration, network bytes và cache growth.
- **Config:** thường nhỏ, nhưng thay hệ số quality/spawn/VFX có thể làm CPU/GPU khác; log **giá trị hiệu lực** khi phân tích.
- **Không coi `Time.deltaTime` là GPU timing.** Dùng Unity Profiler/Frame Debugger/GPU tools theo khả năng platform, thu Player p95/p99, memory và thermal dưới điều kiện gần thực tế.

### Định nghĩa ngưỡng dừng rollout

Một ví dụ **chỉ để thảo luận**: dừng rollout khi crash-free sessions giảm quá 1 điểm phần trăm so baseline, content download failures vượt 2%, hoặc p95 loading tăng 50% trên cùng device cohort. Những ngưỡng này **không phải chuẩn chung**; production phải định nghĩa theo kích thước mẫu, SLO nội bộ và mức độ rủi ro. Một sự cố security/purchase cần ưu tiên dừng ngay theo quy trình riêng, không chờ đủ số liệu thống kê.

## 15. Bài thực hành: xây kế hoạch phát hành Island Quest

**Bối cảnh:** Island Quest có bản Player **412** với **content contract 3**, hỗ trợ banner sự kiện và logic một loại boss cơ bản. Game tải prefab/AudioClip qua Addressables và nhận cấu hình từ endpoint HTTPS. Đội muốn ra một sự kiện mùa mới nhưng vẫn có người chơi ở **build 409, contract 2**. Build 413 sắp phát hành với **content contract 4** và một class kỹ năng boss mới.

### Dữ kiện cố định

| Thành phần | Giá trị của bài thực hành |
| --- | --- |
| Active client A | Build **409**, contract **2**, không có logic banner mới. |
| Active client B | Build **412**, contract **3**, có logic banner và code boss cơ bản. |
| Client C sắp ra mắt | Build **413**, contract **4**, có thêm C# boss ability class mới. |
| Content hiện hành | `island-2.3.3`, contract 3, prefab/âm thanh cũ. |
| Content ứng viên | `island-2.3.4`, contract 3, banner và skin mới, không có script mới. |
| Config ứng viên | `cfg-087`, min build 410, contract 3, content revision `island-2.3.4`, flag ON. |
| Content tương lai | `island-2.4.0`, contract 4, prefab dùng boss ability chỉ có trong build 413. |
| Default an toàn | Banner OFF, optional FX 0, có menu/gameplay cơ bản offline. |
| Server | Kiểm tra quyền/điều kiện nhận reward; không tin flag trên client. |
| Môi trường đo | Staging CDN/config, Player trên target thực, dữ liệu test không chứa thông tin thật. |

### Phần A — phân loại bốn yêu cầu độc lập

Phân loại từng thay đổi thành **Code**, **Content**, **Config** hoặc **phối hợp**, và giải thích điều kiện:

1. Fix một lỗi C# gây damage gấp đôi khi `FixedUpdate` chạy cùng coroutine.
2. Thay texture/mô hình skin đã dùng shader, material và script có sẵn trong build 412.
3. Tạm tắt banner sự kiện vì CDN đang chậm; không thay dữ liệu thưởng đã phát.
4. Thêm boss ability class mới rồi đưa prefab boss cần class đó vào một remote bundle.

**Không gộp các tình huống thành một câu trả lời “upload một bản patch”.** Mỗi ca có mức thay đổi, phụ thuộc và rollback riêng.

### Phần B — phát sự kiện cho build 412

5. Tạo bundle/catalog ứng viên `island-2.3.4` từ Addressables với platform settings phù hợp. Kiểm tra GUID scripts, shader variants, dependencies và content contract 3.
6. Upload catalog/hash/bundles vào staging CDN; kiểm tra URL không trả lỗi và mọi dependency cần tải đều có sẵn. Giữ revision `island-2.3.3` để rollback.
7. Dùng Player build 412 tải và instantiate skin/banner mới; ghi `readyContentRevision` **chỉ sau khi tải, validate và load thành công**.
8. Chạy `ReleasePolicyTests` ở mục 10, bổ sung PlayMode test để xác nhận khi ready revision khác `island-2.3.4` thì banner vẫn OFF.
9. Phát `cfg-087` cho một nhóm nhỏ client 412: ban đầu OFF cho tới khi content ready. Không gửi revision này cho build 409/contract 2.
10. Theo dõi crash/content errors/frame time, tăng cohort có kiểm soát; công bố ngày giờ, owner và ngưỡng rollback.

### Phần C — phát mã boss mới cho build 413

11. Build Player 413 có class mới, kiểm tra IL2CPP/managed stripping, Addressables references và save compatibility. **Không đưa `island-2.4.0` cho Player 412** nếu prefab tham chiếu class chỉ có ở 413.
12. Phát Player 413 qua kênh app theo platform. Theo dõi adoption, chừa khoảng tương thích cho 409/412 hoặc đưa ra minimum version policy rõ ràng.
13. Upload `island-2.4.0` trên kênh content contract 4; không ghi đè đường dẫn/caches contract 3 đang hoạt động. Kiểm tra tải prefab boss trên Player 413.
14. Xuất config **riêng cho contract 4**, bật boss event chỉ với cohort đã có code/content đúng; phân biệt build 413 với 412 trong telemetry.
15. Thực hiện giả lập rollback: tắt event flag, chuyển content pointer về revision an toàn **cùng contract**, xác minh old client vẫn dùng được menu/save và server không xoá item hợp lệ.

### Phần D — kiểm thử mất mạng và cấu hình hỏng

16. Khi offline lúc khởi động, xác nhận app dùng bundled defaults hoặc last-known-good **còn hạn, tương thích**; không kẹt ở màn chờ config.
17. Trả về JSON sai schema, `optionalFxScale=4`, config quá hạn hoặc content contract 4 cho client 412; tất cả phải bị từ chối có lý do.
18. Mô phỏng config flag true nhưng bundle download thất bại: **feature effective OFF**, gameplay cũ vẫn hoạt động.
19. Với người chơi đang ở scene chiến đấu, chỉ chuyển content revision khi trở về điểm an toàn thay vì thay instance đang dùng.
20. Kiểm thử lưu tiến trình khi một item sự kiện đã tồn tại; client cũ phải có chính sách đọc item lạ hoặc phiên bản tối thiểu rõ ràng, không tự xoá item trong bản save.

### Phép tính rollout minh họa

Giả sử cohort canary có **2.000 thiết bị**, mỗi thiết bị cần tải mới **36 MB** content đã nén, không tính HTTP overhead/cache hit. Lưu lượng tối đa lý thuyết cho một lượt tải đầy đủ là:

\[
2.000 \times 36\ \text{MB} = 72.000\ \text{MB}
= 72\ \text{GB}
\]

với quy ước **1 GB = 1.000 MB** cho ví dụ này. Đây là **dữ kiện giả định**, không phải chi phí CDN thật. Trên thực tế, cache, retry, platform variants, download hủy, edge distribution và compression sẽ khiến băng thông thực khác. Nếu chỉ đổi một JSON config vài KB, **không nên bắt 2.000 thiết bị tải lại bundle 36 MB**.

### Bảng kết quả cần nộp

| Test ID | Tình huống | Kết quả kỳ vọng | Bằng chứng cần ghi |
| --- | --- | --- | --- |
| **R01** | Build 412 + content contract 3 | Có thể load revision contract 3. | Player log, prefab/sound behavior. |
| **R02** | Build 409 + `cfg-087` | Từ chối config không tương thích. | Validation reason và fallback. |
| **R03** | Build 412 nhận content contract 4 | Không kích hoạt event/boss mới. | Compatibility gate. |
| **R04** | Flag ON, bundle chưa ready | Không hiện banner; gameplay bình thường. | Desired/effective flag và logs. |
| **R05** | Content revision đúng, config hợp lệ | Banner được bật cho cohort đủ điều kiện. | Effective state trên Player. |
| **R06** | URL/config lỗi hoặc hết hạn | Fallback an toàn, không block menu vô hạn. | Offline test/video/log. |
| **R07** | Thay skin bằng Addressables | Load/instantiate/release đúng, shader và audio ổn. | Memory/Profiler và image comparison. |
| **R08** | Prefab boss tham chiếu C# mới | Chỉ phát cho build 413 có implementation. | Missing Script check, IL2CPP Player. |
| **R09** | Rollback config | Flag tắt theo TTL/refresh policy. | Revision trước/sau, timing. |
| **R10** | Rollback content | Bundles cũ vẫn còn và catalog pointer hợp lệ. | CDN requests và load tests. |
| **R11** | Build 409/412 đang lưu hành | Không bị breaking API/asset/schema âm thầm. | Old-client smoke/save tests. |
| **R12** | Metric sau canary | Có phân đoạn build/content/config và chỉ số lỗi. | Dashboard hoặc test log tổng hợp. |
| **R13** | Device performance | Không vượt ngân sách FPS/memory đã chốt. | Player p95/p99, RAM, thermal nếu có. |

**Tiêu chí đạt:** phân loại đúng ba kênh, dùng hợp đồng tương thích để chặn config/content không phù hợp, có **fallback offline**, chứng minh code mới không thể đến với client cũ chỉ bằng remote prefab, có kế hoạch publish/rollback và bằng chứng Player thật. Ca chưa chạy phải ghi **Not Tested**, không tự điền PASS.

## 16. Ma trận lỗi thường gặp khi vận hành

| Triệu chứng | Nguyên nhân có thể | Hướng chẩn đoán và xử lý |
| --- | --- | --- |
| Đã bật flag nhưng không thấy banner | Client chưa có code, content chưa ready, sai cohort hoặc config chưa refresh. | Log build/contract/revisions/ready state, kiểm tra effective gate. |
| Config đã tắt nhưng vài máy vẫn thấy event | Client offline hoặc giữ cache còn TTL, session snapshot cũ. | Phân biệt publish vs apply time; server chặn hoạt động nhạy cảm. |
| Prefab remote hiển thị Missing Script | Content cần C# implementation không có trong Player hoặc GUID/type đổi. | Kiểm tra script references, content contract và old-client matrix. |
| Android load được nhưng iOS không | Bundle sai platform, texture/shader/renderer dependencies khác. | Build bundles đúng target, Player logs và staging CDN paths. |
| Lỗi chỉ xảy ra trên build 412 | Catalog/config/schema hoặc API chỉ không tương thích với build đó. | So build + content + config tuple, test old client. |
| Update catalog nhưng object đang chơi không đổi | Instance/asset handle cũ vẫn tồn tại. | Chuyển revision ở điểm an toàn, quản lý handle/instance lifetime. |
| Một scene nạp mất material/shader | Shader/variant không có trong Player hoặc pipeline mismatch. | Shader variant inclusion, render pipeline, platform Player capture. |
| Tải đủ bundle nhưng vẫn thiếu asset | Dependency/key/catalog hoặc asset build khác revision. | Validate content manifest, key, hashes, dependency graph. |
| Dùng URL cũ sau rollback lại 404 | Đã xóa bundles cũ khỏi CDN. | Khôi phục artifact bất biến, chính sách retention và old-client tests. |
| Content update làm RAM tăng liên tục | Handle/instantiated objects không release, cache/texture bị giữ. | Memory Profiler, ref count ownership và scene lifecycle. |
| Config JSON hợp lệ nhưng làm gameplay sai | Chỉ parse JSON mà không validate range/contract. | Schema/field validation, safe defaults, NUnit contract tests. |
| Event bật khi asset chưa tải | Chỉ dùng `seasonBannerEnabled`, không kiểm tra readiness. | Effective gate = flag ∧ code ∧ content ∧ eligibility. |
| Cache config từ bản cũ làm crash bản mới | Schema hoặc build window không được kiểm tra lại. | Validate cached config khi mỗi build khởi động; fallback. |
| CDN load failure tăng sau rollout | Region edge propagation, missing bundle, timeout, disk full. | Metrics theo revision/platform/region tổng hợp, giảm cohort. |
| Sự kiện tắt nhưng người chơi vẫn nhận thưởng sai | Client flag dùng để quyết định quyền kinh tế. | Server-side authorization, audit và transaction idempotency. |
| Client cũ mở save mới bị mất item | Save schema không tương thích hoặc rewrite xóa field lạ. | Golden save test, read/compatibility policy, backup. |
| App store rollout bị lỗi nhưng config vẫn ON | Code rollout và config rollout không được điều phối. | Kill switch/fallback, dừng config cho unsupported builds. |
| Hotfix Player đã phát nhưng vẫn có người gặp bug | Client chưa cập nhật, cache/update policy hoặc nhiều channel. | Version adoption telemetry, mandatory-update policy phù hợp. |
| FPS giảm sau đổi skin | Texture/material/VFX/draw calls tăng, không phải chỉ lỗi config. | GPU/CPU profiling theo tuple build/content/config. |
| Một bản Release fail còn Development PASS | Build defines, stripping, IL2CPP, profiler/debug differences. | Release-like Player smoke và build metadata. |

**Quy trình điều tra ngắn:**

1. Ghi **client build, content contract/revision, config revision, platform, scene, network state**.
2. Phân loại lỗi nằm ở **code, content, config, save/backend** hay kết hợp.
3. Tái hiện trên staging với **cùng bộ version**; không dùng build “mới nhất” khi lỗi của người chơi nằm ở bản cũ.
4. Chọn biện pháp hạn chế ảnh hưởng **đúng lớp**: tắt flag, đổi catalog tương thích, sửa backend hoặc phát hotfix binary.
5. Giám sát chỉ số sau rollback và biến lỗi thành regression test có thể chạy lại.

## 17. Tự kiểm tra kiến thức

1. Sửa method C# trong MonoBehaviour có thể hoàn tất bằng một `Addressables.UpdateCatalogs` không?
2. Khi nào đổi prefab/texture có thể dùng content update thay vì Player update?
3. Vì sao prefab chứa script chưa được compile trong Player không thể được cứu chỉ bằng file AssetBundle?
4. Runtime config có thể **tạo class mới** hoặc tải arbitrary code mà không qua phát hành ứng dụng không?
5. `clientBuild`, `contentContract`, `contentRevision` và `configRevision` khác nhau thế nào?
6. Vì sao `seasonBannerEnabled=true` không có nghĩa feature đã sẵn sàng?
7. Nếu Player 409 chỉ hỗ trợ contract 2, vì sao không nên cho dùng config yêu cầu contract 3?
8. Khi mất mạng lúc startup, app nên chọn trạng thái an toàn thế nào?
9. `PlayerPrefs` có đủ an toàn để lưu quyền nhận vật phẩm thanh toán không?
10. Một flag OFF trên server có dừng tức thì sự kiện trên mọi client offline không?
11. Khi Addressables catalog được cập nhật, instance prefab đã spawn có tự đổi sang revision mới không?
12. Vì sao nên giữ bundles cũ khi rollout/rollback content?
13. Rollback content có tự hoàn tác save data đã ghi hoặc phần thưởng đã phát không?
14. Khi một event cần code mới, content mới và flag, nên phát theo thứ tự nào?
15. Backend phải xác minh gì khi người chơi dùng client cũ gửi request nhận reward?
16. Vì sao cần phân đoạn telemetry theo build/content/config thay vì chỉ theo phiên bản app?
17. Một build mới có thể gọi API cũ nhưng save schema mới, cần kiểm tra loại tương thích nào?
18. Trong bài lab, 2.000 thiết bị tải 36 MB mỗi thiết bị tương đương bao nhiêu GB theo đơn vị thập phân?

**Gợi ý tự đối chiếu:**

1. **Không.** Logic C# đã biên dịch cần một Player/code update theo kênh hỗ trợ.
2. Khi asset mới có thể được code, shader, scripts và content pipeline hiện tại của Player sử dụng an toàn.
3. AssetBundle chứa dữ liệu/tham chiếu, không tự bổ sung class C# chưa compile theo cơ chế thông thường.
4. **Không nên coi config là remote code.** Nó chỉ chọn hành vi đã được build; mọi hình thức code hot update khác cần đánh giá kỹ thuật và chính sách riêng.
5. Build định danh binary; contract là khả năng/định dạng content mà code hiểu; content revision định danh bundle/catalog; config revision định danh policy/flags.
6. Còn thiếu code support, content readiness, eligibility và có thể điều kiện backend.
7. Client không hiểu mã/thành phần content mới; validation phải từ chối và dùng fallback.
8. Bundled safe defaults hoặc last-known-good còn hạn/tương thích, không bật tính năng chưa ready.
9. **Không.** PlayerPrefs không chống sửa, quyền kinh tế phải do backend kiểm tra.
10. **Không.** Client cần refresh hoặc hết TTL; thao tác nhạy cảm phải được server chặn.
11. **Không.** Existing instances/handles có vòng đời riêng; catalog ảnh hưởng các lần load tiếp theo.
12. Old clients hoặc catalog cache có thể còn yêu cầu bundle cũ, và rollback cần đường tải hợp lệ.
13. **Không.** Dữ liệu đã commit cần migration/compensation/audit riêng.
14. Phát code hỗ trợ nhưng flag OFF → upload/kiểm thử content → verify ready → bật config theo cohort.
15. Identity, quyền sở hữu, điều kiện event, phiên bản API, idempotency và anti-cheat theo nghiệp vụ.
16. Vì lỗi có thể thuộc đúng một tổ hợp giữa binary/asset/config trên một platform.
17. Save schema/migration, old/new client API compatibility, cloud version/revision và golden data.
18. **72 GB**, vì `2.000 × 36 MB = 72.000 MB`, với `1 GB = 1.000 MB`.

**Kết luận:** phát hành Unity an toàn bắt đầu bằng câu hỏi **“thứ gì thật sự thay đổi?”**. Mã/Player quyết định những khả năng đã biên dịch, Addressables/AssetBundles phân phối **dữ liệu mà mã ấy hiểu**, còn runtime config chọn **khi nào và cho ai dùng những khả năng đã có**. Để vận hành ổn định, cần gắn mỗi lớp với phiên bản và hợp đồng tương thích, chỉ bật feature sau khi code và content đều sẵn sàng, có fallback offline, phát hành theo cohort, giữ đường rollback và theo dõi Player thật theo **build × content × config**. Đừng coi một cờ cấu hình hoặc một lần upload bundle là phép thay thế cho kiểm thử ứng dụng, kiểm soát dữ liệu người chơi và trách nhiệm vận hành sau phát hành.
