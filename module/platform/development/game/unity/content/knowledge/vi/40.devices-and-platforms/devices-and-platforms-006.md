# Phân tích giới hạn bộ nhớ, tải tài nguyên và mạng của bản dựng web trong Unity

## 1. Vì sao cùng một game Unity chạy được trên PC nhưng lỗi trong trình duyệt?

Giả sử **MiniRunner Web Arena** là game hành động 3D triển khai bằng **Unity 6**, có menu, nhân vật điều khiển bằng C#, prefab Enemy, hiệu ứng URP và ba đấu trường. Bản desktop chạy bình thường. Khi đưa bản **Web** lên website, QA nhận phản hồi:

- Mở lần đầu mất nhiều thời gian ở màn Loading; trên đường truyền chậm có lúc đứng ở 90%.
- Trên laptop 16 GB RAM, đấu trường thứ ba tải được; trong trình duyệt của điện thoại, tab có thể bị đóng hoặc game báo hết bộ nhớ.
- Icon Inventory xuất hiện ở Editor nhưng mất trên website; browser console có thông báo **CORS**.
- Sau cập nhật game, một số người chơi nhận **catalog mới nhưng AssetBundle cũ** hoặc tải lại toàn bộ nội dung.
- Đóng scene rồi quay lại, bộ nhớ vẫn cao; nhóm chưa biết đó là cache hợp lệ, Unity heap đã mở rộng hay handle tải động bị giữ.

Các hiện tượng này không nhất thiết có cùng nguyên nhân. Trên Web, **bản build chạy trong sandbox của trình duyệt**; CPU/GPU, bộ nhớ, file, mạng, cache và vòng đời tab đều chịu ràng buộc riêng. Một bản chạy thành công trong Unity Editor không chứng minh được nó chạy ổn trong Chrome/Safari/Firefox trên thiết bị mục tiêu.

Bài thuộc chương **Thiết bị và nền tảng** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức scene/GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, đồ họa, âm thanh, quản lý tài nguyên và đo trên thiết bị đích. Chủ đề tập trung vào **giới hạn bộ nhớ, tải nội dung và mạng của bản dựng Web**; không tìm cách tối ưu mọi hệ gameplay cùng lúc.

Sau bài, bạn có thể:

1. Phân biệt **WebAssembly (Wasm) heap**, dữ liệu `.data`, JavaScript/browser memory, GPU resources và disk cache.
2. Lập ngân sách **tải lần đầu / tải trong gameplay / bộ nhớ đỉnh** và tránh đánh đồng file nén với dữ liệu đã giải nén.
3. Phân chia **nội dung thiết yếu lúc khởi động** và **asset tùy scene** bằng AssetBundles/Addressables.
4. Chẩn đoán lỗi HTTP, gzip/Brotli, MIME, HTTPS, CORS, cache IndexedDB và catalog không tương thích.
5. Thiết kế thao tác tải bất đồng bộ có **timeout, giới hạn payload, trạng thái lỗi, quyền sở hữu handle** và khả năng thử lại có giới hạn.
6. Thu bằng chứng từ **Browser DevTools + Unity Profiler/Memory Profiler**, so **cold/warm load** và kiểm tra browser/thiết bị thật.

**Phiên bản và giới hạn:** Những đường dẫn menu minh họa theo **Unity 6, Web Build Profile**. Một số tính năng (ví dụ giới hạn heap tối đa, multithreading Burst hoặc Progressive Asset Loading) thay đổi giữa các bản **6000.x**; phải kiểm tra chính xác Unity version/package đang dùng. Tên gọi lịch sử “WebGL” vẫn còn trong API `PlayerSettings.WebGL`, dù trong giao diện Unity mới nền tảng được gọi là **Web**.

## 2. Đường đi của dữ liệu từ CDN đến màn hình game

Một bản Unity Web không chỉ là một file `.html`. Thông thường kết quả build có HTML/loader, mã JavaScript, **Wasm** của player và phần dữ liệu `.data` chứa scene/asset cần khởi động.

```text
Browser mở https://game.example.com/
     |
     +-- index.html + loader/framework JavaScript
     |                  |
     |                  +--> Wasm module (.wasm[.br|.gz])
     |                  |
     |                  +--> boot data (.data[.br|.gz])
     |                          |
     |                          +--> virtual file system / asset data
     |                                         |
     |                                         v
     |                             Unity runtime, scenes, shaders
     |                                         |
     |                     vào Arena             v
     +-- HTTPS + CDN ----------------> Remote catalog / AssetBundle
                                               |
                                               +--> Unity-loaded assets
                                               +--> browser HTTP/IndexedDB cache
                                               |
                                         Render on GPU
```

Đây là **sơ đồ khái niệm**. Các bước download, giải nén, cache, WebAssembly compilation và asset loading có thể chồng lấp; thời gian thực phụ thuộc Unity version, server, browser và thiết bị.

### 2.1. Phân biệt bốn kích thước

| Kích thước | Nghĩa | Công cụ kiểm tra |
| --- | --- | --- |
| **Build artifact trên đĩa** | Tổng dung lượng file build trước upload | Xem file trong thư mục Build sau xuất bản |
| **Transfer size** | Byte thực truyền qua mạng, sau gzip/Brotli và cache | DevTools → Network, cột Transferred |
| **Decoded/uncompressed size** | Kích thước dữ liệu cần xử lý sau giải nén | Network resource size, build report, package/asset report |
| **Memory footprint/peak** | Wasm heap, data đã giải nén, JS runtime, native/graphics resources và overhead | Unity Profiler/Memory Profiler + DevTools/OS |

**Không được kết luận** “file `.data.br` chỉ 25 MiB nên game chỉ tốn 25 MiB RAM”. File nén có thể giải thành dữ liệu lớn hơn, rồi thành Texture/Mesh/AudioClip và GPU resources. Những khoản bộ nhớ có thể tồn tại đồng thời ở thời điểm tải, không nhất thiết cộng theo một công thức cố định.

### 2.2. Bootstrap data và asset từ xa là hai lớp tải khác nhau

- **Bootstrap data:** nội dung cần để player khởi tạo và vào menu. Với nhiều Web builds, phần dữ liệu này được đưa vào `.data`, có thể tạo virtual file system trong browser memory.
- **Remote content:** asset được tải khi cần bằng **Addressables/AssetBundles** qua URL, có lifecycle và cache riêng.
- **StreamingAssets:** dữ liệu nguyên bản được đóng vào output; trên Web `Application.streamingAssetsPath` hoạt động như URL, **không phải đường dẫn file có thể đọc bằng `File.ReadAllBytes`**.
- **Saved data:** `Application.persistentDataPath` trên Web gắn với hệ thống file dựa trên **IndexedDB** của trình duyệt; đây không phải ổ đĩa hệ điều hành cho phép truy cập tùy ý.

Đặt quá nhiều AssetBundle “local” dưới `StreamingAssets` có thể **làm startup data phình to**, không đạt mục tiêu chỉ tải đấu trường khi cần. Ngược lại, chuyển **mọi** asset lên CDN khiến menu không tải được khi mất mạng. Cần phân loại tài nguyên theo thời điểm sử dụng.

## 3. Ngân sách bộ nhớ: Wasm heap không phải toàn bộ RAM tab

### 3.1. Unity WebAssembly heap

Unity Web dùng **Wasm linear memory/heap** để chứa nhiều cấu trúc runtime, managed/native objects và asset đã tải. Có các Player Settings như **Initial Memory Size**, **Memory Growth Mode** và **Maximum Memory Size**. Heap có thể mở rộng tùy cấu hình và khả năng browser cấp phát bộ nhớ; **không nên tăng Maximum Memory Size đến mức rất cao chỉ để che leak**.

