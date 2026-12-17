# Dùng Update a Previous Build và đối chiếu các bundle thực sự phải tải lại trong Unity

> **Chương:** Cập nhật Addressables  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game Unity với scene, GameObject, prefab, hành vi C#/MonoBehaviour, tài nguyên hình ảnh/âm thanh, kiểm soát build và hiệu năng trên thiết bị đích. Bài tập trung vào **Addressables Content Update Workflow** khi cần thay asset sau khi player đã phát hành, và phương pháp đo **bundle nào thực sự thay đổi, bundle nào client phải tải, bao nhiêu byte phải truyền**. Ví dụ dùng thuật ngữ trong Addressables 1.21-style; cần đối chiếu package và Unity Editor đúng phiên bản của dự án.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **full Addressables build**, **Update a Previous Build**, **player update**, và **runtime catalog update**.
2. Lưu đúng **`addressables_content_state.bin` của bản phát hành gốc**, chọn nó khi tạo content update, và hiểu vai trò của **Content Update Restriction**.
3. Dự đoán tại sao sửa một texture vài MB có thể khiến một bundle hàng trăm MB phải tải lại; biết khi nào một asset đổi được chuyển sang bundle update mới.
4. Đọc **build layout, bundle name/hash/size, dependencies và catalog mapping** để so sánh nội dung đầu ra, không chỉ so số lượng asset trong project.
5. Dùng `CheckForCatalogUpdates`, `UpdateCatalogs` và `GetDownloadSizeAsync` để **đo số byte còn thiếu theo cache/cấu hình của client**, phân biệt ước tính download với lưu lượng HTTP thực.
6. Thiết kế phát hành **upload bundles trước catalog**, có đường CDN bất biến, version routing, kiểm thử fresh/cached/offline và rollback an toàn.
7. Viết một công cụ Editor C# **so sánh hai thư mục bundle output** và đoạn runtime C# **đo/download dependencies** với quản lý `AsyncOperationHandle` rõ ràng.
8. Làm bài thực hành so sánh hai chiến lược cập nhật và giải thích vì sao người dùng có cache khác nhau sẽ nhận kích thước tải khác nhau.

## 1. Vấn đề: sửa ít nội dung chưa chắc tải ít byte

Ví dụ một game co-op Unity đã phát hành ứng dụng v1.4. Người chơi có một level sa mạc được đóng thành **bundle 90 MB**. Artist chỉ sửa texture giao diện trong level với dữ liệu nguồn khoảng **6 MB**. Nếu việc đóng gói tạo **bundle 90 MB mới với hash khác**, một client đang có bundle 90 MB cũ vẫn có thể phải tải **90 MB mới**, không phải 6 MB.

Lý do: Addressables phân phối **bundle artifact** và phụ thuộc được catalog tham chiếu; nó **không tự tính bản vá nhị phân chỉ chứa vài byte đã đổi bên trong mọi bundle**. Cache được tái sử dụng ở mức bundle/hash theo cơ chế được hỗ trợ.

Ba câu hỏi phải được trả lời riêng:

| Câu hỏi | Đo ở đâu? | Ví dụ |
| --- | --- | --- |
| **Asset nào thay đổi?** | Source diff, Addressables content update report/check. | Texture `desert_ui.png`. |
| **Bundle đầu ra nào thay hash hoặc mới xuất hiện?** | Build layout + manifest/catalog + hash file và thư mục output. | `desert_level.bundle` từ L1 sang L2. |
| **Client cụ thể phải tải bao nhiêu?** | Runtime catalog hiện hành + bộ cache trên thiết bị + `GetDownloadSizeAsync(key)`. | Máy A: 90 MB; máy B: 130 MB vì còn thiếu shared bundle. |

**Không đồng nhất ba khái niệm.** Source diff nhỏ không bảo đảm download nhỏ; output folder tăng 90 MB không chứng minh **mọi client** tải 90 MB; `GetDownloadSizeAsync` có thể trả 0 nếu tất cả dependencies đã có, nhưng không chứng minh asset đã được load vào RAM.

### 1.1. Content update ≠ thay mã C# của player

Một bản cập nhật Addressables có thể thay texture, mesh, prefab, ScriptableObject, AudioClip, scene hoặc dữ liệu đã được client **có khả năng đọc**. Nó không tự cung cấp class C# mới cho một ứng dụng đã build, không thay native plugin và không đảm bảo shader code/renderer feature mới có sẵn.

Nếu prefab v1.4.2 chứa MonoBehaviour class chỉ được thêm vào mã game v1.5, app v1.4 cũ có thể gặp Missing Script/deserialization failure. Khi đó **phải phân luồng catalog theo app compatibility hoặc phát hành app update**; không gọi đây là một content patch thuần.

### 1.2. Bốn vòng đời cần phân biệt

```text
                 Source content trong Git
                           |
                  Full Addressables Build
                           |
    Player build + local catalog + content-state baseline
                           |
                 Player v1.4 phát hành
                           |
                   Asset source thay đổi
                           |
        Check Content Update Restrictions (nếu dùng)
                           |
               Update a Previous Build
               từ content-state baseline
                           |
        Remote bundles + catalog/hash mới
                           |
                Upload/promote lên CDN
                           |
              Player cũ mở menu, kiểm catalog
                           |
              Catalog update + download size
                           |
                  Download dependencies
                           |
                Load prefab/scene bản mới
```

**Build-time** thay đổi output/catal​og; **runtime** là một chuyện khác: client đang chạy chỉ biết nội dung mới khi resolver/catalog tương thích được cập nhật và đủ bundles trong cache hoặc đã tải xong.

## 2. Điều kiện tiên quyết trước lần phát hành gốc

### 2.1. Đã thiết kế để hỗ trợ remote update chưa?

Một workflow chuẩn thường cần:

1. Cài `Addressables` package tương thích với Unity Editor trong dự án.
2. Xác định groups **Local** (bootstrap, thông báo lỗi) và **Remote** (map, event, voice, cosmetics).
3. Cấu hình `Build Path` và `Load Path` qua **Addressables Profiles**, chọn staging/production/target platform phù hợp.
4. Bật **Build Remote Catalog** ở Addressables Settings **trước khi tạo player sẽ nhận content update**, rồi build/publish catalog tại remote path đúng.
5. Kiểm các group dùng đúng **Content Update Restriction** (ví dụ `Can Change Post Release` hoặc `Cannot Change Post Release` trong những package version có tên này).
6. Build Addressables content **cho đúng target** (Windows/Android, v.v.), kiểm Build Layout/Analyze.
7. Build player với **local catalog/bootstrap và cấu hình remote** đã được thử trên player build.
8. Lưu **baseline state, build ID, editor/package version, target, profile, output manifest** và đúng artifact đã phát hành.

Nếu bản player đã phát hành **không được cấu hình remote catalog/workflow hỗ trợ update** như mong muốn, đừng khẳng định có thể chữa hoàn toàn bằng cách upload file lên CDN; có thể phải phát hành **player mới** với cấu hình đúng.

### 2.2. Những artifact của bản gốc cần lưu

| Artifact | Mục đích | Có phải người chơi cần tải trực tiếp? |
| --- | --- | --- |
| **Player build v1.4** | Kiểm tương thích/reproduce lỗi bằng đúng ứng dụng đã phát hành. | Có, qua kênh phân phối app, không phải file content-state. |
| **`addressables_content_state.bin`** | Baseline cho bước **Update a Previous Build**; chứa thông tin cần so với bản content gốc. | **Không**; lưu ở kho build nội bộ. |
| **Remote catalog + catalog hash gốc** | Client dùng để tìm địa chỉ, bundle locations và versions. | Có, thông qua hệ phân phối phù hợp. |
| **Remote bundles và hashes gốc** | Những bundle người dùng có thể đã cache hoặc còn cần theo old catalog. | Có, khi client cần nội dung đó. |
| **Build Layout / Bundle report** | So sánh nhóm asset/dependencies/bundle sizes khi update. | Không; lưu cho QA/CI. |
| **Version manifest và checksum artifact** | Truy được commit, Editor, Addressables, platform, URL/channel. | Chủ yếu nội bộ; client có thể cần app/content version theo thiết kế. |

Trong nhiều phiên bản, file content state được sinh ở khu vực dữ liệu build của Addressables (thường dưới `Library/com.unity.addressables/...`). **Đừng phụ thuộc một đường dẫn cố định trong `Library`**: lấy đúng file sinh bởi full build đã dùng để phát hành rồi **lưu ra kho artifact bền vững**, vì `Library` có thể bị dọn/cached khác nhau trên CI.

**Quy tắc baseline:** `v1.4/Android` và `v1.4/Windows` không dùng lẫn content state file; cũng không lấy file full build v1.5 thay baseline v1.4 chỉ vì mới hơn. Đảm bảo **một cặp app release + target + Addressables build configuration + baseline** được ghi dấu rõ ràng.

