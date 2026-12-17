# Phát hành bundle trước catalog rồi thử cả bản cài mới và bản cũ đã có cache

> **Chương:** Cập nhật Addressables  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa **Addressables catalog**, **AssetBundles**, bản build Unity cài trên máy, kho cache và máy chủ/CDN phát hành nội dung.
2. Nêu đúng thứ tự **đưa bundle mới lên nơi phân phối → xác minh bundle sẵn sàng → đưa catalog mới và tín hiệu cập nhật catalog ra công chúng**; biết vì sao làm ngược lại khiến client tải lỗi.
3. Chuẩn bị content update bằng quy trình của **Addressables**, lưu đúng **content state file** thuộc binary gốc và không vô tình thay bundle/địa chỉ còn được các client cũ dùng.
4. Viết luồng Unity runtime kiểm tra catalog, cập nhật locator, đo kích thước tải và tải dependencies trước khi mở scene; giải phóng các **AsyncOperationHandle** đúng vòng đời.
5. Tách kiểm thử **F: cài mới, cache sạch** và **U: binary cũ đã có cache**, đồng thời kiểm tra mạng chậm, CDN chưa đồng bộ, bundle không tồn tại, tràn bộ nhớ và khôi phục sau gián đoạn.
6. Thiết kế **release manifest, preflight, smoke test, rollback/hotfix** và nhật ký đủ phân biệt lỗi catalog, URL bundle, hash/CDN, schema hay asset loading.
7. Hoàn thành bài thực hành mô phỏng với các phiên bản và kích thước tải được chỉ rõ; không nhầm “đã tải catalog” với “đã tải đủ asset để vào game”.

## 1. Vấn đề cốt lõi: catalog là bản đồ, bundle là dữ liệu thật

Một game Unity có thể đặt prefab, texture, âm thanh hoặc scene vào **Addressables** để tải bằng địa chỉ logic như `levels/forest` thay vì gắn cứng tham chiếu đến file cục bộ. Trong bản build có thể có catalog ban đầu; nếu bật remote catalog và có đường cập nhật phù hợp, client có thể tải **catalog mới** để biết địa chỉ logic hiện trỏ tới dữ liệu nào.

Hãy phân biệt bốn lớp:

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| **Binary game** | APK/AAB, bản iOS đã ký, desktop player hoặc WebGL build | Chứa code, engine, local catalog/local bundles đã đóng gói và khả năng giải mã dữ liệu. |
| **Content catalog** | `catalog_<build>.json` và metadata/hash liên quan | Resource locations, dependency graph và cách tìm bundles; là **chỉ dẫn**, không chứa toàn bộ nội dung asset. |
| **AssetBundles** | Tệp bundle chứa prefab/texture/scene/audio | Nội dung thực client phải tải; thường có tên/hash phụ thuộc build. |
| **Cache phía client** | Bundles đã tải và được Unity giữ để tái sử dụng | Giảm tải mạng, nhưng có thể giữ nhiều thế hệ dữ liệu; không phải bản ghi phát hành authoritative. |

**Thứ tự an toàn:** bundle mới phải truy cập được ở những URL mà catalog mới sẽ tham chiếu **trước khi** bất kỳ client nào được báo có catalog mới. Nếu đưa catalog lên trước, người chơi có thể nhận đường dẫn tới bundle chưa tồn tại và gặp HTTP `404`, CDN miss hoặc lỗi giải nén.

```mermaid
flowchart TD
    A[Build content update từ state của binary cũ] --> B[Tạo bundle + catalog/hash mới]
    B --> C[Upload bundles trước vào remote/CDN]
    C --> D[HEAD/GET kiểm tra URL, size, bytes, hash thực]
    D --> E{Mọi dependency đã sẵn sàng?}
    E -->|Chưa| F[Chưa kích hoạt catalog; sửa và đo lại]
    E -->|Có| G[Upload catalog JSON và xác minh]
    G --> H[Publish tín hiệu/hash cập nhật cuối]
    H --> I[Client cập nhật catalog/locator]
    I --> J[Download dependencies + mở nội dung]
```

Ví dụ: `levels/forest` trước đây nằm trong bundle `forest_old.bundle`; catalog mới trỏ tới `forest_new.bundle`. Nếu client nhận catalog mới lúc `forest_new.bundle` chưa có trên CDN, **bundle cũ đang nằm trong cache không sửa được thiếu sót đó** trừ khi ứng dụng có cơ chế fallback riêng và chính sách tương thích rõ ràng.

### Ba điều không được suy ra

- Catalog được tải thành công **không có nghĩa** mọi bundle mà catalog trỏ tới đều đã được tải/khả dụng.
- Đường URL có response `200` **không tự chứng minh** bytes đúng bundle; CDN có thể trả HTML lỗi hoặc file của bản khác. Cần kiểm tra kích thước, nội dung, hash và cách Unity giải mã/instantiate.
- Bản cài mới chạy được **không chứng minh** bản đã cài từ trước với catalog và cache cũ có thể cập nhật an toàn.

## 2. Định danh phiên bản và quan hệ giữa bản cài cũ và nội dung mới

Với Addressables, **phiên bản binary** và **phiên bản catalog** có thể tiến triển khác nhịp. Không đồng nhất hai loại này với version string hiển thị cho người chơi.

| Dấu mốc | Ví dụ bài học | Hệ quả |
| --- | --- | --- |
| `appVersion` | `1.2.0` | Binary/cài đặt gốc, code và schema mà player hiểu. |
| `contentReleaseId` | `CONTENT-102` | Dấu mốc gói asset/catalog đang phân phối. |
| `catalogId` | `catalog-102` | Bản đồ đường dẫn và dependencies mới. |
| `bundleHash` | SHA-256 trong manifest kiểm tra phát hành | Chứng minh bundle trên server đúng bytes đã build; không tự thay thế cơ chế hash của Addressables. |
| `saveSchema` | `2` | Hợp đồng dữ liệu tiến trình của game; không phải content catalog. |
| `minimumClientVersion` | `1.2.0` | Quy tắc do hệ thống phát hành đặt nếu asset mới cần code tối thiểu. |

Giả sử binary `1.2.0` đã hỗ trợ `LevelDefinition` có các trường `id`, `prefabAddress` và `difficulty`. Nếu asset update chỉ thay hình ảnh/mô hình cùng hợp đồng, có thể không cần đổi binary. Nếu asset mới yêu cầu **component C# chưa có trong binary** hoặc đổi schema runtime, chỉ cập nhật bundles/catalog **không thể bổ sung code đã biên dịch** vào player theo cách tương đương một app update.

**Quy tắc tương thích:** mọi catalog được cung cấp cho binary cũ phải chỉ dẫn tới assets, shaders, types và data format mà binary đó hỗ trợ. Cần một manifest/hệ thống phân tuyến content riêng theo `appVersion`, platform và release nếu các binary không tương thích. Không dùng cùng URL catalog “mới nhất” cho mọi phiên bản khi hợp đồng đã thay đổi.

### Catalog cũ vẫn có người sử dụng

Một số người chơi có thể giữ binary cũ, ở chế độ offline, chưa kiểm tra cập nhật hoặc chưa đóng scene đang sử dụng bundle cũ. Vì vậy:

1. **Không xóa ngay bundle cũ** sau khi phát hành catalog mới.
2. Không ghi đè một bundle cũ **cùng URL** bằng bytes khác khi client/CDN có thể còn cache/giữ hash cũ.
3. Giữ retention policy theo **số binary đang được hỗ trợ**, phiên bản catalog và thời gian cache/rollback.
4. Không coi một lần `CleanBundleCache` là cách bảo đảm mọi máy đã xóa nội dung cũ; thao tác cache có phạm vi và điều kiện riêng.

### Bảng vòng đời minh họa

| Client | Trước cập nhật | Kỳ vọng sau khi publish |
| --- | --- | --- |
| **F — cài mới binary 1.2.0** | Local catalog gốc, cache remote chưa có. | Lấy catalog được phép, tải **đủ bundles mới** và mở scene. |
| **U — binary 1.2.0 từng chơi forest** | Đã cache bundle cũ, có thể đang giữ locator cũ. | Kiểm tra catalog, tải **bundle đã đổi**, tái dùng dependency không đổi nếu hash đúng. |
| **U offline** | Đã có nội dung phù hợp trong cache/local. | Có thể chơi nội dung offline được thiết kế hỗ trợ; không khẳng định đã cập nhật. |
| **Binary 1.1.0 không còn tương thích** | Không hiểu component/schema mới. | Giữ tuyến catalog tương thích hoặc yêu cầu cập nhật app; không cho tải asset gây lỗi im lặng. |