- **Initial Memory Size:** kích thước bộ nhớ Wasm ban đầu; đặt quá thấp có thể phải grow nhiều lần, quá cao có thể gây khó trên thiết bị yếu.
- **Growth Mode:** None/Linear/Geometric theo phiên bản; có đánh đổi cấp phát, độ trễ và bộ nhớ.
- **Maximum Memory Size:** giới hạn cấu hình cho Wasm heap; **không phải bảo đảm trình duyệt có thể cấp phát tới mức đó**. Ví dụ Unity 6.0 có tài liệu API nêu mặc định 2.048 MB, trong khi các nhánh Unity 6 mới có khả năng/khuyến nghị khác. Luôn đối chiếu phiên bản project.
- **Reserved ≠ used:** heap hoặc allocator đã tăng có thể không co ngay sau `Release`; browser process vẫn chiếm bộ nhớ dù số Unity objects đã giảm.

Trình duyệt còn phải chứa **JavaScript engine, dữ liệu file hệ thống ảo, DOM, canvas, GPU/driver allocations và tab khác**. Trên mobile, OS có thể **thu hồi tab không báo trước** khi bộ nhớ hoặc nhiệt độ vượt khả năng thiết bị.

### 3.2. Ví dụ lập ngân sách thay vì đoán RAM

Một bản build giả định có:

| Khoản mục | Ước lượng minh họa | Cần kiểm chứng |
| --- | ---: | --- |
| Wasm memory/Unity heap được reserve ở thời điểm gameplay | 384 MiB | Unity Memory Profiler + DevTools |
| Dữ liệu bootstrap đã giải nén trong browser virtual FS | 72 MiB | Build `.data` và công cụ browser |
| JavaScript/browser-side data, renderer/caches | 80 MiB | Browser memory tools |
| GPU texture/render target | 110 MiB | GPU/platform profiler nếu có |
| Tải một Arena mới, memory peak tăng thêm | 160 MiB | Snapshot/timeline khi load |

Nếu **cộng số mẫu một cách cơ học** sẽ ra `384+72+80+110+160 = 806 MiB`. **Đây chỉ là phép ước lượng kiểm tra ngân sách, không phải RAM thực của tab**: các vùng có thể overlap, một số số liệu “reserved” đã bao gồm object trong khoản khác, và GPU memory có cơ chế ghi nhận riêng. Không dùng tổng này làm kết quả đo. Hãy đo **peak thật tại cùng mốc thời gian** trên Chrome/Firefox/Safari và thiết bị mục tiêu.

**Nguyên tắc hữu ích:** thay vì đặt một ngưỡng “mọi browser có thể dùng 1 GB”, hãy đo **low-end browser/device**, xác định peak của startup, mở Inventory, chuyển Arena và lần quay về. Cần có **headroom** để heap grow, GPU upload, shader compilation và tab/OS hoạt động.

### 3.3. Texture có thể là đỉnh bộ nhớ

Một texture **2048×2048 RGBA32** chưa nén, chưa tính mipmap:

\[
2048 \times 2048 \times 4
=16\,777\,216\ \text{byte}
=16\ \text{MiB}.
\]

Với mip chain đầy đủ, dữ liệu texel lý thuyết tăng khoảng **1/3** (xấp xỉ **21,33 MiB**). Một sprite sheet **truyền qua mạng 3 MiB** không có nghĩa nó chiếm 3 MiB trên GPU. Texture compression trên Web phải phù hợp **GPU/browser/device**; không giả định ASTC/ETC2/BCn luôn có cùng support và memory cost.

Với Web, cần xét riêng **kích thước tải xuống, kích thước giải mã, mipmaps, Read/Write Enabled, render textures, material instances và lifetime asset**.

### 3.4. GC của Web và dữ liệu tạm

Theo tài liệu Unity Web, garbage collector **không thu hồi managed allocations giữa một đoạn mã C# đang chạy**, mà có thể chạy ở cuối frame. Vì vậy, một vòng lặp tạo rất nhiều chuỗi tạm có thể làm memory peak tăng dù kết quả cuối rất nhỏ.

```csharp
using System.Text;

// Không nên: nối chuỗi lặp lại trong cùng một frame.
// string text = "";
// for (int i = 0; i < 100000; i++) text += "x";

// Hướng tốt hơn: cấp phát có kiểm soát.
var builder = new StringBuilder(100000);
for (int i = 0; i < 100000; i++)
    builder.Append('x');
string text = builder.ToString();
```

Đoạn trên minh họa vấn đề phân bổ bộ nhớ, **không** nên xây chuỗi 100.000 ký tự mỗi frame của game thật. Với JSON/buffer lớn, ưu tiên phân chia công việc, reuse collections, giới hạn payload và dọn tài nguyên sau khi dùng. `GC.Collect()` không thay thế việc release Addressables handle/AssetBundle/Texture.

## 4. Giảm tải đầu vào: chỉ đưa tài nguyên cần thiết vào bootstrap

**Đặt câu hỏi cho từng asset:** Người chơi có cần asset này **trước khi nhìn thấy menu đầu tiên** không?

| Nội dung | Tải khi nào? | Cách đóng gói gợi ý |
| --- | --- | --- |
| Font/UI tối thiểu, menu, Loading screen | Startup | Bootstrap `.data` hoặc local content nhỏ |
| Player prefab cần ngay ở level mở đầu | Startup hoặc lúc chọn Start | Scene reference/local bundle theo workflow |
| Mesh/texture/Audio của Arena 2/3 | Sau khi chọn đấu trường | Remote Addressables bundles |
| Cosmetic/skin ít người chọn | Khi mở Shop/chọn skin | Remote bundle có cache/lifetime rõ |
| Video trailer, âm nhạc trang trí | Khi người chơi chủ động mở/xem | Web-hosted video/audio hoặc tải động theo khả năng platform |
| Save slot/cài đặt người chơi | Khi vào game và khi lưu | `persistentDataPath`/backend theo policy |

Không làm hai việc trái nhau: tải toàn bộ Arena 3 trong bootstrap rồi **lại** tải remote qua Addressables. Khi build nội dung, kiểm tra **duplicate dependencies** giữa các bundles/scene. Asset lớn đặt ở local Addressables có thể vẫn bị đóng vào phần dữ liệu cần tải ban đầu tùy group/settings; phải kiểm tra Build Report và Network thực tế.

### 4.1. Phân đoạn theo scene và thời điểm

Một lộ trình phù hợp MiniRunner:

```text
Web boot
  └─ Menu + HUD tối thiểu
       ├─ Player chọn Arena 1 → preload Arena1 bundle
       │      └─ load scene → chơi → unload + release đúng handle
       ├─ Player chọn Arena 2 → preload Arena2 bundle
       └─ Player mở Shop → load cosmetic catalog theo nhu cầu
```

**Cold load** là lần đầu yêu cầu nội dung trong điều kiện cache được định nghĩa; **warm load** là lần dữ liệu đã được cache hoặc nằm trong RAM. Một lần warm nhanh không chứng minh tốc độ startup cho người chơi mới.

### 4.2. Đừng “load trước mọi thứ để khỏi giật”

Preload có ích khi biết chắc người chơi sẽ sử dụng asset sớm và có đủ RAM. Nhưng preload toàn bộ Inventory icons, ba scene và bộ skin có thể biến **startup time** thành phút và đẩy **peak memory** qua ngưỡng của browser yếu.

Thay vào đó, định nghĩa:

- **Essential:** cần ngay → chấp nhận tải trước, tối giản kích thước.
- **Likely next:** có khả năng dùng trong một thời gian ngắn → preload khi network và RAM cho phép.
- **Optional/rare:** tải khi thực sự cần, hiển thị placeholder có kiểm soát.
- **Session cache:** giữ qua nhiều lần chuyển UI/scene khi có ích nhưng đặt **giới hạn số asset/MB và chính sách eviction**.

**Lưu ý về bản Unity:** một số nhánh Unity 6 mới có **Progressive Asset Loading** (tải asset theo scene thay vì toàn bộ khi boot). Không mặc định tất cả 6000.x đều có tùy chọn đó; ngay cả khi bật, vẫn cần đo assets thực sự được tải và tránh duplicate references.

## 5. HTTP, nén và cấu hình máy chủ: tải đúng trước khi tối ưu

Trong Unity Build Profile cho **Web**, Publishing Settings thường có **Compression Format** (Brotli, Gzip, Disabled) và **Decompression Fallback**. Chọn nén có thể giảm byte truyền, nhưng máy chủ phải gửi **đúng header**. Dùng CDN không tự sửa được header sai ở origin.

### 5.1. Bảng cấu hình response

| File/response ví dụ | Header quan trọng | Tại sao? |
| --- | --- | --- |
| `main.wasm.br` | `Content-Encoding: br`, `Content-Type: application/wasm` | Browser giải nén và có thể **stream compile** Wasm |
| `main.wasm.gz` | `Content-Encoding: gzip`, `Content-Type: application/wasm` | Đúng nén và MIME |
| `main.framework.js.br` | `Content-Encoding: br`, `Content-Type: application/javascript` | JavaScript được browser giải mã đúng |
| `main.data.br` | `Content-Encoding: br`, Content-Type phù hợp binary data | Asset data được giải nén đúng |
| `main.wasm` (không nén) | `Content-Type: application/wasm` | Hỗ trợ WebAssembly streaming |
| CDN AssetBundle | CORS policy và caching/version headers đúng | Web app khác origin được phép tải |

**Không double-compress:** nếu file đã có hậu tố `.br`/`.gz`, cấu hình server phải trả `Content-Encoding` tương ứng; đừng nén lần nữa như file thường. Browser console có lỗi giải nén hoặc `incorrect header check` thường cần kiểm tra file **và response headers**.

### 5.2. WebAssembly streaming và fallback

- Để browser compile Wasm trong lúc tải, server trả **`Content-Type: application/wasm`** cho file .wasm, kể cả khi trên disk có nén nhưng đã có header `Content-Encoding` đúng.
- Nếu **Decompression Fallback** bật, loader JavaScript có thể phải nhận và giải nén trước khi khởi tạo Wasm; đây là phương án tương thích khi không cấu hình được server, thường kém tối ưu hơn browser-native decompression/streaming.
- Brotli thường cho gói nhỏ hơn gzip, nhưng phải kiểm tra **hỗ trợ browser, HTTPS và cấu hình CDN**. Không tuyên bố một phương thức luôn nhanh hơn mọi mạng/CPU.
- Tùy chính sách deploy, **file có tên hash** có thể cache lâu; **index.html/manifest/catalog** cần policy tái kiểm tra để tránh trang cũ trỏ tới bundle đã bị xóa.

### 5.3. Cách tự kiểm tra trên website thật

Trong trình duyệt, mở **DevTools → Network**, bật **Disable cache** cho lượt cold, tải lại trang qua **http://localhost** hoặc **HTTPS** chứ không mở trực tiếp `file://index.html`.

1. Chọn request `main.wasm.br` → kiểm tra **Status**, `Content-Encoding`, `Content-Type`, Transferred/Resource Size.
2. Xem **Timing**: DNS/TLS/TTFB/Download, xem server/CDN nào gây chậm.
3. Chọn `.data`, kiểm tra byte tải, thời gian decode/initialize và số lượng asset trong bootstrap.
4. Xem tab **Console** để phân biệt `404`, CORS, MIME, decompression và Wasm allocation error.
5. Chạy lượt warm (cache bật), so **network transfer**; rồi thử browser profile mới/Private window, có thể cache behavior khác.
6. Nếu dùng CDN, kiểm tra **header từ CDN thực tế**, không chỉ cấu hình Nginx/Apache tại origin.

**Không có một “Server config chuẩn cho mọi host”.** Unity có ví dụ riêng cho Apache, Nginx, IIS, Node.js; khi triển khai phải điều chỉnh theo đường dẫn build thật, CDN và bảo mật của site.

## 6. Giới hạn mạng: UnityWebRequest vẫn chịu luật của trình duyệt

Trên Web, `UnityWebRequest` dùng cơ chế Fetch của browser, **không** trực tiếp mở TCP/UDP sockets như ứng dụng native. Những vấn đề thường gặp:

| Vấn đề | Biểu hiện | Kiểm tra |
| --- | --- | --- |
| **CORS** | Browser chặn đọc asset/config từ CDN khác origin | Server cần `Access-Control-Allow-Origin` phù hợp, kiểm tra OPTIONS/preflight |
| **HTTPS mixed content** | Trang HTTPS gọi asset HTTP bị chặn | Dùng HTTPS cho mọi endpoint |
| **404/403** | Asset sai path, quyền CDN hoặc URL hết hạn | Network status và URL versioned |
| **429/503** | Rate limit hoặc server quá tải | Backoff có giới hạn, không retry vô hạn |
| **Offline/timeouts** | Người dùng mất mạng, request không xong | Error state, nút Retry, giữ dữ liệu đã tải hợp lệ |
| **Không có raw socket** | `System.Net.Sockets`, `UnityEngine.Ping` không chạy như native | Dùng UnityWebRequest, Netcode Web support hoặc JS WebSocket/WebRTC theo khả năng |
| **Browser tab background** | Download/update bị giới hạn, timing khác | Test blur/hidden/restore, không giả định callback chính xác theo wall clock |

### 6.1. CORS và xác thực

Nếu trang được host tại `https://game.example.com` nhưng catalog/AssetBundle tại `https://cdn.example.com`, CDN phải cho phép origin tương ứng:

```http
Access-Control-Allow-Origin: https://game.example.com
Vary: Origin
```

Nếu request dùng **cookie/credentials**, không sử dụng wildcard `Access-Control-Allow-Origin: *` với `Access-Control-Allow-Credentials: true`; phải cấu hình origin được phép và chính sách credentials đúng. Với các header custom (chẳng hạn `Authorization`), browser có thể gửi **OPTIONS preflight**; server/CDN cần xử lý `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`. Không chuyển token vào URL query, không log thông tin xác thực để chẩn đoán.

**CORS không phải cơ chế bảo vệ asset thay cho authentication.** Nó giới hạn **trình duyệt nào được đọc response**, không khiến URL bí mật hay ngăn non-browser clients truy cập. Những nội dung cần quyền thật sự phải có backend kiểm soát quyền.

### 6.2. Tại sao DevTools thấy response 200 nhưng Unity vẫn báo lỗi?

- Request bị **CORS chặn**: server có thể trả 200 nhưng JavaScript không được quyền đọc nội dung.
- File được trả về là **HTML lỗi hoặc redirect login**, không phải bundle/JSON/Wasm mong muốn.
- `Content-Encoding` sai khiến data giải nén hỏng.
- Catalog mô tả bundle/hash khác với file trên CDN.
- Request đã xong nhưng **asset parsing/upload** thất bại vì format, heap hoặc GPU.

Đừng chỉ xem `responseCode=200` trong một log; đối chiếu **Content-Type, CORS Console, bytes, hash/content version và Unity asset errors**.

## 7. Cache: HTTP cache, IndexedDB và RAM là ba tầng khác nhau