### 2.3. Sơ đồ version và nội dung trên CDN

```text
https://cdn.example.invalid/game/
  production/
    app-v1.4/
      windows/
        catalogs/...
        bundles/...
      android/
        catalogs/...
        bundles/...
    app-v1.5/
      windows/...
      android/...

Internal CI artifact store (không public):
  release-v1.4/
    windows/content-state.bin
    android/content-state.bin
    build-layouts/
    release-manifest.json
```

Đây là **ví dụ định tuyến**, không phải tên folder bắt buộc của Unity. Quan trọng là **không buộc client v1.4 đọc catalog chỉ hợp app v1.5**, và giữ các remote bundle URLs đã publish **không bị thay bytes tại cùng địa chỉ**.

## 3. Content Update Restriction: chốt cách bundle thay đổi

Trong Addressables Groups, tùy phiên bản có trường **Content Update Restriction** với hai định hướng:

| Chính sách | Nghĩa khi tạo content update cho player cũ | Rủi ro cần kiểm |
| --- | --- | --- |
| **`Cannot Change Post Release`** | Workflow cố giữ **những bundle gốc không bị thay**; asset thuộc nhóm này đã đổi sẽ được nhận diện để **đưa vào group/bundle cập nhật mới** nếu workflow/version hỗ trợ tương ứng. | Asset di chuyển nhóm dẫn tới dependency graph/bundle duplicate/patch overhead; phải kiểm actual layout. |
| **`Can Change Post Release`** | Nhóm được phép **rebuild** khi content đổi; bundle có thay đổi sẽ có hash/bytes mới. | Một asset nhỏ thay đổi có thể làm phải tải lại **bundle lớn** chứa nó. |

Tên hiển thị/nhãn tùy Addressables version (ví dụ một số tài liệu dùng `Prevent Updates`). **Đây không phải điều khiển quyền sửa file trong Unity Editor**: source asset vẫn sửa được; sự khác biệt nằm ở cách content update build phân phối thay đổi tới các **player đã phát hành**.

### 3.1. Ví dụ nhóm nhỏ và nhóm lớn

Giả sử group `LevelMain` chứa 120 assets, tổng bundle 90 MB.

- Nếu group cho phép thay đổi sau release, sửa một texture có thể rebuild bundle 90 MB; người dùng có cache hash cũ phải tải bundle hash mới.
- Nếu group không cho thay đổi sau release, công cụ kiểm restrictions có thể báo asset sửa và đưa nó sang update bundle; bundle gốc tiếp tục phục vụ phần chưa đổi. Patch bundle có thể là 10 MB, **không chắc chỉ 6 MB** vì dependencies, compression và packing.
- Nếu sửa **shared material, atlas hoặc scriptable settings** được tham chiếu bởi nhiều packs, bundle churn có thể rộng hơn cả group của asset trực tiếp thay đổi.

Chính sách nào tốt hơn phụ thuộc **mức độ biến động, chu kỳ phát hành, kích thước bundle, số lượng request, mức dùng chung, CDN/cache và RAM**, không phải “Cannot Change luôn tạo gói nhỏ hơn”.

### 3.2. Check for Content Update Restrictions trước build

Một quy trình build thường dùng chức năng **Check for Content Update Restrictions** (trong menu Tools của Addressables Groups, theo version) với **content state của full build gốc**. Mục tiêu là xác định **những asset bị thay trái với chính sách của nhóm đã phát hành** và, theo workflow của package, sắp xếp chúng vào update group/đường phù hợp.

**Điểm kiểm tra quan trọng:**

1. Chọn đúng **content state baseline của player v1.4**.
2. Đọc danh sách assets thay đổi, **không chỉ tổng số**.
3. Review những asset được chuyển group, bundle names mới, duplicated dependencies.
4. Xem các asset chưa đổi vẫn được tham chiếu ở bundle cũ hay bị rebuild ngoài ý muốn.
5. Chỉ sau đó chạy **Update a Previous Build**.

Nếu thiếu asset state hoặc đã thay đổi group layout khác hoàn toàn, không tùy tiện chọn một content-state file mới để “khỏi báo lỗi”. Điều đó có thể khiến catalog mới không tương thích với người chơi đang có bundle từ bản gốc.

## 4. Thực hiện Update a Previous Build theo thứ tự kiểm soát

### 4.1. Checklist thao tác trong Editor

1. **Checkout đúng source revision** sẽ được đưa vào content release, khóa package/import versions theo release policy.
2. Chọn **Active Build Target** trùng player đã phát hành (ví dụ Android), kiểm Addressables profile của **app v1.4 + release channel**.
3. Sao lưu bundle output/catalog hiện tại nếu còn dùng, xác minh **state gốc v1.4/Android**.
4. Dùng **Check for Content Update Restrictions** (nếu cần) với file content state gốc, xử lý nhóm asset đã đổi và review kết quả.
5. Trong Addressables Groups, dùng **Build > Update a Previous Build** (tên menu theo package version), chọn **content state từ full build đã phát hành**, không tự chọn build state từ một phiên khác.
6. Chờ build hoàn thành; xem errors/warnings, output catalog/hash, bundles, build layout và cấu hình remote paths.
7. So **bundle names/hashes/sizes** của bản mới với baseline; kiểm dependencies và các bundle có hash không đổi.
8. Upload **bundles mới trước**, verify object URLs/size/hash và quyền CDN ở staging.
9. Sau khi mọi bundle sẵn sàng, promote **catalog/hash mới** theo chiến lược publish an toàn; không ghi đè URL bundles bất biến.
10. Trên **player v1.4 thật**, test fresh/cache-old, runtime catalog update và download size của từng label/scene; chỉ sau đó mới promote production.

### 4.2. Không biến content update thành full build mới

Một **full Addressables build** mới có thể tạo toàn bộ bundle set và catalog cho **player build mới**. Nếu làm full build với group/path/config khác rồi chỉ upload catalog mới cho client cũ, những bundle vốn có thể tái sử dụng sẽ bị rehash/repack không cần thiết, và local bundle mapping có thể không khớp.

**Update a Previous Build** dùng baseline để giữ hợp đồng với player gốc: phần được phép thay/repack và phần đã được đóng đi cùng player phải xử lý theo cập nhật nội dung có kiểm soát.

### 4.3. Bốn câu cần hỏi sau khi công cụ báo “Succeeded”

- Có asset nào bị **chuyển group hoặc copy** ngoài ý muốn không?
- Những **bundle đã tồn tại ở release cũ** có giữ nguyên tên/hash/bytes và location khi không cần thay không?
- Catalog mới có tham chiếu **đúng platform/app version/CDN host** và đầy đủ dependencies không?
- Player cũ khi có cache cũ cần tải **bao nhiêu byte** và có mở scene/prefab đúng được không?

**Build succeeded** chỉ nói quy trình tạo artifacts đã xong; nó không tự chứng minh kích thước tải hợp lý hoặc người chơi cũ dùng được content mới.

## 5. Đối chiếu bundle output: tên, hash, kích thước và phụ thuộc

### 5.1. Những thông tin nên đưa vào báo cáo

| Trường | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| **Build ID/target/profile** | Player v1.4 Windows hay Android, staging hay production. | Hai platform luôn có bundle tương thích. |
| **Bundle logical group/name** | Tập assets được pack và vai trò của bundle. | Tên giống nhau thì bytes luôn giống nhau. |
| **Content hash / file SHA-256** | Đối chiếu bundle bytes/identity giữa hai lần build. | File hash riêng chứng minh tính xác thực CDN nếu manifest không được bảo vệ. |
| **Compressed file size** | Bao nhiêu byte một bundle artifact chiếm trong content output. | Đúng bằng dung lượng RAM/VRAM hoặc lượng HTTP transfer cuối cùng. |
| **Contained assets** | Assets nào đi vào bundle. | Asset đổi nhỏ nghĩa là bundle đổi nhỏ. |
| **Bundle dependencies** | Shared bundles/asset references mà client cần tải. | Chỉ bundle chứa scene là đủ mở scene. |
| **Catalog internal ID / URL** | Bundle được client tìm ở đâu. | CDN đã thực sự có file đó và client đã tải được. |
| **Old/New status** | Không đổi, thay bytes/hash, thêm mới, bị ngừng tham chiếu. | Bundle cũ không còn cần cho bất kỳ player/cache/rollback nào. |

**Cách làm:** mở **Build Layout Report** mà Addressables tạo trong cấu hình build tương ứng (tùy version; một số bản có cửa sổ Build Layout Explorer), xem asset packing, dependencies, kích thước; lập inventory bundle files trước/sau với **file size + hash**. Dùng catalog/locators để xác nhận **runtime key → bundle set**, rồi đo trong player.