## 3. Chuẩn bị Addressables trong Editor và content state

Trước khi cập nhật từ xa, bản game ban đầu phải được **build theo quy trình cho phép content update**. Trong cửa sổ Addressables Groups/Profiles (tên menu thay đổi theo phiên bản package), kiểm tra:

- Các group được phân chia thành **local** và **remote** theo kế hoạch. Tệp lớn cập nhật thường xuyên có thể ở remote; asset bootstrap, UI offline tối thiểu thường thuộc local.
- `Build Path` và `Load Path` của remote group được cấu hình theo environment; trong player load URL phải chỉ đúng máy chủ/CDN, **không trỏ tới đường dẫn trên máy build**.
- Đã bật **Build Remote Catalog** khi ứng dụng phải nhận catalog mới; xác minh URL `.json`/`.hash` hoặc cấu trúc metadata tương ứng thực sự xuất hiện trong artifact build.
- Group có **Update Restriction** phù hợp: nội dung được phép đổi sau release và nội dung cố định đều cần hiểu ảnh hưởng đến bundles tạo ra.
- Các dependency chung (shader/material/font/texture) được phân nhóm cẩn thận để tránh một sửa đổi nhỏ khiến nhiều bundle lớn phải tải lại.
- `Addressables` và mọi package/plugin liên quan có version được ghi trong build manifest, không tự giả định API của mọi Unity LTS tương đồng.

### Quy trình phát hành nội dung ban đầu

1. Đặt environment/profiles cho binary production hoặc test; không trộn remote URL staging với production.
2. Chạy quy trình **New Build** của Addressables theo builder dự án sử dụng. Build game player từ kết quả phù hợp; đừng thay đổi âm thầm Addressables settings rồi dùng cùng một binary.
3. Lưu toàn bộ artifact content: bundles, remote catalog/hash và đặc biệt **`addressables_content_state.bin`** gắn với **bản player đã phát hành**.
4. Lưu content state file và release manifest vào kho artifacts có version/backup; **không chỉnh sửa thủ công, không đưa file state từ một build khác vào**.
5. Chụp danh sách keys/labels quan trọng, dependency URLs và điều kiện test F/U làm baseline.

### Cập nhật content sau khi player đã phát hành

Với bản đã phát hành, thông thường cần quy trình **Update a Previous Build** / kiểm tra **Content Update Restrictions** của Addressables theo package đang dùng, **trỏ vào content state file của chính player gốc**. Nếu group được đánh dấu kiểu **Cannot Change Post Release** nhưng asset thay đổi, công cụ có thể chuyển nội dung đổi sang group mới nhằm bảo toàn nhóm cố định; thay đổi cấu trúc tùy thiết lập và phiên bản.

| Group giả định | Chính sách | Hành vi cần xác minh |
| --- | --- | --- |
| `LocalBootstrap` | Asset local đã đóng trong binary. | Không giả định có thể thay bằng remote content mà không thay đổi cấu hình/đường load trong binary. |
| `RemoteLevelsStatic` | Nội dung cố định sau khi release. | Với asset đổi, dùng content update đúng state để không phá binary cũ. |
| `RemoteEventsDynamic` | Cho phép cập nhật thường xuyên. | Có thể build lại group và bundle dependencies; kiểm tra downloaded bytes không tăng bất ngờ. |
| `SharedMaterials` | Dependencies dùng chung. | Thay một material có thể làm nhiều bundle cần update; kiểm tra Build Layout/Analyze. |

**`addressables_content_state.bin` không phải tệp client cần tải.** Đó là metadata dành cho pipeline xây **bản cập nhật nội dung dựa trên build gốc**. Lưu nó theo từng binary được hỗ trợ, đặc biệt khi có các nhánh mobile/desktop hoặc cấu hình build khác nhau.

### Không build “New Build” rồi mặc nhiên coi là Content Update

Một **New Build** của Addressables có thể làm thay đổi tổ chức bundles và catalog. Nếu không dùng state đúng, các client đã phát hành có thể phải tải lại nội dung lớn hoặc gặp URL/compatibility lỗi. Với mỗi kênh cần xác minh cả **đường fresh** và **đường update** trên đúng binary cũ; bản player mới có local catalog khác, không đại diện cho player cũ.

## 4. Pipeline phát hành an toàn: bundle trước, catalog sau

Đây là phần cốt lõi. Nhiệm vụ không phải chỉ “copy folder `ServerData` lên CDN”, mà là **đảm bảo mọi client nhìn thấy một tập tham chiếu nhất quán**. Catalog có thể nằm dưới một URL cố định trong khi bundle thường có tên gắn hash; phải kiểm tra cách Addressables build tạo URL thực tế.

### Giai đoạn A — Build và đóng dấu artifact

1. Đóng băng source/Addressables group settings, chọn **content state** phù hợp với binary đang hỗ trợ.
2. Chạy content update; lưu **bundle files, catalog JSON, catalog `.hash`** (hoặc cơ chế chỉ báo phiên bản tương ứng), report Build Layout, log build và danh sách dependencies.
3. Sinh release ID riêng, ví dụ `CONTENT-102`; tính **SHA-256 và byte size của từng file** trước upload; không nhập hash giả. Tách manifest kiểm tra phát hành khỏi catalog do Addressables sinh.
4. Xác minh metadata compatibility: binary `1.2.0`, Unity/Addressables version, target platform, key `levels/forest`, asset type, shader requirements và các dependency. Nếu không còn tương thích phải đổi tuyến phát hành hoặc cập nhật player.

### Giai đoạn B — Phân phối bundle nhưng chưa kích hoạt catalog

5. Upload **tất cả bundle mới và dependencies** tới vị trí remote production/staging đã định. Ưu tiên tên **immutable/versioned/hash-derived** để không overwrite bundle đang dùng.
6. Nếu có nhiều vùng CDN, đợi upload/replication theo cơ chế provider. Dùng kiểm tra thực sự qua **edge** mà thiết bị test truy cập; nhận `200` từ origin **chưa đủ**.
7. Với URL từ catalog **sắp phát hành**, xác minh tồn tại (`GET` hoặc `HEAD` đúng provider), content length/bytes, hash file đối chiếu manifest và response headers. Một số server không hỗ trợ `HEAD` hoặc CDN có cấu hình khác giữa `HEAD` và `GET`; trong trường hợp đó kiểm tra `GET` có kiểm soát.
8. Không xóa bundle của catalog cũ ở giai đoạn này. Có thể đặt chính sách cache dài cho các bundle bất biến; tránh URL trùng nhưng bytes thay đổi.

### Giai đoạn C — Công bố catalog và tín hiệu cập nhật

9. Chỉ khi **mọi bundle tham chiếu đều sẵn sàng**, tải catalog JSON mới lên vị trí dự kiến. Kiểm tra catalog parse được, tham chiếu đúng các URL, và GET từ client/edge trả **toàn bộ nội dung đúng**.
10. Với pipeline Addressables thông dụng dựa trên remote **catalog hash**, đưa tín hiệu/hash mới ra cuối cùng để `CheckForCatalogUpdates` nhận thấy bản mới; đồng bộ chính xác cặp catalog/hash. Nếu sử dụng **release pointer/manifest riêng**, chuyển pointer **cuối** sau khi bundle và catalog của phiên bản mới đã tồn tại.
11. Nếu catalog JSON buộc ghi đè ở URL cố định, **tránh để client đọc nửa file trong lúc upload**: dùng upload tạm và atomic promotion/đổi object theo khả năng storage/CDN, xác minh version/ETag và nhất quán cache. Không giả định thao tác copy qua nhiều object là một transaction toàn cục.
12. Smoke test **client cache sạch** và **client đã cache cũ** trước khi mở rộng traffic. Ghi kết quả theo release ID, binary version, platform, URL phản hồi và thao tác đã kiểm tra.

**Nguyên tắc bất biến:** chưa hoàn tất B thì không làm C; chưa có đường xử lý lỗi khi C thất bại thì chưa nên mở rộng. Catalog mới là điểm kích hoạt client nhìn thấy dependency mới, vì thế nó phải được phát hành **sau** bundles.

### Ví dụ manifest triển khai (không phải Addressables catalog)

