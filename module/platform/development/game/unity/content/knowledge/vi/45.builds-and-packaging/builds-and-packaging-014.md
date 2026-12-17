# Phục vụ bản Web đã nén rồi kiểm tra tiêu đề phản hồi, tải lần đầu và dữ liệu còn trong bộ nhớ đệm

Một bản Unity WebGL được xuất với **Compression Format = Brotli**. Khi tải lên máy chủ thử, file `Build/Game.wasm.br`, `Build/Game.framework.js.br` và `Build/Game.data.br` đều trả về HTTP `200 OK`, nhưng trình duyệt không khởi động game. Nguyên nhân có thể không phải C# gameplay: **byte được gửi là dữ liệu Brotli, trong khi HTTP response không khai báo `Content-Encoding: br`**. Với **Decompression Fallback tắt**, trình duyệt/Unity loader không có đường giải nén thay thế cho response bị khai báo sai. Sau khi sửa, người thử vẫn có thể thấy giao diện cũ vì cache giữ lại một tệp từ bản trước.

Bài thuộc chương **Build và đóng gói** của module **GAME_UNITY**: phát triển, build và phát hành game Unity dùng scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là thiết kế **một lần triển khai WebGL có thể kiểm chứng**: biết byte nào đang được phục vụ, header nào giúp trình duyệt giải mã đúng, cách làm sạch bộ nhớ đệm để thử cold load và cách bảo đảm khi đổi build người chơi không bị trộn asset mới – cũ.

Tình huống thực hành trong bài dùng mã **`kiem-thu-ban-dung`**, có **bản 41 → 42**. Bản 41 lưu **3 màn đã mở và 20 pha lê**; bản 42 bổ sung tùy chọn **giảm chuyển động**. Nhánh chính của bài là **WebGL Brotli, HTTP headers và cache**. Dữ liệu Android/iOS được nêu riêng khi đánh giá tổng thể release, **không cộng gộp thành chỉ số WebGL**.

> **Lưu ý:** ví dụ tên tệp, Nginx và API minh họa cần đối chiếu **Unity version**, chế độ WebGL Publishing Settings, artifact thực tế, CDN/reverse proxy và trình duyệt được hỗ trợ. Không khẳng định một cấu hình chỉ đúng với một bộ định tuyến hoặc một phiên bản Unity.

## 1. Mục tiêu học tập và tiêu chí đầu ra

Sau bài này, bạn có thể:

1. Phân biệt **nén asset khi build** với **nén response theo HTTP**.
2. Kiểm tra `Compression Format` và `Decompression Fallback` của Unity WebGL.
3. Gắn đúng `Content-Encoding` cho tệp **Brotli** và chọn `Content-Type` của **nội dung sau giải nén**.
4. Phân biệt lỗi HTTP `200` với việc browser **giải mã và chạy game thành công**.
5. Đọc request/response headers, body size, status, Initiator và error trong **DevTools Network/Console**.
6. Dùng **cold load**, **reload có cache**, **hard reload** và **cache mới** cho những câu hỏi kiểm thử khác nhau.
7. Thiết kế cache policy cho **HTML/loader/config** khác với **asset có tên bất biến theo nội dung**.
8. Xác minh không còn file bản **41** bị dùng khi chuyển sang bản **42**.
9. Thử ít nhất **hai trình duyệt**, ghi trước/sau thao tác người dùng đầu tiên đối với audio, keyboard, gamepad.
10. Đưa ra quyết định **PASS / FAIL / BLOCKED / NOT_TESTED** dựa trên bằng chứng, không dựa vào suy đoán.

## 2. Bốn thành phần của một Unity WebGL build

Một bản Unity WebGL thường gồm HTML trang vào, Unity loader JavaScript, JavaScript framework/runtime, WebAssembly và dữ liệu game. Tên tệp và phần mở rộng phụ thuộc phiên bản và cấu hình xuất bản.

~~~text
Web server / CDN
  ├── index.html
  ├── TemplateData/...
  └── Build/
       ├── Game.loader.js
       ├── Game.framework.js.br     (JavaScript đã nén Brotli)
       ├── Game.wasm.br             (WebAssembly đã nén Brotli)
       ├── Game.data.br             (Data/asset bundle đã nén Brotli)
       └── ... tệp khác tùy build
~~~

| Thành phần | Nội dung | Vai trò khi tải |
| --- | --- | --- |
| `index.html` | HTML chứa trang khởi động, tham chiếu loader/config | Entry point, chịu ảnh hưởng cache và deployment |
| `*.loader.js` | JavaScript điều phối Unity startup và asset URLs | Khởi tạo, tải các thành phần còn lại |
| `*.framework.js.br` | JS framework đã nén | Browser phải nhận byte JS sau giải nén |
| `*.wasm.br` | WebAssembly đã nén | Engine cần byte WASM hợp lệ |
| `*.data.br` | Dữ liệu runtime/asset đã nén | Cảnh, resources và nội dung liên quan |
| Các tệp `*.symbols.json`, stream assets, media... | Tùy build | Cần kiểm tra theo định dạng thực của từng file |

**Đừng suy định dạng từ một phần mở rộng duy nhất.** Artifact Unity có thể xuất `.gz`, `.br`, `.unityweb` hoặc các tệp không nén tùy lựa chọn. Khi thiết lập server, trước hết **liệt kê đúng artifacts của build đang triển khai**, không tái sử dụng cấu hình copy từ game khác.

## 3. Ba lớp cần thống nhất: byte, encoding và MIME

Máy chủ không chỉ phải trả file đúng tên. Nó phải mô tả **body response** chính xác để trình duyệt xử lý.

~~~mermaid
flowchart TD
    A[Artifact .wasm.br chứa bytes Brotli] --> B[HTTP response body]
    B --> C[Content-Encoding: br]
    C --> D[Browser giải nén]
    D --> E[Bytes WebAssembly]
    F[Content-Type: application/wasm] --> G[WASM loader / streaming compilation]
    E --> G
    G --> H[Unity runtime chạy]
~~~

- **Byte thực tế:** tệp đã được nén Brotli hay chưa.
- **`Content-Encoding`:** phép biến đổi trên body HTTP, ví dụ `br` hoặc `gzip`. Browser dùng thông tin này để **giải mã body** trước khi consumer xử lý.
- **`Content-Type`:** kiểu media của **nội dung sau khi giải mã**, ví dụ `application/wasm` cho WASM, `application/javascript` cho JS. Không đặt `Content-Type: application/brotli` cho WASM chỉ vì tên có đuôi `.br`.
- **`Content-Length`:** khi được gửi, thường phản ánh **số byte của HTTP representation đã nén**, không phải kích thước WASM sau giải nén.
- **`Vary: Accept-Encoding`:** quan trọng khi server/CDN chọn representation theo header request; giúp cache phân biệt những phản hồi phục vụ cho những khả năng mã hóa khác nhau.

### Bảng mapping thường gặp khi Compression Format = Brotli

| URL artifact thực tế | `Content-Encoding` | `Content-Type` | Mục đích |
| --- | --- | --- | --- |
| `Build/Game.wasm.br` | `br` | `application/wasm` | WASM |
| `Build/Game.framework.js.br` | `br` | `application/javascript` | JS framework |
| `Build/Game.data.br` | `br` | `application/octet-stream` | Unity data binary |
| `Build/Game.symbols.json.br` nếu có | `br` | `application/json` | JSON debug metadata |
| `Build/Game.loader.js` nếu chưa nén | *không có br* | `application/javascript` | Loader JS |
| `index.html` nếu chưa nén | *không có br* | `text/html; charset=utf-8` | Trang HTML |