### 5.2. Phân biệt “bundle bị xóa trong output mới” với “có thể xóa khỏi CDN”

Một bundle cũ không còn được catalog mới tham chiếu **không đồng nghĩa** có thể xóa ngay trên CDN:

- Một app chưa cập nhật catalog vẫn có thể cần URL cũ.
- Player phiên bản trước vẫn được hỗ trợ và trỏ tới bundle cũ.
- CDN cache/proxy hoặc cơ chế rollback cần các bundle bất biến của bản ổn định.
- Nếu old bundle là built-in/local của player v1.4, bản update không thể “xóa nó khỏi thiết bị” giống xóa file download.

**Quy trình giữ lại nội dung cũ** phải dựa trên chính sách hỗ trợ phiên bản, retention và thời gian cập nhật catalog; không chỉ dựa trên một lệnh so thư mục.

### 5.3. Tại sao chỉ diff tên file là chưa đủ?

Tùy **Bundle Naming Mode**, file output có thể mang tên **hash**. Khi bytes thay đổi, filename cũng đổi. Một công cụ so thư mục sẽ thấy **OldName mất + NewName xuất hiện**, nhưng thực chất hai file là **hai phiên bản của cùng logical bundle**. Vì vậy:

1. Diff vật lý theo filename/hash giúp biết những **bytes output nào mới**.
2. Build Layout và catalog giúp biết **asset/dependency/logic** giữa các bundle.
3. Runtime cache và `GetDownloadSizeAsync` giúp biết **user thực cần tải**.

Kết luận “chỉ 2 bundle thêm mới” khi chưa nhìn dependency graph không đủ. Một bundle shared bị thay có thể được nhiều level cùng dùng, khiến download lặp ở những người chơi mở các level khác nhau.

## 6. Thí nghiệm hai chiến lược update trên cùng baseline

Giả sử bản **v1.4 Android** ban đầu đã phát hành với:

| Bundle baseline | Hash giả định | Dung lượng nén | Vai trò |
| --- | --- | ---: | --- |
| `LevelMain.bundle` | L1 | **90 MB** | Level chính, trong đó có texture cần sửa. |
| `SharedMaterials.bundle` | S1 | **40 MB** | Shared materials/atlas. |
| `VoiceVi.bundle` | V1 | **60 MB** | Gói lời thoại riêng, **không** cần cho key sự kiện đang đo. |

Artist thay một asset nguồn **6 MB** trong level và thêm gói sự kiện mới **Event.bundle = 12 MB**. So hai phương án **độc lập**, cùng source thay đổi và cùng baseline:

| Phương án | Kết quả content update build | Bundle cần cho key `event-stage` sau update |
| --- | --- | --- |
| **A: Can Change Post Release** | `LevelMain` bị rebuild thành **L2 = 90 MB**; `SharedMaterials S1 = 40 MB` giữ nguyên; `Event E1 = 12 MB` mới. | L2 + S1 + E1. |
| **B: Cannot Change Post Release** | `LevelMain L1 = 90 MB` giữ nguyên; asset sửa được đưa vào **Patch P1 = 10 MB**; `SharedMaterials S1 = 40 MB` giữ nguyên; `Event E1 = 12 MB` mới. | L1 + S1 + P1 + E1. |

**Quan trọng:** “Patch P1 = 10 MB” là **bundle do Addressables update build tạo ra trong giả định**, **không phải** HTTP binary diff 6 MB của một bundle. Kích thước thực còn phụ thuộc packing, asset dependencies và compression. Không kết luận mọi `Cannot Change Post Release` update đều nhỏ hơn.

### 6.1. Hai hồ sơ cache

| Client | Cache trước update | A — Can Change | B — Cannot Change |
| --- | --- | ---: | ---: |
| **C1: người chơi cũ** | Có L1 (90 MB) + S1 (40 MB), chưa có E1/P1/L2. | Tải **90 + 12 = 102 MB** (L2 + E1). | Tải **10 + 12 = 22 MB** (P1 + E1). |
| **C2: cài mới, cache rỗng** | Chưa có L1/L2/S1/P1/E1. | Tải **90 + 40 + 12 = 142 MB**. | Tải **90 + 40 + 10 + 12 = 152 MB**. |

Trong ví dụ:

- Phương án B giảm cho C1 **`102−22=80 MB`**, tương đương **`80/102≈78,4%`** so với phương án A.
- Nhưng đối với C2, phương án B **tải nhiều hơn 10 MB** vì phải có cả baseline L1 và patch P1.
- Gói VoiceVi V1 không thuộc dependency của key đang đo, do đó **không được tự cộng thêm 60 MB**.
- Hai phương án là **hai content releases thử nghiệm khác nhau**, không cộng bundle/dung lượng của A và B vào một catalog thật.

**Đây là lý do không thể nhìn duy nhất tổng kích thước thư mục output rồi nói “giảm 80 MB download cho tất cả”.** Phải xác định cache và tập key/scene người dùng sắp tải.

### 6.2. Công thức tính dung lượng thiếu theo dependency set

Đặt `D(k, c)` là **tập bundle duy nhất** cần cho runtime key `k` sau khi client đang dùng catalog `c`. Đặt `Cache(u)` là các bundle có **hash/version hợp lệ** trên thiết bị `u`.

\[
\mathrm{ExpectedBytes}(u,k,c)
=\sum_{b\in D(k,c)\setminus Cache(u)}
\mathrm{compressedBytes}(b).
\]

Đây là mô hình tính số byte **bundle payload**, không phải tổng toàn bộ bytes trên wire. HTTP headers, redirects, TLS, retry, range requests và metadata có thể làm lưu lượng thực khác; khi nén/đóng gói, kích thước trên CDN và cách Unity Caching lưu có thể không giống nhau hoàn toàn.

**Tránh cộng hai lần shared dependencies:** nếu label `level-main` và label `event-stage` cùng dùng bundle S1, tổng size cần tải cho **cả hai** không phải lúc nào bằng tổng hai lần gọi `GetDownloadSizeAsync` trước khi tải. Cần tạo **union của các dependencies** hoặc đo sau khi cache đã được cập nhật, và luôn ghi thứ tự thao tác.

### 6.3. Sửa một asset làm nhiều bundle đổi khi nào?

| Kiểu thay đổi | Hiệu ứng có thể thấy ở output | Cần kiểm |
| --- | --- | --- |
| Sửa texture nằm riêng trong một bundle | Một bundle đổi hash. | Tên/version/size; texturing và platform format. |
| Sửa atlas/material dùng chung | Shared bundle đổi; nhiều group phụ thuộc. | Những level/key nào cần tải shared mới. |
| Chuyển prefab sang group khác | Bundle sources/dependencies có thể thay đổi nhiều. | Duplicate deps, indirect references, bundle sizes. |
| Đổi compression/packing mode | Nhiều bundle có bytes/hash khác dù assets không sửa. | So build layout, xác minh setup có chủ ý. |
| Nâng Unity/Addressables package | Import/serialization/bundle output có thể đổi diện rộng. | Content update compatibility và build reproducibility. |
| Đổi mã C#/shader feature | Không giải quyết được chỉ bằng remote assets nếu player cũ thiếu code. | Phân nhánh app version hoặc phát hành player update. |

Đặc biệt với **group packing mode** (pack together, pack separately, by label và biến thể hỗ trợ), việc gom asset thay đổi thường xuyên cùng tài nguyên lớn, ít thay đổi có thể làm bundle churn cao. Không thay toàn bộ group sang 1 asset/bundle một cách máy móc: số lượng HTTP requests, overhead và dependency load cũng tăng.

## 7. Công cụ Editor: so file bundle giữa baseline và update output

Một báo cáo tốt cần **hai lớp**:

1. **Build artifact diff:** những file `.bundle` nào xuất hiện/biến mất, đổi bytes/hash và số byte của **new/changed bundle output**.
2. **Client download diff:** từ catalog mới và trạng thái cache cũ, những dependencies nào còn thiếu thực sự. Phần 8 sẽ đo lớp này trong player.

Ví dụ Editor-only sau **không build Addressables và không sửa group**. Nó chỉ đọc **hai thư mục output đã chuẩn bị** mà CI cung cấp; kết quả xuất vào Unity Console. **Giả định các bundle file cần so có hậu tố `.bundle`**. Nếu naming mode của dự án khác, thay bộ lọc bằng danh sách bundle artifacts sinh từ build layout/manifest đã xác minh.

### 7.1. `Assets/Editor/AddressablesBundleDiff.cs`

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