### 7.1. Data Caching

Trong **Web Publishing Settings**, bật **Data Caching** để hỗ trợ lưu dữ liệu chính vào **IndexedDB**. Unity Web loader cũng có chính sách cache cho các file `.data` và AssetBundle (tùy template/package); theo tài liệu Unity 6, cấu hình mặc định thường **cache và revalidate AssetBundle**. Không copy nguyên một hướng dẫn Unity cũ về override `cacheControl` khi chưa kiểm tra default của phiên bản đang dùng.

- `must-revalidate`: dùng cache nhưng kiểm tra tính hợp lệ với server theo policy.
- `immutable`: dùng cache không revalidate; chỉ an toàn khi URL **versioned/content hashed** và file không bị thay nội dung tại cùng URL.
- `no-store`: tránh cache bằng cơ chế loader, tăng tải lại nhưng hữu ích cho nội dung cần luôn mới.

**Browser HTTP cache** có logic riêng và không bảo đảm sẽ giữ file lớn. **IndexedDB** chịu quota, chính sách eviction/Private Mode và quyền lưu trữ của trình duyệt; không phải “ổ cứng vĩnh viễn”. **Cache trên đĩa còn file** không đồng nghĩa AssetBundle đang giữ trong Unity heap.

### 7.2. Các tình huống cập nhật phiên bản

| Trường hợp | Policy khuyến nghị | Rủi ro |
| --- | --- | --- |
| `main.wasm.br` có tên hash | Cache dài theo hash, giữ file cũ cần thiết cho tab đang chạy | Xóa build cũ quá sớm khiến tab cũ reload lỗi |
| `index.html` | Revalidate/no-cache để phát hiện build mới | Cache HTML cũ trỏ loader/bundle đã xóa |
| Remote catalog | Quản lý phiên bản và kiểm tra update có chủ đích | Catalog mới trỏ bundle chưa upload |
| AssetBundle có URL/hash bất biến | Có thể cache mạnh | URL không đổi nhưng nội dung đổi gây stale |
| Dữ liệu người chơi trong IndexedDB | Có version/schema migration, backup theo thiết kế | Người dùng xóa site data, private mode, quota/eviction |

Khi phát hành, **upload bundle và catalog trước**, rồi thay trỏ của trang/manifest theo quy trình atomic phù hợp. Tránh deploy từng file ghi đè cùng tên khi có người đang chơi; nếu lỗi “thiếu bundle” chỉ xuất hiện sau release, kiểm tra rollout/CDN cache purge và đường tham chiếu.

### 7.3. Offline không tự nhiên hoạt động chỉ vì đã cache

Một số file đã cache không bảo đảm toàn bộ ứng dụng hoạt động offline: lần mở trang vẫn cần HTML/loader, asset URL, policy service worker/browser và khả năng lấy catalog. Chỉ quảng bá chế độ **offline** sau khi đã thiết kế và test end-to-end offline startup, không dựa trên một lần refresh warm thành công.

## 8. Ví dụ C# 1 — ghi ngữ cảnh bộ nhớ và vòng đời Web build

Script `WebBuildMemoryProbe` dùng để **chẩn đoán** trên một GameObject trong scene QA. Nó ghi memory summary thưa (mỗi vài giây), những lần chuyển scene, background/foreground và tín hiệu low-memory; không ghi log mỗi frame.

Tạo `Assets/Game/Scripts/WebBuildMemoryProbe.cs`:

```csharp
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.SceneManagement;

namespace MiniRunner.WebDiagnostics
{
    public sealed class WebBuildMemoryProbe : MonoBehaviour
    {
        [SerializeField, Min(1f)] private float _sampleInterval = 5f;
        private float _nextSample;

        private void OnEnable()
        {
            Application.lowMemory += OnLowMemory;
            SceneManager.activeSceneChanged += OnSceneChanged;
            _nextSample = Time.unscaledTime + _sampleInterval;
            LogSnapshot("enabled");
        }

        private void Update()
        {
            if (!Debug.isDebugBuild ||
                Time.unscaledTime < _nextSample)
                return;

            _nextSample = Time.unscaledTime + _sampleInterval;
            LogSnapshot("periodic");
        }

        public void Mark(string label)
        {
            LogSnapshot(label);
        }

        private void OnApplicationPause(bool paused)
        {
            LogSnapshot(paused ? "pause" : "resume");
        }

        private void OnApplicationFocus(bool focused)
        {
            LogSnapshot(focused ? "focus" : "blur");
        }

        private void OnSceneChanged(Scene before, Scene after)
        {
            LogSnapshot("scene:" + after.name);
        }

        private void OnLowMemory()
        {
            LogSnapshot("low_memory_signal");
        }

        private void LogSnapshot(string marker)
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            long allocated = Profiler.GetTotalAllocatedMemoryLong();
            long reserved = Profiler.GetTotalReservedMemoryLong();
            long unused = Profiler.GetTotalUnusedReservedMemoryLong();

            Debug.Log(
                $"[WEB-MEM] marker={marker} " +
                $"web={Application.platform == RuntimePlatform.WebGLPlayer} " +
                $"scene={SceneManager.GetActiveScene().name} " +
                $"elapsed={Time.realtimeSinceStartup:F1}s " +
                $"allocatedMiB={ToMiB(allocated):F1} " +
                $"reservedMiB={ToMiB(reserved):F1} " +
                $"unusedReservedMiB={ToMiB(unused):F1} " +
                $"screen={Screen.width}x{Screen.height}",
                this);
#endif
        }

        private static double ToMiB(long bytes)
        {
            return bytes / 1048576.0;
        }

        private void OnDisable()
        {
            Application.lowMemory -= OnLowMemory;
            SceneManager.activeSceneChanged -= OnSceneChanged;
        }
    }
}
```

**Cách dùng:** gắn vào `WebDiagnostics` ở scene đầu. Khi mở/đóng Inventory hoặc sau khi unload Arena, gọi `Mark("inventory_closed")` hoặc `Mark("arena_unloaded")` từ controller để có mốc đối chiếu video, Profiler và DevTools. Đặt `_sampleInterval=5` để hạn chế overhead trong bản Development.

**Đọc kết quả đúng:**

- `allocatedMiB` và `reservedMiB` là **thống kê Unity allocator do Profiler báo**, không đại diện cho **toàn bộ RAM của browser tab**, JavaScript engine hay GPU.
- Sự kiện `Application.lowMemory` **không được bảo đảm** chạy trước khi OS kết thúc tab Web. Không xây logic cứu dữ liệu quan trọng chỉ dựa vào callback này.
- `OnApplicationPause/Focus` trên trình duyệt tùy OS/tab policy; không dùng làm timer chính xác hoặc để giả định mọi request sẽ tiếp tục chạy khi tab background.
- Đoạn log chỉ biên dịch trong Editor/Development Build; để theo dõi Release ngoài thực tế, cần telemetry có giới hạn, đã được phép, không thu URL/token/thiết bị định danh cá nhân.
- **Memory reserved tăng rồi không giảm** có thể do heap/allocator giữ vùng nhớ. Chỉ gọi leak khi có bằng chứng object/handle và memory tăng qua những vòng workload tương đương.

## 9. Ví dụ C# 2 — phép thử mạng HTTPS có timeout, retry và giới hạn dữ liệu

Ta cần kiểm tra khả năng tải một **file cấu hình JSON nhỏ** trước khi mở Arena. Endpoint phải là HTTPS do nhóm sở hữu, trả JSON với tối đa vài chục KiB; không tải AssetBundle qua `DownloadHandlerBuffer` của ví dụ này.