```json
{
  "releaseId": "CONTENT-102",
  "compatibleAppVersions": ["1.2.0"],
  "platform": "Android",
  "targetCatalog": "catalog-102",
  "bundles": [
    {
      "name": "forest_new.bundle",
      "url": "https://cdn.example.invalid/releases/CONTENT-102/forest_new.bundle",
      "bytes": 12582912,
      "sha256": "<tinh-tu-file-thuc>"
    },
    {
      "name": "shared_materials.bundle",
      "url": "https://cdn.example.invalid/releases/CONTENT-101/shared_materials.bundle",
      "bytes": 4194304,
      "sha256": "<tinh-tu-file-thuc>"
    }
  ],
  "activation": "publish-catalog-then-hash"
}
```

Hai size ở trên là **12 MiB** và **4 MiB** (1 MiB = 1.048.576 byte). Dependency `shared_materials.bundle` **không đổi**, vì thế catalog tiếp tục tham chiếu URL bất biến thuộc **CONTENT-101** để client đã cache có thể tái dùng; không dời một bundle không đổi sang URL mới chỉ để gom vào thư mục bản cập nhật. URL domain `example.invalid` và các SHA placeholder **không hoạt động**, chỉ mô tả dữ kiện học tập; không được đưa manifest này trực tiếp vào production. Asset có thể phụ thuộc các bundles khác nằm ngoài hai dòng ví dụ; manifest thực phải bao phủ **đủ dependency closure** của catalog được định phát hành.

### Một bảng kiểm tra trước khi gạt công tắc catalog

| Check | Thí dụ bằng chứng | Nếu không đạt |
| --- | --- | --- |
| SHA-256 từng file ở origin | Tệp thực khớp manifest lưu trong CI/artifact registry. | Không công bố catalog. |
| URL qua CDN từ vùng test | GET `200`, bytes/response phù hợp; thử lại từ vùng khác khi cần. | Chờ propagate/sửa CDN, không kích hoạt. |
| Catalog references | Tất cả bundle paths và dependencies hợp lệ cho platform. | Build lại/migrate content đúng state. |
| Binary compatibility | Bản player cũ load được prefab/scene/data schema mới. | Phân tuyến catalog hoặc yêu cầu app update. |
| `catalog` và `.hash` khớp | Hash/metadata mà Addressables tạo đúng phiên cập nhật. | Không dùng hash tay hoặc công bố lệch cặp. |
| Các bundles cũ còn tồn tại | URL cũ vẫn phục vụ cho client chưa update. | Khôi phục/giữ retention. |
| QA F/U đạt | Cache sạch và bản cache cũ đều tải được nội dung. | Dừng phát hành, fix và retest. |

## 5. CDN, catalog hash và cache: đừng để “nội dung mới” bị nhìn thành cũ

Addressables có cơ chế kiểm tra thay đổi remote catalog dựa trên metadata/hash mà build tạo. Tuy nhiên **browser/CDN/OS cache** có thể khiến người chơi nhận tín hiệu phiên bản mới **nhưng đọc catalog cũ**, hoặc nhận catalog mới **nhưng URL bundle trả dữ liệu cũ** nếu cache key/policy không đúng.

### Phân biệt bốn tầng cache

| Tầng | Chứa gì | Lỗi điển hình |
| --- | --- | --- |
| **Unity Addressables/Unity Caching** | AssetBundles đã tải, thường phân biệt theo hash/version resource. | Bundle cũ còn được dùng vì locator chưa update, hoặc cache giữ nhiều thế hệ gây đầy dung lượng. |
| **HTTP/CDN edge** | Catalog JSON, hash file, bundles theo URL và cache headers. | `.hash`/`.json` lệch phiên; edge chưa propagate; negative caching `404`. |
| **Browser WebGL cache** | HTTP cache, service worker, IndexedDB/Data Caching tùy cấu hình. | Client WebGL reload vẫn thấy catalog hoặc bundles từ lần trước. |
| **App local data/save** | Tiến trình, tùy chọn, content release marker do game lưu. | Marker mới được ghi dù tải asset thất bại; save bị reset khi app update. |

**Không gọi mọi hiện tượng “cache” bằng một nút Clear Cache.** Xóa mọi bundles có thể tăng tải về và tạo rủi ro mất khả năng chơi offline. Trước tiên xác định tầng nào đang stale bằng URL, response headers, locator ID, hash, catalog release marker và runtime load.

### Chính sách cache minh họa

- **Bundle URL bất biến**: có thể đặt TTL tương đối dài, miễn là đúng file/hash, cấu hình server và dung lượng cache; không overwrite cùng URL bằng nội dung khác.
- **Catalog và tín hiệu/hash cập nhật**: nên có cache policy cho phép client phát hiện phiên bản mới đúng thời điểm, không bắt client chờ một TTL cũ quá lâu. Khi dùng CDN nhiều edge cần kiểm tra ETag/Cache-Control và purge hợp lệ.
- **`catalog.json` ở URL cố định**: cần publish an toàn và phối hợp `.hash`. Không để `.hash` mới trỏ tới JSON cũ hoặc JSON mới tham chiếu bundles chưa sẵn sàng.
- **AssetBundles dùng compression**: bundle có thể được Unity nén nội bộ theo thiết lập; **không đồng nhất** compression nội bộ bundle với HTTP `Content-Encoding` của body. Đặc biệt trên WebGL phải xác minh cấu hình header tương ứng từng loại tệp.

### Test ít tốn chi phí để bắt lỗi lệch phiên

Với một CDN staging, lần lượt:

1. Ghi catalog/hash trước update và URL các bundle đang dùng.
2. Upload bundles mới, **chưa** công bố catalog; dùng GET trực tiếp kiểm tra các URL mới đã có và đúng bytes.
3. Công bố catalog/hash theo pipeline. Từ **cùng thiết bị** và một mạng khác, gọi kiểm tra catalog, ghi hash/ETag và thời điểm phản hồi.
4. Chọn `levels/forest`, đo `GetDownloadSizeAsync` rồi thử tải và instantiate/đọc asset thật; nếu download size = 0, có thể do asset đã cache hoặc logic key/dependency — **không** tự coi 0 là bằng chứng đã tải phiên mới.
5. Lặp với cache sạch, cache cũ và network offline. Đối chiếu `contentReleaseId` mà game đã **xác nhận tải đủ**, không chỉ mốc “đã kiểm tra URL”.

### Những lỗi HTTP cần phân loại

- `404` bundle mới: có thể upload thiếu, URL sai, CDN chưa propagate hoặc **negative cache**.
- `403`/`401`: bundle private/permission/URL có chữ ký hết hạn; không log token/URL chứa secret.
- `200` nhưng file size/hash sai: origin/CDN trả nhầm bytes, custom rewrite hoặc HTML trang lỗi; không cho game coi là asset đúng.
- `429`, `502`, `503`, timeout: mạng/backend/CDN tạm thời; retry GET có giới hạn và backoff, không spam.
- Catalog `.hash` cập nhật nhưng `.json` stale: cache policy/publish không nhất quán; không tự xóa bundles cũ cho đến khi sửa được phối hợp.

Trên nhiều nền tảng, Addressables có **bản tải cục bộ** và có thể cập nhật catalog từ xa nếu đã cấu hình; nhưng nếu player build gốc không bật remote catalog hoặc không biết URL mới, đưa tệp lên CDN **không tự thêm cơ chế update cho binary đã cài**.

## 6. Ma trận kiểm thử: cài mới, đã cache và đang dùng nội dung

Hai tuyến **F** và **U** bắt buộc được thử riêng. Một lượt chạy thành công trên bản Editor mới build không đại diện cho app đã phát hành.

| Tuyến | Điều kiện trước test | Bước thực hiện | Kỳ vọng |
| --- | --- | --- | --- |
| **F1 — fresh install** | Cài binary `1.2.0` trên thiết bị sạch, không có cached remote bundles. | Mở game, kiểm tra catalog, tải `levels/forest`. | Tải đủ bundles cần thiết; scene/prefab đúng; không dùng metadata stale. |
| **U1 — cached old content** | Binary `1.2.0` từng tải `forest_old.bundle`, giữ cache và save. | Công bố catalog `CONTENT-102`, cập nhật rồi load `levels/forest`. | Lấy bundle đổi, có thể reuse dependency không đổi; save vẫn đúng. |
| **U2 — chưa đóng scene** | Một scene đang dùng asset từ catalog cũ. | Server công bố catalog mới khi game đang chạy. | **Không** release bundles/scene đang sử dụng; chỉ update ở ranh giới an toàn, ví dụ về menu. |
| **O1 — offline** | Client có bản cũ đã cache; mạng bị tắt. | Mở game rồi chọn nội dung offline. | Có fallback nếu **đủ dependencies** và logic hỗ trợ; không tuyên bố bản mới đã tải. |
| **E1 — bundle thiếu** | Catalog mới tham chiếu file chưa upload. | Cho client tải. | Lỗi được báo, không kẹt Loading; **đánh FAIL phát hành**, ngừng kích hoạt. |
| **E2 — catalog/hash lệch** | CDN trả hash mới nhưng JSON cũ. | Kiểm tra cập nhật nhiều lần/qua edge. | Phát hiện bất nhất; không dùng nội dung chưa xác minh là bản mới. |
| **E3 — gián đoạn** | Client download một phần thì mất mạng/app về nền. | Thử trở lại, retry có giới hạn. | Có đường báo lỗi/thử lại; không ghi “đã cập nhật” nếu asset chưa sẵn sàng. |
| **E4 — thiếu dung lượng** | Cache/bộ nhớ thiết bị gần giới hạn. | Tải bundle lớn/scene liên quan. | Báo lỗi hợp lý, không crash/hỏng save; có chính sách dọn cache an toàn. |
| **C1 — binary cũ không tương thích** | Binary `1.1.0` thiếu component mới. | Yêu cầu content update mới. | Giữ catalog phù hợp hoặc hiện yêu cầu **cập nhật ứng dụng**, không cố load nội dung sai schema. |