public static class AddressablesBundleDiff
{
    [MenuItem("Tools/Addressables/Compare Bundle Outputs")]
    public static void Compare()
    {
        string baseline = Environment.GetEnvironmentVariable(
            "ADDRESSABLES_BASELINE_DIR");
        string updated = Environment.GetEnvironmentVariable(
            "ADDRESSABLES_UPDATE_DIR");

        if (string.IsNullOrEmpty(baseline)
            || string.IsNullOrEmpty(updated)
            || !Directory.Exists(baseline)
            || !Directory.Exists(updated))
        {
            throw new InvalidOperationException(
                "Set valid BASELINE_DIR and UPDATE_DIR.");
        }

        Dictionary<string, Entry> oldFiles = Scan(baseline);
        Dictionary<string, Entry> newFiles = Scan(updated);

        long bytesNew = 0;
        long bytesChanged = 0;
        int added = 0;
        int changed = 0;
        int unchanged = 0;
        int removed = 0;

        foreach (var pair in newFiles.OrderBy(p => p.Key))
        {
            Entry current = pair.Value;
            if (!oldFiles.TryGetValue(pair.Key, out Entry previous))
            {
                added++;
                bytesNew += current.Bytes;
                Debug.Log("NEW: " + pair.Key
                    + " bytes=" + current.Bytes);
                continue;
            }

            if (current.Sha256 != previous.Sha256)
            {
                changed++;
                bytesChanged += current.Bytes;
                Debug.Log("CHANGED: " + pair.Key
                    + " old=" + previous.Bytes
                    + " new=" + current.Bytes);
            }
            else
            {
                unchanged++;
            }
        }

        foreach (string name in oldFiles.Keys)
        {
            if (!newFiles.ContainsKey(name))
                removed++;
        }

        Debug.Log(
            "Bundle file diff: NEW=" + added
            + ", CHANGED=" + changed
            + ", SAME=" + unchanged
            + ", MISSING_FROM_NEW_OUTPUT=" + removed
            + ", new+changed bytes="
            + (bytesNew + bytesChanged));
    }

    private static Dictionary<string, Entry> Scan(string folder)
    {
        string root = Path.GetFullPath(folder).TrimEnd(
            Path.DirectorySeparatorChar,
            Path.AltDirectorySeparatorChar);

        var result = new Dictionary<string, Entry>(
            StringComparer.OrdinalIgnoreCase);

        foreach (string file in Directory.GetFiles(
            root, "*.bundle", SearchOption.AllDirectories))
        {
            string full = Path.GetFullPath(file);
            string relative = full.Substring(root.Length)
                .TrimStart(Path.DirectorySeparatorChar,
                    Path.AltDirectorySeparatorChar)
                .Replace('\\', '/');

            using (var stream = File.OpenRead(full))
            using (var sha = SHA256.Create())
            {
                byte[] digest = sha.ComputeHash(stream);
                string hash = BitConverter.ToString(digest)
                    .Replace("-", "").ToLowerInvariant();

                result.Add(relative, new Entry
                {
                    Bytes = stream.Length,
                    Sha256 = hash
                });
            }
        }

        if (result.Count == 0)
            Debug.LogWarning(
                "No *.bundle files found in " + root);

        return result;
    }

    private sealed class Entry
    {
        public long Bytes;
        public string Sha256;
    }
}
```

### 7.2. Đọc kết quả công cụ đúng nghĩa

- `NEW`: đường dẫn bundle xuất hiện trong thư mục update nhưng không có ở baseline **theo tên vật lý**.
- `CHANGED`: cùng relative path nhưng bytes/hash đã đổi.
- `SAME`: cùng relative path và SHA-256 bằng nhau.
- `MISSING_FROM_NEW_OUTPUT`: file có ở baseline mà không thấy trong thư mục mới; **không phải lệnh xóa khỏi CDN**.
- `new+changed bytes`: tổng kích thước file **mới/thay bytes theo phép so đường dẫn**. Đây **không phải `GetDownloadSizeAsync` của client** và không tính HTTP.

**Hạn chế khi filename có hash:** một logical bundle đổi hash sẽ hiện **NEW + MISSING** thay vì `CHANGED`. Muốn map hai bản của cùng logical bundle, dùng **Addressables Build Layout/Content Catalog** để lấy group/asset/dependency identities; công cụ file diff không tự biết chúng. **Một thư mục update chỉ chứa changed bundles** cũng không thể được so như full output mà không ghi rõ phạm vi đã xuất.

### 7.3. Cách dùng trong CI mà không trộn baseline

1. Lấy artifact **baseline bundle output của đúng v1.4/Android** vào directory chỉ đọc.
2. Tạo update build ở **workspace khác**, tránh xóa/ghi đè baseline.
3. Đặt hai biến môi trường tới directory **tương ứng**, gọi Editor method trong CI hoặc dùng menu khi local.
4. Lưu Console log và kèm Build Layout/catalog diffs.
5. Nếu `new+changed bytes` tăng bất thường, kiểm asset churn và settings khác trước khi publish.
6. Kết luận download cuối cùng bằng **player v1.4 cached/fresh** ở phần sau.

Không lấy output Android so với baseline Windows: khác target compression/shader/import nên diff không trả lời câu hỏi “content update cho app Android có nhỏ không?”.

## 8. Đo bundle thực sự phải tải trên player đã phát hành

### 8.1. Thứ tự runtime rất quan trọng

```text
Player v1.4 vào menu (đã đóng remote gameplay scene)
                         |
              Initialize/Current catalog
                         |
              CheckForCatalogUpdates
                  /            \
              Không đổi        Có thay đổi
                  |                |
                  |          UpdateCatalogs
                  |                |
                  +-------+--------+
                          |
              GetDownloadSizeAsync(key)
                          |
                     size > 0?
                   /          \
                Có             = 0
                |               |
         UI hỏi xác nhận       Có thể đã local/cache
                |               |
          DownloadDependenciesAsync(key)
                   |             |
                   +-------------+
                          |
               Load/Instantiate/LoadScene
                          |
                 Release/UnloadScene