**Bảng là bản đồ để kiểm tra, không phải lệnh tự thêm `br` cho mọi URL.** Nếu server trả file chưa nén, thêm `Content-Encoding: br` sẽ làm browser cố giải nén sai và gây lỗi. Ngược lại, nếu body thực sự Brotli mà thiếu header này, browser sẽ chuyển byte nén cho loader như dữ liệu gốc.

### Hai lỗi phải phân biệt

1. **Sai encoding:** body là Brotli, response thiếu `Content-Encoding: br` → byte chưa được trình duyệt giải nén đúng. Đây là dấu hiệu chính được cung cấp trong tình huống.
2. **Sai MIME:** body sau giải nén là WASM nhưng `Content-Type` lại là `application/octet-stream` → có thể làm đường **WebAssembly streaming compilation** thất bại hoặc phải fallback theo API/loader, tùy runtime; phải sửa MIME đúng, không dựa vào việc browser “có thể tự đoán”.

`200 OK` chỉ nói HTTP request thành công, **không chứng minh nội dung hoặc encoding đã hợp lệ**.

## 4. Unity Publishing Settings: nén khi build và giải nén dự phòng

Trong Unity Editor, chọn WebGL target và xem **Player Settings → Publishing Settings** (vị trí menu theo Unity version). Hai tùy chọn quan trọng:

| Tùy chọn | Chức năng | Ý nghĩa vận hành |
| --- | --- | --- |
| **Compression Format: Disabled** | Không đóng gói các build files bằng định dạng nén này | Ít phụ thuộc header giải nén nhưng tải nhiều byte hơn |
| **Compression Format: Gzip** | Tạo các artifacts Gzip ở cấu hình tương ứng | Cần response `Content-Encoding: gzip` khi dùng browser decompression |
| **Compression Format: Brotli** | Tạo các artifacts Brotli | Cần `Content-Encoding: br` từ server nếu không dùng fallback |
| **Decompression Fallback: Off** | Browser/server phải xử lý đúng native HTTP decompression | Tập trung cấu hình server và CDN |
| **Decompression Fallback: On** | Unity cung cấp cơ chế JS giải nén theo cấu hình build | Khác quy trình phát hành và tên artifacts, có chi phí khởi động |

**Không tự đổi `Decompression Fallback` sang On như một mẹo chữa server mà không rebuild và kiểm tra artifacts.** Khi bật fallback, Unity có thể sinh các tệp `.unityweb` và đường xử lý/headers khác; muốn dùng phải xây dựng lại gói và triển khai tương ứng. Nó không chứng minh `.br` cũ đã được phục vụ đúng và có thể tăng overhead.

### Chọn phương án nào?

- **Phương án A — native Brotli:** giữ build Brotli, fallback Off, cấu hình web server và CDN trả **đúng encoding, MIME**. Đây là nhánh được giao để sửa trong bài.
- **Phương án B — decompression fallback:** rebuild với tùy chọn fallback phù hợp, xác minh output/new loader và test performance/compatibility lại. Chỉ chọn khi hạ tầng không thể phục vụ native encoding đúng hoặc yêu cầu triển khai đặc thù.
- **Phương án C — nén ít hơn/không nén:** có thể dùng để chẩn đoán riêng trong môi trường QA nhưng không kết luận tốt hơn về chi phí tải người dùng nếu chưa đo network.

**Không kết hợp artifacts từ A và B trên cùng đường URL**. Loader/config nào phải tương ứng với nội dung đã build của chính nó.

## 5. Đường đi thực tế của response: origin, proxy, CDN, browser

Một server cấu hình đúng nhưng CDN sửa hoặc bỏ header vẫn gây lỗi cho người dùng.

~~~mermaid
flowchart LR
    A[Unity artifact .br] --> B[Origin web server]
    B --> C[Reverse proxy / CDN]
    C --> D[Browser]
    D --> E[Unity loader]
    B -. HTTP headers .-> C
    C -. Headers cuối .-> D
~~~

| Lớp | Cần xác minh |
| --- | --- |
| **Artifact store** | File nào được upload, hash và byte thực tế có đúng bản 42 không? |
| **Origin** | Path rewrite, MIME, Content-Encoding, 200/404, Content-Length |
| **Proxy/CDN** | Có strip/rewrite Content-Encoding, recompress, cache theo encoding/URL sai không? |
| **Browser cache/Service Worker** | Có giữ index/loader/JS/WASM/data bản 41 không? |
| **Unity loader** | URLs nào đã được tạo, tài nguyên nào fail, WASM/data version có đồng bộ không? |

**Lệnh gửi tới origin chỉ chứng minh origin**, không chứng minh public domain qua CDN. Hãy thực hiện probe ở **đúng URL người chơi dùng**; nếu cần, so với endpoint origin do nhóm vận hành cấp quyền để xác định layer gây sai.

### Cẩn trọng với thương lượng encoding

Browser hiện đại thường gửi `Accept-Encoding` có `br` khi dùng HTTPS. Điều đó **không tự khiến server thêm `Content-Encoding: br`**. Nếu server phục vụ trực tiếp `Game.wasm.br` như một static file, phải cấu hình mapping header; nếu hệ thống hỗ trợ content negotiation ở một URL không mang đuôi `.br`, cần `Vary: Accept-Encoding` và cách chọn representation đúng.

Không phục vụ Brotli cho một client không hỗ trợ giải mã; khi cần hỗ trợ client như vậy, cung cấp đường **Gzip/không nén hoặc build fallback** theo policy. Không chỉ thêm `Vary` rồi giả định máy khách sẽ tự giải nén.

## 6. Mẫu cấu hình Nginx cho static Brotli artifacts

Ví dụ **giản lược** dưới đây áp dụng khi Unity đã tạo `*.wasm.br`, `*.js.br` và `*.data.br`; Nginx đang phục vụ **chính file có đuôi .br**. Nó không chạy chức năng nén tự động và không thay thế cấu hình TLS/CDN/ngữ cảnh server thực tế.

~~~nginx
server {
    listen 443 ssl;
    server_name qa.example.invalid;
    root /srv/unity-web/42;

    # TLS certificate/config đầy đủ do hạ tầng quản lý.
    # index.html phải được revalidate khi deploy bản mới.
    location = / {
        try_files /index.html =404;
        add_header Cache-Control "no-cache, must-revalidate" always;
    }

    location = /index.html {
        add_header Cache-Control "no-cache, must-revalidate" always;
    }

    # Unity loader không fingerprint theo nội dung:
    # revalidate để tránh trỏ tới asset build cũ.
    location ~* \.loader\.js$ {
        default_type application/javascript;
        add_header Cache-Control "no-cache, must-revalidate" always;
    }

    # Các .br response mang MIME của payload sau giải nén.
    location ~* \.wasm\.br$ {
        default_type application/wasm;
        add_header Content-Encoding br always;
        add_header Vary Accept-Encoding always;
        add_header Cache-Control "no-cache, must-revalidate" always;
    }

    location ~* \.js\.br$ {
        default_type application/javascript;
        add_header Content-Encoding br always;
        add_header Vary Accept-Encoding always;
        add_header Cache-Control "no-cache, must-revalidate" always;
    }

    location ~* \.data\.br$ {
        default_type application/octet-stream;
        add_header Content-Encoding br always;
        add_header Vary Accept-Encoding always;
        add_header Cache-Control "no-cache, must-revalidate" always;
    }
}
~~~

### Đọc cấu hình đúng cách