Định dạng response minh họa:

```json
{
  "schema": 1,
  "arenaId": "arena-01",
  "maxEnemies": 40
}
```

Script `WebConfigSmokeTest.cs` có **host allowlist**, kết thúc khi thành công, retry tối đa hai lần với kết nối/HTTP 429 hoặc 5xx, timeout 15 giây, giới hạn payload **64 KiB** sau tải và xác thực schema. Đây là **smoke test/debug workflow**, không phải một networking SDK đầy đủ.

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

namespace MiniRunner.WebDiagnostics
{
    public sealed class WebConfigSmokeTest : MonoBehaviour
    {
        [Serializable]
        public sealed class ArenaConfig
        {
            public int schema;
            public string arenaId;
            public int maxEnemies;
        }

        [Header("Chỉ dùng endpoint HTTPS của dự án")]
        [SerializeField] private string _configUrl;
        [SerializeField] private string _allowedHost;

        private const int MaxBytes = 64 * 1024;
        private const int MaxAttempts = 2;
        private Coroutine _routine;
        private UnityWebRequest _activeRequest;

        public void StartSmokeTest()
        {
            if (!isActiveAndEnabled || _routine != null) return;

            if (!Uri.TryCreate(_configUrl, UriKind.Absolute, out Uri uri)
                || uri.Scheme != Uri.UriSchemeHttps
                || !string.Equals(uri.Host, _allowedHost,
                    StringComparison.OrdinalIgnoreCase))
            {
                Debug.LogError(
                    "[WEB-NET] HTTPS URL/allowedHost không hợp lệ.", this);
                return;
            }

            _routine = StartCoroutine(Run());
        }

        private IEnumerator Run()
        {
            try
            {
                for (int attempt = 1; attempt <= MaxAttempts; attempt++)
                {
                    bool retry = false;
                    using (var req = UnityWebRequest.Get(_configUrl))
                    {
                        _activeRequest = req;
                        req.timeout = 15;
                        float start = Time.realtimeSinceStartup;
                        yield return req.SendWebRequest();

                        long status = req.responseCode;
                        double duration = Time.realtimeSinceStartup - start;

                        if (req.result == UnityWebRequest.Result.Success)
                        {
                            ulong received = req.downloadedBytes;
                            if (received > MaxBytes)
                            {
                                Debug.LogError(
                                    "[WEB-NET] JSON vượt 64 KiB.", this);
                                yield break;
                            }

                            ArenaConfig data = null;
                            try
                            {
                                data = JsonUtility.FromJson<ArenaConfig>(
                                    req.downloadHandler.text);
                            }
                            catch (Exception ex)
                            {
                                Debug.LogWarning(
                                    "[WEB-NET] JSON invalid: " +
                                    ex.GetType().Name, this);
                            }

                            if (data == null || data.schema != 1 ||
                                string.IsNullOrWhiteSpace(data.arenaId) ||
                                data.maxEnemies < 1 ||
                                data.maxEnemies > 100)
                            {
                                Debug.LogError(
                                    "[WEB-NET] Response schema invalid.",
                                    this);
                                yield break;
                            }

                            Debug.Log(
                                $"[WEB-NET] success attempt={attempt} " +
                                $"seconds={duration:F2} " +
                                $"bytes={received} " +
                                $"maxEnemies={data.maxEnemies}", this);
                            yield break;
                        }

                        // Retry chỉ dành cho lỗi kết nối/transient.
                        retry =
                            req.result == UnityWebRequest.Result.ConnectionError ||
                            status == 429 || status >= 500;
                        Debug.LogWarning(
                            $"[WEB-NET] failure attempt={attempt} " +
                            $"status={status} kind={req.result} " +
                            $"seconds={duration:F2}", this);
                    }

                    _activeRequest = null;
                    if (!retry || attempt == MaxAttempts) yield break;

                    yield return new WaitForSecondsRealtime(2f * attempt);
                }
            }
            finally
            {
                _activeRequest = null;
                _routine = null;
            }
        }

        private void OnDisable()
        {
            // Không để request tiếp tục áp dữ liệu lên scope đã đóng.
            if (_activeRequest != null)
                _activeRequest.Abort();
            if (_routine != null)
                StopCoroutine(_routine);
            _routine = null;
            _activeRequest = null;
        }
    }
}
```

### 9.1. Thực hiện

1. Deploy một `config.json` nhỏ trên HTTPS domain của dự án, ví dụ `https://cdn.example.com/game/config.json`; để Inspector `_configUrl` khớp URL đã triển khai và `_allowedHost` khớp hostname.
2. Tạo nút QA gọi `StartSmokeTest()` trong scene Web build; giữ Unity Console, browser Console và Network cùng mở.
3. Test cùng-origin thành công; sau đó chuyển sang CDN khác origin **đã cấu hình CORS**, kiểm tra kết quả.
4. Tạm **gỡ header CORS** trên staging: browser báo chặn, script log failure; không tự động “fix” bằng tắt bảo mật trình duyệt.
5. Test 404, 503, timeout và payload JSON không đúng schema. **404 không được retry**; 503 có thể retry tối đa một lần.
6. Disable GameObject QA khi request còn chạy, xác nhận không có callback khác tự áp cấu hình vào Arena đã đóng.

**Giới hạn quan trọng của code:** `DownloadHandlerBuffer` vẫn **buffer cả response trước khi kiểm tra `MaxBytes`**. Vì vậy giới hạn 64 KiB **không ngăn peak memory nếu server trả file khổng lồ**; endpoint chỉ dành cho cấu hình nhỏ đã kiểm soát. Với file lớn/không tin cậy, cần **server-side size limit**, Content-Length check (khi browser/CORS cho phép đọc header) hoặc download handler/streaming phù hợp platform. Đừng tải AssetBundle 200 MiB như JSON.

`timeout`, `Abort` và retry chịu cơ chế Fetch của browser, nên thời điểm callback chính xác có thể khác giữa các nền tảng. Các lỗi **CORS/mixed content** thường trông giống connection failure trong C#, nên chẩn đoán bằng **browser Console**; code retry ở đây bị giới hạn số lần nhưng không khắc phục được CORS.

## 10. Ví dụ C# 3 — một AssetReferenceSprite có owner rõ ràng

Tải remote asset **không chỉ là hoàn tất network**: còn thời gian giải nén bundle, tạo Texture/Sprite và giữ reference. Demo sau dùng Addressables cho **một icon Shop** và release khi popup thật sự đóng, ngăn callback đến muộn gán Sprite vào UI đã tắt.

Tạo `WebShopIconView.cs` (yêu cầu Addressables + uGUI):

```csharp
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

namespace MiniRunner.WebDiagnostics
{
    public sealed class WebShopIconView : MonoBehaviour
    {
        [SerializeField] private AssetReferenceSprite _icon;
        [SerializeField] private Image _image;

        private AsyncOperationHandle<Sprite> _handle;
        private bool _ownsHandle;

        private void OnEnable()
        {
            if (_image != null) _image.sprite = null;
            if (_image == null || _icon == null ||
                !_icon.RuntimeKeyIsValid())
                return;

            _handle = Addressables.LoadAssetAsync<Sprite>(_icon);
            _ownsHandle = true;
            _handle.Completed += OnLoaded;
        }

        private void OnLoaded(AsyncOperationHandle<Sprite> completed)
        {
            if (!_ownsHandle || !_handle.Equals(completed))
                return;

            if (completed.Status == AsyncOperationStatus.Succeeded &&
                isActiveAndEnabled && _image != null)
                _image.sprite = completed.Result;
            else if (completed.Status != AsyncOperationStatus.Succeeded)
                Debug.LogWarning("Không tải được Shop icon.", this);
        }

        private void OnDisable()
        {
            if (_image != null) _image.sprite = null;
            if (!_ownsHandle) return;

            _ownsHandle = false;
            _handle.Completed -= OnLoaded;
            if (_handle.IsValid())
                Addressables.Release(_handle);
        }
    }
}
```