```

Đặt **UpdateCatalogs trước GetDownloadSizeAsync** nếu mục tiêu là đo download của **catalog mới**. Đo size trước update chỉ là số bytes cho **catalog cũ** — có thể bằng 0 do client đã cache hết; nếu lấy số 0 đó làm lý do không tải gì rồi chuyển catalog mới, scene có thể fail do thiếu bundle mới.

### 8.2. API và ý nghĩa phép đo

| API | Trả lời gì? | Cần chú ý |
| --- | --- | --- |
| `CheckForCatalogUpdates` | Những catalog đang có phiên bản mới theo remote hash/update policy. | Mạng, URL, khả năng kiểm metadata; lỗi không có nghĩa “không có update”. |
| `UpdateCatalogs` | Cập nhật locators/catalog trong runtime cho catalog được chọn. | Cần menu safe point; tránh thao tác đồng thời với remote asset handles đang sống. |
| `GetDownloadSizeAsync(key)` | Tổng bytes dependencies **chưa có trong cache hợp lệ** theo resolver hiện tại, khi operation thành công. | Estimate, không gồm mọi HTTP overhead, không phải RAM/VRAM. |
| `DownloadDependenciesAsync(key)` | Yêu cầu tải đầy đủ dependencies cho key/label. | Quản lý handle và errors, có thể dùng cache. |
| `GetDownloadStatus` | Bytes/progress đối với download operation khi hỗ trợ. | Tiến độ download khác `PercentComplete` của dependency graph. |
| `LoadAssetAsync/LoadSceneAsync` | Tải asset/scene vào runtime và dùng dependencies. | Download xong chưa có nghĩa asset đã load vào bộ nhớ. |
| `Release/ReleaseInstance/UnloadSceneAsync` | Giảm ownership refs; dọn runtime resources theo vòng đời. | Không xóa disk cache như một thao tác tất yếu. |

`GetDownloadSizeAsync` cần được kiểm **`Status == Succeeded`**. Nếu label sai hoặc catalog chưa load, một lỗi không được chuyển thành “cần 0 byte, đã sẵn sàng”. Cũng cần ghi đúng **runtime key/label**; hai label có dependencies chung không nên cộng sizes mù quáng.

### 8.3. Code `AddressablesUpdateAndDownloadProbe.cs`

Đây là **probe thực hành** dùng cho một màn local Menu, không phải dịch vụ tải song song production. Nó làm **hai operation riêng biệt**: kiểm catalog & đo size; sau khi UI xin phép người chơi, tải dependencies. Game thật phải có một **content lifetime owner** xác nhận remote scene/instances cũ đã release trước khi gọi `RefreshCatalogAndMeasure`.

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.AddressableAssets.ResourceLocators;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressablesUpdateAndDownloadProbe
    : MonoBehaviour
{
    [SerializeField]
    private string contentKey = "event-stage";

    public bool Busy { get; private set; }
    public bool CatalogChecked { get; private set; }
    public bool DependenciesReady { get; private set; }
    public long MissingBytes { get; private set; }
    public float DownloadPercent { get; private set; }
    public string LastError { get; private set; }

    private AsyncOperationHandle<List<string>> checkHandle;
    private AsyncOperationHandle<List<IResourceLocator>> updateHandle;
    private AsyncOperationHandle<long> sizeHandle;
    private AsyncOperationHandle downloadHandle;

    private bool hasCheck;
    private bool hasUpdate;
    private bool hasSize;
    private bool hasDownload;

    public IEnumerator RefreshCatalogAndMeasure()
    {
        if (Busy)
            yield break;

        Busy = true;
        CatalogChecked = false;
        DependenciesReady = false;
        MissingBytes = 0;
        LastError = null;

        // false = caller tự Release handle.
        checkHandle = Addressables.CheckForCatalogUpdates(false);
        hasCheck = true;
        yield return checkHandle;

        bool checkOk =
            checkHandle.Status == AsyncOperationStatus.Succeeded;

        var updates = checkOk
            ? new List<string>(checkHandle.Result)
            : new List<string>();

        Addressables.Release(checkHandle);
        hasCheck = false;

        if (!checkOk)
        {
            Fail("Không kiểm được remote catalog.");
            yield break;
        }

        if (updates.Count > 0)
        {
            // KHÔNG gọi nếu gameplay vẫn giữ remote
            // handles; menu/content owner bảo đảm điều kiện.
            updateHandle = Addressables.UpdateCatalogs(
                updates, false);
            hasUpdate = true;
            yield return updateHandle;

            bool updateOk = updateHandle.Status
                == AsyncOperationStatus.Succeeded;

            Addressables.Release(updateHandle);
            hasUpdate = false;

            if (!updateOk)
            {
                Fail("Catalog update thất bại.");
                yield break;
            }
        }

        sizeHandle =
            Addressables.GetDownloadSizeAsync(contentKey);
        hasSize = true;
        yield return sizeHandle;

        bool sizeOk =
            sizeHandle.Status == AsyncOperationStatus.Succeeded;
        if (sizeOk)
            MissingBytes = sizeHandle.Result;

        Addressables.Release(sizeHandle);
        hasSize = false;

        if (!sizeOk)
        {
            Fail("Không đo được dependencies của key.");
            yield break;
        }

        CatalogChecked = true;
        Busy = false;

        Debug.Log(
            "Addressables key=" + contentKey
            + "; missing bundle bytes=" + MissingBytes,
            this);
    }

    public IEnumerator DownloadAfterUserConsent()
    {
        if (Busy || !CatalogChecked)
            yield break;

        Busy = true;
        DependenciesReady = false;
        DownloadPercent = 0f;
        LastError = null;

        // Giữ handle cho tới khi xong; không hứa
        // release handle sẽ hủy HTTP ngay lập tức.
        downloadHandle = Addressables
            .DownloadDependenciesAsync(contentKey, false);
        hasDownload = true;

        while (!downloadHandle.IsDone)
        {
            DownloadPercent =
                downloadHandle.GetDownloadStatus().Percent;
            yield return null;
        }

        bool ok =
            downloadHandle.Status
            == AsyncOperationStatus.Succeeded;

        DownloadPercent = ok ? 1f : 0f;
        DependenciesReady = ok;

        Addressables.Release(downloadHandle);
        hasDownload = false;
        Busy = false;

        if (!ok)
            LastError = "Download dependencies thất bại.";
    }

    private void Fail(string message)
    {
        LastError = message;
        CatalogChecked = false;
        DependenciesReady = false;
        Busy = false;
        Debug.LogWarning(message, this);
    }

    private void OnDestroy()
    {
        // Tốt nhất controller sống đến hết operation.
        // Đây là giải phóng reference khi object bị hủy;
        // Release không đảm bảo huỷ HTTP request lập tức.
        if (hasCheck) Addressables.Release(checkHandle);
        if (hasUpdate) Addressables.Release(updateHandle);
        if (hasSize) Addressables.Release(sizeHandle);
        if (hasDownload) Addressables.Release(downloadHandle);
    }
}
```

### 8.4. Cách ghép với UI theo trạng thái

1. Trước khi chuyển vào menu, **unload remote scene và release các handles liên quan**. Đảm bảo không có operation tải khác đang thay catalog.
2. UI hiển thị “Kiểm tra nội dung”, chạy `StartCoroutine(RefreshCatalogAndMeasure())`.
3. Đợi `Busy=false` rồi kiểm **`CatalogChecked`** và **`LastError`**; chỉ khi thành công mới hiển thị `MissingBytes` như ước lượng theo cache hiện tại.
4. Nếu size lớn hơn 0, thông báo tải bao nhiêu MB, có thể nhắc mạng di động/dung lượng trống; người chơi chọn Download hoặc Back.
5. Nếu đã được xác nhận, chạy `DownloadAfterUserConsent()`; UI đọc `DownloadPercent` ở tần suất hợp lý, không tạo chuỗi mới mỗi frame khi không cần.
6. Chỉ khi `DependenciesReady=true` và việc kiểm lại key/cấu hình đạt yêu cầu mới load prefab/scene tương ứng.
7. Khi chuyển scene, hệ owner giữ các load/instance handles và release tại đúng lúc. Probe **không** trực tiếp instantiate nên không chịu trách nhiệm `ReleaseInstance` cho gameplay objects.

**Các giới hạn cần nói rõ:** code không làm offline fallback tự động, không triển khai pause/resume/cancel HTTP ở cấp byte, không xác minh entitlement, không chặn key bị đổi giữa check và download bởi một hệ khác, không xử lý vòng đời app khi bị kill. Nó **đo theo một key và một catalog hiện hành**, không đo tổng kích thước tất cả bundles trên CDN.

### 8.5. Mục tiêu đo hai chiều

Trên player đã chạy `GetDownloadSizeAsync`, ghi:

```text
App version: 1.4.0
Target: Android ARM64
Catalog before: release-v1.4-r1
Catalog after:  release-v1.4-r2
Key: event-stage
Cache profile: prior release (L1, S1 cached)
MissingBytes: 22000000 (giả định phương án B)
DownloadDependencies result: Succeeded
Elapsed: đo bằng realtime trên thiết bị
HTTP payload: kiểm bằng network/CDN diagnostics nếu có
Load stage: test prefab/scene & dependencies
```

**Ghi chính xác đơn vị:** 22 MB hệ thập phân là **22.000.000 byte**; Unity/UI có thể hiển thị MiB (`22.000.000/1.048.576≈20,98 MiB`). Không báo 22 MB rồi lấy một ảnh UI 20,98 MiB làm bằng chứng thiếu dữ liệu.

## 9. Vì sao kết quả đo trên device khác với Build Layout?

Build Layout là **tài liệu output**; còn runtime phụ thuộc key được chọn, catalog ở thời điểm đo, cache và mạng. So sánh:

| Tình trạng | Build Layout | Runtime có thể thấy |
| --- | --- | --- |
| Bundle đổi hash nhưng client chưa từng tải nó | Báo bundle mới. | Cần tải bundle mới nếu key đang chọn phụ thuộc nó. |
| Bundle đổi hash nhưng user không mở scene đó | Báo bundle mới. | `GetDownloadSizeAsync` cho key khác có thể 0. |
| Bundle shared S1 giữ hash, client đã cache | S1 unchanged. | 0 byte cho S1. |
| Bundle shared S1 giữ hash, client mới cài | S1 unchanged. | Phải tải S1 nếu key phụ thuộc nó. |
| Catalog chưa update | File output mới đã có trên CDN. | Client vẫn dùng catalog cũ; size có thể 0. |
| Bundle đã cache nhưng chưa instantiate | Catalog/bytes sẵn. | Size 0, nhưng RAM/VRAM mới tăng khi load. |
| CDN 404 hay 403 | Build output chứa file. | Download fail dù size estimator báo >0. |
| App dùng sai platform catalog | Output có files. | Có thể không load được hoặc texture/shader sai. |

### 9.1. Ba kịch bản thiết bị bắt buộc

**Test A — Cached old release:** cài app v1.4, mở content `r1` để tạo cache L1/S1, giữ nguyên app, publish `r2` lên staging, mở lại menu và đo download. Đây là trường hợp trực tiếp kiểm **“cập nhật tốn bao nhiêu cho người dùng cũ?”**

**Test B — Fresh clean install:** cài app v1.4 trên thiết bị hoặc môi trường cache sạch, trỏ tới catalog `r2` hợp lệ và đo. Kết quả này kiểm **“người dùng mới tải bao nhiêu để dùng content r2?”**