1. `root /srv/unity-web/42` là đường dẫn **minh họa**, không phải đường dẫn đã tạo/được phép trong workspace.
2. `default_type` đặt kiểu MIME khi file `.br` chưa có mapping khác; hãy xác minh header cuối từ Nginx vì cấu hình `types` của server có thể ảnh hưởng.
3. `add_header ... always` giúp thêm header ở một số status khác; tuy nhiên lỗi/redirect/chuyển route khác phải được kiểm tra riêng.
4. Các rule minh họa đang dùng **`no-cache, must-revalidate` cho cả artifacts** để tránh stale khi tên file bị tái sử dụng giữa bản 41/42. **Không tối ưu cuối cùng** nếu asset đã fingerprint. Khi mọi artifact có URL bất biến, có thể chọn cache lâu hơn.
5. Nếu `Game.symbols.json.br` hoặc loại file nén khác tồn tại, bổ sung mapping MIME riêng. Không ép JSON thành `application/javascript`.
6. Nginx `add_header` trong từng `location` có thể thay đổi cách kế thừa headers ở cấp server. Các security headers khác, ví dụ `X-Content-Type-Options: nosniff`, cần được cấu hình và kiểm tra **trên phản hồi cuối**.
7. Trước rollout, validate configuration bằng công cụ hạ tầng và quy trình review của đội. Không thay cấu hình production trực tiếp chỉ vì ví dụ chạy được ở QA.

### Khi cache theo URL bất biến

Nếu đường dẫn đã version hóa/fingerprint, ví dụ `/releases/42/Build/....wasm.br` và bản 42 **không bao giờ bị ghi đè ở cùng URL**, có thể đặt cache lâu:

~~~text
Cache-Control: public, max-age=31536000, immutable
~~~

Chỉ dùng ở **các artifact thật sự immutable**, được phép public caching, và sau khi kiểm tra đường đi không tái sử dụng URL cho nội dung khác. **HTML/manifest/loader chọn release mới** cần TTL ngắn hoặc revalidation phù hợp. Không dùng cache 1 năm cho `index.html` đang bị ghi đè mỗi bản.

## 7. Apache, object storage và CDN: cùng hợp đồng, cấu hình khác

Không phải dự án nào cũng dùng Nginx. Quy tắc HTTP vẫn giống nhau:

| Hệ phân phối | Việc cần cấu hình | Rủi ro |
| --- | --- | --- |
| **Apache HTTP Server** | `AddType` theo extension/phân loại và `Header set Content-Encoding` đúng cho tệp đã nén | MIME mapping sai với `*.wasm.br` |
| **Static object storage** | Upload object kèm `Content-Type` và `Content-Encoding` metadata | Object đã upload nhưng metadata sai, sửa file không sửa metadata |
| **CDN** | Preserve/rewrite headers và cache theo chính sách, phân biệt encoded representations | Edge tiếp tục trả B41 hoặc xóa `br` |
| **Reverse proxy** | Không double-compress/double-decompress; forward header hợp lệ | Body không khớp header |
| **Dev server** | Có thể có default MIME/encoding khác production | Editor/localhost PASS nhưng public FAIL |

**Đừng sao chép một đoạn `.htaccess`/Nginx vào hệ khác rồi kỳ vọng mapping tự tương đương.** Kiểm tra **status + response headers + actual bytes + browser loader** sau toàn bộ chuỗi phân phối.

### Khi origin lưu sẵn `.br`

Nếu public URL `Game.wasm.br` trỏ thẳng tới file nén sẵn, server **không cần nén lại**. Điều cần làm là mô tả đúng encoding và nội dung. Một proxy bật dynamic Brotli trên file đã Brotli nhưng không hiểu trạng thái có thể dẫn tới **double encoding** hoặc xử lý lệch; phải kiểm tra đường origin → edge.

## 8. Kiểm tra HTTP response bằng command và DevTools

Dùng **đúng public URL** mà trang game đang gọi. Các lệnh sau phục vụ **minh họa thao tác QA**, không chạy trong bài học và không có bằng chứng về server thật.

### PowerShell/Windows: dùng curl.exe

~~~powershell
# Dùng curl.exe để tránh alias curl cũ của Windows PowerShell.
# -D - in response headers; -o NUL bỏ nội dung tải.
# Có thể dùng GET để tránh khác biệt HEAD/GET ở proxy.
curl.exe -sS -D - -o NUL ^
  -H "Accept-Encoding: br" ^
  "https://qa.example.invalid/Build/Game.wasm.br"
~~~

Trong PowerShell 5.1, ký tự nối dòng `^` thuộc **cmd.exe**, không phải PowerShell. Nếu chạy ngay trong **PowerShell**, viết trên **một dòng** hoặc dùng backtick PowerShell (nhưng không cần thiết ở ví dụ). Lệnh tương đương PowerShell trên một dòng:

~~~powershell
curl.exe -sS -D - -o NUL -H "Accept-Encoding: br" "https://qa.example.invalid/Build/Game.wasm.br"
~~~

Ví dụ output mong đợi sau sửa:

~~~http
HTTP/2 200
content-type: application/wasm
content-encoding: br
vary: Accept-Encoding
cache-control: no-cache, must-revalidate
content-length: 2480000
~~~

`2480000` là **kích thước giả định**, không phải số đo của build 42. Header names không phân biệt chữ hoa/thường. Trong một số cấu hình HTTP/2, số/kiểu response headers có thể khác; chỉ so các điều kiện hợp đồng cần thiết.

### Không lạm dụng HEAD

`curl.exe -I` dùng **HEAD request**, có thể đi qua code path khác với GET ở proxy/server. Test bằng GET qua `-D - -o NUL` để thấy metadata của đường tải thực tế; với file lớn, lệnh vẫn tải body rồi bỏ, nên lưu ý traffic. Khi cần kiểm tra giải nén, sử dụng công cụ có **Brotli support**:

~~~powershell
# curl --compressed tự thương lượng hỗ trợ encoding của bản curl.
# Nếu curl được build thiếu Brotli, nó không phải công cụ
# xác nhận native br decoding trên browser.
curl.exe --compressed -sS -D - -o NUL "https://qa.example.invalid/Build/Game.wasm.br"
~~~

Công cụ command-line chỉ là **bằng chứng HTTP phụ**. Trình duyệt thật vẫn phải chứng minh Unity loader có thể parse/instantiate WASM, nạp data và vào scene.

### Trong DevTools

1. Mở **Network** trước khi điều hướng, bật **Preserve log** khi cần theo dõi chuyển trang/redirect.
2. Chọn request `Game.wasm.br`, `Game.framework.js.br`, `Game.data.br`: ghi URL, status, `Content-Encoding`, `Content-Type`, `Cache-Control`, `ETag`, transferred size và initiator.
3. Mở **Console** để xem lỗi giải nén, parse JS, WASM compile, 404, CORS hoặc MIME.
4. So **Request Headers** (đặc biệt `Accept-Encoding`) với **Response Headers**.
5. Kiểm tra response đến từ **Network / disk cache / memory cache / Service Worker**, không chỉ nhìn status `200`.
6. Ghi **build marker** trong HTML/loader/game để chứng minh đã nhận đúng bản 42.
7. Thử tiếp tục vào gameplay scene, đợi loading hoàn tất; không tính “HTML hiện loader” là cold-load PASS.

### Kết quả nào là đủ?

Một ảnh chụp `200 OK` **không đủ**. Tối thiểu cần **đúng headers + đúng bytes/response format + game vào scene + đúng build marker + không còn lỗi WebGL trong Console**.

## 9. Xác nhận byte thực và MIME, không suy từ tên file

Hai câu hỏi độc lập:

1. **File upload là gì?** `.wasm.br` có thực sự được nén bằng Brotli và sau giải nén chứa WebAssembly?
2. **Server đang phát gì?** Public response có body tương ứng, `Content-Encoding: br` và `Content-Type: application/wasm` không?

### Kiểm tra ở nơi có quyền truy cập artifact

Với file local từ bản Unity build, công cụ Brotli có thể thử tính hợp lệ trước khi upload. Ví dụ:

~~~text
brotli --test Build/Game.wasm.br
~~~