### Bắt đầu từ cùng artifact gốc

Đối với **U1**, không uninstall app, không clear Unity cache và không dùng bản player vừa build lại nếu mục tiêu là kiểm tra **binary cũ đã phát hành**. Nên lưu bản cài/binary hash và bằng chứng:

```text
APP_VERSION=1.2.0
APP_BUILD=<build code đã phát hành>
ADDRESSABLES_CONTENT_STATE=<artifact của binary gốc>
CONTENT_BEFORE=CONTENT-101
CACHED_KEY=levels/forest
CACHED_BUNDLE=forest_old.bundle
SAVED_PROGRESS=<snapshot không nhạy cảm>
CONTENT_AFTER_EXPECTED=CONTENT-102
```

Với **F1**, cần môi trường cài mới thật; nếu chỉ xóa cache ở một app đang cài, đó là một ca **cache-clean** hữu ích nhưng chưa tương đương kiểm thử installation/first launch.

## 7. C# — kiểm tra catalog, tải dependencies rồi mới cho vào màn chơi

Để kiểm chứng trên player, hãy tạo một scene **Bootstrap/Menu** không tham chiếu trực tiếp đến asset remote đang được cập nhật. Nút “Chuẩn bị màn Rừng” gọi quy trình **tuần tự**, không cho hai lượt update chạy đồng thời.

Ví dụ dùng package **Addressables** có các API `CheckForCatalogUpdates`, `UpdateCatalogs`, `GetDownloadSizeAsync`, `DownloadDependenciesAsync` và `LoadAssetAsync<T>`. Hãy đối chiếu signatures với package đang cài; ví dụ được viết để minh họa chính sách, **chưa được biên dịch trong một Unity project cụ thể**.

Tạo file **`RemoteLevelPreparation.cs`**:

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public enum ContentLoadState
{
    Idle,
    CheckingCatalog,
    UpdatingCatalog,
    MeasuringDownload,
    Downloading,
    LoadingAsset,
    Ready,
    Failed
}

public sealed class RemoteLevelPreparation : MonoBehaviour
{
    [SerializeField] private string levelKey = "levels/forest";

    private Coroutine running;
    private AsyncOperationHandle<GameObject> levelHandle;

    public ContentLoadState State { get; private set; } =
        ContentLoadState.Idle;
    public string Message { get; private set; } = "";
    public long PlannedDownloadBytes { get; private set; }

    public GameObject PreparedPrefab =>
        levelHandle.IsValid() &&
        levelHandle.Status == AsyncOperationStatus.Succeeded
            ? levelHandle.Result : null;

    public event Action<ContentLoadState, string> StateChanged;

    public void Prepare()
    {
        // Không chồng các lượt update hay sửa catalog khi còn
        // một asset handle của phiên cũ đang được giữ.
        if (!isActiveAndEnabled || running != null ||
            levelHandle.IsValid())
            return;

        running = StartCoroutine(PrepareRoutine());
    }

    private IEnumerator PrepareRoutine()
    {
        try
        {
            Change(ContentLoadState.CheckingCatalog,
                "Đang kiểm tra nội dung mới...");

            List<string> changedCatalogs;
            var check = Addressables.CheckForCatalogUpdates(false);
            try
            {
                yield return check;
                if (check.Status != AsyncOperationStatus.Succeeded)
                {
                    Fail("Không kiểm tra được remote catalog.");
                    yield break;
                }

                changedCatalogs = check.Result == null
                    ? new List<string>()
                    : new List<string>(check.Result);
            }
            finally
            {
                if (check.IsValid())
                    Addressables.Release(check);
            }

            if (changedCatalogs.Count > 0)
            {
                Change(ContentLoadState.UpdatingCatalog,
                    "Đang cập nhật danh sách nội dung...");

                var update =
                    Addressables.UpdateCatalogs(changedCatalogs, false);
                try
                {
                    yield return update;
                    if (update.Status != AsyncOperationStatus.Succeeded)
                    {
                        Fail("Cập nhật catalog không thành công.");
                        yield break;
                    }
                }
                finally
                {
                    if (update.IsValid())
                        Addressables.Release(update);
                }
            }

            Change(ContentLoadState.MeasuringDownload,
                "Đang kiểm tra dung lượng cần tải...");

            var size = Addressables.GetDownloadSizeAsync(levelKey);
            try
            {
                yield return size;
                if (size.Status != AsyncOperationStatus.Succeeded)
                {
                    Fail("Không tính được dung lượng dependencies.");
                    yield break;
                }

                PlannedDownloadBytes = size.Result;
            }
            finally
            {
                if (size.IsValid())
                    Addressables.Release(size);
            }

            if (PlannedDownloadBytes > 0)
            {
                Change(ContentLoadState.Downloading,
                    "Đang tải bundles cần thiết...");

                var download =
                    Addressables.DownloadDependenciesAsync(
                        levelKey, false);
                try
                {
                    yield return download;
                    if (download.Status !=
                        AsyncOperationStatus.Succeeded)
                    {
                        Fail("Không tải đủ dependencies.");
                        yield break;
                    }
                }
                finally
                {
                    if (download.IsValid())
                        Addressables.Release(download);
                }
            }

            Change(ContentLoadState.LoadingAsset,
                "Đang kiểm tra asset thực...");

            var load =
                Addressables.LoadAssetAsync<GameObject>(levelKey);
            bool retain = false;
            try
            {
                yield return load;
                if (load.Status != AsyncOperationStatus.Succeeded ||
                    load.Result == null)
                {
                    Fail("Asset không tải được hoặc sai kiểu.");
                    yield break;
                }

                levelHandle = load;
                retain = true; // Giữ reference trong menu.
                Change(ContentLoadState.Ready,
                    "Màn chơi đã sẵn sàng.");
            }
            finally
            {
                if (!retain && load.IsValid())
                    Addressables.Release(load);
            }
        }
        finally
        {
            running = null;
        }
    }

    // Gọi khi KHÔNG còn prefab/scene instance nào sử dụng
    // handle này và trước lượt update khác.
    public void ReleasePrepared()
    {
        if (levelHandle.IsValid())
            Addressables.Release(levelHandle);
        levelHandle = default;
        if (running == null)
            Change(ContentLoadState.Idle, "");
    }

    private void Fail(string message)
    {
        Change(ContentLoadState.Failed, message);
    }

    private void Change(ContentLoadState state, string message)
    {
        State = state;
        Message = message;
        StateChanged?.Invoke(state, message);
    }