**Test C — Offline after download:** sau khi tải thành công nội dung cần thiết, ngắt mạng, khởi động lại, vào cùng scene. Kiểm catalog/metadata, authentication (nếu có) và mọi dependencies **thật sự sẵn**, không đơn thuần dựa vào cờ `Ready` được lưu trong PlayerPrefs.

### 9.2. Khi size bằng 0 nhưng level không mở được

Không kết luận “Addressables bug” ngay. Kiểm lần lượt:

1. Operation size có `Status == Succeeded`, key có đúng không?
2. Catalog đã update chưa, hay size=0 do catalog cũ?
3. Bundle cache có hợp lệ/đủ dependencies theo version hiện tại không?
4. Scene/prefab có C# component/shader/renderer feature phù hợp với app v1.4 không?
5. `LoadAssetAsync/LoadSceneAsync` có lỗi resource location/dependency hay deserialize không?
6. Có code gameplay khác đang giữ handle cũ hoặc gọi Release quá sớm không?
7. Có lỗi network/entitlement khi tải meta/config dù bundle đã cache không?

**Download size là một chỉ số, không phải bài kiểm thử chơi được.** Cần kiểm load/instantiate, test runtime scene, object references và memory sau cập nhật.

## 10. Phát hành, caching và rollback một content update

### 10.1. Build thành công chưa thể publish ngay

```text
           Full build baseline v1.4 stored
                        |
           Update a Previous Build r2
                        |
           Compare bundle output/layout
                        |
             Compatibility gate
                        |
              Upload NEW bundles
                        |
          Verify all URLs/sizes/hashes
                        |
        Publish catalog/hash on staging
                        |
        Player v1.4 cached + fresh tests
                        |
        Canary rollout / production gate
                        |
             Monitor errors and bytes
                        |
                Rollback if needed
```

**Không publish catalog trước khi bundle URLs tồn tại.** Nếu catalog r2 đã trỏ tới `P1.bundle` nhưng CDN còn trả HTTP 404, client cập nhật metadata rồi không thể lấy asset. Đặc biệt nguy hiểm khi catalog mới cũng khiến client không dùng được content r1 trong trạng thái hiện tại.

### 10.2. Quy tắc CDN và hash

- **Bundles bất biến:** đặt tên hoặc đường dẫn có version/hash, đừng sửa bytes dưới cùng URL đã được cache lâu dài.
- **Catalog/hash có chính sách cache khác:** cần cách client phát hiện metadata mới; cấu hình TTL/CDN cache theo quy trình và package.
- **Không xóa baseline bundles cũ ngay:** player cũ chưa update và rollback có thể vẫn cần chúng.
- **Phân nhánh platform:** bundle Android không được tự coi tương thích với Windows chỉ vì address giống.
- **Phân nhánh app compatibility:** app v1.4 và v1.5 có thể có class/serialization/shader khác.
- **Có manifest deploy:** ghi bundle URI/hash/bytes, catalog version, target, build ID và thời điểm publish.
- **Giữ quyền upload/CDN riêng:** không cho mọi PR trên CI có quyền ghi production bundles/catalogs.

**Hash bundle là nhận diện nội dung/cache**, không đồng nghĩa chữ ký nguồn gốc đáng tin nếu một kẻ tấn công kiểm soát được cả metadata. Dùng HTTPS, kiểm soát quyền publish và, khi yêu cầu cao hơn, cơ chế ký manifest/attestation phù hợp.

### 10.3. Chính sách cập nhật khi player đang dùng scene

Một client đang chơi level r1 có thể vẫn giữ `AsyncOperationHandle` của prefab/scene/bundle cũ. Update catalog ngay lập tức trong khi game vẫn dùng các handles này có thể khiến phiên chạy trộn tài nguyên hoặc không giải phóng được bộ nhớ đúng lúc.

**Điểm an toàn để cập nhật:**

1. Hoàn tất gameplay/transaction đang chạy.
2. Trở về local menu, unload scene remote và release instance/load handles không còn dùng.
3. Kiểm các services không còn download/instantiate song song.
4. Check/Update catalog.
5. Tính lại size và hỏi user nếu phải tải thêm.
6. Download dependencies, load content mới, xác minh rồi cho vào scene.

Nếu cần cập nhật **ngay giữa trận multiplayer**, phải có một giao thức content version đồng bộ server/clients và safe transition riêng; không để mỗi client tự áp catalog r2 vào những thời điểm khác nhau rồi giả định NetworkObject/prefab vẫn tương thích.

### 10.4. Rollback không phải chỉ xóa một file trên CDN

Giả sử nội dung r2 có prefab sai collider, người chơi đã tải patch P1. Quy trình xử lý:

1. Dừng rollout/promotion r2; ghi catalog/hash, bundle set và các app versions bị ảnh hưởng.
2. Xác minh bản r1 vẫn được giữ đầy đủ và tương thích với player v1.4.
3. Đưa **catalog rollback/corrected catalog** qua kênh phân phối có version/cache policy rõ; không ghi đè bytes của P1 hay L1 đã publish.
4. Đảm bảo client nhận biết thay đổi metadata theo quy tắc `CheckForCatalogUpdates`/remote hash; nếu CDN còn cache catalog r2, phải kiểm TTL/propagation.
5. Với scene/prefab đã **load trong RAM**, yêu cầu chuyển đến safe menu/reload scene (hoặc restart nếu product policy), không hứa thay ngay object đang sống.
6. Test **client chưa tải r2**, **đã tải r2**, **offline**, **client đang ở scene r2** và **app cũ**.
7. Nếu lỗi đòi thay mã C#/native plugin, rollback content không đủ; cần player release theo quy trình store.

Một bundle P1 vẫn nằm trong cache sau rollback **không tự chứng minh game đang dùng nó**: catalog/locators quyết định dependencies được resolve. Cleanup disk cache có thể là bước housekeeping sau khi đảm bảo không còn version cần dùng; **không xóa cache trong lúc asset đang active** chỉ để ép rollback.

## 11. Ma trận kiểm thử cập nhật và đo bundle

Để thử thực chất, cần ít nhất **bản player v1.4 gốc** (đã release/test tương đương), baseline content r1 và staging content r2. Không thay bằng một player mới build từ source hiện tại vì nó có thể mang code/shader/config khác, che mất lỗi compatibility của người dùng thật.

| Mã | Trạng thái | Hành động | Bằng chứng/tiêu chí đạt |
| --- | --- | --- | --- |
| **U01** | Baseline v1.4/Android và content state hợp lệ. | Update a Previous Build r2. | Build thành công; state đúng app/platform; catalog và bundle report có mặt. |
| **U02** | Content state sai v1.5 hoặc sai Windows. | Cố dùng làm baseline Android v1.4 trong môi trường thử cô lập. | Pipeline chặn/review sai baseline; không publish nhầm. |
| **U03** | `Can Change Post Release`, asset 6 MB sửa. | Build update rồi diff. | Xác nhận bundle logical L2/hash mới và 90 MB theo dữ liệu bài; không suy tải 6 MB. |
| **U04** | `Cannot Change Post Release`, asset 6 MB sửa. | Check restrictions rồi update. | L1 giữ nguyên; update group P1 và dependencies đúng theo build report. |
| **U05** | C1 cache L1/S1 từ r1. | Update catalog, đo key `event-stage`. | Theo dữ kiện A: 102 MB; B: 22 MB, không cộng VoiceVi. |
| **U06** | C2 cache rỗng. | Dùng cùng player/catalog của từng phương án. | Theo dữ kiện A: 142 MB; B: 152 MB; đủ dependencies khi load. |
| **U07** | Catalog vẫn r1. | Đo trước và sau `UpdateCatalogs`. | Ghi hai số khác nhau khi resolver thay đổi; không dùng size cũ làm quyết định tải r2. |
| **U08** | Bundle shared S1 chưa cache. | Tải hai labels cùng dùng S1. | S1 chỉ cần tải một lần theo hash khi thực sự dùng chung; kiểm network log. |
| **U09** | CDN bundle P1 trả 404. | Publish catalog trước bundle trong staging. | Download fail có báo lỗi/Retry; release gate chặn production. |
| **U10** | CDN bundle trả 403. | Kiểm quyền/entitlement. | Không retry vô hạn lỗi permission. |
| **U11** | Mạng mất giữa download. | Tắt mạng hoặc mô phỏng packet loss. | Không vào level chưa sẵn, không làm hỏng dữ liệu core; Retry có giới hạn. |
| **U12** | Client đã cache đầy đủ. | Mở lại offline sau tải. | Level load nếu catalog/metadata/dependencies và policy offline cho phép. |
| **U13** | Client Android dùng sai Windows bundles. | Test routing lỗi trên staging. | Phát hiện sai platform, không publish. |
| **U14** | Prefab r2 có class v1.5-only. | Load bằng app v1.4. | Compatibility gate fail, không có Missing Script trong release. |
| **U15** | Shared shader/material đổi. | So build layout/dependencies. | Xác định mọi bundle/hash bị churn, kiểm shader trên GPU thiết bị thật. |
| **U16** | Group packing mode thay đổi. | Rebuild update trên staging. | Đo bundle churn, so size; không nhầm source diff nhỏ với output diff lớn. |
| **U17** | Thiết bị thiếu disk space. | Tải pack lớn khi storage thấp. | Lỗi có xử lý, save game/local UI vẫn hoạt động. |
| **U18** | Runtime scene đang giữ remote handles. | Cố update catalog. | Content owner hoãn đến safe menu; không hot-swap bừa. |
| **U19** | Client đã dùng r2. | Publish rollback/corrected catalog. | Quay lại level ổn định sau reload theo policy, không reuse prefab r2 đang sống. |
| **U20** | Repeat load/instantiate/unload. | Lặp 10–20 lần. | Không leak references/GC/VRAM do thiếu `Release`. |