Lệnh cần công cụ Brotli được cài đặt. Nó chỉ xác minh stream Brotli **không lỗi định dạng**, chưa chứng minh byte sau giải nén là WASM, hay build phù hợp với loader. Khi cần kiểm tra sâu, giải nén tệp ở **môi trường QA** rồi so hash/cấu trúc/format theo công cụ tin cậy.

### Nhận diện WebAssembly

WASM binary có magic bytes định danh (bốn byte đầu):

~~~text
00 61 73 6D   # "\0asm"
~~~

Sau khi giải nén đúng, đó là một dấu hiệu **WASM binary**, nhưng vẫn chưa xác nhận hoàn toàn module có thể instantiate hoặc có đúng version. Test thực bằng browser là bắt buộc.

### Khi MIME bị sai

- `application/wasm` dùng cho dữ liệu WASM sau giải nén.
- `application/javascript` dùng cho JS framework/loader.
- `application/octet-stream` thông dụng cho Unity binary `.data`.
- `application/json` cho JSON nếu file đó có thật.
- `text/html` cho entry HTML; **không để server fallback 404 thành HTML với status 200** ở URL WASM — file sai nhưng response vẫn “thành công”.

**Không bật content sniffing như giải pháp thay MIME đúng**. Với bảo mật và tính nhất quán, nên phục vụ MIME chính xác và kiểm tra dưới header `X-Content-Type-Options: nosniff` nếu hạ tầng sử dụng.

## 10. Phân biệt tải lần đầu, reload và cache cũ

Từ góc nhìn QA, các hành vi này trả lời các câu hỏi khác nhau:

| Kiểu tải | Điều muốn biết | Cạm bẫy |
| --- | --- | --- |
| **Cold load – cache rỗng** | Build 42 chạy khi khách chưa có asset nào | Cache Service Worker/Cache Storage chưa thật sạch |
| **Normal reload – cache còn** | Trình duyệt chọn sử dụng cache/revalidation như người chơi thật | Không phát hiện B41 stale nếu không kiểm tra marker |
| **Hard reload/Disable cache** | Origin hiện tại có chạy khi bypass HTTP cache không | Có thể che lỗi cache production |
| **Fresh browser profile/private test** | Kết quả không bị dữ liệu phiên trước tác động | Private/incognito không tự chứng minh không có CDN cache |
| **Upgrade browser session B41 → B42** | Tải HTML/config mới và đúng assets B42 | HTML mới nhưng JS/WASM/data cũ |

**Đừng dùng “Disable cache” suốt bài thử rồi tuyên bố cache policy đã PASS.** Việc tắt cache hữu ích để cô lập lỗi origin, nhưng phải có một lượt **bật cache bình thường** để kiểm tra update thực tế.

### Cache có nhiều tầng

~~~text
Browser HTTP cache
  ├── Memory cache / Disk cache
  ├── Service Worker + Cache Storage (nếu app dùng)
  ├── HTTP conditional request (ETag / 304)
  └── Browser navigation state

CDN cache
  ├── Edge object và thời hạn TTL
  └── Vary: Accept-Encoding / cache key

Origin storage
  ├── HTML + loader version
  └── JS/WASM/data artifacts
~~~

Một request trong DevTools ghi `304 Not Modified` **không tự là lỗi**: nếu đã revalidate và entity thực không thay đổi, đó là hành vi hợp lệ. Lỗi là **tệp B41 được dùng cho B42** do URL/ETag/TTL/Service Worker/deployment sai.

## 11. Chính sách cache cho bản Web nhiều phiên bản

### Nhóm “entry chọn bản đang phát hành”

Gồm `index.html`, loader/config/manifest nào **có thể đổi ở cùng URL** khi chuyển từ 41 sang 42.

Chính sách gợi ý:

~~~http
Cache-Control: no-cache, must-revalidate
~~~

`no-cache` **không có nghĩa cấm lưu**; nó yêu cầu cache revalidate trước khi sử dụng. Nếu muốn cấm lưu trong trường hợp thật sự cần, có thể dùng `no-store` nhưng cần cân nhắc performance/privacy và không mặc định là tối ưu.

### Nhóm asset bất biến theo URL

Ví dụ publish bản 42 tại đường `/releases/42/Build/...` và **không ghi đè** artifact ở URL này; hoặc tên có content hash đủ mạnh.

Chính sách gợi ý:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

**Chỉ dùng `immutable` khi URL không bao giờ bị dùng lại cho nội dung khác.** Tên `Build/Game.wasm.br` giống nhau ở B41/B42 **không tự bất biến**, dù hai file đều là WASM nén Brotli.

### Sơ đồ update an toàn

~~~mermaid
flowchart TD
    A[Upload toàn bộ artifacts của B42 vào URL riêng] --> B[Kiểm tra hash + response headers]
    B --> C[Kiểm tra B42 chạy qua URL riêng]
    C --> D[Publish index/loader manifest trỏ đến B42]
    D --> E[Revalidate entry / CDN invalidation khi cần]
    E --> F[Kiểm thử session đang có cache B41]
    F --> G{Có file B41 bị dùng cho B42?}
    G -- Có --> H[Block rollout, sửa cache/deployment]
    G -- Không --> I[Cho rollout theo kế hoạch]
~~~

**Thứ tự quan trọng:** upload assets trước, đổi entry cuối để tránh khoảng thời gian HTML bản 42 trỏ tới file chưa tồn tại. Khi có Service Worker, phải thiết kế **versioning và update lifecycle riêng**, không mặc định HTTP `Cache-Control` sẽ kiểm soát cả Cache Storage.

### Không “xóa mọi cache” để sửa lâu dài

Purge CDN có thể là bước khẩn cấp, nhưng bản sửa lâu dài phải làm rõ URL/version/TTL và chính sách triển khai. Nếu deploy sau lại ghi đè file `Game.wasm.br` cùng URL với `max-age=31536000, immutable`, lỗi sẽ quay lại.

## 12. Bằng chứng rằng bản 42 đang chạy

Dù trang HTML ghi `version 42`, trình duyệt vẫn có thể tải `framework.js.br` hoặc `data.br` cũ từ cache. Cần **liên kết bản được hiển thị với chính artifacts**.

### Bộ nhận diện phát hành

| Trường | Vai trò |
| --- | --- |
| Release ID `42` | Đánh dấu phiên bản nghiệp vụ, khác với bộ asset cụ thể |
| Git commit/build pipeline ID | Truy vết nguồn đã build |
| Asset manifest hashes | Xác nhận `wasm`, `framework.js`, `data` đúng gói |
| Loader/config version | Chọn đúng artifacts cho release |
| Deploy timestamp và CDN invalidation event | Điều tra chậm propagation |
| Browser/OS/Device ID của QA | Tái lập lỗi |
| Response `ETag`/`Last-Modified` | Phụ trợ phân tích revalidation |
| Unity runtime build marker | Đối chiếu game đã khởi động đúng bản |

### Ví dụ ghi build marker trong Unity

~~~csharp
using UnityEngine;

public sealed class WebBuildIdentity : MonoBehaviour
{
    // Giá trị này do pipeline/release profile gán khi build.
    [SerializeField] private string releaseId = "42";
    [SerializeField] private string buildCommit = "<build-commit>";

    private void Start()
    {
        Debug.Log(
            "[WEB_RELEASE] release=" + releaseId +
            " commit=" + buildCommit +
            " unityVersion=" + Application.unityVersion +
            " appVersion=" + Application.version +
            " platform=" + Application.platform);
    }
}
~~~

**Mã minh họa không tự đồng bộ release ID:** pipeline thực phải đưa đúng build ID/commit và kiểm tra đó là dữ liệu của artifact hiện hành. Không hard-code `42` rồi để nguyên qua nhiều bản, vì khi ấy log có thể “nói” 42 trong một file cũ.