    private void OnDisable()
    {
        if (running != null)
            StopCoroutine(running);
        running = null;

        // Chỉ an toàn khi owner không còn instance phụ thuộc.
        ReleasePrepared();
    }
}
```

### Giải thích những điểm dễ sai

1. **Có remote catalog mới thì update locator trước.** `CheckForCatalogUpdates` chỉ trả danh sách catalog có thể cần đổi, chưa tải/khởi tạo mọi asset mà catalog mới nhắc đến.
2. Sau update, mới gọi **`GetDownloadSizeAsync(levelKey)`** theo resource locator hiện hành. Giá trị bằng **0** có thể vì bundle đã cache; vẫn nên thử `LoadAssetAsync` để kiểm tra asset thật.
3. `DownloadDependenciesAsync` tải các dependencies phù hợp mà Addressables xác định cho key. Dòng này **không nhất thiết xác minh mọi key trong catalog**; nếu game có ba level, thử đủ ba keys quan trọng hoặc một label được bảo đảm bao phủ tập cần dùng.
4. **Release operation handles** sau khi dùng kết quả của check/update/size/download để không giữ tham chiếu không cần thiết. `LoadAssetAsync<GameObject>` giữ handle tới khi các đối tượng sử dụng asset đã kết thúc vòng đời.
5. Script chỉ **prepare prefab**, chưa `Instantiate` hay tải `Addressable Scene`. Nếu dự án cần spawn, dùng cơ chế `Addressables.InstantiateAsync`/`ReleaseInstance` hoặc quản lý lifetime cho instance riêng; **không release asset handle trong lúc scene hoặc instance vẫn tham chiếu**.
6. `StopCoroutine` và `Addressables.Release` **không bảo đảm hủy request mạng hoặc rollback catalog update đang thực hiện**. Production nên dùng một bootstrap manager tồn tại xuyên scene, tránh dừng giữa `UpdateCatalogs`; nếu lỗi hoặc app bị hủy giữa chừng, khởi động lại/kiểm tra trạng thái và chỉ tiếp tục khi asset load được.
7. Trên một số phiên bản Addressables, update catalog có thể tương tác với các operation đang chạy và auto-clean cache. **Không update khi scene/asset sử dụng locator cũ đang hoạt động**; vào menu/điểm chuyển cảnh an toàn trước.
8. Không lưu cờ “CONTENT-102 đã cài” chỉ vì `UpdateCatalogs` thành công. Chỉ ghi **trạng thái nội dung sẵn sàng** sau khi key cốt lõi và mọi dữ liệu cần thiết được tải và validate, theo định nghĩa sản phẩm.

### Trạng thái UI nên phản ánh đúng công việc

| State | UI gợi ý | Cách xử lý khi thất bại |
| --- | --- | --- |
| `CheckingCatalog` | “Đang kiểm tra cập nhật...” | Báo kiểm tra không được; có nút Thử lại/Offline nếu an toàn. |
| `UpdatingCatalog` | “Đang cập nhật danh sách nội dung...” | Không tự cam kết có thể tiếp tục với locator cũ sau lỗi giữa chừng. |
| `MeasuringDownload` | “Đang kiểm tra dung lượng...” | Không hiển thị số tải tự bịa. |
| `Downloading` | “Đang tải nội dung...” | Có thông báo về mạng/dung lượng; retry thủ công có giới hạn. |
| `LoadingAsset` | “Đang kiểm tra màn chơi...” | Báo sai key/type/asset; không vào scene. |
| `Ready` | “Sẵn sàng chơi.” | Chỉ khi asset load hoàn tất; nếu cần nhiều key phải kiểm tra tất cả. |
| `Failed` | “Không tải được nội dung. Thử lại hoặc quay về menu.” | Log lỗi có correlation ID, không kẹt ở Loading. |

**Không hiển thị tỷ lệ % chỉ từ `GetDownloadSizeAsync`**: hàm đó tính dung lượng cần tải, không báo tiến trình. Khi muốn progress, đọc trạng thái operation trong lúc nó đang chạy bằng API download status của phiên bản Addressables, cập nhật UI với tần suất hợp lý và xử lý trường hợp total size không xác định.

## 8. C# — cổng kiểm tra “được phép công bố catalog” và NUnit

Một release pipeline cần bằng chứng machine-readable trước bước **publish catalog/hash**. Có thể dùng các check của CDN/CI để điền dữ liệu, rồi chạy một chính sách **không phụ thuộc mạng** để ngăn bấm nhầm nút kích hoạt.

Ví dụ dưới đây định nghĩa các record xác minh do **build/deployment tool đã đo thật** cung cấp. Nó **không tự tải bundle hay tính hash**, vì logic thu bằng chứng thuộc CI/CD hoặc công cụ kiểm tra triển khai riêng. Tạo **`CatalogPublicationPolicy.cs`**:

```csharp
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

public sealed class BundleEvidence
{
    public string bundleId;
    public long expectedBytes;
    public long observedBytes;
    public string expectedSha256;
    public string observedSha256;
    public bool reachableFromRequiredEdges;
}

public static class CatalogPublicationPolicy
{
    private static readonly Regex Sha256Pattern =
        new Regex("^[a-fA-F0-9]{64}$");

    public static List<string> GetBlockers(
        IReadOnlyList<BundleEvidence> bundles,
        bool catalogJsonUploadedAndVerified,
        bool oldBundlesRetained)
    {
        var errors = new List<string>();
        if (!catalogJsonUploadedAndVerified)
            errors.Add("Catalog JSON chưa kiểm tra xong.");
        if (!oldBundlesRetained)
            errors.Add("Bundle cũ cần cho client trước chưa được giữ.");

        if (bundles == null || bundles.Count == 0)
        {
            errors.Add("Chưa có danh sách bundle cần phát hành.");
            return errors;
        }

        var ids = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (BundleEvidence item in bundles)
        {
            if (item == null ||
                string.IsNullOrWhiteSpace(item.bundleId))
            {
                errors.Add("Thiếu bundleId.");
                continue;
            }

            if (!ids.Add(item.bundleId))
                errors.Add("Bundle ID trùng: " + item.bundleId);

            if (!item.reachableFromRequiredEdges)
                errors.Add("CDN chưa sẵn sàng: " + item.bundleId);

            if (item.expectedBytes <= 0 ||
                item.observedBytes != item.expectedBytes)
                errors.Add("Sai kích thước: " + item.bundleId);

            if (string.IsNullOrWhiteSpace(item.expectedSha256) ||
                string.IsNullOrWhiteSpace(item.observedSha256) ||
                !Sha256Pattern.IsMatch(item.expectedSha256) ||
                !Sha256Pattern.IsMatch(item.observedSha256) ||
                !string.Equals(item.expectedSha256,
                    item.observedSha256,
                    StringComparison.OrdinalIgnoreCase))
                errors.Add("Sai SHA-256: " + item.bundleId);
        }

        return errors;
    }
}
```

Tạo **`CatalogPublicationPolicyTests.cs`** trong Edit Mode test assembly:

```csharp
using NUnit.Framework;

public sealed class CatalogPublicationPolicyTests
{
    private static BundleEvidence Valid()
    {
        string sha = new string('a', 64);
        return new BundleEvidence
        {
            bundleId = "forest_new.bundle",
            expectedBytes = 12582912,
            observedBytes = 12582912,
            expectedSha256 = sha,
            observedSha256 = sha,
            reachableFromRequiredEdges = true
        };
    }

    [Test]
    public void AllDependenciesReady_CanPublishCatalogSignal()
    {
        var errors = CatalogPublicationPolicy.GetBlockers(
            new[] { Valid() }, true, true);
        Assert.IsEmpty(errors);
    }

    [Test]
    public void MissingBundle_BlocksPublication()
    {
        var item = Valid();
        item.reachableFromRequiredEdges = false;
        Assert.IsNotEmpty(CatalogPublicationPolicy.GetBlockers(
            new[] { item }, true, true));
    }

    [Test]
    public void WrongBytesOrHash_BlocksPublication()
    {
        var item = Valid();
        item.observedBytes = 4000;
        item.observedSha256 = new string('b', 64);

        var errors = CatalogPublicationPolicy.GetBlockers(
            new[] { item }, true, true);
        Assert.That(errors, Has.Some.Contains("kích thước"));
        Assert.That(errors, Has.Some.Contains("SHA-256"));
    }

    [Test]
    public void CatalogNotVerified_BlocksPublication()
    {
        Assert.IsNotEmpty(CatalogPublicationPolicy.GetBlockers(
            new[] { Valid() }, false, true));
    }

    [Test]
    public void RemovingOldBundles_BlocksPublication()
    {
        Assert.IsNotEmpty(CatalogPublicationPolicy.GetBlockers(
            new[] { Valid() }, true, false));
    }