**Thứ tự sử dụng:** menu mở → view có quyền sở hữu handle → Addressables download/catalog/bundle/load Sprite → UI sử dụng Sprite → menu đóng thật bằng `SetActive(false)` → bỏ Sprite reference → `Release(handle)`.

### 10.1. Không đồng nhất ba điều sau

- **UI không còn Sprite**: view đã ngừng dùng object.
- **Addressables reference count về 0**: asset/dependencies đủ điều kiện unload nếu không còn owner khác.
- **RAM và disk cache giảm**: có thể chưa giảm, vì allocator/bundle chung, GPU texture, cache browser/IndexedDB và chiến lược cleanup.

Nếu cùng icon được dùng trong Inventory, Shop và Quest, không nên tạo ba vòng download/unload liên tục khi chuyển tab. Dùng **cache cấp session có owner/lease**, giới hạn dung lượng và kiểm thử eviction. Không gọi `Addressables.Release` lặp lại lên **một handle struct được copy** ở nhiều nơi.

### 10.2. Remote Addressables trên Web

- Tạo **Remote Load Path** qua HTTPS/CDN và **Build Remote Content** đúng Web target.
- Kiểm tra CORS cho catalog, hash và từng AssetBundle URL (kể cả các request GET/OPTIONS cần thiết).
- Đưa **catalog và bundle tương thích** lên server theo thứ tự deploy đã thống nhất; giữ version cũ khi còn phiên player sử dụng.
- Theo dõi **cache hits** trong browser Network và **reference count** trong Addressables diagnostics; chúng là hai số đo khác nhau.
- Không sử dụng `AssetDatabase` hay đường dẫn `Assets/Project/...` trong Web Player; chúng là API/path Editor.

Code chỉ quản lý **một Sprite ở một popup**. Hệ sản phẩm nên bổ sung placeholder, spinner, nút retry, error UI và chính sách timeout ở tầng catalog/download theo package đang dùng.

## 11. Những giới hạn browser dễ quên khi thiết kế game

### 11.1. File, save và quyền truy cập

- `StreamingAssets` trên Web là URL đọc qua `UnityWebRequest`. **Không gọi `File.ReadAllText(Application.streamingAssetsPath + ...)`** như trên desktop.
- `Application.persistentDataPath` trỏ đến hệ thống file gắn với **IndexedDB**; không phải thư mục hệ điều hành tùy ý và có thể bị xóa khi người chơi xóa site data, private mode hoặc browser quota/eviction.
- Nếu dữ liệu save quan trọng, thiết kế **mã phiên bản/schema migration**, xác minh lưu/đọc lại sau reload browser, và đồng bộ server có kiểm soát nếu cần chơi nhiều máy.
- Browser **không hỗ trợ native file I/O/sockets** theo cách ứng dụng desktop; các API `System.Net.Sockets` hoặc `UnityEngine.Ping` không phải giải pháp đo mạng Web.

### 11.2. Multithreading không được giả định giống native

Trong Unity 6, mức hỗ trợ **WebAssembly threads** thay đổi giữa các bản 6000.x. Tùy version, có chế độ **Native C/C++ Multithreading** yêu cầu browser hỗ trợ `SharedArrayBuffer` và server có **COOP/COEP/CORP**. Các phiên bản Unity 6 mới có thể hỗ trợ thêm **C# Jobs đã biên dịch Burst** chạy song song; **không coi `System.Threading` C# thông thường là được hỗ trợ như desktop**.

Để bật threading khi thực sự cần:

1. Kiểm tra phiên bản Editor/Build Profile và package hỗ trợ chính xác.
2. Kiểm tra browser có hỗ trợ SharedArrayBuffer và site có **cross-origin isolation**.
3. Cấu hình COOP/COEP và resource CORS/CORP **đúng từng origin/CDN**, tránh làm asset bị chặn.
4. Đo lợi ích thực trên thiết bị; thêm threads không tự giải quyết tải asset/băng thông/chậm GPU.

**Không bật COEP chỉ để “fix WebAssembly” mà không kiểm tra các iframe, analytics và CDN resources**: cross-origin embedded resources không đủ quyền có thể bị chặn ngay cả khi trước đây CORS/network tải bình thường.

### 11.3. Tab lifecycle và audio

Trình duyệt có thể giới hạn **background tab**, trì hoãn timer hoặc tạm dừng render. Audio Web còn chịu chính sách **autoplay / user gesture**; đừng cho rằng nhạc tự phát trước tương tác người chơi. Khi game quay lại từ tab khác:

- Đồng bộ lại gameplay timer/paused state dựa trên **thời gian thật** nếu cần.
- Không giả định coroutine/network operation đã hoàn tất khi tab bị background.
- Kiểm tra input/focus/audio resume và loading UI.
- Lưu checkpoint đúng thời điểm, không dựa duy nhất vào `OnApplicationQuit` như ứng dụng desktop.

## 12. Quy trình profiling và dựng kịch bản có thể tái hiện

### 12.1. Chuẩn bị bộ thử

Tạo `WebArenaBenchmark` gồm **menu tối thiểu, Inventory với icon tải động, Arena 1 và Arena 2**. Đặt mục tiêu giả định:

| Nhóm | Mốc kiểm thử | Mục đích |
| --- | --- | --- |
| Startup | Từ `navigationStart` đến menu tương tác được | Tổng download + compile + init + load menu |
| Arena transition | Từ nút Start đến frame đầu tiên chơi được | Bundle, scene, shader/material, tạo prefab |
| Memory peak | Startup, mở Inventory, chuyển Arena, return menu | Phát hiện memory crest/retained objects |
| Cold network | Browser profile sạch, cache trống, mạng giả lập | UX người chơi lần đầu |
| Warm network | Cùng build, cache đã có, reload | Cache revalidation và load CPU/asset |
| Offline | Bật chế độ Offline sau khi cache | Lỗi/placeholder/retry, không tự hứa offline |
| Long session | 10 lần Arena1 → Menu → Arena2 → Menu | Leak, cache growth, heap expansion |

**Thông số cố định:** Build ID/commit, Unity version, Web Build Profile, compression, heap settings, quality/render scale, browser/OS/device, URL/CDN, loại connection, các tab khác, trạng thái IndexedDB và versions của catalog.

### 12.2. Browser DevTools

| Công cụ | Dùng làm gì? | Không được suy ra |
| --- | --- | --- |
| **Network** | Số request, transfer size, Status, timing, caching, CORS preflight | Số bytes tải **không phải** peak RAM |
| **Console** | Wasm compile, MIME, CORS, exception, JS loader error | Không chứa mọi Unity native crash |
| **Performance** | Main-thread browser tasks, frame pacing, long tasks | Không thay đầy đủ Unity CPU/GPU Profiler |
| **Memory/Performance Monitor** | JS heap, tab process memory nếu browser hỗ trợ | Không phải tất cả GPU/Unity native allocations |
| **Application/Storage** | Cache Storage, IndexedDB, Local Storage, quota/clear site data | Có cache trên disk **không** có nghĩa asset loaded |
| **Unity Profiler/Memory Profiler** | C# scripts, native objects, GC, asset ownership | Development/profiling overhead khác Release |