### Kết quả reload cần nêu

- HTML/loader/config được kiểm tra lại hoặc trỏ tới versioned URL đúng.
- B42 WASM/JS/data đều được lấy từ B42 hoặc từ cache **chỉ khi hashes đúng B42**.
- B41 assets có thể còn **nằm trong storage** nhưng **không được sử dụng để chạy B42**. Không bắt buộc xóa tất cả byte B41 khỏi disk nếu nó không bị tham chiếu.
- UI và bản build marker thể hiện 42, tính năng **giảm chuyển động** có trong game khi được bật.
- Nếu còn B41 trong request log, kiểm tra đó là **session B41 vẫn đang chạy** hay là B42 đã tham chiếu nhầm. Không tính session cũ đang active là lỗi update nếu policy cho phép kết thúc phiên cũ; phải ghi rõ phạm vi test.

## 13. Hai trình duyệt: ma trận lạnh, nóng và cập nhật

Tình huống `kiem-thu-ban-dung` yêu cầu **thử hai trình duyệt**, mỗi trình duyệt phải được kiểm tra từ cache rỗng và tải lại. Gọi tạm là **Browser X** và **Browser Y**; tên/version được ghi lúc QA thực hiện, không tự giả định Chrome và Firefox đã được chạy.

| Lượt | Cache/browser state | Build cần thấy | Điều kiểm tra |
| --- | --- | --- | --- |
| X1 | Browser X profile sạch/empty cache | 42 | Cold load, headers, game vào scene |
| X2 | Browser X reload bình thường | 42 | Revalidation/cache hit hợp lệ, không lỗi |
| X3 | Browser X đã dùng B41 rồi deploy B42 | 42 sau cập nhật | Không dùng WASM/JS/data B41 cho B42 |
| Y1 | Browser Y cache sạch | 42 | Cold load, headers, game vào scene |
| Y2 | Browser Y reload bình thường | 42 | Không stale, UI/input/audio ổn |
| Y3 | Browser Y đã dùng B41 rồi deploy B42 | 42 sau cập nhật | Service Worker/CDN/browser cache không giữ sai |

**Đối với X3/Y3, phải chuẩn bị trạng thái B41 trước khi đưa B42 lên**. Không thể thử “cache cũ” bằng cách mới cài browser sau khi B42 đã xuất hiện. Trong môi trường QA có thể dùng URL/hosting staging với cùng đường public được kiểm soát để thực hiện phép thử tuần tự.

### Bằng chứng cho từng lượt

- Browser name/version, OS, device QA ID, cache state và test timestamp.
- Network HAR/screenshot thể hiện URL/header của WASM/JS/data; không kèm session token/cookie.
- Console errors (nếu có), Unity release/build marker, thời điểm loader hoàn tất.
- **Transferred bytes**, cache source và tải lần đầu nếu công cụ hỗ trợ.
- Trạng thái input/audio trước và sau thao tác đầu tiên.
- Khi reload, ghi liệu network request đã là `200`, `304`, cache, Service Worker hay CDN; so với artifact hash.
- Khi fail, ghi tầng lỗi: HTTP, decompress, MIME, WASM compile, asset loading, Unity runtime hay gameplay.

**Mỗi Browser có ít nhất một cold load và một reload**. Nếu chỉ dùng hard reload/disable cache, chưa đủ để khẳng định cache policy qua bản 41→42.

## 14. Đo cold load và tách khỏi hiệu năng gameplay

**Cold load** đo từ điều hướng bắt đầu đến khi game thực sự sẵn sàng cho người chơi, không chỉ `DOMContentLoaded` của trang HTML.

### Những mốc nên ghi

~~~text
Navigation start
  ↓
HTML/loader downloaded
  ↓
JS framework + WASM + data downloaded
  ↓
Decompression / WebAssembly initialization
  ↓
Unity splash / first scene initialized
  ↓
Menu interactive / first input accepted
~~~

| Metric | Mục đích | Điều kiện đo |
| --- | --- | --- |
| **Transfer size** | Số byte tải qua network | Cold profile, CDN region và browser rõ |
| **Download duration** | Network throughput/latency | Đường mạng/giới hạn tương đương |
| **WASM compile/init time** | Startup cost phía client | Thiết bị, browser, CPU và phiên bản |
| **Time-to-interactive** | Người chơi thực sự có thể thao tác | Định nghĩa marker cụ thể trong game |
| **Console warnings/errors** | MIME, format, API, security | Gắn log với request bị lỗi |
| **Frame time sau startup** | Hiệu năng gameplay | Đo tách khỏi download/compile |

Không cộng thời gian tải hoặc p95 frame time của Android/iOS vào “Web cold load”; đây là **hai nhóm đo khác nhau**. Nếu muốn so hai browser, giữ **network conditions, thiết bị/sức mạnh CPU, build và scene** rõ ràng; các trình duyệt khác nhau có cache và chính sách tối ưu riêng.

### Tại sao phải thử cả lần tải thứ hai?

Một bản Web có thể cold load chạy được, nhưng khi reload:

- Cache giữ HTML B41, trỏ tới assets không còn.
- Cache dùng framework.js B41 với WASM B42 gây lỗi khởi tạo.
- CDN giữ response thiếu `Content-Encoding` trong cache dù origin đã sửa.
- Service Worker dùng chiến lược cache-first không cập nhật.
- Cache key không phân biệt encoding, trả response không phù hợp.

**Do đó cold PASS không đồng nghĩa warm/update PASS.**

## 15. Audio, keyboard, gamepad và hành động đầu tiên

Trong browser, một số API cần **user gesture**, cửa sổ được focus hoặc quyền truy cập. Không nên nhầm lỗi “âm thanh chưa phát trước khi người dùng click” với lỗi Brotli, cũng không coi âm thanh phát sau click là bằng chứng rằng tất cả asset build đúng.

### Quy trình quan sát

| Giai đoạn | Audio | Keyboard | Gamepad |
| --- | --- | --- | --- |
| **Trước thao tác đầu tiên** | Ghi có bị chính sách autoplay chặn hay đang muted | Ghi focus trang/canvas, phím có bị browser xử lý | Ghi thiết bị nhận diện, trạng thái kết nối theo browser |
| **Click/tap bắt đầu** | Tạo gesture để resume audio theo policy game | Đưa focus vào canvas/interactive element | Nếu cần, nhấn một nút trên tay cầm để browser nhận |
| **Sau thao tác đầu tiên** | Thử nhạc, SFX, mute, resume | Thử input menu/gameplay, repeat/focus | Thử điều hướng, mapping và unplug/replug |
| **Sau reload** | Kiểm tra unlock state theo chính sách browser | Focus có được trả lại đúng không | Có bị mất kết nối/ownership không |

**Không khẳng định gamepad sẽ nhận diện ngay khi load trang**: nhiều browser yêu cầu người dùng tương tác với gamepad trước khi xuất hiện trong Gamepad API. Với keyboard, kiểm tra focus trên canvas, shortcut của browser, trường nhập và pointer lock nếu game dùng.

### Liên hệ bản 42 và giảm chuyển động

Bản 42 thêm tùy chọn **giảm chuyển động**. Với bản Web, kiểm tra:

1. Toggle có xuất hiện và hoạt động ở B42, không xuất hiện nhầm do cache B41.
2. Hiệu ứng camera shake/screen transitions/animation được giảm **đúng tính năng đã mô tả**, không chỉ đổi nhãn UI.
3. Input vẫn dùng được khi toggle; không làm kẹt focus sau refresh.
4. Cài mới có default phù hợp; nếu có lưu cài đặt trong browser storage, reload vẫn giữ được theo policy.
5. Nếu người dùng đã dùng B41 trong browser, sau B42 các cài đặt cũ được migrate/đọc an toàn, không bịa rằng browser storage giống cơ chế save native mobile.