### 11.1. Tập bằng chứng tối thiểu

Mỗi test bundle/download nên ghi:

- **Application:** `app version`, build/commit ID, target, Unity/Addressables version.
- **Content:** baseline content state identity, old/new catalog versions/hash, group policy, bundle layout IDs.
- **Client:** cache profile (fresh/cached old/cached new), key/label, device/storage state và network conditions.
- **Kết quả build:** tên bundle cũ/mới, SHA-256 file, compressed size, dependencies, changed/unchanged status.
- **Kết quả runtime:** `GetDownloadSizeAsync` status/bytes **sau catalog update**, download operation result, bytes thực nếu mạng/CDN cho phép đo, load/play outcome.
- **Chẩn đoán:** logs/stack traces (không chứa tokens), HTTP status, memory/frame spike và rollback test.

Không lấy **download size của C1 trên Android** rồi kết luận C2 Windows hoặc người chưa có cache cũng tải giống vậy. Tập dependencies và artifact platform có thể khác.

### 11.2. Hiệu năng và storage

Một bundle tải 22 MB nhưng giải nén ra texture/mesh/audio có thể chiếm **hàng trăm MB RAM/VRAM**. Khi kiểm cập nhật, đo đồng thời:

1. **Disk payload/cache** tăng bao nhiêu khi tải, có headroom đủ cho write/temp files không?
2. **Runtime memory** khi load content mới, có giữ đồng thời asset cũ và mới gây peak RAM/VRAM?
3. **Frame hitches** khi instantiate shader/material/scene mới, có ảnh hưởng gameplay không?
4. **Cache cleanup** có bảo toàn offline support và các app versions còn được hỗ trợ không?

Một cập nhật “tiết kiệm 80 MB tải” không tự tốt hơn nếu nó tạo 300 MB duplicated shared assets trong runtime hoặc làm người dùng mới tải thêm nhiều file nhỏ qua mạng độ trễ cao. Chọn chiến lược theo **mức dùng thực + budget download/memory/latency**.

## 12. Bài thực hành: đo cập nhật cho game Sandport v1.4

**Bối cảnh giả định:** game Unity `Sandport` đã phát hành v1.4 Android với remote catalog r1. Đội giữ đúng `addressables_content_state.bin` của full build gốc; player v1.4 có code/shader đủ đọc các asset sửa trong bài. Đang chuẩn bị content r2 bằng **Update a Previous Build** cho cùng target Android.

### 12.1. Dữ liệu đề bài

| Bundle r1 | Hash | Kích thước nén | Tình trạng |
| --- | --- | ---: | --- |
| `LevelMain` | L1 | **90 MB** | Dùng bởi `event-stage`. |
| `SharedMaterials` | S1 | **40 MB** | Dùng chung bởi level và sự kiện. |
| `VoiceVi` | V1 | **60 MB** | Label riêng, không phải dependency của `event-stage`. |

Source r2 chỉ đổi texture **6 MB** bên trong `LevelMain` và thêm `Event E1 = 12 MB`. Hai phương án dùng **cùng baseline**:

| | **A — Can Change** | **B — Cannot Change** |
| --- | --- | --- |
| Bundle level sau update | `L2` **90 MB** mới; không cần L1 khi resolve r2. | Giữ `L1` **90 MB**, thêm `Patch P1` **10 MB**. |
| Shared | Giữ `S1` **40 MB**. | Giữ `S1` **40 MB**. |
| Event | Thêm `E1` **12 MB**. | Thêm `E1` **12 MB**. |
| Dependency set của `event-stage` | L2 + S1 + E1. | L1 + S1 + P1 + E1. |

Hồ sơ người dùng:

- **C1 — đã chơi v1.4:** cache chứa L1 và S1; không có E1/L2/P1.
- **C2 — cài mới:** cache hoàn toàn rỗng.
- **C3 — chỉ từng tải gói voice:** cache chứa V1, không có L1/S1/E1/L2/P1.

Các kích thước tính **MB hệ thập phân**, bỏ qua HTTP headers/retry/temporary files, không có trùng lặp dependencies ngoài những bundle ghi trong bảng. Mỗi phương án là **một release r2 thử nghiệm riêng**; **không cộng bundle của phương án A với B**.

### 12.2. Câu hỏi

1. Trong công đoạn build, **file nào** cần lưu từ full build v1.4 để chạy `Update a Previous Build`? Vì sao không chọn file tạo bởi một full build v1.5 mới nhất?
2. Phân biệt tác dụng của `Check for Content Update Restrictions` và `Update a Previous Build`. Bước nào review changed assets và bước nào tạo catalog/bundle update?
3. Với **C1**, tính `GetDownloadSizeAsync("event-stage")` theo mô hình cho **A** và **B**. Phương án nào tiết kiệm hơn bao nhiêu MB và bao nhiêu phần trăm so với A?
4. Với **C2**, tính số MB cần tải của từng phương án và so sánh; tại sao patch nhỏ hơn không luôn giúp cài mới tải ít hơn?
5. Với **C3**, tính size cho `event-stage` theo A/B; có được trừ gói VoiceVi đã cache 60 MB khỏi số phải tải không?
6. Nếu thay source 6 MB nhưng phương án A làm tải 90 MB bundle L2, tỷ số `bytes bundle mới / bytes asset đã sửa` là bao nhiêu lần? Điều này có nghĩa Addressables tải thêm 84 MB “lỗi” không?
7. Sau khi client C1 mở r1 offline, `GetDownloadSizeAsync` báo 0; rồi player nhận catalog r2. Vì sao cần **đo lại** size thay vì vào scene ngay?
8. Một shared material trong S1 bị đổi ở r2, khiến S2 có hash khác và size 40 MB. Nếu phương án A cũng cần L2/E1, client C1 (chỉ có S1 và L1) phải tải thêm bao nhiêu MB theo **kịch bản thay đổi mới này**? Không trộn với câu 3.
9. Viết thứ tự deploy staging để tránh **catalog trỏ bundle trả 404**. Nếu cần rollback, vì sao không xóa P1/L2 khỏi CDN ngay?
10. Đề xuất ma trận test gồm **cached-old, fresh, offline, Android wrong-platform, shared dependency update, CDN 404, memory peak và rollback**. Với mỗi ca, nêu nguồn bằng chứng.

### 12.3. Gợi ý tự đối chiếu

- **Câu 1–2:** dùng **`addressables_content_state.bin` đúng full build v1.4/Android**, không tự lấy file v1.5. Chức năng kiểm restrictions nhận diện/review changed assets và xử lý nhóm theo policy; **Update a Previous Build** tạo content output/catalog mới từ baseline tương ứng.
- **C1:** A = `90+12=102 MB`. B = `10+12=22 MB`. Chênh lệch `102−22=80 MB`, tiết kiệm `80/102×100≈78,4%` so với A.
- **C2:** A = `90+40+12=142 MB`. B = `90+40+10+12=152 MB`; B nhiều hơn **10 MB** vì người dùng mới phải tải cả L1 và P1.
- **C3:** cùng kết quả như C2, vì cache V1 **không thuộc dependencies** của `event-stage`; không được trừ 60 MB vô cớ.
- **Câu 6:** `90/6=15 lần` bundle output so với lượng source asset sửa. Đây là hệ quả **đóng gói lại toàn bundle**, không nhất thiết là “download bug”; cần xem group packing và update restrictions.
- **Câu 7:** số 0 thuộc **catalog r1/cache L1/S1**. Khi catalog r2 đổi dependency set, phải đo lại sau `UpdateCatalogs`; C1 có thể cần 102 MB (A) hoặc 22 MB (B).
- **Câu 8:** đây là **thí nghiệm độc lập**: C1 không có S2, cần **90 MB L2 + 40 MB S2 + 12 MB E1 = 142 MB** theo A. Không cộng 142 MB này vào 102 MB của Câu 3.
- **Câu 9:** upload bundles mới → verify URLs/hash/size → publish catalog/hash → test trên app gốc → rollout. Giữ old bundles để phục vụ clients cũ/rollback; CDN propagation và in-memory assets cần policy reload.