**Đo cold** bằng một browser profile mới hoặc clear **đúng** cache/site data của staging; nút **Disable cache** chỉ ảnh hưởng cache theo cơ chế DevTools, chưa chắc xóa mọi IndexedDB/service worker. Ghi rõ thao tác reset thay vì tuyên bố đã “cold tuyệt đối”.

### 12.3. Đo trên các nền tảng thật

Tối thiểu thử:

- Chrome và Firefox trên desktop 64-bit ở cấu hình mục tiêu.
- Safari trên macOS nếu nằm trong danh sách hỗ trợ, chú ý WebKit/browser policies.
- Một hoặc nhiều browser **mobile** nếu sản phẩm nhắm điện thoại, kiểm tra touch, orientation, RAM và vòng đời tab.
- Mạng tương đương 4G yếu, Wi-Fi nhanh, offline, chuyển mạng trong lúc tải.

**Một browser trên PC không đại diện cho mọi thiết bị.** Nếu hệ thống thiếu nguồn lực test thiết bị thật, ghi rõ coverage gap thay vì kết luận “Web chạy mọi máy”.

### 12.4. Mẫu report một lượt

```text
Build:       web-qa-017, Unity 6000.x, commit <short-hash>
Browser:     Chrome desktop 64-bit, OS/GPU thực tế
Scenario:    cold -> menu -> Arena 2 -> menu -> reload warm
Compression: Brotli; Decompression Fallback off
Cache:       browser profile sạch (đã xác nhận IndexedDB trống)
Network:     giả lập 6 Mbit/s, latency 100ms
Initial UI:  [đo ms bằng Performance/Custom markers]
Wasm/data:   [transferred bytes / decoded bytes]
Arena:       [asset request/start -> playable, ms]
Memory:      [Unity allocated/reserved + browser process peak]
Errors:      [CORS/HTTP/loader/asset]
```

Dòng trên là **mẫu chưa điền**, không phải bằng chứng đã thu; dùng Build ID và kết quả đo thật khi làm lab. Không thu URL có token, tài khoản, IP riêng hoặc thông tin nhận diện người chơi trong report chia sẻ công khai.

## 13. Thực hành MiniRunner Web Arena — 16 ca kiểm thử

**Đề bài:** Game Unity 6 URP có menu, Arena 1 và Arena 2. Một số icon Shop nằm trong Remote Addressables. Site host tại `https://game.example.com`, CDN tại `https://cdn.example.com`. Bản Web dùng Brotli, Data Caching; QA cần đo tải lần đầu, lần sau, memory và lỗi mạng.

| Ca | Thử nghiệm | Kết quả cần kiểm chứng |
| --- | --- | --- |
| A | Build Web, host bằng HTTP local hoặc HTTPS | Player mở được; không dựa vào `file://` |
| B | `.wasm.br` từ server | `Content-Encoding: br`, `Content-Type: application/wasm` |
| C | `.framework.js.br` | `Content-Encoding: br`, JS MIME hợp lệ |
| D | Tắt `Content-Encoding` của Wasm trên staging | Có thể phát sinh lỗi loader/decompression; xác định từ Network/Console |
| E | Cold start trên browser profile sạch | Ghi transferred bytes, startup-to-interactive và memory peak |
| F | Warm reload cùng build | Kiểm tra cache hit/revalidation và thời gian load; không hứa 0 byte |
| G | Remote icon từ CDN có CORS đúng | Tải và hiện Sprite, không lỗi browser console |
| H | CDN bỏ CORS trên staging | Browser chặn dù server có thể trả HTTP 200; UI hiện error/placeholder |
| I | Config trả 404 | `WebConfigSmokeTest` không retry 404 vô ích |
| J | Config trả 503 rồi 200 | Retry giới hạn, ghi số attempt và thời gian |
| K | Download JSON trả quá 64 KiB | Tool từ chối parse, lưu ý buffer đã được tải |
| L | Đóng popup khi icon chưa tải xong | Callback không gán vào UI đã đóng, handle được release |
| M | Mở/đóng Shop và hai Arena 10 lần | Count/objects không tăng không giới hạn, memory cache được giải thích |
| N | Browser quota thấp / Private mode | Data Caching có thể không lưu; game báo lỗi hoặc tải lại có kiểm soát |
| O | Update catalog và bundle phiên mới | Không trộn cũ/mới; tab cũ và URL hash xử lý đúng |
| P | Thiết bị/browsers có RAM thấp và mạng chậm | Không tự coi kết quả desktop là PASS; kiểm tra graceful failure |

### 13.1. Thực hiện theo thứ tự

1. Đóng băng build commit, ghi Unity/Web settings và lượng dữ liệu bootstrap. Tạo ít nhất một remote bundle riêng cho Arena 2.
2. Deploy trang/loader/Wasm/data và remote bundles qua HTTPS, cấu hình server headers theo Unity docs.
3. Dùng DevTools Network kiểm tra **Status, Content-Encoding, Content-Type, transfer/decoded size**, không chỉ chụp thanh Loading.
4. Mở Memory Profiler ở những mốc đã xác định. Gắn `WebBuildMemoryProbe` và ghi output.
5. Chạy cold start và warm start; đo lượng transfer, startup, memory/GC và khả năng thao tác UI.
6. Gắn `WebConfigSmokeTest` vào menu QA, test 404/503/CORS/offline với **server staging**. Không đổi cấu hình production thật.
7. Gắn `WebShopIconView` vào popup Shop; tải icon từ Remote Addressables, mở/đóng nhanh và kiểm tra release handle.
8. Chạy **10 vòng menu → Arena 1 → menu → Arena 2 → menu**, ghi số đối tượng, Addressables handles và allocated/reserved memory sau cleanup ổn định.
9. Thử cập nhật phiên mới: upload bundle/catalog đúng thứ tự, kiểm tra index HTML, cache invalidation và khả năng các tab cũ đang mở.
10. Lặp trên thiết bị yếu/browser khác với network throttle; lưu report A/B và kết luận giới hạn hỗ trợ thực tế.

### 13.2. Các bài tính định lượng

1. Một file `.data.br` có kích thước tải **18 MiB**, tốc độ mạng hiệu dụng **6 Mbit/s**. Tính **thời gian tải lý tưởng tối thiểu** nếu bỏ qua TCP/TLS/RTT/decompression. Dùng 1 MiB = 1.048.576 byte, 1 Mbit/s = 1.000.000 bit/s.
2. Bootstrap `.data` sau giải nén là **90 MiB**; file tải 18 MiB. Tính tỷ số kích thước uncompressed/compressed. Vì sao không được suy game chỉ tốn 90 MiB RAM?
3. Một texture RGBA32 2048×2048 không mipmap tốn bao nhiêu MiB? Nếu có **12 texture** cùng kích thước thì lượng texel chưa nén lý thuyết là bao nhiêu MiB? Có thể dùng kết quả để kết luận GPU RAM thực không?
4. Với 384 MiB heap reserve, 72 MiB virtual data, 80 MiB JS overhead, 110 MiB GPU và 160 MiB Arena peak, tổng cộng cơ học bằng bao nhiêu MiB? Tại sao tổng đó **không phải** phép đo browser process?
5. UI có một AssetReferenceSprite được tải bởi Shop và Inventory **bằng hai handle độc lập**. Shop đóng/release một handle; Inventory vẫn mở. Asset còn bao nhiêu quyền sở hữu của hai view? Browser disk cache có bị xóa ngay không?
6. Người chơi gặp **HTTP 404** và **503** khi tải config. Chính sách retry nào đúng hơn? Có nên retry vô hạn cho 404 và CORS?
7. Bản build dùng Brotli nhưng CDN trả file `.wasm.br` với Content-Type `application/octet-stream` và không có `Content-Encoding`. Có thể ảnh hưởng khởi tạo Wasm thế nào? Cần sửa hai header nào?
8. Sau 10 lượt vào Arena rồi về menu, `allocatedMiB` quay về gần baseline, còn `reservedMiB` giữ mức mới cao. Có thể khẳng định memory leak không? Cần thêm bằng chứng nào?