## 16. Phân loại lỗi và tìm nguyên nhân theo tầng

| Triệu chứng | Điều cần kiểm tra trước | Không nên kết luận vội |
| --- | --- | --- |
| `200 OK` nhưng JS parse lỗi ký tự lạ | Body là Brotli nhưng `Content-Encoding` thiếu/sai | “C# gameplay bug” |
| WASM streaming compile lỗi | `Content-Type: application/wasm`, byte sau decode, loader/runtime | “Bật/tắt WebAssembly trong Unity là đủ” |
| Browser tải HTML cho URL `.wasm.br` | Rewrite/SPA fallback sai hoặc file 404 che bằng HTTP200 | “File WASM hỏng” |
| Build mới vẫn thấy menu cũ | HTML/loader/asset/CDN/Service Worker cache | “Unity không rebuild” khi chưa kiểm hash |
| Chỉ Browser X lỗi | Headers thật, cache state, browser version, policy | “Browser Y PASS nghĩa X không cần hỗ trợ” |
| Lỗi chỉ sau reload | Conditional GET/ETag/TTL/version URL | “Cache tốt vì 304” |
| Audio im trước click | Autoplay policy, volume/mute, user gesture | “Brotli hoặc asset load fail” |
| Keyboard không chạy | Canvas focus, browser shortcut/input capture | “Netcode không nhận input” |
| Gamepad không hiện | User gesture, mapping, browser support, cable/Bluetooth | “Tay cầm không được hỗ trợ trên mọi OS” |
| Trang game chạy nhưng hiện scene B41 | Runtime build ID và asset hashes | “index.html 42 nên game chắc là 42” |

### Thứ tự điều tra khuyến nghị

1. **Xác minh artifact**: hash/tên/format của file do Unity build.
2. **HTTP headers và body public**: đúng `Content-Encoding` và `Content-Type`.
3. **Browser cold load**: có khởi động game và vào scene được không?
4. **Browser warm reload**: có dùng lại cache hợp lệ không?
5. **B41 → B42 cache update**: HTML/loader/WASM/JS/data có đồng bộ không?
6. **Runtime & UI**: audio, keyboard, gamepad và reduced-motion option có hoạt động?
7. **Monitoring/rollout**: có lỗi khác chỉ xuất hiện sau CDN propagation hay dưới traffic thật?

Đừng đổi nhiều yếu tố cùng một lúc (nén, cache, loader, CDN routing) rồi tuyên bố biết nguyên nhân. Sửa trước **header thiếu `br`**, kiểm tra MIME, sau đó xác minh cache/versioning như một nhánh độc lập.

## 17. C# policy test: mapping MIME không dựa vào dấu .br cuối

Có thể tách quy tắc đặt `Content-Type` thành một hàm **thuần C#**, để test contract trong pipeline hạ tầng. Đây **không phải code chạy bên trong WebGL Player để sửa server**.

### WebCompressedAssetPolicy.cs

~~~csharp
using System;

public static class WebCompressedAssetPolicy
{
    // Tập trung vào các tệp phổ biến của bài thực hành.
    // Không thay thế kiểm tra actual output của Unity.
    public static string ExpectedMime(string artifactPath)
    {
        if (string.IsNullOrWhiteSpace(artifactPath))
            throw new ArgumentException("Empty artifact path.");

        string clean = artifactPath.Split('?')[0];

        if (clean.EndsWith(".wasm.br",
            StringComparison.OrdinalIgnoreCase))
            return "application/wasm";

        if (clean.EndsWith(".js.br",
            StringComparison.OrdinalIgnoreCase))
            return "application/javascript";

        if (clean.EndsWith(".data.br",
            StringComparison.OrdinalIgnoreCase))
            return "application/octet-stream";

        if (clean.EndsWith(".json.br",
            StringComparison.OrdinalIgnoreCase))
            return "application/json";

        throw new NotSupportedException(
            "Định dạng không nằm trong policy mẫu.");
    }

    public static bool HasCorrectBrotliHeaders(
        string artifactPath,
        string contentType,
        string contentEncoding)
    {
        if (!string.Equals(contentEncoding?.Trim(),
            "br", StringComparison.OrdinalIgnoreCase))
            return false;

        // Content-Type có thể có thêm parameters; với các
        // kiểu binary ở đây nên đối chiếu media type chính.
        string mime = (contentType ?? "").Split(';')[0].Trim();

        return string.Equals(
            mime,
            ExpectedMime(artifactPath),
            StringComparison.OrdinalIgnoreCase);
    }
}
~~~

### NUnit EditMode / .NET tests

~~~csharp
using NUnit.Framework;

public sealed class WebCompressedAssetPolicyTests
{
    [Test]
    public void WasmBrotli_NeedsEncodingAndWasmMime()
    {
        Assert.IsTrue(
            WebCompressedAssetPolicy.HasCorrectBrotliHeaders(
                "Build/Game.wasm.br",
                "application/wasm",
                "br"));

        Assert.IsFalse(
            WebCompressedAssetPolicy.HasCorrectBrotliHeaders(
                "Build/Game.wasm.br",
                "application/wasm",
                "")); // Tình huống server hiện tại.
    }

    [Test]
    public void FrameworkJavascript_NeedsJsMime()
    {
        Assert.IsTrue(
            WebCompressedAssetPolicy.HasCorrectBrotliHeaders(
                "Build/Game.framework.js.br",
                "application/javascript",
                "br"));

        Assert.IsFalse(
            WebCompressedAssetPolicy.HasCorrectBrotliHeaders(
                "Build/Game.framework.js.br",
                "application/octet-stream",
                "br"));
    }

    [Test]
    public void BinaryData_NeedsOctetStream()
    {
        Assert.IsTrue(
            WebCompressedAssetPolicy.HasCorrectBrotliHeaders(
                "Build/Game.data.br",
                "application/octet-stream",
                "br"));
    }
}
~~~

**Giới hạn rất quan trọng:** test này xác nhận **policy với string input**, không tạo HTTP request, không kiểm chứng CDN và không giải nén byte. Một server trả chính xác header nhưng gửi file hỏng vẫn **FAIL** trên browser. Với production, bổ sung integration smoke test đo **GET qua URL công khai**, so artifact hash và chạy game trong browser mục tiêu.

## 18. Ma trận release gates: không trộn Web với mobile

Tình huống `kiem-thu-ban-dung` còn chứa dữ liệu ba thiết bị native của bản 41 → 42. Đây là **nhánh quyết định phát hành riêng**; bài WebGL không được biến các thông số ấy thành “FPS WebGL”.

### Kết quả native được cung cấp (số giả lập)

| Máy | Frame P95 phút đầu → phút 20 | Bộ nhớ đỉnh | Nâng cấp từ bản 41 |
| --- | --- | ---: | --- |
| Android A | **26 → 31 ms** | **640 MB** | Giữ **3 màn và 20 pha lê** |
| Android B | **30 → 46 ms** | **920 MB** | Giữ **3 màn và 20 pha lê** |
| iOS C | **21 → 27 ms** | **700 MB** | Giữ **3 màn nhưng chỉ còn 10 pha lê** |

**Ngưỡng của bài tập:** frame time P95 **không quá 33,3 ms**, bộ nhớ đỉnh **không quá 800 MB**, **không mất tiến trình**.

| Máy | P95 phút 20 | Memory | Save sau nâng cấp | Kết luận dữ liệu mẫu |
| --- | --- | --- | --- | --- |
| **A** | **31 ≤ 33,3** PASS | **640 ≤ 800** PASS | 3 màn, 20 pha lê PASS | **PASS ba điều kiện trong bảng** |
| **B** | **46 > 33,3** FAIL | **920 > 800** FAIL | 3 màn, 20 pha lê PASS | **FAIL hiệu năng và bộ nhớ** |
| **C** | **27 ≤ 33,3** PASS | **700 ≤ 800** PASS | Chỉ 10/20 pha lê FAIL | **FAIL giữ tiến trình** |