## 13. Lỗi phổ biến khi dùng Update a Previous Build

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy content-state file | Chưa lưu artifact của full build hoặc Library bị dọn. | Lưu baseline bền vững **trước release**; xác minh đúng target/app. |
| Chọn state file mới nhất nhưng update lỗi | File của full build v1.5, không phải baseline player v1.4. | Gắn artifact identity theo release/target, dùng đúng file gốc. |
| Sửa 6 MB nhưng tải 90 MB | `Can Change` group rebuild bundle lớn. | Xem build layout/packing, cân nhắc update restriction và group boundaries. |
| `Cannot Change` vẫn tạo gói lớn | Dependencies/shader/material hoặc group layout kéo theo bytes khác. | Kiểm asset relocation, duplicated dependencies và bundle sizes. |
| Bundle không đổi nhưng người dùng tải lại | Cache bị xóa, URL/hash/catalog routing khác, key khác. | So cache profile và actual dependency set trên player. |
| Diff tool báo nhiều NEW/MISSING | Bundle naming chứa hash, file đổi tên. | Map logical bundle qua Build Layout/catalog; không dựa tên vật lý đơn lẻ. |
| Tổng sizes trong output nhỏ mà client tải lớn | Shared dependencies thiếu cache hoặc metadata mới yêu cầu bundle khác. | Đo `GetDownloadSizeAsync(key)` với đúng cache, kiểm graph. |
| Size=0 rồi load fail | Đo catalog cũ, key sai, cache hỏng hoặc type/shader incompatibility. | Kiểm status, UpdateCatalogs, runtime load logs. |
| Windows content dùng trên Android | Sai Build Target/profile/CDN route. | Build riêng platform, kiểm compression và player build. |
| Remote prefab Missing Script | Đòi class chưa có trong player cũ. | App compatibility gate/player update, không chỉ patch content. |
| CDN 404 sau khi catalog mới publish | Upload catalog trước bundle hoặc path/hash sai. | Bundle-first, verify, catalog-last và rollback. |
| Client luôn nhận catalog cũ | CDN hash/TTL/cache-control chưa cập nhật. | Xem request/response headers, remote hash, URL routing. |
| Offline sau update thất bại | Catalog mới trỏ bundle chưa cache, phụ thuộc xác thực mạng. | Kiểm cache/deps và offline policy trước khi cho vào scene. |
| Tải được nhưng RAM tăng nhanh | Old/new handles cùng sống, quên Release/UnloadScene. | Update tại menu, theo dõi ownership và memory snapshots. |
| Delete cache làm game phải tải lại hàng GB | Cleanup quá sớm hoặc xóa shared bundles đang cần. | Cache retention/cleanup sau khi không còn handles; thử offline. |
| Rollback được catalog nhưng scene vẫn sai | Prefab/scene r2 đang sống trong RAM hoặc CDN edge còn metadata cũ. | Safe reload/restart policy và kiểm catalog hash thật. |
| So 2 labels rồi cộng sizes thành gấp đôi | Shared bundle xuất hiện trong cả hai dependency graphs. | Tính union, thực hiện sequential download và đo lại. |
| Test chỉ bằng fresh install | Bỏ sót vấn đề với cache cũ/rollback hoặc app version cũ. | Bắt buộc cached-old và player released artifact. |

## 14. Checklist nghiệm thu một Content Update

- [ ] Đã cố định **app version, platform, Unity Editor, Addressables package, profile và remote paths**.
- [ ] Có `addressables_content_state.bin` từ **full content build thực sự dùng cho player đã phát hành**.
- [ ] Player gốc đã có khả năng remote catalog/content updates theo thiết kế; không tự bịa cơ chế cho app cũ.
- [ ] Các group được chọn `Can Change Post Release`/`Cannot Change Post Release` theo mức biến động và dependency ownership.
- [ ] Đã chạy **Check for Content Update Restrictions** khi cần, review asset relocation và duplicated dependencies.
- [ ] Đã chạy **Update a Previous Build** với baseline chính xác, lưu logs/layout/catalog/bundle output.
- [ ] Đã so **bundle physical files**, hash, sizes và Build Layout/logical dependency changes.
- [ ] Không dùng riêng source diff hoặc folder size để khẳng định runtime download bytes.
- [ ] Đã đo `GetDownloadSizeAsync` **sau khi client cập nhật catalog**, kiểm status và key hợp lệ.
- [ ] Đã kiểm download size theo ít nhất **cached-old** và **fresh empty cache**.
- [ ] Đã xác nhận load prefab/scene tương thích với **mã C#/shader có trong app gốc**.
- [ ] Không update catalog tùy tiện khi gameplay đang giữ remote asset handles.
- [ ] Có release policy cho Addressables handles, scene unload, runtime memory/VRAM và disk cache.
- [ ] CDN deploy **immutable bundles trước**, verify hash/size/HTTP, rồi promote catalog/hash.
- [ ] Vẫn giữ old bundle URLs/catalog baseline cho app versions/rollback được hỗ trợ.
- [ ] Đã thử Android và Windows bằng **bundles đúng target**, không so/copy artifacts lẫn nhau.
- [ ] Có test offline với cache hợp lệ, missing bundle, packet loss, HTTP 403/404 và thiếu storage.
- [ ] Có rollback plan và kiểm client đã cache nội dung lỗi hoặc vẫn đang giữ scene trong RAM.
- [ ] Có bằng chứng build ID/catalog hash, bundle set, cache profile, bytes cần tải/bytes thực và play outcome.
- [ ] Nếu hiệu năng download cải thiện nhưng **RAM/UX/latency** xấu hơn, đã ghi tradeoff và quyết định dựa đo thực.

**Ghi nhớ:** `Update a Previous Build` không biến AssetBundles thành binary patches nhỏ tùy ý. Nó giúp **phát hành nội dung tương thích với full build gốc** theo policy của nhóm, nhưng muốn biết một cập nhật thực sự nhẹ đến đâu phải **đối chiếu bundle output cùng dependency graph**, rồi đo **`GetDownloadSizeAsync` trên player với cache thật**. “Sửa 6 MB”, “sinh bundle mới 90 MB” và “client cần tải 22 MB” là ba phép đo khác nhau; chỉ kết hợp cả ba mới tối ưu đúng.

## Tài liệu tham khảo chính thức

- [Unity Addressables — Content Update Workflow](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/ContentUpdateWorkflow.html): tạo content update trên previous build, content state và group restrictions.
- [Unity Addressables — Remote Content Distribution](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/RemoteContentDistribution.html): remote groups, catalog và đường phân phối.
- [Unity Addressables — Build Layout Report](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/BuildLayoutReport.html): bundle size, asset packing và dependency reporting.
- [Unity Addressables — Asset Group Schema](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/GroupSchemas.html): group settings, packing/bundling và content update restrictions.
- [Unity Addressables — Downloading Dependencies](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/DownloadDependencies.html): `GetDownloadSizeAsync`, `DownloadDependenciesAsync` và caching.
- [Unity Addressables — Memory Management](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/MemoryManagement.html): lifetime và ref counting của handles.
- [Unity Addressables — Updating Catalogs](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/LoadContentCatalogAsync.html): catalog loading/update theo package.
- [Unity Manual — AssetBundles](https://docs.unity3d.com/Manual/AssetBundlesIntro.html): nguyên lý bundle, target platform và dependency.
- [Unity Manual — Caching](https://docs.unity3d.com/Manual/AssetBundles-Cache.html): bundle cache và các vấn đề theo bản Unity.
- [Unity Scripting API — UnityWebRequest](https://docs.unity3d.com/ScriptReference/Networking.UnityWebRequest.html): request/network diagnostics khi cần.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GC và bộ nhớ khi load content trên thiết bị.

> **Lưu ý phiên bản:** đường dẫn chứa `addressables_content_state.bin`, menu `Update a Previous Build`/`Check for Content Update Restrictions`, `Content Update Restriction`, Build Layout, bundle naming, các overload `UpdateCatalogs` và cách cache được quản lý có thể khác theo **Unity Editor, Addressables package và build target**. Các số trong bảng và code là **dữ kiện workshop**, chưa được chạy trên dự án Unity thật. Trước khi dùng production, xác minh bằng **đúng player đã phát hành**, content state gốc và cache trên thiết bị đích; sau đó mới quyết định publish.