### 13.3. Tự đối chiếu

- **1:** `18×1.048.576×8 / 6.000.000 ≈ 25,17 giây` **tối thiểu theo throughput giả định**; thời gian thực còn DNS/TLS/RTT, contention, HTTP overhead, giải nén và Wasm compile.
- **2:** `90 / 18 = 5` lần. File uncompressed có thể nằm trong virtual filesystem và asset load tạo thêm objects/textures; RAM của tab gồm cả JS/Wasm/GPU/buffer.
- **3:** `2048×2048×4 = 16.777.216 bytes = 16 MiB`; 12 texture → **192 MiB** chưa mipmap/overhead. Định dạng GPU có thể nén hoặc format khác.
- **4:** `384+72+80+110+160 = 806 MiB`. Không phải process RAM thực vì vùng có thể chồng lấp, số liệu có loại reserved/used khác nhau và GPU memory tính riêng.
- **5:** Còn **một quyền** do Inventory giữ. `Release` ảnh hưởng reference/lifetime asset trong Unity, **không tự xóa file cache IndexedDB/HTTP**.
- **6:** 404 thông thường là sai key/path nên **không retry**; 503 hoặc network transient có thể retry ít lần với backoff. CORS phải sửa phía server, không retry liên tục.
- **7:** Thiếu Content-Encoding có thể gây lỗi giải nén; MIME không phải `application/wasm` làm mất hoặc lỗi streaming compile. Sửa **`Content-Encoding: br`** và **`Content-Type: application/wasm`**, kiểm tra nội dung file thực.
- **8:** **Không**. Unity allocator có thể giữ memory reserved để tái dùng. So Memory Profiler snapshots, Addressables refs, live Texture/Bundle/GameObject và trend qua workload lặp lại; kiểm tra browser process và OS memory pressure.

## 14. Những lỗi Web thường gặp và hướng xử lý

| Biểu hiện | Nguyên nhân có thể | Hành động ưu tiên |
| --- | --- | --- |
| Thanh Loading đứng lâu dù network hết tải | Giải nén, Wasm compile, asset initialize, heap growth | Browser Performance + Unity startup markers, tách network và init |
| Lỗi giải nén `.br`/`.gz` | Server/CDN thiếu hoặc sai Content-Encoding | Kiểm tra header theo extension build |
| Wasm streaming không hoạt động | MIME không phải `application/wasm` hoặc Decompression Fallback | Chỉnh Content-Type/loader policy |
| Game hoạt động khi mở local HTML ở máy này nhưng lỗi ở máy khác | `file://` chịu security restriction | Host qua localhost/HTTPS |
| Remote icon chỉ lỗi trên website | CDN khác origin không cho CORS | Xem Console/OPTIONS/Access-Control headers |
| UnityWebRequest error nhưng HTTP 200 | Browser đã chặn response CORS hoặc asset decode lỗi | Đọc browser Console và Unity logs |
| Web build dùng nhiều RAM ngay khi mở | Bootstrap `.data` lớn, heap initial cao, texture/reserve | Giảm boot content, đo memory peak, tuning heap theo thiết bị |
| Browser tab bị đóng khi tải Arena | Peak memory/quota/GPU pressure | Giảm asset, stream scene, kiểm thử thiết bị RAM thấp |
| Garbage Collector không thu hồi chuỗi tạm giữa loop | Cấp phát rất nhiều trong một frame | StringBuilder, reuse buffer, chia workload |
| Trình duyệt còn dùng RAM sau `Release` | Heap reserved/bundle shared/caches còn giữ | So object lifetime/count với browser memory |
| Warm load nhanh nhưng cold load rất chậm | Cache hit che latency hoặc startup quá lớn | Test profile sạch và network throttle |
| Reload vẫn tải lại toàn bộ | Cache disabled/evicted, URL hash đổi, no-store | Kiểm tra IndexedDB, HTTP caching và manifest |
| Sau cập nhật có bundle cũ/404 | Catalog CDN không đồng bộ, purge sai thứ tự | Atomic version deploy, giữ old content, invalidate có chiến lược |
| Browser private mode không lưu save | IndexedDB quota/privacy/eviction | Kiểm tra save readback, báo giới hạn, server sync nếu có |
| StreamingAssets `File.ReadAllText` không chạy | Web path là URL | Dùng `UnityWebRequest` |
| Socket TCP/UDP hoặc ping thất bại | Web sandbox không cho raw socket | Dùng browser-compatible networking API |
| Bật Web threads rồi CDN asset bị chặn | Thiếu COOP/COEP/CORP hoặc CORS policy | Kiểm tra cross-origin isolation và từng resource |
| Development nhanh/chậm khác Release | Instrumentation/exception/symbols khác | Đo riêng, xác minh trải nghiệm Release |

## 15. Tổng kết và tài liệu Unity chính thức

**Bản dựng Web phải được tối ưu đồng thời theo byte tải, bộ nhớ đỉnh, vòng đời nội dung và ràng buộc bảo mật trình duyệt**:

1. **Đo bốn thứ tách biệt:** transfer size, decoded data, Unity allocated/reserved và memory của browser/GPU.
2. **Giảm bootstrap:** chỉ giữ scene/UI/asset cần cho khởi động, tải Arena/cosmetic theo nhu cầu qua bundles/Addressables.
3. **Giữ heap và GC có headroom:** tránh cấp phát tạm cực lớn trong một frame, kiểm tra memory growth trên browser/mobile thực.
4. **Deploy HTTP đúng:** Brotli/gzip kèm Content-Encoding; Wasm đúng `application/wasm`; HTTPS, CORS và CDN cache policy phù hợp.
5. **Thiết kế cache đúng lifetime:** IndexedDB giúp giảm lượt tải sau, nhưng không thay `Addressables.Release` hoặc bảo đảm offline/save vĩnh viễn.
6. **Dự phòng lỗi mạng:** timeout, bounded retry, placeholder, báo lỗi rõ, kiểm tra catalog/bundle version và không nhầm CORS với HTTP error.
7. **Regression trên thiết bị thật:** test cold/warm, online/offline, nhiều browser, vòng mở/đóng scene và cập nhật bản mới trước phát hành.

### Tài liệu Unity chính thức

- [Unity 6 — Memory in Unity Web](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/memory)
- [Unity 6 — Cache behavior in Web](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/caching)
- [Unity 6 — Web networking](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/networking)
- [Unity 6 — Web Player settings](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/class-player-settings-web-gl)
- [Unity 6 — Deploy a Web application](https://docs.unity.com/en-us/engine/6000.3/manual/platform-specific/webgl/building-distribution/deploying)
- [Unity 6 — Web build output files](https://docs.unity.com/en-us/engine/6000.5/manual/platform-specific/webgl/building-distribution/building)
- [Unity 6 — StreamingAssets path](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/application/streamingassetspath)
- [Unity 6 — persistentDataPath on Web](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/application/persistentdatapath)
- [Unity 6 — Web threading support (version-specific)](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityeditor/playersettings/webgl/threadssupport)
- [Unity 6 — PlayerSettings.WebGL.dataCaching](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/playersettings/webgl/datacaching)
- [Unity 6 — AssetBundles runtime loading](https://docs.unity.com/en-us/engine/6000.0/manual/assets-and-media/assets-managing-runtime/assetbundles-section/asset-bundles-native)