**Không kết luận A đạt toàn bộ release certification** chỉ từ ba điều kiện bảng: còn cần fresh install, UI orientation/safe area, background giữa load scene, tùy chọn giảm chuyển động và logs. B và C cần retest đúng vấn đề; **tạm dừng mở rộng rollout** theo dữ kiện tình huống.

### Những chứng cứ native không thay cho Web

- **Android:** cần merged `AndroidManifest.xml` cuối, Gradle build variant, install/update logs. Không suy từ một file manifest nguồn chưa merge.
- **iOS:** cần bundle identifier, cấu hình signing trong Xcode project, logs khởi động trên thiết bị. Không đưa private key hoặc signing secret vào báo cáo.
- **B:** P95 tăng 30 → 46 ms từ phút đầu đến phút 20; **không quy lỗi cho nhiệt độ chỉ vì frame time tăng**. Ghi trạng thái thermal do thiết bị báo **nếu có**, rồi cô lập CPU/GPU/bộ nhớ/cảnh/độ sáng/nguồn điện.
- **C:** chạy lại **tuyến nâng cấp từ bản sao hồ sơ gốc 41** có 3 màn và 20 pha lê; kiểm tra migration và save semantics, không dùng trạng thái đã bị mất pha lê làm baseline.
- **A/B/C:** các thao tác cài mới và nâng cấp là **hai tuyến độc lập**. Với fresh install, không kỳ vọng có hồ sơ 41 cũ; với nâng cấp, không uninstall giữa hai bản.

Không lấy bất kỳ P95/memory nào ở bảng này làm phép đo của **hai Web browsers**, vì bài không cung cấp dữ liệu Web frame time/memory.

## 19. Thực hành chính: sửa Web Brotli rồi thử cache bản 41 → 42

**Mã tình huống: `kiem-thu-ban-dung`.** Bản 41 có tiến trình mẫu **3 màn đã mở, 20 pha lê**; bản 42 thêm **tùy chọn giảm chuyển động**. Máy chủ thử đang phục vụ **Unity WebGL Brotli** nhưng **thiếu `Content-Encoding`** và bản build **không bật `Decompression Fallback`**. Hai trình duyệt phải được chạy từ **cache rỗng**, rồi tải lại; sau đó thử đường sử dụng cache từ bản 41 khi triển khai bản 42.

### Phần A — Chuẩn bị và kiểm tra artifacts

1. Ghi **Unity Editor version**, WebGL build profile, `Compression Format`, `Decompression Fallback`, release ID, build ID/commit và ngày deploy.
2. Xác nhận B42 có tính năng **giảm chuyển động** được đưa vào UI và gameplay; không dùng một file B41 đổi tên thành B42.
3. Kiểm tra artifacts thực có `*.wasm.br`, `*.framework.js.br`, `*.data.br` hay format khác. **Không giả định** đúng ba file nếu build tạo thêm.
4. Với mỗi artifact, ghi relative path, byte length và hash từ pipeline hoặc công cụ được ủy quyền.
5. Kiểm tra Brotli stream với công cụ tương thích; khi cần, xác minh WASM sau giải nén có magic bytes `00 61 73 6D` và JS/data đúng định dạng.
6. Ghi rõ loader/config đang trỏ tới những URL nào. Nếu URL giống giữa B41 và B42, đánh dấu cần revalidation trước khi triển khai.

### Phần B — Tái hiện lỗi và sửa header

7. Từ public QA URL, dùng GET/DevTools kiểm tra `Game.wasm.br`, `Game.framework.js.br` và `Game.data.br`.
8. Ghi **trạng thái lỗi ban đầu**: body Brotli, thiếu `Content-Encoding: br`, fallback Off. Không tự đánh dấu kết nối PASS chỉ vì HTTP200.
9. Cấu hình web server hoặc object metadata để trả đúng **`Content-Encoding: br`** cho file thực sự Brotli.
10. Cấu hình `Content-Type` theo payload: WASM `application/wasm`, JS `application/javascript`, data `application/octet-stream`.
11. Kiểm tra cuối đường **origin → CDN → browser**; nếu edge còn header cũ, xử lý cache/deploy theo chính sách thay vì chỉ sửa origin.
12. Không bật fallback như một sửa đổi âm thầm; nếu dùng fallback làm phương án khác, phải rebuild và làm một nhánh QA riêng.
13. Sau sửa, lưu một bảng **URL, HTTP status, Content-Encoding, Content-Type, bytes/hash, loader outcome**.

### Phần C — Hai trình duyệt, cold load và reload

14. Chọn Browser X/Y theo platform support matrix, ghi tên/version/OS/device ID. Nếu có Service Worker, bảo đảm test profile “cold” thật sự không giữ Cache Storage cũ.
15. Browser X: cache rỗng → mở B42 → chờ game vào MainMenu/scene → ghi Console/Network và build marker.
16. Browser X: **bật cache bình thường** → reload → xác minh không dùng file B41 hoặc lỗi giải nén; ghi `200/304/cache` theo thực tế.
17. Thực hiện tương tự cho Browser Y. Chú ý khởi động và WebAssembly compilation có thể khác; không suy từ Browser X.
18. Với đường **B41 → B42**, khởi động B41 trước và để browser lưu cache trong điều kiện bình thường; sau đó deploy B42 tại entry URL được thiết kế.
19. Reload/điều hướng lại với browser **không xóa cache**; ghi rõ HTML/loader/JS/WASM/data thuộc B42, hoặc tệp B41 nào còn được dùng sai.
20. Nếu test hard reload chạy nhưng normal reload lỗi, tập trung vào `Cache-Control`, `ETag`, Service Worker, asset URL và CDN cache keys.

### Phần D — Input, audio và tùy chọn giảm chuyển động

21. Trước tương tác đầu tiên, ghi trạng thái **audio, keyboard focus và gamepad recognition**; đừng mặc định browser đã cho phép autoplay.
22. Click/tap vào canvas/menu; nếu dùng gamepad, nhấn nút đầu tiên theo yêu cầu browser. Ghi lại trạng thái sau tương tác.
23. Thử keyboard/gamepad di chuyển menu, chọn nút, pause và trở về; nếu sản phẩm cần pointer lock/fullscreen, thử theo hành động của người dùng.
24. Bật **giảm chuyển động** và xác nhận thay đổi trong camera shake/transition/FX đúng định nghĩa sản phẩm. Thử reload để đánh giá lưu lựa chọn nếu yêu cầu.
25. Test input/audio trên cả Browser X/Y sau cold và reload, không chỉ ở một browser.
26. Nếu trang còn hiển thị B41, **chưa kiểm chứng được tính năng mới của B42**; ưu tiên sửa cache/version trước khi đánh PASS reduced-motion.

### Phần E — Liên hệ release native nhưng không trộn phép thử

27. Chạy riêng tuyến **fresh install** và **upgrade 41 → 42** của Android/iOS. Giữ **cùng cảnh, đường đi và mức sáng màn hình** khi đo, ghi máy/OS/Unity version/build variant/error.
28. Android: lưu merged Manifest, Gradle variant và install/update logs; iOS: Bundle ID, Xcode signing configuration và startup logs. Không đưa signing keys vào hồ sơ.
29. Thử nút sát mép sau **đổi hướng màn hình** và đưa ứng dụng về nền **giữa lúc tải scene**; kiểm tra sau khi resume.
30. Ghi thermal status do OS/device cung cấp khi có; không quy p95 tăng là thermal throttling nếu chưa có bằng chứng.
31. Với B và C, **tạm dừng mở rộng** và chỉ retest trên B, chạy lại đường nâng cấp của C bằng **bản sao save 41 nguyên gốc**.