    [Test]
    public void DuplicateEvidence_IsNotAccepted()
    {
        Assert.IsNotEmpty(CatalogPublicationPolicy.GetBlockers(
            new[] { Valid(), Valid() }, true, true));
    }
}
```

**Giới hạn của test:** chuỗi gồm 64 ký tự `a` chỉ **giả lập hash có định dạng** để kiểm tra logic. Nó **không phải SHA của bundle thật** và không nên được điền vào release manifest production. Cổng này chỉ đáng tin khi CI thực sự đọc SHA của tệp phát hành, fetch qua đúng CDN edge, kiểm tra dependency closure và cập nhật thông tin **mới nhất trước công bố**. Một pipeline có kiểm tra nhiều phút trước rồi để asset bị thay thế sau đó vẫn có thể thất bại.

**Khi update không tạo bundle mới:** chính sách phải hỗ trợ ca chỉ thay metadata/catalog theo thiết kế. Hàm demo yêu cầu danh sách bundle không rỗng vì bài đang thử **phát hành bundle trước catalog**; không coi quy tắc bài tập này là luật chung cho mọi Addressables build.

## 9. Ghi số liệu nào khi tải nội dung và kiểm tra đúng version?

Đừng chỉ ghi “đã download thành công”. Muốn tìm nguyên nhân người chơi bị kẹt Loading, cần biết **catalog nào đã được dùng**, **key nào lỗi**, **URL bundle nào**, **tiến trình tải có hoàn tất không** và **client từng cache gì**.

| Trường log | Ví dụ minh họa | Mục đích |
| --- | --- | --- |
| `appVersion` / build ID | `1.2.0` / `player-120-41` | Xác định code mà client hiểu. |
| `contentReleaseId` | `CONTENT-102` | So với đợt bundle/catalog được publish. |
| `platform` / OS | `Android` / OS phiên bản thử | Kiểm tra đúng platform bundles; không trộn Android và iOS. |
| `catalogId` / remote hash | `catalog-102` / giá trị lấy thật | Xác định client đã thấy locator phiên nào. |
| `assetKey` | `levels/forest` | Chỉ ra entry đang tải. |
| `bundleUrl` / bundle ID | Đã khử token, chỉ logical path | Bắt sai URL, stale CDN và thiếu file. |
| `getDownloadSizeBytes` | `12582912` | Ước lượng còn phải tải theo cache/locator hiện hành. |
| `downloadResult` / `loadResult` | `Succeeded` / `Failed` | Phân biệt tải bytes với dựng object/scene. |
| `elapsed` | Thời gian theo đồng hồ monotonic trong cùng client | Đo chậm do kiểm tra catalog, download hay instantiate. |
| `cacheScenario` | `F1` hoặc `U1` | Biết client mới hay đã có bundle cũ. |
| `errorCategory` | `404`, timeout, schema mismatch, out-of-memory | Có hướng xử lý đúng thay vì mọi lỗi thành “mất mạng”. |

**Không log URL chứa token, credential, user ID nhạy cảm hoặc toàn bộ save.** Nếu dùng signed CDN URLs, ghi logical bundle ID, status và correlation ID do hệ thống cung cấp; giới hạn retention và người có quyền xem telemetry.

### Tính kích thước tải minh họa

Giả sử trong `CONTENT-102`, `forest_new.bundle` có **12 MiB** và `shared_materials.bundle` có **4 MiB**. Kết quả có thể là:

- **F1:** cache sạch, phải tải cả hai bundle ⇒ **16 MiB** payload bundles trong giả định; HTTP overhead, metadata, compression/transport và các dependencies khác có thể làm số đo thực khác.
- **U1:** client đã cache đúng **hash của shared_materials.bundle** (4 MiB không đổi), chỉ forest đổi ⇒ **12 MiB** nội dung mới theo hai bundle trong ví dụ.
- **U1 nhưng shared material đổi hash:** cả hai cần tải lại ⇒ **16 MiB**. File trông “giống tên” không đủ để chứng minh có thể tái sử dụng.

Nếu mạng có tốc độ tải hữu dụng không đổi giả định **4 MiB/s**, bỏ qua latency, retry và parse, hai lượng payload tương ứng **4 giây** và **3 giây**. Đây là **phép chia lý thuyết**, không phải cam kết thời gian tải của Addressables/Unity/thiết bị. Với đường truyền thật cần đo download elapsed, RTT/jitter, CDN throughput, giải nén và thời gian instantiate.

**Không cộng dung lượng hai ca F1 và U1** thành một lượt tải 28 MiB; đó là hai client/điều kiện độc lập. Dữ liệu cache trong bài chỉ giúp hiểu dependency reuse, không phải giá trị được `GetDownloadSizeAsync` bảo đảm cho mọi project.

## 10. Bài thực hành: chuyển từ CONTENT-101 sang CONTENT-102

### Bối cảnh

Một game Unity đã phát hành **binary `1.2.0`** có màn Rừng ở key **`levels/forest`**. Player hỗ trợ remote catalog và chưa cần bổ sung code C#. Nhóm đã lưu **`addressables_content_state.bin` của chính binary 1.2.0**; các bundles thuộc hai phiên bản có URL không trùng nhau.

Sản phẩm cần cập nhật từ **`CONTENT-101`** lên **`CONTENT-102`**:

| Thành phần | CONTENT-101 | CONTENT-102 |
| --- | --- | --- |
| Catalog | `catalog-101` | `catalog-102` |
| Bundle màn Rừng | `forest_old.bundle` | `forest_new.bundle`, **12 MiB** |
| Dependency vật liệu dùng chung | `shared_materials.bundle`, hash S | Cùng bundle, **4 MiB**, **hash S không đổi** |
| Binary tối thiểu | `1.2.0` | `1.2.0` |
| Save schema | `2` | Vẫn là `2` |

Đây là dữ kiện mô phỏng để thực hành; cần thay bằng **URL, bundle names và hash thực** khi triển khai. Không giả định asset có thay đổi code hoặc save migration chỉ vì catalog tăng phiên bản.

### Phần A — đóng gói và công bố theo thứ tự

1. Lấy `addressables_content_state.bin` đã lưu từ đợt build binary 1.2.0; kiểm tra platform target, Unity/Addressables version, remote group paths.
2. Dùng quy trình **content update của Addressables**, sinh bundle mới và catalog/hash mới; kiểm tra Build Layout để biết dependency nào đổi và dữ liệu nào bị kéo tải lại.
3. Lập release manifest chứa `CONTENT-102`, URL các bundle, byte size và **SHA-256 tính từ file**. Lưu release artifacts theo tên phiên bản, không overwrite binary release trước.
4. Upload **`forest_new.bundle` và mọi dependency mới**. Giữ `forest_old.bundle` cùng URL cũ. Kiểm tra mỗi URL/edge từ ít nhất mạng máy QA hoặc các vùng CDN bắt buộc; kiểm tra bytes và SHA.
5. Upload **catalog JSON** sau khi bundle sẵn sàng; xác minh catalog tham chiếu đúng URLs. Sau đó mới đưa **catalog hash/activation marker** mới ra nơi client quan sát.
6. Chạy `RemoteLevelPreparation.Prepare()` trên player test; chỉ ghi `CONTENT-102 Ready` khi catalog update, download dependencies và asset load đều thành công.

### Phần B — hai tuyến kiểm thử độc lập

**Tuyến F1 — cài mới:** cài binary 1.2.0 trên máy test sạch, chưa có cache remote. Truy cập server sau khi công bố `CONTENT-102`, cập nhật catalog rồi tải `levels/forest`. Ghi HTTP status, catalog ID, các bundle đã tải, bytes, thời gian và kết quả vào màn. Nếu một dependency thuộc local bundle trong binary thì ghi rõ và **không tính nhầm là tải remote**.

**Tuyến U1 — binary cũ có cache:** giữ app 1.2.0 đã chạy `CONTENT-101`, trong cache có `forest_old.bundle` và `shared_materials.bundle` với hash S. **Không uninstall, không clear cache**. Khi `CONTENT-102` được công bố, gọi update tại **menu**, không khi màn Rừng đang giữ asset handle. Sau update, kiểm tra chỉ những dependencies thay đổi cần tải, prefab hiển thị đúng, tiến trình vẫn được giữ và vẫn mở được màn.

**Đừng biến U1 thành F1** bằng cách build lại player rồi xóa cache. Kết quả cài mới và kết quả nâng cấp có rủi ro khác nhau: U1 có locator, bundles, save và object lifetime từ phiên trước.

### Phần C — bốn ca lỗi tách biệt

| Ca | Can thiệp độc lập | Câu hỏi |
| --- | --- | --- |
| **P1 — thứ tự sai** | Catalog/hash `CONTENT-102` được công bố trước, nhưng `forest_new.bundle` chưa có trên CDN. | Client mới/cũ sẽ gặp điều gì? Có được mở rộng phát hành? |
| **P2 — CDN chưa sẵn sàng** | Bundle có trên origin, nhưng một edge người chơi truy cập vẫn trả `404`. | Giai đoạn nào phải chặn? `HEAD 200` từ origin đã đủ chưa? |
| **P3 — cache lệch catalog** | Edge trả `.hash` mới nhưng catalog JSON cũ, hoặc hash cũ dù JSON đã mới. | Cần kiểm tra response headers, ID, cache và quy trình publish thế nào? |
| **P4 — binary không tương thích** | Binary `1.1.0` chưa có component C# mà `CONTENT-102` cần. | Có nên cho binary cũ dùng chung catalog không? |

Trong mỗi ca ghi **PASS/FAIL/BLOCKED** theo điều kiện đề bài, không “sửa” bằng cách xóa tất cả cache mà bỏ qua nguồn lỗi.

### Phần D — tính dung lượng và quyết định tải

Giả sử chỉ có hai bundle remote nêu trên, không tính HTTP overhead, latency hoặc dữ liệu khác:

1. F1 cache sạch: tải cả `forest_new.bundle` **12 MiB** và `shared_materials.bundle` **4 MiB**. Tính số MiB phải tải.
2. U1 đã cache đúng hash S của dependency 4 MiB, nhưng bundle forest đã đổi. Tính số MiB cần tải mới.
3. U1 trong bản thử phụ, dependency 4 MiB cũng đổi hash. Tính dung lượng cần tải.
4. Nếu tốc độ tải hữu dụng **4 MiB/s** không đổi và bỏ qua overhead, tính thời gian thuần tải cho F1/U1 giả định.
5. Mở menu khi scene cũ còn đang giữ asset handle; nhóm muốn gọi `UpdateCatalogs` ngay. Chọn hành vi an toàn hơn.

### Bảng tự đối chiếu

| Câu hỏi | Đáp án và lý do |
| --- | --- |
| Thứ tự đúng | **Bundle và dependencies trước → kiểm tra CDN → catalog JSON → hash/tín hiệu cập nhật cuối** theo quy trình build đang dùng. |
| F1 | **16 MiB** remote payload trong giả định; phải kiểm tra asset load thật. |
| U1, shared hash S không đổi | **12 MiB** nội dung mới; dependency hợp lệ có thể tái sử dụng từ cache. |
| U1, dependency cũng đổi hash | **16 MiB**; không dùng cache cũ cho dependency khác hash. |
| Thời gian lý thuyết F1 ở 4 MiB/s | \(16 / 4 = \mathbf{4}\) giây, chưa kể chi phí khác. |
| Thời gian lý thuyết U1 ở 4 MiB/s | \(12 / 4 = \mathbf{3}\) giây, chưa kể chi phí khác. |
| P1 | **FAIL phát hành**: catalog mới có thể trỏ tới bundle thiếu. Ngừng kích hoạt; tải bundles/khôi phục trạng thái nhất quán trước khi thử lại. |
| P2 | **BLOCKED** tại bước verify bundles; origin `200` không chứng minh edge sẵn sàng. |
| P3 | **FAIL kiểm tra nhất quán**; kiểm tra TTL, ETag, hash/JSON versions, invalidation và thứ tự công bố. |
| P4 | **BLOCKED** binary 1.1.0; phân tuyến catalog tương thích hoặc bắt buộc update app. |
| Update khi scene cũ đang giữ handle | **Hoãn** tới menu/điểm không còn giữ tham chiếu cần bảo toàn; không cố giải phóng asset đang sử dụng. |
| `GetDownloadSizeAsync == 0` | Chưa thể kết luận content mới đã hợp lệ; cần kiểm tra key/locator, asset load và ID phiên. |

Những phép tính là **các ca riêng**, không cộng F1 với U1. Con số 12/16 MiB trong bài là payload giả định; trong một dự án thực phải dùng Build Layout/Addressables download size/telemetry để xác định dependencies thực tế.

## 11. Khi cập nhật thất bại: dừng, khôi phục và phát hành lại an toàn

Một lỗi công bố catalog không có nút “Undo” bảo đảm cho mọi client. Có người chưa thấy catalog mới, người khác đã tải JSON mới, người khác nữa đã cache bundle và mở scene. Bởi vậy cần **quy trình incident** thay vì chỉ xóa tệp vừa upload.

### Ba thời điểm và hành động phù hợp

| Thời điểm phát hiện | Trạng thái người chơi có thể đang thấy | Hành động |
| --- | --- | --- |
| **Trước công bố catalog/hash** | Chỉ binary/catalog cũ còn được dùng. | Không kích hoạt, sửa bundles/metadata, kiểm tra CDN rồi mới tiếp tục. Đây là thời điểm sửa ít rủi ro nhất. |
| **Đã công bố catalog nhưng chưa nhiều người tải** | Một số edge/client có hash/catalog cũ, số khác đã thấy mới. | Ngừng rollout/pointer khi được hỗ trợ; giữ cả bundles cũ/mới, điều tra các edge và xác định bản nào đã tới client. |
| **Client đã load nội dung mới** | Game có thể giữ scene, bundle và save sinh từ dữ liệu mới. | Không cố xóa cache/bundle trên máy người dùng từ xa; chuẩn bị catalog sửa mới hoặc binary hotfix tương thích, test lại F/U và các đường save. |

**Khôi phục catalog cũ không chắc lập tức hoàn nguyên mọi client.** Nếu publish lại `.hash` cũ hoặc trỏ pointer về cũ, client có thể còn cached locator/asset mới, CDN chưa đồng bộ, hoặc save đã đổi. Cách an toàn thường là **tạo một release sửa lỗi có ID/hash mới**, giữ đường tải cho cả các phiên còn hiệu lực, rồi xác minh cơ chế chuyển từ mỗi trạng thái thực tế. Quyết định cụ thể phụ thuộc pipeline Addressables và hạ tầng phát hành.

### Không dùng thao tác cache như một “rollback toàn năng”

Addressables có các API quản lý cache và tải dependencies theo package; chúng **không thay thế**:

- Bản sao catalog/bundles đã duyệt;
- Logic kiểm tra compatibility và giữ save;
- Quyết định không release bundle khi scene đang sử dụng;
- Quy trình bảo đảm client đã nhận đúng locator sau update.

Việc xóa cache không thể bổ sung component code thiếu trong binary cũ, không sửa một URL `404` trên CDN và không bảo đảm asset đang giữ trong bộ nhớ được thay ngay bằng asset từ catalog mới.

### Timeout, retry và vòng đời scene

Ứng dụng cần nói rõ khi kiểm tra catalog không được, tải bị gián đoạn hoặc không còn dung lượng:

1. Đặt **giới hạn tổng thời gian chờ** cho màn Loading; Addressables operation có thể bị chậm vì mạng, không nên mặc định chờ vô hạn. Cơ chế timeout/retry ở tầng kết nối phải phù hợp package, platform và backend.
2. Retry các thao tác tải **an toàn/idempotent** có giới hạn, backoff và trạng thái UI; không tự tạo nhiều `UpdateCatalogs` song song khi người chơi bấm liên tục.
3. Nếu app background giữa download, khi foreground phải **kiểm tra lại operation/catalog/asset readiness**; không tự viết “đã cập nhật” dựa trên trạng thái trước background.
4. Không rời scene bootstrap chỉ vì catalog mới đã kiểm tra xong. Chỉ chuyển scene khi **tập asset cốt lõi** đã load hoặc có fallback offline đủ dependency.
5. Nếu lỗi liên quan tới cache/dung lượng, ưu tiên **đường quản lý cache có kiểm soát** và thông báo dung lượng; không xóa mọi dữ liệu lưu của người chơi để thử lại.

### Nếu remote server không còn sẵn sàng

Khi server/CDN mất kết nối, game có thể tiếp tục bằng local bundles/cache **nếu sản phẩm đã thiết kế offline và kiểm chứng dependencies đầy đủ**. Nên có trạng thái riêng như `OfflineExistingContent`, không gán `ContentReadyOnline`. Khi không có asset cốt lõi, cho Retry/Back/Exit thay vì mở scene thiếu prefab. Với nội dung có kiểm tra quyền truy cập hoặc giao dịch, cache client **không** thay thế xác thực của backend.

## 12. Troubleshooting và checklist chốt phát hành

| Triệu chứng | Nguyên nhân có thể | Bằng chứng/cách xử lý |
| --- | --- | --- |
| Player báo 404 cho `forest_new.bundle` | Công bố catalog trước bundle, sai remote path hoặc CDN chưa replicate. | So URL từ catalog, kiểm tra GET thực ở edge; giữ hash cũ cho tới khi mọi bundle sẵn sàng. |
| Máy mới tải được, máy cache cũ lại lỗi | Content state không khớp binary cũ, stale locator, bundle cũ bị xóa, dependency thay đổi. | Reproduce U1 **trên binary gốc**, giữ cache và so content state/build layout. |
| Hash/catalog mới nhưng asset vẫn cũ | Hash/JSON hoặc HTTP cache stale, operation chưa update locator, asset handle cũ vẫn được giữ. | So request/ETag/ID, thời điểm update, active handles; thử lại sau khi quay về menu. |
| `GetDownloadSizeAsync` trả 0 nhưng `LoadAssetAsync` lỗi | Asset key sai, dependencies không hợp lệ, stale catalog hoặc lỗi load/runtime. | Ghi key/locator, handle status/exception; không coi size=0 là PASS. |
| Update xong tải lại nhiều gigabyte | Group restrictions/dependency layout sai, New Build thay vì update đúng state. | So Addressables Build Layout, hash dependencies, group packing và `content_state.bin` gốc. |
| iOS không mở prefab mới sau content update | Component C# chưa có trong binary, stripping, shader/asset incompatibility. | Check player logs, type/schema, code availability; cần binary update nếu thiếu code. |
| Asset không xuất hiện vì đường dẫn local trong remote URL | Profile Build/Load Path nhầm môi trường. | Xem effective URL trong catalog đã build, phân biệt Editor profile và runtime path. |
| Android tải được nhưng WebGL báo lỗi nén | HTTP `Content-Encoding`/`Content-Type` sai với file WebGL thực. | Xem response GET và actual bytes, không chỉ đuôi `.br` hoặc `.gz`. |
| App bị kẹt ở Updating | Operation chạy giữa scene transition, HTTP timeout/429/503, download không báo kết quả. | Log thời gian từng giai đoạn, status handle, giới hạn chờ và retry có kiểm soát. |
| Dùng `Release` rồi scene mất material/texture | Handle phụ thuộc còn đang dùng bị giảm reference count quá sớm. | Quản lý lifecycle của asset/instance, chỉ release khi không còn sử dụng. |
| Xóa cache xong player không chơi offline | Đã xóa dependency duy nhất nằm ở remote cache. | Giữ local bootstrap/fallback và có kiểm tra offline trước hành động dọn cache. |
| Người dùng nhận bản mới nhưng log lại ghi CONTENT-101 | Ghi marker trước khi load hoàn tất hoặc đọc marker stale. | Chỉ commit marker sau khi load/validate đủ keys, tách `offered` với `ready`. |
| Rollback catalog nhưng lỗi vẫn còn | Client/CDN có locator/bundle mới, save schema đã thay. | Xác minh trạng thái từng cohort; phát hành bản sửa có ID mới và retest F/U. |

### Checklist bắt buộc trước khi bật catalog mới

1. [ ] Đã dùng **content state file của đúng player gốc** và lưu lại các file đầu ra/Build Layout.
2. [ ] Các AssetBundles, dependencies và địa chỉ được phân chia đúng **nền tảng/nhánh app**; không tải bundle Android cho iOS/PC.
3. [ ] Có bảng URL, byte size, SHA-256 thật và bằng chứng fetch thành công tại các CDN edge cần thiết.
4. [ ] Các bundle cũ cần cho catalog/binary đang được hỗ trợ vẫn còn và URL/bytes không bị overwrite.
5. [ ] Catalog JSON parse được, trỏ tới **toàn bộ dependencies đang tồn tại**; tín hiệu/hash cập nhật chỉ được publish **sau** bundle/catalog.
6. [ ] Client **F1 cache sạch** chạy được và tải đủ nội dung mới; kiểm tra scene/prefab/âm thanh/vật liệu, không chỉ HTTP 200.
7. [ ] Client **U1 binary cũ + cache cũ** chạy được, không mất save, không gây download lại mọi asset do lỗi group.
8. [ ] Đã thử scene đang giữ handle, app background giữa download, offline, bundle thiếu, CDN stale và thiếu dung lượng theo phạm vi thiết bị.
9. [ ] UI có các trạng thái Checking/Downloading/Ready/Failed rõ ràng, Retry/Back và không giữ spinner vô hạn.
10. [ ] Có release ID, artifact hashes, runtime logs không nhạy cảm và **kế hoạch dừng/khắc phục** nếu update gặp lỗi.

Nếu chưa có bằng chứng ở mục quan trọng, đánh dấu **BLOCKED** kèm nguyên nhân. Không biến ca test chưa chạy thành PASS vì máy phát triển vẫn mở được game.

## 13. Câu hỏi tự kiểm tra

1. Catalog khác bundle ở vai trò nào? Vì sao catalog mới được công bố trước bundle sẽ nguy hiểm?
2. `addressables_content_state.bin` dùng trong build pipeline hay là file phải gửi đến client?
3. Vì sao bản Addressables New Build không mặc nhiên là quy trình an toàn để cập nhật nội dung cho mọi binary cũ?
4. Khi sửa material dùng chung, vì sao có thể phải tải lại nhiều bundles hơn phần texture vừa đổi?
5. `CheckForCatalogUpdates` và `UpdateCatalogs` đã bảo đảm `levels/forest` có thể mở chưa?
6. `GetDownloadSizeAsync` trả 0 cho một key có bảo đảm nội dung đúng catalog mới không?
7. Vì sao `DownloadDependenciesAsync` cho một key không thể chứng minh mọi key trong catalog đều đã tải?
8. `Addressables.Release` có bảo đảm hủy tải mạng đang diễn ra không? Khi nào không nên release asset handle?
9. Sự khác nhau giữa hai test F1 và U1 là gì? Vì sao uninstall app sẽ làm hỏng ý nghĩa của U1?
10. Trong ví dụ, F1 cần tải 12 MiB + 4 MiB, còn U1 đã cache dependency 4 MiB đúng hash. Mỗi ca tải bao nhiêu MiB?
11. Nếu `.hash` mới đến client nhưng `.json` vẫn cũ ở CDN, cần kiểm tra tầng cache và quy trình nào?
12. Nếu binary `1.1.0` thiếu component mới, có nên cho nó tải catalog CONTENT-102 không?
13. Vì sao xóa `forest_old.bundle` ngay sau khi publish sẽ gây rủi ro?
14. Có thể “rollback bằng cách xóa bundle mới” khi một số client đã tải catalog mới và mở scene không?
15. Nếu mất mạng khi download, game có thể tiếp tục offline trong trường hợp nào?
16. Vì sao một HTTP `200` trên CDN chưa đủ chứng minh Addressables update đạt?

**Gợi ý đáp án:** (1) Catalog chỉ nơi tải, bundle chứa nội dung; catalog sớm trỏ tới file chưa có. (2) Dành cho **content update build** gắn với player gốc. (3) Vì thay cấu trúc/hash/URLs và làm mất tương thích/khả năng tái dùng cache. (4) Dependency packing ảnh hưởng nhiều bundle. (5) Chưa; cần tải dependencies và kiểm tra asset. (6) Không; cần locator/key, hash và load thực. (7) Chỉ giải quyết dependency của key hoặc label được yêu cầu. (8) Không bảo đảm; release khi không còn instance/scene sử dụng. (9) F1 sạch, U1 có binary/cache/save cũ; uninstall xóa điều kiện U1. (10) **16 MiB** và **12 MiB**. (11) HTTP/CDN cache, ETag, TTL, hash/JSON consistency và thứ tự publish. (12) Không; giữ tuyến compatible hoặc yêu cầu app update. (13) Client chưa cập nhật vẫn cần bundle cũ. (14) Không; giữ cả hai thế hệ, sửa catalog/activation an toàn và retest. (15) Khi có đủ local/cached dependencies và game hỗ trợ offline. (16) Có thể sai bytes/hash, sai bundle format, thiếu dependency hoặc code runtime không tương thích.

## Kết luận

**Phát hành AssetBundles trước rồi mới công bố catalog** là quy tắc quan trọng để Addressables không đưa người chơi tới nội dung chưa tồn tại. Một pipeline đáng tin cậy phải bắt đầu bằng **content state của đúng player gốc**, tạo bundles có định danh không đè phiên bản cũ, xác minh bytes/hash qua CDN, rồi mới kích hoạt catalog/hash theo cách mà bản build hiểu được. Sau đó phải thử **cả cài mới với cache sạch lẫn binary cũ đã có cache**, kiểm tra download dependencies và asset load thật, bảo toàn dữ liệu lưu và không release asset đang sử dụng. Khi gặp lỗi, đừng tự động xóa cache hoặc hứa rollback tức thời; hãy quan sát version/URLs/handles, giữ phiên bản cũ cần thiết, ngừng mở rộng và retest một bản content sửa lỗi có dấu vết. Làm đúng những bước này giúp trò chơi Unity cập nhật tài nguyên từ xa **nhất quán, có khả năng kiểm chứng và ít rủi ro hơn cho người chơi đang dùng bản cũ**.