### Mẫu bảng Web cần điền

| Check | Browser X | Browser Y | Bằng chứng |
| --- | --- | --- | --- |
| Cold profile thực sự rỗng | … | … | Test setup |
| WASM body là Brotli, `Content-Encoding: br` | … | … | Network response |
| WASM MIME `application/wasm` | … | … | Response header |
| JS MIME `application/javascript` | … | … | Response header |
| Data MIME `application/octet-stream` | … | … | Response header |
| Không có lỗi decode/compile | … | … | Console + game launch |
| Build marker B42 | … | … | Runtime log/UI |
| Normal reload không dùng B41 sai | … | … | Request URL/hashes/cache source |
| B41 → B42 cache update | … | … | Trước/sau deployment |
| Audio trước/sau gesture | … | … | Reproduction notes |
| Keyboard trước/sau focus | … | … | Input test |
| Gamepad sau tương tác đầu tiên | … | … | Device/browser test |
| Reduced motion hoạt động B42 | … | … | UI/visual QA |
| Overall Web gate | … | … | Chỉ PASS khi đủ chứng cứ |

Các ô “…” là **NOT_TESTED** cho đến khi người học chạy trên server/browser thật. Dữ liệu bài tập chỉ đủ để **dự đoán lỗi cấu hình**, không cho phép điền số cold-load time hoặc khẳng định hai browser đã PASS.

## 20. Tự đối chiếu và quyết định từ dữ kiện đã cho

### Về WebGL

Từ dữ kiện **“tệp nén Brotli, thiếu thông tin mã hóa nội dung, không bật giải nén dự phòng”**, đánh giá ban đầu là **FAIL ở hợp đồng phục vụ Web** nếu các response thật đúng như mô tả. Điều cần sửa là:

- Body Brotli phải có `Content-Encoding: br`.
- `.wasm.br` cần `Content-Type: application/wasm`; `.js.br` là `application/javascript`, `.data.br` là `application/octet-stream`, trên đúng artifacts.
- Kiểm tra edge/public response, không chỉ cấu hình origin.
- Chạy cold load trên **hai browser**, rồi normal reload và B41→B42 cache update.
- Đảm bảo B42 chạy **đúng WASM/JS/data của B42**, không chỉ HTML có nhãn B42.
- Ghi audio, keyboard, gamepad trước/sau gesture và thử reduced-motion option.

**Sau khi sửa headers chưa thể tự cho Web PASS** vì chưa có số liệu/console và phép thử browser thật. Ngưỡng P95 33,3 ms và 800 MB ở ví dụ native cũng không tự tạo kết quả Web; nếu sản phẩm áp ngưỡng cho Web, phải đo riêng trên browser/device đích theo policy được định nghĩa.

### Về Android/iOS (quyết định release tổng thể, nhánh riêng)

- **Android A:** P95 26→31 ms, 640 MB, còn 3 màn và 20 pha lê. **Đạt ba điều kiện được cung cấp**.
- **Android B:** P95 30→46 ms, 920 MB, còn tiến trình. **Không đạt hai giới hạn P95 và memory**. Cần đo lại với điều kiện tương đương, xem nhiệt theo telemetry nếu có, không tự quy nguyên nhân.
- **iOS C:** P95 21→27 ms và 700 MB đạt; nhưng sau upgrade còn **10 pha lê** thay vì 20. **FAIL integrity/migration** dù performance PASS.
- **Hành động:** **tạm dừng mở rộng rollout** theo dữ kiện; kiểm tra lại B và chạy lại nâng cấp C từ **bản sao save 41 nguyên vẹn**.

**Không cộng dồn ba máy thành một “điểm trung bình”** để làm mất FAIL ở B/C. Cũng không tính kết quả native là Web QA.

### Ba điều kiện để phê duyệt Web build

1. **Serving gate PASS:** artifacts đúng, `Content-Encoding` và `Content-Type` đúng ở public URL, không lỗi decode/compile.
2. **Cache/version gate PASS:** B42 cold/warm/B41→B42 ở hai browsers lấy đúng artifacts B42, không bị stale do CDN/HTTP cache/Service Worker.
3. **Experience gate PASS:** game vào scene, audio/keyboard/gamepad theo user-gesture policy, giảm chuyển động B42 hoạt động; có log và bằng chứng.

Nếu một gate còn FAIL/BLOCKED/NOT_TESTED, chưa được kết luận Web release đã đạt.

## 21. Câu hỏi ôn tập

1. `Compression Format = Brotli` khác gì nén dynamic ở CDN?
2. Vì sao body có đuôi `.br` không tự làm browser giải nén?
3. `Content-Encoding: br` và `Content-Type: application/wasm` mô tả hai điều gì khác nhau?
4. Khi nào `Content-Type: application/octet-stream` đúng, và khi nào nó là MIME sai cho WASM?
5. Vì sao một response HTTP200 vẫn có thể làm Unity WebGL không khởi động?
6. Nếu bật `Decompression Fallback`, tại sao phải rebuild và kiểm tra tên artifacts?
7. Vì sao không được cấu hình `Content-Encoding: br` cho loader JS chưa nén?
8. CDN có thể làm lỗi header dù origin đã đúng bằng cách nào?
9. `Vary: Accept-Encoding` hữu ích trong trường hợp nào?
10. Khi test `curl -I`, vì sao nên so với GET của browser?
11. `Cache-Control: no-cache` có nghĩa cấm lưu trong browser không?
12. Khi nào phù hợp đặt `max-age=31536000, immutable`?
13. Vì sao không nên ghi đè nội dung B42 tại URL B41 đã được cache immutable?
14. `304 Not Modified` có luôn là lỗi “browser lấy bản cũ” không?
15. Service Worker có thể khiến hard reload và normal reload cho kết quả khác ra sao?
16. B41 đã nằm trong cache; làm thế nào xác nhận B42 không dùng nhầm B41 WASM?
17. Vì sao nên ghi cả release marker trong game và artifact hashes?
18. Tại sao audio trước click và sau click có thể khác nhau dù network đã thành công?
19. Khi gamepad không hiện lúc startup, bước nào cần thử trước khi kết luận lỗi Input System?
20. Với Browser X/Y chưa được chạy, có thể khẳng định Web PASS chỉ từ việc sửa header không?
21. Android B có P95 phút 20 là 46 ms và memory 920 MB: kết luận gì với hai ngưỡng của bài?
22. iOS C còn 10 pha lê sau upgrade: vì sao performance PASS không bù được dữ liệu mất?
23. Vì sao cần hai tuyến **fresh install** và **upgrade** tách biệt?
24. Vì sao không thể suy nguyên nhân thermal chỉ từ P95 tăng theo thời gian?
25. Để retest C công bằng, cần bắt đầu từ bản save nào và ghi loại bằng chứng gì?

**Kết luận:** Triển khai Unity WebGL Brotli là một **hợp đồng giữa artifact bytes, HTTP response headers, browser decoder và Unity loader**. Khi máy chủ phục vụ `.br` nhưng thiếu `Content-Encoding: br` và fallback tắt, HTTP200 không đủ để game chạy. Hãy sửa đúng MIME/encoding, kiểm tra response qua CDN, rồi chạy **cold load, normal reload và update từ cache B41 lên B42 trên hai browser**. Chỉ khi headers, bytes, versioned assets, input/audio và tính năng giảm chuyển động đều được kiểm chứng bằng Player WebGL thật mới được cho Web PASS. Các kết quả Android/iOS về hiệu năng, bộ nhớ và save migration phải được đánh giá **trên tuyến riêng**; đừng dùng một chỉ số đạt để che một lỗi mất tiến trình hoặc lỗi cache.

