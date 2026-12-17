# Tải nội dung lớn, lưu tạm và phát theo luồng

## 1. Bối cảnh: video hiện trường lớn hơn bộ nhớ người dùng sẵn có

Trong ứng dụng **Sổ tay hiện trường** của một nhóm kỹ thuật, người dùng xem lại video hướng dẫn kiểm tra thiết bị, nghe ghi chú âm thanh, xem hình chất lượng cao và đôi khi muốn tải một video để dùng **không có kết nối**. Tệp video có thể dài hàng trăm MiB; mạng di động thay đổi từ Wi-Fi sang 4G hoặc mất kết nối; người dùng chuyển màn, khóa thiết bị, thay tài khoản hoặc hủy tải giữa chừng.

Một cách triển khai sai là gọi HTTP để nhận **toàn bộ byte của video vào RAM**, sau đó mới ghi ra đĩa và phát. Cách này có thể làm ứng dụng hết bộ nhớ, tốn dung lượng tạm gấp đôi, không có khả năng tiếp tục tải và gây trải nghiệm chờ lâu. Ở chiều ngược lại, chỉ đưa URL vào trình phát mà không hiểu **streaming, cache, DRM, authentication, expiry và đường offline** cũng có thể làm video không phát hoặc bị lộ dữ liệu.

Giải pháp xuất phát từ việc chọn đúng **chiến lược truyền, lưu và phát**:

- **Tải đầy đủ** khi người dùng cần một bản sao offline đáng tin cậy hoặc định dạng không hỗ trợ stream tốt.
- **Progressive download/playback** khi có thể phát ngay khi đủ buffer, thường với MP4/audio hỗ trợ truy cập ngẫu nhiên.
- **Adaptive bitrate streaming** như HLS/DASH khi cần thích nghi băng thông và chuyển chất lượng, đặc biệt với video dài.
- **Tệp tạm/cache** để tránh tải lặp khi hợp lệ, nhưng không nhầm với nội dung offline đã cam kết giữ.

Bài thuộc chương **Camera và đa phương tiện** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ offline và tác vụ nền, cũng như cân nhắc giải pháp đa nền tảng. Phạm vi chủ yếu là **nội dung media đã tạo hoặc do máy chủ phân phối**; không trình bày lại cách xin quyền camera/microphone hoặc xử lý tín hiệu cảm biến. `SPECIAL_NOTE` rỗng và không có `PRACTICE_CONTEXT` riêng trong đầu vào bài.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **download to file, progressive playback, adaptive streaming, application cache và durable offline asset**.
2. Thiết kế đường đi **metadata → authorization → transfer/stream → verify → local commit → playback** mà không tải media lớn vào RAM.
3. Hiểu HTTP `Range`, `206 Partial Content`, `Content-Range`, `ETag`, `If-Range` và cách tránh ghép dữ liệu của hai phiên bản file.
4. Dùng chiến lược buffer, prefetch, caching, retry, cancel, resume có giới hạn và giải phóng tệp tạm.
5. Trên Android, sử dụng đúng phạm vi **Media3 ExoPlayer**, Media3 offline download hoặc Android platform DownloadManager/WorkManager và lưu file riêng tư.
6. Trên iOS, sử dụng **AVPlayer**, `URLSessionDownloadTask`/background URLSession và **AVAssetDownloadURLSession** cho HLS offline.
7. Bảo vệ signed URLs, token, bản quyền/DRM, phân vùng cache theo tài khoản, quota và chính sách xóa.
8. Thiết kế UX cho **Buffering / Downloading / Paused / Pending / Completed / Expired / Failed / OfflineUnavailable**.
9. Lập ma trận kiểm thử mạng yếu, mất mạng, không đủ dung lượng, hủy giữa chừng, đổi tài khoản, process termination và phát offline.

### 1.2. Giả định minh họa xuyên suốt

Một video hướng dẫn có mã `VID-101`, độ dài **12 phút**. Máy chủ có thể phục vụ:

| Biến thể | Bitrate trung bình giả định | Mục đích |
|---|---:|---|
| Chất lượng thấp | 0,8 Mbit/s | Mạng yếu hoặc tiết kiệm dữ liệu. |
| Chất lượng trung bình | 2,0 Mbit/s | Màn điện thoại, mạng ổn định. |
| Chất lượng cao | 4,5 Mbit/s | Wi-Fi/màn lớn khi chất lượng nguồn cho phép. |

Ngoài ra có một tệp MP4 nguyên khối dung lượng **300 MiB** để tải offline. Giả sử thiết bị có **360 MiB** dung lượng trống và quy định sản phẩm dành lại **80 MiB** làm khoảng dự phòng. Số liệu này là **giả định đào tạo**, không phải kích thước/bitrate chung của nền tảng hoặc dữ liệu đo thực tế. Chi tiết tính toán xuất hiện ở phần sau và bài thực hành.

## 2. Thuật ngữ: download, streaming và cache không phải một việc

| Khái niệm | Dữ liệu đến thế nào? | Khi nào phát? | Điều gì xảy ra khi offline? |
|---|---|---|---|
| **Full download** | Nhận toàn bộ tài nguyên vào một file có quản lý. | Sau khi hoàn tất, hoặc một số pipeline có thể phát trước nếu thiết kế. | Phát được khi file/codec/license còn hợp lệ và lưu bền vững. |
| **Progressive playback** | Trình phát nạp dữ liệu dần từ URL/file, có thể dùng byte range. | Khi có buffer đủ để khởi đầu. | Không bảo đảm phát hết khi mất mạng nếu chưa cache đủ. |
| **HLS/DASH adaptive streaming** | Tải manifest rồi từng đoạn/segment theo bitrate. | Phát sau khi có đủ buffer đầu. | Chỉ offline nếu có chiến lược **offline download** các đoạn/track và license hợp lệ. |
| **HTTP/browser/network cache** | Lưu phản hồi theo HTTP caching rules. | Có thể tái dùng khi còn hợp lệ. | Có thể bị evict hoặc không đủ segment để phát toàn bộ. |
| **App-managed temporary file** | File đang tải/biến đổi/giải nén. | Không mặc định cho user “đã tải xong”. | Có thể bị xóa, chưa hoàn chỉnh, không đáng tin cậy. |
| **Durable offline asset** | Tệp/segments có metadata, kiểm tra toàn vẹn và owner. | Sau **local commit** hoặc xác minh trạng thái offline. | Có cam kết cụ thể trong quota/license/retention policy. |

**Stream không có nghĩa không dùng bộ nhớ hoặc ổ đĩa.** Trình phát vẫn buffer, có thể cache, tạo decoder surfaces và giữ một phần dữ liệu. Mục tiêu là **giới hạn tài nguyên dùng tại một thời điểm**, tránh phải nạp cả video lớn vào RAM.

### 2.1. Streaming ≠ upload

Bài tập trung vào **tải và phát nội dung từ nguồn đến thiết bị**. Upload video từ camera lên backend là hướng ngược lại, có vấn đề tương tự về chunking/retry/idempotency nhưng API và hợp đồng server khác. Không dùng ví dụ `Range GET` cho việc upload rồi suy ra một POST đã được commit.

### 2.2. HLS/DASH không phải tên codec

**HLS** thường có manifest `.m3u8` và các segment theo media playlist; **MPEG-DASH** thường có manifest `.mpd`. Chúng điều phối rendition/segment và thời gian phát, còn video/audio được mã hóa bởi **codec** như H.264/HEVC/AAC tùy thiết bị. Một URL HLS hợp lệ **không tự bảo đảm** thiết bị giải mã được mọi codec hoặc DRM stream.

### 2.3. Tài nguyên được tải xong ≠ user được xem mãi

Media tải hoàn chỉnh có thể hết thời hạn quyền truy cập, offline license hoặc bị thu hồi. UI phải phân biệt **bytes tồn tại**, **asset đã được xác minh** và **quyền phát còn hợp lệ**. Một file có thể đang nằm trong app storage nhưng không còn được phép phát.

## 3. Bản đồ kiến trúc từ metadata tới media

~~~mermaid
flowchart TD
    UI[Compose / SwiftUI - danh sách video] --> META[MediaCatalogRepository]
    META --> AUTH[Session + backend authorization]
    AUTH --> CONTRACT[Media metadata: ID, URL, mime, length, ETag, DRM, expiry]
    CONTRACT --> DECISION{Người dùng chọn xem hay tải offline?}
    DECISION -->|Xem ngay| PLAYER[Media3 ExoPlayer / AVPlayer]
    PLAYER --> MANIFEST[Manifest / progressive HTTP]
    MANIFEST --> NETWORK[Media origin / CDN]
    DECISION -->|Tải offline| DOWNLOAD[DownloadCoordinator]
    DOWNLOAD --> STAGING[Private staging file / segment store]
    STAGING --> VERIFY[Kiểm tra status, size, hash, license, owner]
    VERIFY --> COMMIT[Atomic-ish commit + local metadata]
    COMMIT --> LIBRARY[(Offline Media Catalog)]
    LIBRARY --> LOCALPLAYER[Phát từ local asset khi còn hợp lệ]
    NETWORK --> DOWNLOAD
    NETWORK --> PLAYER
~~~

Một hệ thống thực tế có thể có CDN, API metadata, token service, DRM license server, key-management và thumbnail provider riêng. Không nên hardcode URL CDN như định danh domain: `VID-101` là ID ổn định, còn **URL, token, ETag, expiry** là metadata của **một phiên bản cụ thể** và có thể đổi.

### 3.1. Phân chia trách nhiệm

| Thành phần | Nên sở hữu | Không nên sở hữu |
|---|---|---|
| **UI Screen** | User action, trạng thái trình bày, lệnh xem/tải/hủy. | Raw media bytes, quyền truy cập backend, native worker thread. |
| **Media catalog/repository** | Metadata, owner, cache index, quyền khả dụng, trạng thái offline. | View/Activity references. |
| **Playback controller** | Player lifecycle, buffer, track/quality, seek, audio focus/session. | Cam kết offline chỉ dựa vào `bufferedPosition`. |
| **Download coordinator** | Operation ID, pending/transferring/paused/verifying/committed, retry/resume. | Tự suy user login nghĩa là được xem mọi media. |
| **Staging store** | Tệp tạm, bytes received, temp quota, cleanup. | Công bố tệp chưa verify là hoàn chỉnh. |
| **Offline catalog** | Mapping `accountId + mediaId + version` → file/segments, checksum/license/expiry. | Lưu raw access tokens trong metadata hiển thị. |
| **Backend/CDN** | Authorization, representation version, HTTP Range/ETag/cache headers, signed URL và DRM khi có. | Giả định client luôn online hoặc có dung lượng vô hạn. |

### 3.2. Nguyên tắc một nguồn dữ liệu đáng tin

Màn xem hỏi repository **“VID-101 có asset offline hợp lệ không?”** trước khi quyết định local/remote. Không suy ra file tồn tại chỉ vì `File.exists()`: file có thể bị tải dở, bị sửa, không thuộc account hiện tại hoặc license hết hạn. Ngược lại, không tải lại từ mạng nếu offline catalog đã xác nhận asset phiên bản phù hợp và user có quyền phát.

## 4. Chọn chiến lược theo use case

| Tình huống | Ưu tiên | Vì sao |
|---|---|---|
| Video 12 phút muốn xem ngay trên mạng di động. | **HLS/DASH adaptive streaming** khi backend hỗ trợ, hoặc progressive MP4 có range. | Giảm thời gian tới frame đầu và điều chỉnh chất lượng. |
| File MP4 300 MiB cần mang tới hiện trường không có mạng. | **Managed full download** nếu đủ chỗ và được cấp quyền offline. | Xác định hoàn tất và kiểm tra integrity. |
| Podcast/audio dài nhưng không hỗ trợ HLS. | Progressive HTTP + byte ranges nếu server/player hỗ trợ; full download khi offline. | Có thể seek và resume tùy representation. |
| Một ảnh JPEG/HEIF rất lớn. | Decoder có resize/downsample, tải bằng file stream khi cần. | Không decode ảnh gốc vào Bitmap/UIImage lớn vô cớ. |
| Người dùng chỉ cần xem thumbnail và metadata. | Tải **thumbnail** nhỏ, lazy load media khi mở. | Giảm dữ liệu/pin/dung lượng. |
| Chương trình video được mã hóa DRM có offline license. | Offline HLS/DASH media download + DRM contract phù hợp. | Bytes chưa đủ nếu thiếu key/license. |
| Mạng hạn chế hoặc data saver. | Tùy chọn chất lượng thấp, preload ngắn, Wi-Fi-only offline download. | Tôn trọng chi phí và kỳ vọng người dùng. |

Không chọn từ khóa “streaming” chỉ để tránh việc tải 300 MiB. **Streaming một video 4,5 Mbit/s xem đủ 12 phút vẫn có thể truyền hàng trăm MB**, trừ khi người dùng dừng sớm/chuyển rendition thấp. Khác biệt nằm ở **thời điểm và cách truyền**, không phải phép màu loại bỏ byte.

### 4.1. Ba câu hỏi trước khi làm

1. **Mục tiêu UX:** xem ngay, seek tùy ý, xem offline, hay chỉ lấy file để chia sẻ?
2. **Hợp đồng backend:** progressive file có byte range và ETag? Có HLS/DASH/DRM? URL có hết hạn không?
3. **Giới hạn thiết bị:** RAM, disk quota, data saver, codec/DRM support, background restrictions, tài khoản và chính sách lưu/xóa?

## 5. Tính trước băng thông và dung lượng

### 5.1. Bitrate khác kích thước file

Với bitrate trung bình \(R\) (bit/s), thời lượng \(T\) (giây), dữ liệu media gần đúng theo **decimal MB** là:

\[
\operatorname{Size}_{MB}\approx \frac{R \times T}{8\times 10^6}.
\]

Với video giả định 12 phút, \(T=720\) giây:

| Rendition | Công thức | Dữ liệu lý thuyết |
|---|---|---:|
| 0,8 Mbit/s | \(0{,}8 \times 720 / 8\) | **72 MB** |
| 2,0 Mbit/s | \(2{,}0 \times 720 / 8\) | **180 MB** |
| 4,5 Mbit/s | \(4{,}5 \times 720 / 8\) | **405 MB** |

Các giá trị chỉ tính payload media theo bitrate trung bình giả định, **chưa gồm audio nếu bitrate video-only, manifest, HTTP overhead, encryption/packaging và cache/index**. Trong HLS/DASH, player có thể thay rendition giữa chừng; **không cộng cả ba kích thước** để tính một lượt xem bình thường.

### 5.2. MiB và MB phải phân biệt

\[
1\ \text{MiB}=2^{20}=1\,048\,576\ \text{byte},\qquad
1\ \text{MB}=10^6\ \text{byte}.
\]

File MP4 giả định **300 MiB** chứa \(300\times 2^{20}=314\,572\,800\) byte, tương đương khoảng **314,57 MB** theo đơn vị thập phân. Nếu nhân MB với MiB vô thức, quota có thể sai vài phần trăm.

### 5.3. Thời gian truyền lý thuyết và thực tế

Ở **10 Mbit/s** thông lượng truyền ổn định, tải 300 MiB cần ít nhất:

\[
t_\text{ideal}=\frac{300\times 2^{20}\times 8}{10\times 10^6}
\approx 252\ \text{giây}\approx 4{,}19\ \text{phút}.
\]

Nếu throughput hiệu dụng chỉ bằng **75%** tốc độ danh định, thời gian khoảng **336 giây** hay **5,6 phút**. Đây là **giả định đơn giản**, chưa xét TCP/TLS ramp-up, RTT, mạng biến động, CDN, token refresh hoặc retry. Dùng throughput đo theo session, không lấy tốc độ mạng hiển thị trên status bar làm cam kết hoàn tất.

### 5.4. Khoảng trống không phải dung lượng có thể dùng hết

Với dung lượng trống 360 MiB và khoản dự phòng 80 MiB:

\[
\text{Ngân sách cho tải}=360-80=\boxed{280\ \text{MiB}}.
\]

Tệp 300 MiB **không đủ điều kiện tải full** theo policy này, ngay cả khi `getFreeSpace` đang hiện 360 MiB. Chưa tính temp metadata, filesystem overhead hoặc các download chạy song song. UI nên đề xuất **xem stream / chọn rendition thấp nếu offline package có hỗ trợ / giải phóng dung lượng**, không bắt đầu rồi hy vọng OS không báo hết ổ.

### 5.5. Tính buffer theo thời gian phát, không tính theo phần trăm file

Ở bitrate 2 Mbit/s, buffer **10 giây** cần gần \(2 \times 10/8 = 2{,}5\) MB media (không tính overhead). Đây là ước lượng giúp hiểu player cần bao nhiêu dữ liệu để giảm stall, **không phải buffer mặc định Media3/AVPlayer**. Khi mạng dao động, player dùng thuật toán buffer/adaptive quality; người viết app không nên đặt một size cố định rồi hứa không bao giờ stall.

## 6. HTTP cho file lớn: response, range và cache validators

### 6.1. Các mã trạng thái quan trọng

| Status | Ý nghĩa cần xử lý |
|---|---|
| `200 OK` | Server trả cả representation hoặc không chấp nhận range; nếu đang nối tiếp file cũ, **không được append tùy tiện**. |
| `206 Partial Content` | Server trả phần byte đúng range đã yêu cầu; xác minh `Content-Range` trước khi append. |
| `304 Not Modified` | Dùng với conditional GET/cache validation; không phải nội dung mới để ghi vào file rỗng. |
| `401/403` | Token/quyền không hợp lệ hoặc bị từ chối; không lặp vô hạn, không biến thành lỗi mạng chung. |
| `404/410` | Tài nguyên không có/hết hiệu lực theo contract. |
| `408/429/5xx` | Có thể retry theo loại lỗi, `Retry-After`/backoff và giới hạn lần thử. |
| `416 Range Not Satisfiable` | Range ngoài kích thước/representation; kiểm tra `Content-Range: bytes */<total>` khi được cung cấp. |

### 6.2. Yêu cầu byte range

~~~http
GET /media/VID-101.mp4 HTTP/1.1
Host: media.example.invalid
Range: bytes=1048576-
If-Range: "v17-strong-etag"
Accept-Encoding: identity
~~~

Khi server trả `206`:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 1048576-314572799/314572800
Content-Length: 313524224
ETag: "v17-strong-etag"
Content-Type: video/mp4
~~~

*Ví dụ HTTP là giả lập*: một MP4 300 MiB có tổng **314.572.800 byte**, offset 1.048.576 là đầu byte MiB thứ hai. Độ dài đoạn nhận: \(314\,572\,800-1\,048\,576 = 313\,524\,224\) byte. Kiểm tra cả **start, end, total**, representation validator và số byte thực ghi; không chỉ tin `Content-Length`.

### 6.3. Vì sao phải dùng `ETag` và `If-Range`?

Giả sử client có 1 MiB đầu của **phiên bản video V17**, nhưng CDN đã thay file bằng V18. Nếu client cứ gửi `Range: bytes=1048576-` rồi append phần đuôi V18, file bị **ghép hai phiên bản**, có thể giải mã sai mà không báo lỗi rõ.

Khi dùng **strong ETag** đúng contract cùng `If-Range`:

- Nếu representation chưa thay đổi và server hỗ trợ range, có thể nhận `206` để append.
- Nếu validator không khớp, server có thể trả **`200` toàn bộ bản mới**, và client phải **bỏ partial cũ/tải lại từ đầu**, không append.
- Nếu server không hỗ trợ range hoặc trả `200` cho range request, client cũng phải restart/replace đúng.
- **Weak ETag (`W/"..."`) không thích hợp làm validator của `If-Range`**. Khi chỉ có Last-Modified, chỉ sử dụng dạng validator theo điều kiện HTTP semantics và tin cậy của server.

Đừng dựa vào `Accept-Ranges: bytes` như bằng chứng chắc chắn mọi range sẽ thành công; hãy **xem response thực tế**. Nếu representation bị HTTP compression biến đổi, byte offset có thể không còn phù hợp bản client đang giữ; cần một hợp đồng encoding ổn định khi resume, đặc biệt với file media.

### 6.4. `416` không phải lúc nào cũng là “tải xong”

Nếu client yêu cầu offset lớn hơn tổng file, server có thể trả `416`. Chỉ kết luận local asset hoàn chỉnh khi **kích thước, validator, checksum/verification** khớp. Offset sai có thể do corruption, file version đổi hoặc partial file bị cắt, không nên tự báo “Completed”.

### 6.5. Signed URL, redirects và cache-control

URL phát media có thể là **short-lived signed URL**. Khi nhận `403` do URL hết hạn, client cần xin **URL mới qua API metadata được ủy quyền**, không tự chèn token vào query tùy tiện hay retry URL cũ vô hạn. Redirects giữa CDN domains có thể ảnh hưởng auth headers; **không forward bearer token qua host không tin cậy**. Đọc `Cache-Control`/`Vary` và chính sách riêng tư trước khi dùng disk cache; một response `private` khác với nội dung `public` dùng chung CDN.

## 7. Hợp đồng máy chủ: client cần biết những gì trước khi phát hoặc tải?

Với media dài, backend không nên chỉ trả một URL không có metadata. Ví dụ contract cho video `VID-101`:

~~~json
{
  "mediaId": "VID-101",
  "version": "v17",
  "title": "Hướng dẫn kiểm tra thiết bị",
  "durationSeconds": 720,
  "playback": {
    "type": "hls",
    "uri": "https://media.example.invalid/signed/playlist.m3u8",
    "expiresAt": "2026-12-16T00:00:00Z"
  },
  "download": {
    "type": "progressive",
    "uri": "https://media.example.invalid/signed/VID-101.mp4",
    "sizeBytes": 314572800,
    "etag": "\"v17-strong-etag\"",
    "sha256": null,
    "offlineAllowed": true
  },
  "drm": {
    "scheme": "none"
  }
}
~~~

Đây là **mô hình JSON minh họa**, không phải API thật; `sha256: null` diễn tả **checksum chưa được cung cấp**, không phải hash hợp lệ. Trường `sha256` chỉ có ích khi backend phát **giá trị thật qua metadata được xác thực** và client tính hash so sánh. `offlineAllowed` trong metadata chỉ thể hiện policy tại thời điểm lấy; cần tái kiểm tra quyền khi áp dụng và không suy ra có thể phá DRM/license. **Không** đặt raw access token, refresh token hoặc license key vào metadata lưu ở nơi người dùng khác đọc được.

### 7.1. Những contract cần chốt

| Vấn đề | Câu hỏi cụ thể với backend/CDN |
|---|---|
| Identity | `mediaId` và `version` có ổn định, version đổi khi bytes đổi không? |
| Auth | Metadata và media URL xác thực thế nào, URL có bị hết hạn giữa download? |
| Range | GET hỗ trợ `Range`, `If-Range`, trả `206/200/416` đúng không? |
| Cache | `Cache-Control`, `ETag`, `Last-Modified`, `Vary` và dữ liệu riêng tư ra sao? |
| Media format | MP4 progressive có moov/index thích hợp? HLS/DASH codecs, manifests và segments ra sao? |
| DRM | Có license online/offline, thời hạn và key rotation không? |
| Integrity | Có strong validator, kích thước và checksum của full file/segment không? |
| Download rights | Có được tải offline, giữ bao lâu, có phải xóa khi logout/thu hồi? |
| Retry | `429`/`Retry-After`, rate limit, CDN redirects và error taxonomy? |
| Telemetry | Dùng metrics/status không nhận dạng; không log signed URLs. |

### 7.2. CDN không nên là nguồn quyết định quyền tài khoản

Một URL CDN có chữ ký có thể được chấp nhận trong thời gian ngắn để truyền file, nhưng ứng dụng vẫn cần **backend authorization** khi lấy metadata/cấp URL theo account và quyền truy cập. Nếu U-17 đăng xuất và U-28 đăng nhập, download cũ thuộc U-17 **không được tự động gắn vào thư viện U-28** chỉ vì URL cũ còn truy cập được.

### 7.3. MIME/codec và device capability

`Content-Type: video/mp4` hoặc `application/vnd.apple.mpegurl` giúp client chọn loader nhưng chưa chứng minh codec được hỗ trợ. Media3 và AVPlayer vẫn có thể báo codec/DRM/source failure. Nên publish codec/container/encryption profile phù hợp và kiểm thử trên danh sách thiết bị mục tiêu, không chỉ trên emulator.

## 8. Progressive playback: phát sớm nhưng chưa có toàn bộ file

Ở progressive playback, player có thể mở URL MP4/audio, nạp một lượng đầu đủ khởi phát và tiếp tục đọc qua mạng trong lúc phát. Nếu muốn **seek** tới phút thứ 10, player có thể gửi một **byte range** khác để đọc gần vị trí cần thiết, tùy layout/container và HTTP server.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Player
    participant CDN as Media CDN
    U->>P: Mở VID-101
    P->>CDN: GET video.mp4 (có thể Range)
    CDN-->>P: Headers + bytes đầu
    P->>P: Buffer và parse metadata/codec
    P-->>U: Frame đầu khi ready
    loop Trong lúc xem
        P->>CDN: Đọc thêm bytes khi cần
        CDN-->>P: Byte chunks
    end
    U->>P: Seek đến phút 10
    P->>CDN: GET Range tương ứng nếu hỗ trợ
    CDN-->>P: 206 Partial Content
    P-->>U: Tiếp tục khi buffer đủ
~~~

### 8.1. Bố trí MP4 ảnh hưởng thời gian bắt đầu

Metadata/index như `moov` atom của MP4 cần ở vị trí mà player có thể đọc hợp lý. Với **fast start/streamable MP4** thường bố trí metadata đầu file để tránh chờ tải gần hết mới phát; các file khác có thể cần range reads. Không đồng nhất một extension `.mp4` với khả năng progressive streaming tốt. Backend/media pipeline phải xuất file phù hợp với player và seek requirement.

### 8.2. Buffering là trạng thái bình thường, không phải lỗi mạng ngay lập tức

Player có thể ở `BUFFERING` khi mới mở, seek xa hoặc adaptive switch. Sau timeout/khả năng tải thực sự không đạt, mới chuyển sang error/retry theo product policy. Đừng cứ thấy buffer giảm là tự restart player; điều đó có thể làm mất position và tăng request.

### 8.3. Một lần xem không phải một lần tải xong

User xem 30 giây đầu của VID-101 rồi thoát. Player có thể chỉ nhận một phần nhỏ. **Không** đánh dấu VID-101 là `OfflineReady` chỉ vì frame đầu đã hiển thị hoặc `bufferedPosition` lớn. Muốn offline, dùng **download workflow** có integrity/index/license và commit rõ.

## 9. HLS/DASH: phát theo từng đoạn và bitrate thích ứng

Adaptive streaming thường bắt đầu bằng **manifest**, lựa chọn các video/audio tracks rồi tải các **segments/chunks**. Player có thể thay bitrate khi băng thông hoặc kích thước viewport đổi.

~~~mermaid
flowchart LR
    UI[Play] --> M[Manifest .m3u8 hoặc .mpd]
    M --> ABR[Adaptive bitrate estimator]
    ABR --> LOW[Variant 0.8 Mbit/s]
    ABR --> MID[Variant 2.0 Mbit/s]
    ABR --> HIGH[Variant 4.5 Mbit/s]
    LOW --> SEG[Segment cache/buffer]
    MID --> SEG
    HIGH --> SEG
    SEG --> DEC[Decode video + audio]
    DEC --> FRAME[Render]
    DEC --> ABR
~~~

Trong thực tế, mỗi segment đại diện khoảng thời gian playback theo manifest, có encryption/DRM/byte-range options tùy format. Player thường **không tải cả ba variants**; nó chọn track thích hợp, có thể prefetch một số segments. Audio/video/subtitle có thể là **các representations riêng**.

### 9.1. HLS và DASH trên hai nền tảng

| Khía cạnh | Android | iOS/iPadOS |
|---|---|---|
| HLS online | Media3 ExoPlayer hỗ trợ qua media3-exoplayer-hls. | AVPlayer hỗ trợ HLS native. |
| MPEG-DASH online | Media3 ExoPlayer hỗ trợ qua media3-exoplayer-dash. | AVPlayer không có DASH playback native tương đương trong API chuẩn; thường dùng HLS hoặc giải pháp khác có kiểm chứng. |
| Progressive MP4/audio | Media3 ExoPlayer Progressive. | AVPlayer hoặc AVAudioPlayer khi local/audio phù hợp. |
| HLS offline | Media3 offline download/segment cache theo download system và DRM contract. | AVAssetDownloadURLSession cho offline HLS assets. |
| DRM | Widevine/platform DRM theo SDK/thiết bị; offline license policy. | FairPlay Streaming với license/keys và entitlement/contract phù hợp. |

Đừng quyết định “một URL DASH cho mọi thiết bị iOS” chỉ vì Android đang phát được. Khi backend phục vụ cả Android/iOS, thường cần xây pipeline **HLS-compatible** cho Apple devices, kiểm thử codecs, playlist variants, captions và DRM.

### 9.2. Lựa chọn bitrate không phải chỉ so một số Mbit/s

ABR quyết định theo throughput lịch sử, mức buffer, số lần rebuffer, viewport, device capabilities và policy. Nếu mạng chỉ 1,2 Mbit/s, rendition 4,5 Mbit/s khó bền vững, nhưng việc chọn 0,8 Mbit/s còn phụ thuộc network variance và audio/overhead. Không ghi một if-statement cố định `if wifi → 4.5 Mbps`.

### 9.3. Chất lượng offline và quality ladder

Download offline có thể chọn **một subset các tracks/renditions**. Với video 12 phút, rendition 0,8 Mbit/s khoảng **72 MB** theo giả định media bitrate; đó là một phương án tiết kiệm dung lượng hơn file 300 MiB, **nếu backend và offline player thực sự cho phép chọn track/package**. Không dùng công thức để khẳng định `AVAssetDownloadURLSession` hoặc Media3 tải đúng 72 MB: còn audio, subtitles, encryption, segment overhead và adaptive selection.

### 9.4. DRM/license có thể quyết định offline khả dụng hay không

Một HLS encrypted stream không tự biến thành một tệp MP4 giải mã được chỉ vì các segments đã được tải. Nếu cần offline playback với DRM, phải có **offline key/license workflow** được content provider cho phép. Khi license hết hạn, không nên cố bypass encryption; UI hiển thị cần gia hạn/không khả dụng offline.

## 10. Cache, tệp tạm và thư viện offline: ba cấp cam kết

### 10.1. Phân loại storage

| Cấp lưu trữ | Mục đích | Ai có thể xóa? | UI được nói gì? |
|---|---|---|---|
| Player buffer RAM | Phát liên tục trong một session. | Player/OS. | “Đang phát” khi phát được, không nói “đã tải offline”. |
| Network/disk segment cache | Tăng tốc xem lại, giảm download lặp. | App eviction policy và có thể OS/storage policy. | Không cam kết xem offline đầy đủ. |
| Staging file `.part` | File đang tải hoặc chưa verify. | Download coordinator sau fail/cancel/expiry. | “Đang tải” hoặc “Tạm dừng”, không “Đã tải xong”. |
| Offline asset đã commit | Lưu nội dung được user chọn, version/owner/integrity hợp lệ. | App theo quota/retention, user xóa/logout policy. | “Có thể xem offline” **trong phạm vi license/quyền/storage đã cam kết**. |

**Không nên đặt durable offline asset chỉ trong cache directory** nếu OS/app có thể tự dọn nó mà UX vẫn hứa “đã tải và luôn có”. Ngược lại, nếu một asset có thể tải lại và user không yêu cầu giữ, đừng đưa tất cả cache vào Documents/backup khiến sao lưu phình to.

### 10.2. Storage map gợi ý

~~~text
App private storage/
  cache/
    player-segments/           # evictable
    thumbnails/                # evictable
  staging/
    U-17/
      VID-101.v17.<uuid>.part   # incomplete; not visible as offline-ready
  offline-media/
    U-17/
      VID-101/
        v17/
          media.mp4            # committed asset, nếu được phép
  database/
    offline_catalog           # owner, version, state, size, hash, expiry
~~~

Đây là **mô hình logic**, không phải lời khuyên dùng raw user ID làm tên thư mục trong sản phẩm thật; có thể dùng key đã mã hóa/hashed hoặc opaque account namespace. Phải chống path traversal từ metadata bên ngoài và sử dụng URL/file path do app kiểm soát. Với HLS offline, layout có thể là segment store/OS-managed asset package chứ không phải file `media.mp4`.

### 10.3. Quota là một chính sách, không chỉ một lệnh xóa

Quota nên xét **per-account, total-app, per-media và free-space reserve**. Eviction có thể dùng LRU hoặc priority, nhưng không xóa:

- Asset đang phát hoặc đang download nếu chưa xử lý lease an toàn.
- File chứa dữ liệu user tạo/chưa đồng bộ mà không thể lấy lại.
- Asset user chọn “giữ offline” nếu cam kết sản phẩm không cho tự xóa (trừ khi thông báo rõ policy/storage pressure).

Khi device còn rất ít chỗ, **hủy download mới** có thể tốt hơn xóa ngầm một bản nháp duy nhất. Xử lý concurrent downloads bằng reservation/quota accounting để hai job không cùng nghĩ còn đủ 280 MiB.

### 10.4. Commit và crash consistency

Một workflow tải tệp:

~~~text
1. Create/download operation with accountId, mediaId, version, expected bytes.
2. Reserve storage within policy.
3. Write to unique staging file.
4. Flush/close; verify length, ETag/version, optional SHA-256.
5. Move/rename to managed final location on suitable filesystem.
6. Commit offline catalog metadata in database.
7. Expose state OfflineReady only when file + metadata agree.
8. On next launch, reconcile orphan staging/final files safely.
~~~

**Move file và database transaction không phải một transaction nguyên tử chung**. Nếu crash giữa bước 5 và 6, có thể có orphan final file; nếu catalog commit trước rename, UI có thể thấy record trỏ đến file không tồn tại. Chọn ordering và **reconciliation** rõ. Trên một volume, rename thường rẻ hơn copy nhưng **không tự đồng nghĩa dữ liệu đã được fsync/durable** trên mọi filesystem/API. Với lưu trữ quan trọng, đối chiếu API file protection, flush/sync và crash recovery thực tế.

### 10.5. Kiểm tra format không thay integrity

Một file có đuôi `.mp4` và `Content-Type: video/mp4` vẫn có thể hỏng hoặc là nội dung không tin cậy. Kiểm tra kích thước, hash từ trusted source nếu có, parse bằng player có xử lý lỗi, hạn chế kích thước và không chạy nội dung tải về như code. Với DRM, cần kiểm tra license trạng thái khác với checksum của raw segments.

## 11. Bộ điều phối download: trạng thái, resume và retry an toàn

Không nên để màn hình sở hữu một `Job` tải file duy nhất rồi mất toàn bộ thông tin khi màn hình bị pop. Nếu người dùng yêu cầu **lưu offline**, download cần một **operation ID bền vững**, owner và state có thể khôi phục sau recreation/process death.

### 11.1. Một state machine cần thiết

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Checking: Có mạng/policy phù hợp
    Checking --> Downloading: Đủ quyền và ngân sách lưu
    Checking --> Waiting: Chờ Wi-Fi, dung lượng hoặc auth
    Downloading --> Pausing: User pause hoặc policy thay đổi
    Pausing --> Paused: Ghi checkpoint và đóng stream
    Paused --> Checking: User resume hoặc điều kiện trở lại
    Downloading --> Verifying: Nhận đủ bytes/segments
    Verifying --> Committing: Size/hash/license phù hợp
    Committing --> OfflineReady: Tệp và catalog đồng thuận
    Downloading --> Retrying: Lỗi tạm thời
    Retrying --> Checking: Backoff và retry budget còn
    Downloading --> Failed: Lỗi terminal hoặc vượt quota
    Verifying --> Failed: Integrity không khớp
    Queued --> Cancelled: User cancel
    Paused --> Cancelled: User cancel
    Failed --> Cancelled: User xóa
    OfflineReady --> Expired: Quyền/license hết hạn
~~~

**Paused** khác **Cancelled**: paused có thể giữ tệp `.part`/checkpoint theo policy, còn cancelled nên giải phóng reservation và xóa temp khi không cần. **Failed** không nhất thiết có thể retry; `403` do không đủ quyền, checksum mismatch và no-space là những trường hợp khác network timeout.

### 11.2. Metadata của một operation

~~~text
DownloadOperation:
  operationId: opaque stable ID
  accountId: owner namespace
  mediaId: VID-101
  version: v17
  sourceKind: progressive | hls | dash
  signedUrlExpiresAt: optional
  expectedBytes: optional/known
  receivedBytes: verified progress
  strongEtag: optional
  expectedSha256: optional
  stagingRef: internal file/segment store key
  state: Queued/Downloading/Paused/Verifying/OfflineReady/...
  retryCount, lastErrorType, updatedAt
~~~

**Không lưu bearer token, full signed URL hoặc nội dung ảnh/video trong telemetry.** Operation metadata cần vừa đủ để resume đúng phiên bản, không dùng đường file/URI do user nhập làm path đích.

### 11.3. Resume algorithm cho tệp progressive

1. Đọc metadata/download state cùng staging file (chỉ tin bytes thực sự ghi và xác minh được).
2. Nếu chưa có bytes: GET file mới.
3. Nếu có `N` bytes và **strong ETag/version** phù hợp: gửi `Range: bytes=N-` cùng `If-Range`.
4. Nếu response `206`, xác minh `Content-Range.start == N`, total/version phù hợp, rồi append vào staging.
5. Nếu response `200`, tạo lại staging cho **toàn bộ representation mới**; không append 200 vào file cũ.
6. Nếu `416` hoặc length/ETag lạ: xác minh với metadata tin cậy; restart hoặc lỗi thay vì giả định hoàn chỉnh.
7. Khi đủ bytes, đóng stream, kiểm tra size/hash, rồi commit file/catalog. Chỉ lúc đó mới `OfflineReady`.

Nếu server không hỗ trợ range ổn định, **tải lại từ đầu** có thể an toàn hơn cố resume. Với adaptive HLS/DASH, resume bằng **segment/track-specific offline manager**, không dùng byte offset của manifest `.m3u8` làm tiến độ toàn video.

### 11.4. Retry có giới hạn

| Failure | Hành vi |
|---|---|
| Network timeout/tạm mất mạng | Paused/Waiting, retry có exponential backoff + jitter. |
| `429`/`503` có `Retry-After` | Tôn trọng thời gian retry theo server nếu phù hợp; không spam request. |
| HTTP `401` | Refresh session/URL khi contract cho phép; nếu user logout thì dừng. |
| HTTP `403` | Có thể do URL hết hạn hoặc không đủ quyền; hỏi backend metadata/auth thay vì retry vô hạn. |
| `404/410` | Terminal/asset version không còn; có UX phù hợp. |
| `200` khi đang resume `Range` | Restart representation, không ghép. |
| File/DB full hoặc quota reserve fail | Dừng/giải phóng, yêu cầu người dùng giải phóng dung lượng. |
| Hash mismatch | Không commit, quarantine/xóa staging và báo lỗi integrity. |
| User Cancel | Không tự retry. |

**Không triển khai retry bằng vòng lặp vô hạn trong UI thread**. Ngay cả lỗi tạm thời cũng cần retry budget, cancellation, backoff và điều kiện nền tảng.

## 12. Chiến lược cache: tránh rò account và tránh “đã tải” giả

### 12.1. HTTP cache và application media cache khác nhau

`OkHttp Cache` hoặc `URLCache` có thể tái dùng HTTP response theo headers, nhưng một trình phát media thường có **buffer/cache policy riêng**, và DRM/segment access có thể đi qua loader khác. Không tự suy rằng vì app cài OkHttp Cache nên Media3/AVPlayer **đã dùng chung cache đó**. Cần cấu hình data source/URL loading và kiểm tra behavior thực tế.

### 12.2. Cache key phải bao gồm phiên bản và quyền

Ví dụ khóa logic:

~~~text
cacheKey = hash(
  accountNamespace,
  mediaId,
  version,
  representationId,
  drmVariantIfApplicable
)
~~~

Không chỉ lấy `mediaId=VID-101` nếu hai tài khoản hoặc hai versions được truy cập khác nhau. URL signed có thể **đổi theo request** dù bytes không đổi, vì thế dùng full signed URL như cache key sẽ tạo nhiều entry vô ích; ngược lại, gộp URL thành cùng key mà không xét **content version/owner** gây dữ liệu lẫn. Thư viện phải tuân chính sách bảo vệ file nội bộ và backend auth.

### 12.3. Khi nào invalidate?

- Nội dung được thay bằng version khác.
- Người dùng logout/đổi account và policy yêu cầu xóa hoặc khóa offline media.
- Offline license/permission hết hạn.
- File hỏng, checksum không khớp hoặc bị OS/storage cleanup.
- Quota eviction hợp lệ (và cập nhật catalog).

**Không xóa dữ liệu đang phát trước khi giải phóng media lease một cách an toàn**. Với player cache, có thể có segments đang được dùng; phối hợp eviction với download/player layer để tránh corrupt file.

### 12.4. Prefetch có lợi nhưng có chi phí

Prefetch thumbnail/metadata hoặc một đoạn đầu media khi người dùng sắp mở có thể giảm latency, nhưng **không** tự tải trước cả playlist/video chỉ vì một cell đi vào viewport. Chọn policy theo Wi-Fi/data saver/battery, foreground state, user opt-in và mục đích truy cập. Khi người dùng cuộn qua hàng trăm media cards, aggressive prefetch có thể tiêu tốn hàng GB dữ liệu.

### 12.5. Offline availability phải được tính lại

Không duy trì một Boolean `isDownloaded` trong Preferences mãi. Khi mở app, kiểm tra offline catalog và file/package existence, version, license, account access; nếu cache đã evict hoặc file bị xóa, chuyển sang `OfflineUnavailable` chứ không báo phát được rồi crash.

## 13. Ảnh lớn và âm thanh dài: cùng nguyên tắc nhưng pipeline khác

### 13.1. Không giải mã ảnh kích thước đầy đủ để hiển thị thumbnail

Ảnh 12.000 × 8.000 pixel khi giải mã RGBA 4 byte/pixel có thể cần gần:

\[
12\,000\times8\,000\times4 =
384\,000\,000\text{ byte}\approx 366{,}2\ \text{MiB},
\]

**chưa tính decoder buffer, copy và overhead**. Dù JPEG nén chỉ vài chục MiB, decode toàn bộ để hiển thị thẻ 200 × 120 px vẫn có thể gây OOM.

- Android: dùng `BitmapFactory.Options.inJustDecodeBounds`/`inSampleSize` hoặc thư viện ảnh với downsampling, cache giới hạn và lifecycle.
- iOS: `CGImageSourceCreateThumbnailAtIndex` với options phù hợp, hoặc image pipeline/downsampling trước khi tạo `UIImage`/`SwiftUI.Image` lớn.
- Với ảnh riêng tư, tránh tải URL quá sớm khi thumbnail đủ dùng; đọc EXIF/orientation theo yêu cầu, tránh lộ GPS không cần thiết.

### 13.2. Audio long-form cũng cần buffer

Đối với podcast/audio dài, Media3/AVPlayer có thể phát progressive/HLS. `MediaRecorder`/`AVAudioRecorder` là công cụ **ghi âm**, không phải downloader/player dành cho media dài; đừng trộn acquisition resource của microphone với offline audio playback.

Nếu người dùng nghe một ghi chú 30 giây local, phát từ file riêng tư có thể đơn giản hơn adaptive streaming. Nếu audio 3 giờ trên server, cần cache/seek/buffer và background audio policy riêng. Trong cả hai, khi user chuyển màn, **quyết định player/session có tiếp tục** theo UX, không chỉ dựa vào việc View còn composition.

### 13.3. Media metadata không nhất thiết đã tin cậy

Tên file, duration, width/height, thumbnail, codec, hash có thể sai hoặc giả. Đặt giới hạn kích thước/timeout và validate ở client khi mở; ở backend còn cần kiểm tra loại media khi user upload. Không lấy filename do máy chủ gửi làm đường file thực tế có thể chứa `../`.

## 14. Android: tải file lớn bằng luồng byte thay vì ByteArray toàn bộ

Một downloader ứng dụng có thể dùng HTTP client như OkHttp để đọc `ResponseBody.byteStream()` trong `Dispatchers.IO`, ghi từng buffer vào file staging và báo progress. Điểm quan trọng là **streaming bytes**, **đóng tài nguyên**, kiểm tra status và **không công bố hoàn chỉnh trước verify**.

### 14.1. Mẫu Kotlin tối giản cho lần tải full đầu tiên

~~~kotlin
import java.io.File
import java.io.FileOutputStream
import java.security.MessageDigest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request

data class StagedDownload(
    val bytesWritten: Long,
    val sha256Hex: String
)

suspend fun stageFullFile(
    client: OkHttpClient,
    url: String,
    staging: File
): StagedDownload = withContext(Dispatchers.IO) {
    require(!staging.exists()) {
        "Staging file must be a new private path"
    }

    val call = client.newCall(
        Request.Builder().url(url).build()
    )

    try {
        call.execute().use { response ->
            check(response.code == 200) {
                "Unexpected HTTP status: " + response.code
            }
            val body = requireNotNull(response.body)
            val digest = MessageDigest.getInstance("SHA-256")
            var total = 0L

            body.byteStream().use { input ->
                FileOutputStream(staging).use { output ->
                    val bytes = ByteArray(64 * 1024)
                    while (true) {
                        currentCoroutineContext().ensureActive()
                        val count = input.read(bytes)
                        if (count < 0) break
                        if (count == 0) continue

                        output.write(bytes, 0, count)
                        digest.update(bytes, 0, count)
                        total += count
                    }
                }
            }

            StagedDownload(
                bytesWritten = total,
                sha256Hex = digest.digest().joinToString("") {
                    "%02x".format(it.toInt() and 0xff)
                }
            )
        }
    } catch (error: Throwable) {
        // Caller quyết định giữ/xóa staging để retry.
        // Không công bố là OfflineReady.
        throw error
    }
}
~~~

**Giới hạn ví dụ:**

- Đây là downloader **từ byte 0**, không tự hỗ trợ `Range/If-Range`, signed URL refresh, retry, progress reporting hay commit metadata. Nếu HTTP client trả `206` ngoài dự tính, mẫu **không ghi**.
- `ensureActive()` kiểm tra cancellation giữa các lần đọc, nhưng một **blocking `input.read()`** có thể chưa dừng ngay khi `Job` bị cancel. Production cần gắn cancellation với `Call.cancel()`, ví dụ qua OkHttp coroutine adapter/callback cancellation hoặc coordinator sở hữu `Call`, và đảm bảo cleanup.
- Dữ liệu lớn hơn free space có thể gây `IOException`; cần reserve/quota trước và xử lý local error.
- `sha256Hex` chỉ là hash được tính, **chưa là integrity verification** nếu không so với expected hash từ metadata tin cậy.
- Code không làm `FileOutputStream.fd.sync()`, rename, DB transaction hoặc background scheduling; **chưa** cam kết durable offline.
- URL phải là HTTPS endpoint được cho phép theo auth policy. Không in URL nếu chứa chữ ký/token trong exception logs.

### 14.2. Khi resume, không tái dùng hàm full-download tùy tiện

Downloader resume cần **append mode** chỉ khi nhận `206` với `Content-Range`/validator đúng. Nếu `200`, tạo **staging mới** hoặc reset file trước khi ghi; nếu `416`, reconcile. Hash của partial content có thể được lưu checkpoint riêng hoặc tính lại khi verify toàn file; không nối tiếp digest sai phiên bản.

### 14.3. Đừng hiển thị progress sai

Nếu `Content-Length` không có, server nén/stream chunked hoặc dùng HLS segments, `bytesRead/totalBytes` có thể **không tính được phần trăm đúng**. UI dùng progress **indeterminate** hoặc lượng bytes nhận có chú giải. Với Media3 offline HLS, API offline download riêng cung cấp progress theo download state/segment, không áp `Content-Length` của manifest `.m3u8` làm total size của video.

## 15. Android: phát media bằng Media3 ExoPlayer

**AndroidX Media3 ExoPlayer** là lựa chọn phổ biến cho video/audio playback với buffering, track selection và hỗ trợ progressive, HLS hoặc DASH qua module tương ứng. Nó không biến tệp đã tải offline thành media được index tự động: cần cấu hình **data source/cache**, local URI và quyền/DRM đúng.

### 15.1. Tạo player có lifecycle owner rõ

~~~kotlin
import android.content.Context
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.exoplayer.ExoPlayer

fun createHlsPlayer(
    context: Context,
    manifestUrl: String
): ExoPlayer {
    val player = ExoPlayer.Builder(
        context.applicationContext
    ).build()

    val media = MediaItem.Builder()
        .setUri(manifestUrl)
        .setMimeType(MimeTypes.APPLICATION_M3U8)
        .build()

    player.setMediaItem(media)
    player.prepare()
    return player
}
~~~

Mẫu chỉ **khởi tạo và prepare**; không tự phát khi user chưa có ý định, không tự thêm DRM, auth headers, cache policy, subtitle tracks hay audio focus. Với DASH dùng MIME thích hợp như `MimeTypes.APPLICATION_MPD` và thêm **media3-exoplayer-dash**. Với HLS thêm **media3-exoplayer-hls**; không chỉ thêm `media3-exoplayer` rồi cho rằng mọi module đều có sẵn. Kiểm tra phiên bản Media3/Compose tương thích trong project.

### 15.2. Giải phóng player khi owner hết hiệu lực

Trong Jetpack Compose, có thể sở hữu ExoPlayer theo destination và dùng `DisposableEffect` để release:

~~~kotlin
@Composable
fun PlaybackRoute(
    url: String,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current.applicationContext
    val player = remember(url) {
        createHlsPlayer(context, url)
    }

    DisposableEffect(player) {
        onDispose {
            player.release()
        }
    }

    AndroidView(
        modifier = modifier,
        factory = { viewContext ->
            PlayerView(viewContext).apply {
                this.player = player
            }
        },
        update = { view ->
            view.player = player
        },
        onRelease = { view ->
            view.player = null
        }
    )
}
~~~

Cần import Compose `remember`, `DisposableEffect`, `AndroidView`, `LocalContext` và Media3 `PlayerView`. Đây là **mẫu ownership tối thiểu**, phù hợp khi playback **chỉ sống cùng screen** và người dùng đã chủ động yêu cầu xem. Nếu đổi URL hoặc destination bị dispose, instance cũ được release. Một số Compose UI versions có overload `AndroidView(onRelease=...)` khác nhau; kiểm tra API của phiên bản project.

**Giới hạn thực tế:** một destination trong back stack có thể vẫn tồn tại trong Composition, hoặc app chuyển background mà không dispose player. Vì thế production phải **điều khiển pause/play theo lifecycle thích hợp**, audio focus và user intent. Nếu sản phẩm cho **nghe audio nền**, player owner có thể là `MediaSessionService`/foreground media playback session hợp lệ, **không** đặt nó vào Composable rồi mong tiếp tục khi screen mất.

### 15.3. Player states không đồng nghĩa download states

| ExoPlayer state | Hiểu đúng |
|---|---|
| `STATE_IDLE` | Chưa prepare hoặc reset, không phải “media không tồn tại”. |
| `STATE_BUFFERING` | Đang cần dữ liệu để phát/seek; có thể là trạng thái tạm. |
| `STATE_READY` | Đủ dữ liệu để bắt đầu/tiếp tục; **không** có nghĩa file đã tải đầy đủ. |
| `STATE_ENDED` | Playback đã tới cuối timeline; **không** chứng minh offline package tồn tại. |
| `onPlayerError` | Cần phân loại nguồn/decoder/DRM/network, không map hết thành “không có mạng”. |

`playWhenReady` và `isPlaying` khác nhau: player có thể được yêu cầu phát nhưng vẫn buffering hoặc tạm ngừng vì điều kiện khác. Đừng dùng `isPlaying=false` như bằng chứng tài khoản mất quyền.

### 15.4. Chất lượng, subtitles, accessibility

Media3 có track selection controls và metadata về audio/video/subtitles. Khi product muốn giảm dữ liệu, có thể cho user chọn quality ceiling hoặc data saver; **đừng cố chọn bitrate cụ thể không có trong manifest**. Hiển thị phụ đề/captions, TalkBack controls, orientation/adaptive layout và âm lượng phù hợp. Đối với nội dung riêng tư, tránh hiển thị tiêu đề/thumbnails nhạy cảm trên màn khóa nếu người dùng chưa đồng ý.

## 16. Android: tải HLS/DASH để phát offline bằng Media3

Khi nội dung phát theo HLS/DASH, một URL `.m3u8`/`.mpd` chỉ là **manifest**. Tải riêng vài KB manifest bằng HTTP rồi báo “đã tải video” là sai: cần những segments, tracks, metadata và DRM keys/license nếu có. **Media3 offline download** có các thành phần như `DownloadRequest`, `DownloadManager` và `DownloadService` cho bài toán tải nội dung media.

### 16.1. Hai `DownloadManager` khác nhau

| Tên | Namespace | Công dụng |
|---|---|---|
| **Media3 DownloadManager** | `androidx.media3.exoplayer.offline.DownloadManager` | Quản lý media download, tracks/segments và offline index/cache. |
| **Android platform DownloadManager** | `android.app.DownloadManager` | Dịch vụ hệ thống tải tài nguyên HTTP, có notification/storage/rules riêng. |

**Không** khởi tạo `android.app.DownloadManager` rồi mong nó hiểu manifest HLS thành offline package hoàn chỉnh. Khi viết import, dùng **fully qualified API hoặc alias có chủ đích** để tránh trộn hai manager.

### 16.2. Tạo yêu cầu tải HLS

~~~kotlin
import androidx.media3.common.MimeTypes
import androidx.media3.exoplayer.offline.DownloadRequest
import androidx.media3.exoplayer.offline.DownloadService
import android.net.Uri

fun queueHlsOfflineDownload(
    context: Context,
    downloadId: String,
    playlistUri: Uri
) {
    val request = DownloadRequest.Builder(
        downloadId,
        playlistUri
    )
        .setMimeType(MimeTypes.APPLICATION_M3U8)
        .build()

    DownloadService.sendAddDownload(
        context,
        NotebookDownloadService::class.java,
        request,
        false
    )
}
~~~

`NotebookDownloadService` là class ứng dụng phải tự triển khai, **không có sẵn**. Một implementation thực cần:

- Service/Manifest declaration, version Media3 tương thích và foreground-service behavior/notification policy theo Android/target SDK.
- Cung cấp cùng **Media3 DownloadManager, DownloadIndex, Cache, DataSource.Factory và DownloadNotificationHelper** tại process/service owner phù hợp.
- Chọn offline tracks/quality nếu backend cung cấp nhiều variants, quản lý requirements/quota.
- Kết nối player với **cache-based data source** tương thích khi phát offline; không chỉ mở network playlist URL.
- Trạng thái và lifecycle của download service; auth headers, signed URL refresh và DRM license nếu có.
- Chính sách cache partition theo account và cleanup metadata khi logout/hết hạn.

Vì thiếu các cấu hình trên, đoạn code này chỉ minh họa **cách gửi một Media3 download request**, **không** là dịch vụ tải HLS đầy đủ đã biên dịch.

### 16.3. Media3 download state

Trong Media3, đối tượng download/index cung cấp các trạng thái như queued/downloading/completed/failed/removing tùy phiên bản. Ứng dụng nên map chúng sang domain UI state; **Completed của Media3** chứng minh media segments/index đạt định nghĩa tải của manager, nhưng business policy vẫn phải kiểm tra **owner, version, license và integrity** trước khi nói “Có thể xem offline”.

### 16.4. Tránh hai download engines cùng ghi một cache

Nếu một WorkManager tự tải segments vào thư mục A trong khi Media3 DownloadManager dùng cache B, player có thể không nhìn thấy segments, hoặc hai hệ thống xóa dữ liệu của nhau. Chọn **một media offline pipeline có chủ sở hữu rõ**. Muốn tự viết downloader progressive thì dùng file/catalog riêng; muốn offline HLS/DASH thì ưu tiên công cụ hỗ trợ manifest/segment và DRM semantics.

### 16.5. Signed URL đổi và cache key

Playlist signed URL có thể hết hạn giữa download. Ứng dụng cần hợp đồng refresh URL/headers, không mặc định Media3 biết xin URL mới từ backend có session. Cache key phải gắn media/version/account; nếu content provider thay manifest/segment URLs mà không giữ ổn định content identity, cần giải quyết trước khi hứa resume xuyên phiên.

## 17. Android: tải nền, WorkManager và platform DownloadManager

### 17.1. Chọn đúng cơ chế theo sản phẩm

| Trường hợp | Hướng cân nhắc | Ràng buộc |
|---|---|---|
| Tải vài tệp ngắn trong màn foreground. | Coroutine + OkHttp, UI sở hữu intent, repository quản lý staging. | Hủy/cleanup khi user rời màn tùy UX. |
| Người dùng bấm “Tải để xem offline” và muốn tiến trình bền qua rời màn. | **Media3 DownloadService** cho HLS/DASH; **WorkManager** hoặc managed transfer phù hợp cho file progressive. | Background execution/FGS policy, quota, auth và trạng thái bền. |
| Một file công khai muốn hệ thống xử lý như một download. | `android.app.DownloadManager`. | Hợp với system-managed HTTP file transfer, xem xét destination, auth, privacy, status. |
| Trình phát audio tiếp tục khi tắt màn. | Media3 MediaSession/MediaSessionService theo use case. | Playback foreground-service policy và user-visible controls, **không phải download engine**. |

### 17.2. WorkManager là scheduler, không phải codec/streaming player

Một `CoroutineWorker` có thể được lên lịch với `Constraints` như chỉ chạy khi có kết nối mạng không đo cước, báo tiến độ, retry và lưu download operation trong DB:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleOfflineFileDownload(
    context: Context,
    mediaOperationId: String
) {
    val request = OneTimeWorkRequestBuilder<
        ProgressiveMediaDownloadWorker
    >()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.UNMETERED
                )
                .build()
        )
        .build()

    WorkManager.getInstance(context)
        .enqueueUniqueWork(
            "download-" + mediaOperationId,
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

`ProgressiveMediaDownloadWorker` là worker do dự án xây; **ví dụ chưa truyền operation ID qua input Data**, chưa thể tải thật. Production cần gửi một **opaque operationId** vào WorkRequest, rồi Worker đọc state/owner/URL qua repository, không hardcode signed URL hoặc token vào unique work name. `UNMETERED` là policy minh họa cho tải lớn, không có nghĩa người dùng luôn muốn chờ Wi-Fi; cho user chọn nếu phù hợp.

WorkManager có thể trì hoãn theo OS constraints, battery saver, quotas và background restrictions. **Không hứa “tiếp tục ngay khi người dùng khóa máy” hoặc “hoàn tất đúng 12:00”**. Với long-running workers/foreground services, các yêu cầu service type/notification của Android/target và WorkManager versions phải được xem xét riêng.

### 17.3. DownloadManager của Android có thích hợp dữ liệu riêng tư không?

`android.app.DownloadManager` hữu ích cho **system-managed file downloads** với persistence/notification/resume theo cơ chế của hệ thống. Tuy nhiên:

- Tùy API/destination, file có thể được đưa vào vị trí người dùng/ứng dụng khác truy cập; không mặc định phù hợp **media riêng tư theo account**.
- Auth headers/signed URL expiry, checksum và quyền offline phải được app kiểm tra trước/sau.
- Progress/state cần query qua download ID, không dùng callback của UI làm nguồn thật.
- Không dùng nó để giải mã HLS/DASH, xử lý DRM offline license hoặc triển khai một custom catalog/eviction policy một cách tự động.

Nếu yêu cầu là media riêng tư có download policy phức tạp, ưu tiên **app-managed staging/offline store** hoặc Media3 offline pipeline. Nếu download public file để user lưu vào Downloads, platform manager có thể thuận tiện.

### 17.4. Hủy job khác với xóa asset đã commit

Khi user chọn “Hủy tải”:

1. Invalidate operation để callback không commit muộn.
2. Cancel WorkManager/Media3 download hoặc platform DownloadManager request theo API tương ứng.
3. Chờ/đối chiếu trạng thái cleanup, giữ/xóa `.part` theo policy.
4. Giải phóng reservation; cập nhật catalog.
5. **Không xóa asset offline khác** đang được user giữ hoặc file nội dung người dùng đã tạo chưa đồng bộ.

### 17.5. Process death và khởi động lại

Worker/DownloadService có thể bị OS dừng và khởi tạo lại theo scheduler, **không bảo đảm cùng instance Java/Kotlin sống mãi**. Persist operation metadata/bytes checkpoint và reconcile tệp khi process mới khởi chạy. Không dựa vào một `var downloadedBytes` trong ViewModel để tiếp tục file 300 MiB.

## 18. Android: đường dẫn file, URI và an toàn lưu trữ

### 18.1. App-private storage

| API | Phạm vi gợi ý | Đặc tính |
|---|---|---|
| `context.cacheDir` | Thumbnail, segment cache, staging có thể xây lại. | Có thể dọn; không cam kết tồn tại lâu dài. |
| `context.filesDir` | Offline assets có chính sách giữ, dữ liệu app-managed. | Private app storage, bị xóa khi uninstall; cần quota/security. |
| `MediaStore` | User-visible media theo mục tiêu xuất bản/lưu vào shared library. | Dùng đúng loại collection, scoped storage và privacy. |
| `ACTION_CREATE_DOCUMENT`/Storage Access Framework | User chọn nơi xuất file. | URI permission theo grant; không suy ra raw file path. |
| `FileProvider` | Chia sẻ tệp app-private với ứng dụng ngoài có kiểm soát. | Dùng `content://` grant, không dùng `file://` tùy tiện. |

Không xin broad storage permission chỉ để tải MP4 vào `filesDir` của ứng dụng. Ngược lại, nếu user chọn “Lưu vào Downloads” hoặc “Chia sẻ”, cần chủ động **export** theo cơ chế nền tảng thay vì đưa file private path ra cho app khác.

### 18.2. Không xử lý URL như tên file

~~~text
Sai:
  finalPath = filesDir + "/" + serverUrl.substringAfterLast("/")

Đúng hơn:
  finalPath = privateStorageRoot
            + "/" + accountNamespace
            + "/" + opaqueMediaId
            + "/" + verifiedVersion
            + "/asset.bin"
~~~

`opaqueMediaId`/`version` phải được normalize/validate, không nhận `../`, slash hoặc ký tự dẫn đến path traversal. Định dạng tệp/extension có thể dựa vào metadata đã kiểm tra, không chỉ dựa vào `Content-Disposition` của response. Tránh để signed URL xuất hiện trong tên file hoặc log.

### 18.3. Atomic-ish commit với tệp tạm

Ghi tệp mới trong cùng private filesystem, đóng/kiểm tra và đổi sang final path có thể giảm cửa sổ trạng thái nửa chừng. Nhưng **File.renameTo()** có kết quả Boolean, khác nhau theo filesystem và không tương đương một DB transaction. Nếu rename thất bại, không đánh dấu catalog `OfflineReady`. Tại lần app mở tiếp theo, reconcile những final files không có catalog hoặc catalog không thấy file.

### 18.4. Không xử lý file media như dữ liệu không giới hạn

Mỗi request cần kiểm tra **size cap, deadline, content-type, container/codec support và disk budget**. Server có thể bỏ Content-Length, trả nhiều bytes hơn công bố hoặc đổi response khi redirect; downloader phải dừng khi vượt quota, không chờ storage full. Có thể streaming hash trong lúc ghi, nhưng hash final phải đối chiếu trusted expected value.

## 19. Android: lifecycle, audio focus và người dùng rời màn

### 19.1. Player và download có thể có owner khác nhau

~~~text
Playback owner: VideoDetail destination
  onStart/onResume → có thể tiếp tục khi user intent còn
  onStop/Back       → pause/release nếu video-only UX

Download owner: OfflineDownloadCoordinator
  vẫn có thể tiếp tục khi màn VideoDetail bị pop
  theo OS policy, WorkManager/Media3 service và user choice

Asset owner: OfflineMediaRepository
  sống theo app/account/storage policy, không theo Activity instance
~~~

Nếu user bấm **Tải offline** rồi Back, app có thể tiếp tục tải nếu chính sách UI đã giải thích và cơ chế nền tảng phù hợp; nếu user bấm **Hủy**, phải dừng. Đừng dùng `DisposableEffect.onDispose` của player để xóa download đã đăng ký ở repository.

### 19.2. Audio focus và media controls

Khi phát video/audio, cân nhắc audio focus, media session, headset unplug, Bluetooth route changes và thông báo/control trên màn khóa theo loại ứng dụng. Media3 có hỗ trợ audio attributes/audio focus và MediaSession phù hợp, nhưng **không tự động** biến mọi player embedded trong Compose thành background media player được phép. Với video-only, khi app background có thể pause; với podcast có chủ ý nghe nền, dùng session/service thiết kế cho media playback.

### 19.3. Quyền khi người dùng đổi tài khoản

U-17 đang tải VID-101, rồi logout; U-28 login khi download vẫn đang hoạt động:

- Operation cũ phải **bị invalidated hoặc gắn đúng account U-17 theo policy**, không tự đổi owner sang U-28.
- Media3/cache keys, file paths và offline catalog phải tách account.
- Kết quả download đến muộn không được tạo `OfflineReady` trong thư viện U-28.
- Signed URL hết hạn sau logout có thể vẫn tạm truy cập được; điều đó **không phải authorization mới**.
- Nếu sản phẩm chọn giữ tài liệu U-17 trên thiết bị dùng chung, phải bảo vệ khả năng xem/giải mã dưới account U-28; có thể xóa theo logout policy và business requirements.

### 19.4. Sau rotation hoặc process recreation

Một ViewModel player có thể sống qua rotation nhưng player view/surface phải gắn lại đúng Activity; một download job persist qua process có thể tiếp tục ở service/worker mới, **không** giữ cùng Java object. UI đọc `OfflineDownloadOperation` từ repository/manager, không tạo download thứ hai chỉ vì `LaunchedEffect` chạy lại.

## 20. iOS: tải tệp lớn bằng URLSession download task

Trên iOS, `URLSession` cung cấp **data tasks**, **download tasks** và **upload tasks**. Với một tệp lớn cần đưa xuống đĩa, download task thường phù hợp hơn cách nạp toàn bộ response vào một `Data` khổng lồ. Với Swift concurrency, `URLSession.download(from:)` trả một **URL tới tệp tạm do hệ thống tạo** và `URLResponse` khi hoàn tất.

### 20.1. Tải vào file tạm rồi di chuyển ngay

~~~swift
import Foundation

enum MediaDownloadError: Error {
    case unexpectedResponse
    case httpFailure(Int)
    case destinationAlreadyExists
}

struct StagedFile {
    let localURL: URL
    let response: HTTPURLResponse
}

func stageFile(
    remoteURL: URL,
    stagingURL: URL,
    session: URLSession = .shared
) async throws -> StagedFile {
    let (temporaryURL, response) =
        try await session.download(from: remoteURL)

    guard let http = response as? HTTPURLResponse else {
        throw MediaDownloadError.unexpectedResponse
    }
    guard http.statusCode == 200 else {
        throw MediaDownloadError.httpFailure(http.statusCode)
    }

    let fileManager = FileManager.default
    try fileManager.createDirectory(
        at: stagingURL.deletingLastPathComponent(),
        withIntermediateDirectories: true
    )
    guard !fileManager.fileExists(
        atPath: stagingURL.path
    ) else {
        throw MediaDownloadError.destinationAlreadyExists
    }

    // Tệp download tạm phải được move/copy tới nơi app sở hữu
    // trước khi vòng đời callback/download task kết thúc.
    try fileManager.moveItem(
        at: temporaryURL,
        to: stagingURL
    )
    return StagedFile(localURL: stagingURL, response: http)
}
~~~

Mẫu minh họa **download task foreground/async**, không chứa hết mọi bước production:

- URL đã được phép truy cập, có HTTPS/auth policy và được cấp hợp lệ; nếu URL signed hết hạn cần xin lại qua backend.
- Tệp `stagingURL` phải là **đường private/opaque mới, do app cấp**, không nhận trực tiếp filename từ server. Có race fileExists/move nếu nhiều writers; quản lý download bằng coordinator/unique destination.
- Kiểm tra size/hash/ETag và quota sau khi move, rồi mới commit offline catalog. `http.statusCode==200` là hợp lý cho full download mới; với resume `206` cần thuật toán riêng.
- Không tuyên bố tệp đã bền vững sau `moveItem`; có thể cần file protection, backup exclusion, consistency recovery.
- API `download(from:)` không phải background transfer API; khi user rời app, **không bảo đảm** phiên tải tiếp tục như URLSession cấu hình nền.

### 20.2. Đừng dùng `data(for:)` để giữ cả video trong RAM

~~~swift
// Không phù hợp cho file lớn nếu Data giữ toàn bộ response:
let (bytes, response) = try await URLSession.shared.data(
    from: url
)

// Phù hợp hơn cho download tệp lớn:
let (temporaryFile, response) = try await URLSession.shared.download(
    from: url
)
~~~

`URLSession.data(from:)` hữu ích với JSON, metadata, thumbnail nhỏ hoặc trường hợp cần bytes có giới hạn. Nó không phải API “bị cấm”, chỉ cần xét memory budget. Download task giúp hệ thống ghi xuống một temporary file, còn app cần **move file kịp thời** và quản lý quota.

### 20.3. Đọc kết quả tạm ngay khi có callback

Trong delegate-based `URLSessionDownloadDelegate.urlSession(_:downloadTask:didFinishDownloadingTo:)`, hệ thống cung cấp `location: URL` tới file tạm. File này được quản lý ngắn hạn; **di chuyển/copy tới vị trí app kiểm soát ngay trong callback** trước khi callback kết thúc. Nếu chỉ lưu đường URL tạm trong database và đọc sau vài giờ, file có thể đã bị xóa.

### 20.4. Resume bằng resume data có điều kiện

`URLSessionDownloadTask.cancel(byProducingResumeData:)` có thể cung cấp **resume data** cho một số điều kiện, và `URLSession.downloadTask(withResumeData:)`/các API tương ứng có thể tạo task tiếp tục. Tuy nhiên:

- Resume data **không bảo đảm luôn có** hoặc luôn dùng được; tùy response/server, transfer state, OS và tình huống hủy.
- Không coi resume data là representation/version validator độc lập; vẫn phải kiểm tra final asset integrity/authorization.
- Resume data có thể chứa metadata nhạy cảm liên quan URL/headers; bảo vệ trong private storage và xóa theo account/expiry.
- Nếu server không hỗ trợ range hoặc asset đổi, client có thể phải **tải lại từ đầu**.

Không hứa resume chính xác từ byte N trên mọi server chỉ vì `URLSession` cung cấp API resume.

## 21. iOS: background URLSession cho download tiếp tục ngoài màn hình

Một user có thể chọn tải video offline rồi chuyển sang app khác. `URLSessionConfiguration.background(withIdentifier:)` cho phép hệ thống quản lý một số transfers ngoài tiến trình UI và có thể relaunch app để giao callbacks, **trong các điều kiện OS hỗ trợ**.

### 21.1. Tạo background session

~~~swift
import Foundation

final class BackgroundMediaDownloader: NSObject,
    URLSessionDownloadDelegate {

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier: "org.example.notebook.media.downloads"
        )
        config.sessionSendsLaunchEvents = true
        config.isDiscretionary = false
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func enqueue(remoteURL: URL) -> Int {
        let task = session.downloadTask(with: remoteURL)
        task.resume()
        return task.taskIdentifier
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        // Tại đây:
        // 1. Map taskIdentifier → operation owner/media/version.
        // 2. Chuyển location vào private staging file ngay.
        // 3. Kiểm tra HTTP status, length, hash, auth/license.
        // 4. Commit catalog hoặc ghi lỗi theo operation ID.
        // Không lưu location tạm để sử dụng sau callback.
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Phân loại completion/error; reconcile metadata.
    }

    func urlSessionDidFinishEvents(
        forBackgroundURLSession session: URLSession
    ) {
        // Giao cho AppDelegate/owner gọi completionHandler
        // do UIApplication cung cấp, đúng thời điểm.
    }
}
~~~

Đây là **khung delegate**, không phải downloader hoàn chỉnh: chưa lưu task mapping bền vững, chưa implement move/checksum, AppDelegate callback, concurrency synchronization, authorization refresh hoặc background-safe file protection. Dùng một **identifier ổn định và duy nhất** cho cùng background session policy; không tạo identifier ngẫu nhiên mỗi lần mở app rồi để lại những sessions không quản lý được.

### 21.2. Xử lý app relaunch và delegate events

Với UIKit app lifecycle, OS có thể gọi:

~~~swift
func application(
    _ application: UIApplication,
    handleEventsForBackgroundURLSession identifier: String,
    completionHandler: @escaping () -> Void
) {
    // App giữ completionHandler theo background session ID.
    // Recreate/reattach URLSession bằng cùng identifier + delegate.
    // Khi nhận urlSessionDidFinishEvents, hoàn tất
    // thao tác cập nhật trạng thái/UI thích hợp và gọi handler.
}
~~~

Đây là **method sketch** cần đặt trong AppDelegate/ứng dụng UIKit phù hợp với target và scene lifecycle; không phải function global độc lập chạy được. Khi dùng SwiftUI App lifecycle, vẫn cần tích hợp delegate/lifecycle entry points đúng. App không nên gọi completion handler trước khi xử lý xong các events/handoff cần thiết, cũng không giữ handler vô hạn.

### 21.3. Background session không hứa chạy ngay hoặc hoàn tất sau force-quit

OS có thể trì hoãn transfers dựa trên battery, mạng, discretionary scheduling và tài nguyên. Nếu user **force-quit app từ app switcher**, iOS thường không tự relaunch app để xử lý background transfers như tình huống OS-initiated termination; **không hứa** transfer vẫn sẽ hoàn tất trong mọi trường hợp. Khi app mở lại, enumerate tasks/reconcile local catalog thay vì giả định đã có file.

### 21.4. HTTP/file validation và auth khi app không foreground

Background download có thể dùng một signed URL đã hết hạn khi OS bắt đầu transfer muộn. Nếu background service cần auth refresh, không nên giả định có thể chạy tùy ý một network/login flow tương tác ngoài app. Thiết kế signed URL TTL/refresh contract hoặc chấp nhận thất bại và yêu cầu user thử lại. Trước commit, xác minh owner/version/HTTP result và file, không chỉ `didFinishDownloadingTo`.

### 21.5. Tải nền khác phát nền

`URLSessionConfiguration.background` quản lý network transfer, **không** cấp quyền cho camera/microphone hoặc làm `AVPlayer` tiếp tục phát trong nền. Nếu ứng dụng cần nghe audio với màn hình khóa, phải thiết kế **AVAudioSession + Background Modes** và media control policy riêng. Không gộp tất cả vào “background enabled”.

## 22. iOS: phát progressive và HLS bằng AVPlayer

`AVPlayer` hỗ trợ phát local/remote media, đặc biệt **HLS native** trên iOS. Màn hình SwiftUI có thể dùng `VideoPlayer` hoặc giao diện UIKit với `AVPlayerLayer`/`AVPlayerViewController`. Một URL từ server chỉ là **đầu vào cần authorization**, không phải bảo đảm codec/DRM và khả năng truy cập.

### 22.1. Player owner tách khỏi View.body

~~~swift
import SwiftUI
import AVKit

@MainActor
final class VideoPlaybackOwner: ObservableObject {
    @Published private(set) var player: AVPlayer?

    func open(url: URL) {
        close()
        player = AVPlayer(
            playerItem: AVPlayerItem(url: url)
        )
        // Không tự phát nếu UX yêu cầu user bấm Play.
    }

    func close() {
        player?.pause()
        player?.replaceCurrentItem(with: nil)
        player = nil
    }
}

struct VideoDetailScreen: View {
    let url: URL
    @StateObject private var owner = VideoPlaybackOwner()

    var body: some View {
        Group {
            if let player = owner.player {
                VideoPlayer(player: player)
            } else {
                ProgressView("Đang chuẩn bị trình phát")
            }
        }
        .onAppear {
            owner.open(url: url)
        }
        .onChange(of: url) { _, newURL in
            owner.open(url: newURL)
        }
        .onDisappear {
            owner.close()
        }
    }
}
~~~

Đoạn code dùng biến thể `onChange(of:)` với hai tham số trên **iOS 17+**; với deployment target thấp hơn dùng overload phù hợp. Đây là mẫu **screen-bound owner**: khi màn biến mất, player được pause/release reference. Production cần phối hợp `scenePhase`/audio-session policy, buffer/error observer, item cleanup, deep link/expired URLs, duplicate onAppear guard và đăng ký KVO/time observers đúng cách.

**Đừng khởi tạo `AVPlayer(url:)` trực tiếp trong SwiftUI `body`**: `body` có thể được đánh giá lại và tạo nhiều player/items. Nếu app muốn playback tiếp khi điều hướng qua nhiều màn hoặc nghe audio nền, owner nên sống ở **audio/media session coordinator** rộng hơn với UX controls và background policy hợp lệ.

### 22.2. Theo dõi ready, buffering và lỗi

Các tín hiệu như `AVPlayerItem.status`, `timeControlStatus`, `isPlaybackLikelyToKeepUp` và các error/log observations cho biết quá trình phát. Cần quản lý lifetime/cleanup của KVO observers hoặc periodic time observer tokens khi item/player đổi, tránh callback vào ViewModel đã bị loại bỏ.

| Tín hiệu | Diễn giải |
|---|---|
| Player item `readyToPlay` | Có thể bắt đầu theo tài nguyên hiện tại, **không** xác nhận offline. |
| `waitingToPlayAtSpecifiedRate` | Đang chờ đủ điều kiện/buffer, không mặc nhiên “mất mạng”. |
| `playing`/`paused` | Trạng thái playback, không phải download progress. |
| Playback error | Có thể network, codec, DRM, expired token, IO, không dùng một lỗi chung. |
| Item đến cuối | Phát hết timeline, không chứng minh file offline đã commit. |

### 22.3. HLS manifest và AVPlayer

~~~swift
import AVFoundation

let manifest = URL(
    string: "https://media.example.invalid/master.m3u8"
)!
let player = AVPlayer(url: manifest)
// Player xử lý HLS manifest/segments theo network policy.
// Chưa cấu hình offline asset, DRM, auth hay lifecycle.
~~~

Đây là URL giả lập, chỉ cho thấy `AVPlayer` có thể nhận HLS URL. Nếu manifest/segment có authentication headers, signed URL expiry hoặc FairPlay, cần pipeline/server contract tương ứng. **Không** assume AVPlayer có thể phát một URL DASH `.mpd` chỉ vì Media3 trên Android phát được.

### 22.4. AVPlayer buffer không phải offline cache

Một video đã phát gần hết không đồng nghĩa tất cả segments được lưu bền vững và index hóa. Khi user rời app hoặc OS dọn cache, buffer có thể mất; nếu muốn “Xem offline”, phải dùng workflow offline media phù hợp.

### 22.5. Playback audio nền là một yêu cầu riêng

Với podcast/audio có chủ ý nghe nền, có thể cần cấu hình `AVAudioSession` category `playback`, Background Modes và lock-screen/media command controls theo policy, cùng interruption/route changes. Với video hướng dẫn không cần nền, pause khi scene background thường phù hợp. Không tự chọn background playback chỉ vì tệp đang tải offline.

## 23. iOS: tải HLS offline bằng AVAssetDownloadURLSession

**AVAssetDownloadURLSession** của AVFoundation được thiết kế cho tải **HLS assets** để phát offline; khác với việc dùng `URLSession.download(from:)` tải vài KB playlist `.m3u8`. Nó quản lý media selection, asset package và local playback URL theo hệ thống.

### 23.1. Luồng điển hình

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as OfflineDownloadCoordinator
    participant SESSION as AVAssetDownloadURLSession
    participant CDN as HLS CDN
    participant DB as Local Offline Catalog
    U->>APP: Tải VID-101 chất lượng offline
    APP->>APP: Kiểm tra owner/quota/license/metadata
    APP->>SESSION: Tạo AVAssetDownloadTask
    SESSION->>CDN: Tải manifest và segments theo HLS
    CDN-->>SESSION: Packages + progress
    SESSION-->>APP: Hoàn tất/đường local asset và errors
    APP->>APP: Kiểm tra offline policy/license/asset
    APP->>DB: Commit mediaId/version/account/local asset ref
    DB-->>U: Sẵn sàng ngoại tuyến
~~~

### 23.2. Mẫu API cấp cao

~~~swift
import AVFoundation

// Skeleton - downloadSession phải được tạo/configure riêng:
let asset = AVURLAsset(
    url: URL(
        string: "https://media.example.invalid/master.m3u8"
    )!
)

let task = downloadSession.makeAssetDownloadTask(
    asset: asset,
    assetTitle: "VID-101",
    assetArtworkData: nil,
    options: nil
)
task?.resume()
~~~

`downloadSession` cần là một **`AVAssetDownloadURLSession` được tạo từ background configuration và download delegate** theo API/OS version; snippet cố ý bỏ phần factory, delegate, track selection, FairPlay offline license và task metadata. Production cần xử lý **progress callbacks, local asset location, URL reattachment, errors, account/expiry và asset cleanup**; không chỉ gọi `resume()` rồi đánh dấu downloaded.

### 23.3. Offline HLS là asset package, không phải MP4 nguyên khối

`AVAssetDownloadURLSession` có thể tạo **tài nguyên offline được hệ thống quản lý** với địa chỉ local asset; không giả định nó trả đúng một file `VID-101.mp4` mà app có thể tự di chuyển sang Downloads. Lưu **tham chiếu asset hợp lệ** và dùng AVPlayer/AVURLAsset theo contract offline, không trực tiếp sửa nội dung package do OS quản lý.

### 23.4. Chọn rendition, subtitles và dung lượng

Offline package có thể bao gồm audio tracks, subtitles và video renditions theo lựa chọn API. Đặt policy dựa trên mức chất lượng cần thiết, dung lượng ước tính và sự hỗ trợ của player. Giá trị 72 MB tính từ 0,8 Mbit/s **không** tự dự đoán kích thước package có encryption, audio/subtitles và overhead.

### 23.5. DRM FairPlay và offline keys

Khi HLS dùng FairPlay, có thể cần `AVContentKeySession` và persistent content keys với license contract được provider cho phép. Không được lưu raw key vào `UserDefaults`/log hoặc giả định mọi license có thể offline. Khi user logout/asset hết hạn, quản lý key/asset theo quyền và retention policy; không bypass DRM để “bảo đảm” offline.

### 23.6. Tách download task khỏi màn hình

Một `AVAssetDownloadTask` có thể được quản lý bởi app-level downloader/repository thay vì SwiftUI `VideoDetailScreen`. Khi user chuyển màn, download tiếp tục theo background/session policy nếu được phép; khi user **hủy tải** thì phải cancel và reconcile package/metadata. Đừng để một `onDisappear` tự xóa offline package đã được user xác nhận giữ.

## 24. iOS: nơi lưu file, backup, file protection và dung lượng

### 24.1. Caches khác Application Support

| Thư mục | Ý nghĩa sử dụng | Cam kết |
|---|---|---|
| `temporaryDirectory` | File thao tác ngắn hạn/staging có thể tái tạo. | Có thể bị dọn; không coi là offline library. |
| `cachesDirectory` | Segment/thumbnail hoặc cache có thể tải lại. | OS có thể evict trong một số điều kiện. |
| `applicationSupportDirectory` | File dữ liệu app quản lý, offline content theo policy. | App chịu trách nhiệm quota/cleanup; uninstall xóa app container. |
| `documentDirectory` | Tài liệu user tạo/cần hiển thị qua File Sharing/Files khi chọn. | Không mặc định phù hợp mọi CDN cache hoặc DRM package. |

Với asset có thể tải lại, cân nhắc **exclude from backup** (`URLResourceKey.isExcludedFromBackupKey`) khi phù hợp hướng dẫn Apple và loại dữ liệu. Không đưa hàng GB media cache vào iCloud backup nếu không cần. Ngược lại, file người dùng tạo chưa đồng bộ không nên bị đối xử như media có thể tải lại.

### 24.2. File protection ảnh hưởng download nền

iOS có **Data Protection** cho file trên thiết bị. Nếu app chọn chính sách protection mạnh như file chỉ mở được khi thiết bị đang unlocked, một background URLSession callback đến khi device locked có thể **không đọc/ghi được file đích ngay**. Chọn `FileProtectionType`/metadata phù hợp threat model và thời điểm hoạt động; nếu không thể truy cập khi locked, giữ pending state và xử lý khi điều kiện cho phép. Không hạ protection vô cớ chỉ để có downloader “luôn chạy”.

### 24.3. Không giữ toàn bộ dữ liệu trong `Data` hoặc `UIImage`

Swift `Data(contentsOf:)` cho file video lớn hoặc một ảnh decode size khổng lồ có thể gây memory pressure. Với file lớn dùng URLSession download task/file handles/streaming, với ảnh dùng thumbnail generation qua ImageIO. Với `AVAssetDownloadURLSession`, không tự copy mọi segment sang một mảng `Data` để đếm progress.

### 24.4. Reconcile sau crash

App có thể chết sau khi move temp file nhưng trước khi DB commit; hoặc sau khi task hoàn tất mà UI chưa nhận event. Khi khởi động:

1. Đọc persisted download operations.
2. Reattach background session cùng identifier để lấy trạng thái thực.
3. Kiểm tra private staging/final files và offline HLS assets có còn không.
4. Verify version/size/hash/license nếu cần.
5. Cập nhật catalog, xử lý orphans theo policy và chỉ hiển thị offline-ready khi đạt.

Không dùng một `@State private var isDownloaded = true` làm nguồn sự thật xuyên process.

## 25. Bảo mật, quyền và DRM trong media streaming

### 25.1. Content access không giống URL access

URL signed có thể hết hạn hoặc được tạo cho một media version. App phải:

- Xin URL qua backend đã xác thực và đúng account/workspace/report.
- Gắn operation với `accountId + mediaId + version`, không tự dùng current account ở callback về muộn.
- Chỉ cache nội dung riêng tư trong namespace bảo vệ; không share cache giữa U-17/U-28.
- Refresh URL khi hết hạn theo contract, không tự chuyển signed URL sang URL không ký.
- Không ghi URL/token/query signature vào crash logs, screenshots analytics hoặc clipboard.
- Khi logout/thu hồi quyền, dừng hoặc khóa playback/download theo policy và kiểm soát file/license đã lưu.

Một URL CDN có chữ ký có thể còn hiệu lực sau logout trong một thời gian; đó không có nghĩa **tài khoản mới được quyền xem nội dung cũ**.

### 25.2. TLS và redirects

Dùng HTTPS với certificate validation của nền tảng, không tắt xác thực TLS để sửa lỗi mạng thử nghiệm. Khi request redirect sang CDN host khác, xác định **headers nào được phép gửi**; không chuyển bearer token tới một host lạ. Nếu có custom certificate pinning, phải thiết kế key rotation/recovery, tránh app ngừng phát media khi CDN thay certificate hợp lệ.

### 25.3. DRM không phải integrity checksum

| Cơ chế | Vai trò | Không thay thế |
|---|---|---|
| SHA-256 từ metadata đáng tin | Phát hiện bytes không khớp version kỳ vọng. | DRM/authorization hoặc chứng minh nội dung là hợp pháp. |
| ETag strong | Validator một HTTP representation cho cache/range. | Hash mật mã hay quyền offline vĩnh viễn. |
| HTTPS | Bảo vệ kênh truyền. | Quyền truy cập backend, file-at-rest policy. |
| Widevine/FairPlay | Quản lý khóa/phát nội dung bảo vệ theo license. | Local download state/UX/retention. |
| Offline license | Cho phép phát có điều kiện ngoài mạng. | Tệp/segments chưa tải đủ, license expiry, thiết bị không hỗ trợ. |

Nội dung có bản quyền thường có các giới hạn download/copy/DRM. Không gợi ý “tách khóa khỏi stream để ghép MP4” như cách làm offline; cần tích hợp đúng SDK và hợp đồng license.

### 25.4. Dữ liệu nhạy cảm trong thumbnail và notification

Thumbnail video hiện trường có thể chứa người, biển số, thiết bị hoặc giấy tờ. Không tự đưa thumbnail vào lock-screen download notification, hệ thống share sheet hoặc cache public mà không đánh giá riêng tư. Khi user từ chối notification, download vẫn có thể tiếp tục hoặc dừng theo policy/OS, nhưng app không hứa đã hiển thị alert.

### 25.5. Dữ liệu phân tích không cần media payload

Để đo chất lượng playback/download, log tổng hợp:

~~~text
media_kind,operation_kind,network_type,outcome,elapsed_ms
video,playback,wifi,start_success,810
video,playback,mobile,rebuffer,4200
video,download,wifi,storage_insufficient,15
video,download,mobile,resume_version_mismatch,500
~~~

Các dòng là **mẫu giả**, không phải kết quả đo của VID-101. Tránh raw URL, video title nếu nhạy cảm, token, GPS EXIF, device identifier và media bytes. Ngay cả thống kê timing/account có thể liên quan dữ liệu người dùng; cần retention, sampling/consent policy phù hợp.

## 26. Quản lý lifecycle, hủy tác vụ và kết quả đến muộn

### 26.1. Một thao tác phát và tải có owner riêng

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as VideoDetailScreen
    participant P as PlaybackOwner
    participant D as DownloadCoordinator
    participant DB as OfflineCatalog
    U->>S: Mở VID-101
    S->>P: Play request phiên 8
    P-->>S: Buffering -> Ready
    U->>S: Chọn Tải offline
    S->>D: enqueue VID-101 v17 cho U-17
    D->>DB: Persist operation pending
    U->>S: Back
    S->>P: pause/release playback owner
    Note over D,DB: Download vẫn tiếp tục nếu policy/OS cho phép
    D->>DB: File verified, offline catalog commit
    U->>S: Mở lại VideoDetail
    DB-->>S: OfflineReady hoặc Failed/Waiting state
~~~

Một `onDisappear`/`onStop` xử lý **player** không được vô điều kiện xóa **download**. Download có thể sống dài hơn một màn; nhưng nếu user nhấn **Hủy tải**, phải invalidate operation, cancel engine và cleanup.

### 26.2. Chống callback muộn khi đổi media/account

Ví dụ:

~~~text
t0: U-17 bắt đầu tải VID-101 v17, op=DL-7.
t1: User logout U-17, U-28 login.
t2: Callback DL-7 báo hoàn tất.
t3: Nếu callback lấy "currentAccount" = U-28,
    sẽ gán media U-17 vào thư viện U-28 → SAI.
~~~

Giải pháp là lưu **immutable operation owner/account/media/version**, không lấy lại owner bằng cách đọc “current user” ở thời điểm callback. Khi account/session đổi, worker/coordinator có **generation token hoặc persisted policy** quyết định abort/quarantine/retain encrypted asset thuộc U-17. Chỉ commit khi owner/policy còn hợp lệ.

### 26.3. Cancellation client không xóa file tạm tức thì trong mọi OS

WorkManager cancel, Media3 remove, `URLSessionTask.cancel()` hoặc `AVAssetDownloadTask.cancel()` là yêu cầu hủy theo API. Hệ thống có thể cần thời gian đóng transfer/file handle; callback vẫn có thể đã queued. **Invalidate operation trước**, theo dõi terminal state và cleanup staging sau khi chắc không còn writer hợp lệ; không xóa file đang được một task khác tiếp tục ghi.

### 26.4. Khi user đang phát và signed URL hết hạn

Player có thể giữ segments/connection cũ đến khi cần request mới rồi nhận 403. Coordinator nên phân biệt **auth expired** với **network down**, xin lại URL qua backend khi có phiên hợp lệ, chuyển media source/prepare theo API mà giữ position khi an toàn; không lặp vô hạn hoặc log token. Nếu user đã logout, **không refresh** bằng token account mới để xem media cũ.

### 26.5. Khi device storage thay đổi giữa download

Không chỉ check free space lúc bắt đầu. Trong 5 phút tải, ứng dụng khác có thể ghi thêm dữ liệu, OS có thể dọn cache, thumbnail khác có thể phát sinh. Cần giám sát quota/IO failures, dừng khi vượt reservation, không tiếp tục tạo file hỏng. UI báo **Không đủ dung lượng** và cho user lựa chọn hủy/xóa hợp lệ, không âm thầm xóa draft.

## 27. UX: phản ánh chính xác trạng thái của video và download

### 27.1. Hai nhóm trạng thái riêng

| Playback | Ý nghĩa | Download | Ý nghĩa |
|---|---|---|---|
| Idle | Chưa yêu cầu phát. | NotDownloaded | Chưa có asset offline cam kết. |
| Preparing | Thiết lập player/source. | Queued | Đã xếp yêu cầu, chưa truyền bytes. |
| Buffering | Chờ đủ dữ liệu để phát. | WaitingForNetwork | Chờ điều kiện kết nối. |
| Ready/Playing | Phát có thể bắt đầu/đang chạy. | Downloading | Đang tải bytes/segments. |
| Paused | User/lifecycle pause phát. | Paused | Tải tạm dừng và có checkpoint (nếu hỗ trợ). |
| Ended | Playback tới cuối. | Verifying | Nhận đủ bytes, đang kiểm tra. |
| PlayerError | Codec/network/DRM/IO lỗi. | OfflineReady | File/segments, version, owner/license hợp lệ. |
| OfflineUnavailable | Không có dữ liệu để phát offline. | Failed/Expired | Lỗi hoặc asset/license không còn hợp lệ. |

Không dùng một Boolean `isLoading` cho cả playback và offline download. Có thể player đã **Playing** từ mạng trong khi người dùng đồng thời **Downloading** để lưu offline; hai state được hiển thị cùng lúc nhưng có controller khác.

### 27.2. Mẫu lời nhắn

| Điều kiện | UX phù hợp |
|---|---|
| Mạng chậm, player buffering. | “Đang chuẩn bị video...” kèm khả năng thử lại/chất lượng thấp hơn. |
| Download có tổng bytes xác định. | “Đã tải 84/300 MiB” hoặc phần trăm từ source hợp lệ. |
| Download HLS không biết total. | “Đang tải để xem offline...” với tiến độ do offline manager cung cấp hoặc indeterminate. |
| Cache chỉ có vài đoạn. | “Cần kết nối để xem tiếp”, không “Sẵn sàng offline”. |
| Không đủ dung lượng theo quota. | “Cần thêm dung lượng trước khi tải”, kèm kích thước dự kiến và chỗ dọn phù hợp. |
| User chọn pause. | “Đã tạm dừng. Có thể tiếp tục khi điều kiện cho phép.” nếu hỗ trợ resume. |
| URL hết hạn. | “Phiên tải cần xác thực lại”, không ghi raw URL/code token. |
| Download verify xong. | “Đã tải để xem offline” nếu license và account hợp lệ. |
| License hết hạn. | “Cần kết nối để gia hạn quyền phát”, không hiển thị lỗi file hỏng chung. |

### 27.3. Chọn “Wi-Fi only” có nghĩa gì?

“Chỉ tải bằng Wi-Fi” nên được giải thích là **download policy**, không phải “không bao giờ dùng mobile data trong playback”. Nếu user xem trực tuyến, có thể vẫn dùng 4G; cho data saver/quality control riêng. Trên Android có thể dùng `UNMETERED` constraint; iOS background URLSession có các network policy properties, nhưng hành vi phụ thuộc OS và user settings. Không hứa scheduling tức thì.

### 27.4. Accessibility

Video có caption/subtitle khi cung cấp, playback controls có label TalkBack/VoiceOver, progress không phụ thuộc màu, nút Cancel/Pause dễ tiếp cận, thông báo lỗi có hành động. Không autoplay video có âm thanh ngay khi list cell xuất hiện. Nếu user đang dùng trình đọc màn hình, cần để họ điều khiển player và biết download đang diễn ra mà không spam announcements mỗi 1% progress.

## 28. Hiệu năng, pin và mạng: đo trải nghiệm thay vì suy đoán

### 28.1. Metrics playback

- **Time to first frame (TTFF)**: từ user Play tới frame có thể xem.
- **Rebuffer count/duration**: số lần và tổng thời gian chờ sau khi đã phát.
- **Startup failure rate**: tỷ lệ video không khởi đầu được.
- **Average selected bitrate/quality changes**: phản ánh ABR nhưng không được dùng riêng như điểm tốt/xấu.
- **Seek latency**: thời gian sau khi user tua đến frame mới.
- **Decoder/network/DRM error rate**: phân loại nguyên nhân.

Nên phân biệt theo **network type, media format/codec và device class**, thu tổng hợp, không cần gửi full URL hay media content. Một rendition chất lượng thấp đôi khi là **quyết định tốt** nếu giúp user tránh stalls.

### 28.2. Metrics download/offline

- Tỷ lệ **OfflineReady** trong số user-initiated downloads.
- Thời gian từ queue tới commit và bytes thực truyền, số retry/resume.
- Tỷ lệ **storage insufficient**, checksum mismatch, 401/403, 416 và canceled.
- Dung lượng staging orphan, số asset metadata lệch file thực.
- Tỷ lệ user thử phát offline nhưng asset/license không hợp lệ.
- Tần suất eviction và số lần phải tải lại do quota policy.

Chỉ số “100% completed” không có ý nghĩa nếu bao gồm file temp chưa verify hoặc user không phát được vì DRM expiry.

### 28.3. Không dùng vô hạn RAM/buffer để chữa mạng yếu

Tăng buffer liên tục có thể làm tốn RAM và trì hoãn latency; giảm bitrate, prefetch hợp lý, CDN gần người dùng và HTTP Range/segment architecture thường hữu ích hơn. Benchmark trên thiết bị có RAM thấp và điều kiện mạng dao động; không chỉ test laptop/thiết bị flagship trên Wi-Fi.

### 28.4. Pin và thermal

Video decode độ phân giải cao, adaptive streaming liên tục, network radio và hashing file lớn đều tốn pin/CPU. Nếu user khóa màn trong video-only UX, pause player/giảm hoạt động phù hợp. Không tự tải trước hàng loạt video trong background nếu không có opt-in/policy. Hashing/download nên nằm ở IO/worker queue có kiểm soát, không block main thread.

## 29. Ma trận kiểm thử download, streaming và offline

### 29.1. Kiểm thử giao thức và toàn vẹn

| Ca | Điều kiện tạo | Kết quả kỳ vọng |
|---|---|---|
| **T01** | GET MP4 đầy đủ, HTTP 200, Content-Length đúng, hash đúng. | Tải staging, verify, commit và offline catalog `Ready`. |
| **T02** | Server không có `Content-Length`. | Vẫn stream bytes xuống file trong quota; progress indeterminate; không chia cho 0. |
| **T03** | Resume từ N byte, HTTP 206 `Content-Range` start đúng và strong ETag khớp. | Append đúng offset, kiểm tra full file trước commit. |
| **T04** | Resume từ N, server trả HTTP 200 toàn file mới. | Không append; restart/replace staging và version. |
| **T05** | Server trả 206 nhưng `Content-Range` start sai. | Từ chối append, lỗi protocol/restart theo policy. |
| **T06** | Server trả `416`. | Không tự kết luận completed; kiểm tra size/validator/checksum. |
| **T07** | ETag thay V17 → V18 trong khi partial V17 tồn tại. | Không ghép hai versions; reset/revalidate. |
| **T08** | Full file nhận đủ bytes nhưng hash khác expected. | `IntegrityFailed`, không `OfflineReady`. |
| **T09** | Signed URL hết hạn trong tải, CDN trả 403. | Xin URL mới qua backend nếu session có quyền; không loop vô hạn. |
| **T10** | 429/503 có `Retry-After`. | Backoff/retry budget đúng; không spam CDN. |

### 29.2. Kiểm thử lưu trữ và offline

| Ca | Điều kiện | Kết quả |
|---|---|---|
| **T11** | Free 360 MiB, reserve 80 MiB, yêu cầu file 300 MiB. | Báo thiếu quota theo policy, không ghi file đến khi hết ổ. |
| **T12** | Hai download song song cùng check free space. | Có shared reservation; không over-commit vượt budget. |
| **T13** | App chết sau rename final file nhưng trước DB commit. | Reconcile orphan, không hiển thị asset chưa có metadata hợp lệ. |
| **T14** | DB báo Ready nhưng file offline bị xóa/evict. | UI chuyển OfflineUnavailable, không crash. |
| **T15** | Cache chỉ chứa manifest và vài segments HLS. | Không hiển thị “đã tải toàn bộ”. |
| **T16** | License offline hết hạn trong khi bytes còn. | Không bypass DRM; yêu cầu gia hạn/quyền phát. |
| **T17** | User hủy download khi stream còn ghi file. | Invalidate operation, cancel writer, cleanup đúng lúc; không tạo catalog Ready muộn. |
| **T18** | Storage đầy lúc ghi staging. | LocalStorageFailed; không mất draft khác và không báo hoàn tất. |

### 29.3. Kiểm thử Android

| Ca | Cách thử | Điều cần xác minh |
|---|---|---|
| **T19** | Video HLS online trên Media3, seek và đổi bitrate. | Buffering/track state đúng, playback khi network phù hợp, không tự coi offline. |
| **T20** | Media3 HLS offline download, tắt mạng rồi phát. | Player dùng đúng local media cache và license, không lén yêu cầu manifest từ mạng. |
| **T21** | WorkManager download được lên lịch `UNMETERED`, chuyển sang mạng metered. | Chờ theo constraint, trạng thái không giả Completed. |
| **T22** | User rời VideoDetail trong khi tải offline. | Player lifecycle riêng; download tiếp tục hoặc pause theo user/OS policy, không bị double enqueue. |
| **T23** | Process bị kill rồi app khởi động lại. | Offline operation/checkpoint được reconcile, player RAM không được coi vẫn sống. |
| **T24** | Mở file riêng tư bằng `content://` share flow. | URI grant theo thời gian/mục đích; không lộ `file://` raw path. |

### 29.4. Kiểm thử iOS

| Ca | Điều kiện | Kết quả |
|---|---|---|
| **T25** | `URLSession.download` hoàn tất và trả temporary URL. | App move/copy vào private staging kịp thời, validate trước commit. |
| **T26** | Background URLSession download, app bị OS terminate và relaunch (điều kiện hỗ trợ). | Reattach session identifier, handle delegate events, reconcile. |
| **T27** | User force-quits app. | Không hứa OS relaunch/background transfer hoàn tất; trạng thái sau mở lại được kiểm tra. |
| **T28** | AVPlayer HLS phát rồi scene background. | Pause/continue theo UX/audio-session policy; không tạo player mới vì `body` chạy lại. |
| **T29** | `AVAssetDownloadURLSession` hoàn tất HLS offline, thử không mạng. | Local asset package + license valid; phát đúng không cần remote. |
| **T30** | iOS device locked trong background download, file protection không cho ghi. | Không mất catalog, xử lý pending/retry khi mở khóa theo policy. |

### 29.5. Kiểm thử bảo mật và quyền sở hữu

| Ca | Điều kiện | Kết quả |
|---|---|---|
| **T31** | U-17 đang tải VID-101, logout, U-28 login trước callback. | Không có asset U-17 trong offline catalog U-28; callback cũ được đối chiếu owner. |
| **T32** | CDN redirect sang host không được tin cậy. | Không forward bearer token vô điều kiện; reject/limit theo allowlist. |
| **T33** | Server trả filename chứa `../`. | Không tạo file ngoài app-controlled directory. |
| **T34** | Access token/signed URL xuất hiện trong exception. | Telemetry được redact, không log raw secret. |
| **T35** | User hủy mạng, player đang buffered 5 giây. | Phát phần có sẵn nếu policy cho phép, sau đó Buffering/NetworkUnavailable; không báo offline Ready. |

**Bảng trên là kế hoạch kiểm thử**, không phải kết quả đã chạy. Nên có ít nhất một thiết bị Android cấu hình thấp, một máy iPhone/iPad thật, mạng yếu được mô phỏng có kiểm soát và server fixture hỗ trợ tùy chỉnh status/range/ETag. Simulator/emulator hữu ích nhưng không thay thử thiết bị thực cho decoder, background và thermal behavior.

### 29.6. Phân chia unit/integration/device tests

| Tầng test | Tốt nhất để xác minh | Không tự chứng minh |
|---|---|---|
| Pure unit | State machine, quota math, range parser, ETag version, filename validation. | Codec/DRM hoặc OS task scheduling thật. |
| Mock server integration | HTTP 200/206/416, malformed Content-Range, delays, redirects, retry. | Pin, network radio và thiết bị thật. |
| Repository/file integration | Tệp tạm, rename, DB reconciliation, storage full, account isolation. | Background transfer của OS thật. |
| Media player integration | ExoPlayer/AVPlayer error mapping, buffering, track selection. | Mọi codec/DRM trên tất cả model thiết bị. |
| Device/E2E | Playback quality, background restrictions, audio focus, offline/DRM. | Tính đúng của mọi race trừ khi có fixture kiểm soát. |

### 29.7. Không dùng `sleep` để giả lập lỗi mạng

Mock HTTP server cần điều khiển chính xác:

~~~text
Case RangeMismatch:
  client already has bytes 0..1048575
  client sends Range bytes=1048576-
  mock server returns 206 with Content-Range start=999999
  expected: client aborts append, records protocol error

Case VersionChanged:
  client has ETag "v17-strong-etag"
  client requests If-Range "v17-strong-etag"
  server current ETag "v18-strong-etag"
  mock returns 200 full v18
  expected: v17 partial is not appended
~~~

Không cần ghi raw media bytes trong log để xác minh; có thể dùng tệp test tạo từ fixture đã kiểm tra, size/hash/reference version và assert state/file length.

## 30. Bài thực hành: chọn download hay streaming cho VID-101

### 30.1. Đề bài và dữ kiện chung

Ứng dụng Sổ tay hiện trường có video `VID-101` dài **12 phút**, account thử `U-17` được phép xem và tải offline; account `U-28` **không được quyền xem** video này. Backend có:

- **Một MP4 progressive** dài **300 MiB**, strong ETag `"v17-strong-etag"`, HTTP Range ổn định và expected SHA-256 (giá trị hash thực do fixture cung cấp, không bịa).
- **Một HLS master playlist** có các renditions video trung bình 0,8 / 2,0 / 4,5 Mbit/s.
- Signed URLs có thể **hết hạn giữa quá trình tải**; metadata endpoint được bảo vệ bằng auth hợp lệ.
- Thiết bị có **360 MiB trống** và chính sách của app yêu cầu giữ lại **80 MiB dự phòng**.
- Mạng khi online có throughput danh định **10 Mbit/s**, có ca riêng đạt hiệu quả giả định **75%**.
- Android dùng Media3; iOS dùng AVPlayer và AVAssetDownloadURLSession; có offline catalog theo account.

Các số liệu là **giả định bài tập**. `MiB` tính theo \(2^{20}\) byte, `MB` là \(10^6\) byte, `Mbit/s` tính theo \(10^6\) bit/giây. Các ca C1–C12 **độc lập**, không cộng số bytes/media từ một ca sang ca khác trừ khi ca ghi rõ.

### 30.2. Các tình huống cần giải

| Mã | Điều kiện cụ thể | Cần quyết định |
|---|---|---|
| **C1 — Xem ngay** | U-17 muốn xem VID-101 qua 4G, không muốn lưu offline. | Chọn progressive hay adaptive streaming? State nào trước frame đầu? |
| **C2 — Tải MP4** | U-17 bấm Tải offline tệp 300 MiB với free 360 MiB, reserve 80 MiB. | Có đủ quota không? Tính chính xác khoảng thiếu. |
| **C3 — HLS thấp** | Chọn variant 0,8 Mbit/s cho 12 phút, giả định bitrate đã gồm media cần tính. | Dữ liệu media ước tính decimal MB và MiB, có thể nằm trong budget 280 MiB không? |
| **C4 — HLS trung bình/cao** | So sánh 2,0 và 4,5 Mbit/s cho 12 phút. | Mức nào có thể vượt budget theo ước lượng, lưu ý overhead. |
| **C5 — Thời gian tải** | Tải MP4 300 MiB ở 10 Mbit/s, rồi ở mức 75% thông lượng danh định. | Tính thời gian lý thuyết và giả định thực tế. |
| **C6 — Resume hợp lệ** | Staging có đúng 1 MiB đầu V17, server trả 206 từ byte 1.048.576 đến hết cùng strong ETag. | Bytes còn phải nhận và điều kiện append. |
| **C7 — Version đổi** | Partial V17 còn 1 MiB, máy chủ đã chuyển V18 và trả HTTP 200. | Có được append không? Làm gì với staging và catalog? |
| **C8 — Range lỗi** | Partial có N bytes; server trả 206 nhưng `Content-Range` start khác N hoặc `416`. | Tiếp tục hay dừng/reconcile? |
| **C9 — iOS temp file** | `URLSessionDownloadTask` trả temporary location và app chưa move trước khi callback kết thúc. | Rủi ro và cách sửa. |
| **C10 — Android background** | U-17 đã bấm tải HLS; user rời VideoDetail và tắt màn. | Player và Media3 DownloadService có owner nào? Có hứa tải xong ngay không? |
| **C11 — Đổi account** | U-17 đang tải VID-101, U-28 login; callback tải thành công tới muộn. | Có cho U-28 xem offline không? Quy tắc commit? |
| **C12 — DRM/expiry** | HLS segments đã lưu đủ nhưng license offline hết hạn khi không có mạng. | UI nói gì? Có thể bypass key không? |

### 30.3. Câu hỏi bổ sung

1. Vẽ luồng **stream → staging → verify → file/catalog commit → offline playback** và tách player state khỏi download state.
2. Viết bảng mapping lỗi cho 401/403, 200 khi Range, 206 sai Content-Range, 416, hash mismatch, storage full và user cancel.
3. Giải thích vì sao player `Ready`/`readyToPlay` không đủ chứng minh asset offline đầy đủ.
4. Chỉ ra API Android và iOS phù hợp khi tải **progressive file** và **HLS offline**.
5. Nêu ít nhất **sáu ca kiểm thử** gồm version change, partial resume, no-space, process death, offline license và account switching.
6. Mô tả telemetry tối thiểu không ghi URL ký, token, tiêu đề riêng tư hay media payload.

### 30.4. Kết quả cần nộp

Nộp một **decision table C1–C12**, phép tính có đơn vị rõ, state diagram và checklist test. Bài làm được đánh giá theo **đúng logic, chứ không theo việc báo thành công**; không được nói một download HLS thật sự dài 72 MB khi chưa biết audio/segment overhead. Không có yêu cầu chạy thử trên production server.

## 31. Lời giải và đối chiếu bài thực hành

### 31.1. Các kết quả tính toán chính

**C2 — MP4 không đủ quota**

\[
B=360-80=280\ \text{MiB};\qquad
300-280=\boxed{20\ \text{MiB thiếu}}.
\]

Nếu tải 300 MiB trong khi ban đầu còn 360 MiB, sau khi tải chỉ còn **60 MiB trống**, thấp hơn khoản dự phòng 80 MiB. Kết luận: **không được bắt đầu full MP4 theo policy**, kể cả chưa tính staging overhead. Có thể cho user giải phóng dung lượng hoặc chọn một offline HLS rendition nhỏ hơn khi được backend cho phép.

**C3 — HLS chất lượng thấp**

\[
S_{0.8}=0{,}8\times720/8=72\ \text{MB}
\approx \boxed{68{,}7\ \text{MiB}}.
\]

So với budget 280 MiB, **ước lượng payload media thấp hơn budget**. Nhưng **chưa kết luận download chắc chắn thành công** nếu audio/packaging/DRM/segments/metadata cộng thêm hoặc thiết bị có ít chỗ hơn tại lúc tải. Cần offline manager cung cấp estimate/real progress và reservation policy.

**C4 — HLS trung bình và cao**

| Chất lượng | Decimal MB | Quy đổi xấp xỉ MiB | So với budget 280 MiB |
|---|---:|---:|---|
| 2,0 Mbit/s | **180 MB** | **171,7 MiB** | Có thể vừa về mặt media bitrate, chưa tính overhead. |
| 4,5 Mbit/s | **405 MB** | **386,2 MiB** | **Không vừa**; vượt budget khoảng 106,2 MiB trước overhead. |

Không cộng 72 + 180 + 405 MB trong một lượt xem thông thường: adaptive player chọn bitrate/segments theo thời gian. Một offline package có thể chứa nhiều tracks/variants nếu user yêu cầu; lúc đó dung lượng phải được ước tính theo lựa chọn offline download cụ thể.

**C5 — Thời gian tải MP4**

\[
\text{bytes}=300\times 1\,048\,576=314\,572\,800,
\]

\[
t_{10}=314\,572\,800\times8/(10\times10^6)
\approx\boxed{252\ \text{giây}},
\]

\[
t_{75\%}=314\,572\,800\times8/(7{,}5\times10^6)
\approx\boxed{336\ \text{giây}}.
\]

Khoảng **4 phút 12 giây** ở 10 Mbit/s lý tưởng và **5 phút 36 giây** khi effective throughput 7,5 Mbit/s. Đây là **ước lượng làm tròn**, chưa tính HTTP/TLS/retry/CPU.

**C6 — Resume V17 từ 1 MiB**

\[
\text{remaining}=300\times2^{20}-1\times2^{20}
=\boxed{313\,524\,224\ \text{byte}}=\boxed{299\ \text{MiB}}.
\]

Client chỉ được append khi server trả `206`, `Content-Range` start = **1.048.576**, total = **314.572.800**, validator/version đúng và bytes thực nhận phù hợp. Sau khi toàn file đủ, kiểm tra expected SHA-256 từ trusted fixture trước commit.

### 31.2. Bảng hướng giải C1–C12

| Ca | Hướng giải đúng |
|---|---|
| **C1** | Ưu tiên **adaptive HLS** nếu backend/player hỗ trợ và 4G dao động; progressive MP4 cũng có thể phát nhưng cần byte-range/index. UI từ Preparing → Buffering → Playing; không gắn cờ OfflineReady. |
| **C2** | Không đủ: budget 280 MiB, file 300 MiB, **thiếu 20 MiB** theo reserve policy; còn overhead chưa tính. |
| **C3** | 0,8 Mbit/s trong 720 giây khoảng **72 MB ≈ 68,7 MiB**, có vẻ phù hợp budget payload; cần xác nhận audio/segments/license/real size. |
| **C4** | 2,0 Mbit/s khoảng **171,7 MiB**; 4,5 Mbit/s khoảng **386,2 MiB**, mức cao vượt budget khoảng 106,2 MiB. |
| **C5** | 10 Mbit/s lý tưởng khoảng 252 giây; hiệu dụng 75% (7,5 Mbit/s) khoảng 336 giây. |
| **C6** | Nhận tiếp **299 MiB** nếu 206/Content-Range/strong ETag đúng, rồi verify toàn bộ. |
| **C7** | **Không append 200 vào partial V17**. Bỏ/quarantine partial V17, tải lại full V18 với metadata/checksum mới và commit version mới sau verify. |
| **C8** | Sai range/416 cần **dừng ghép và reconcile** offset/total/version; nếu không xác minh được, restart hoặc error. |
| **C9** | URLSession download temporary file có vòng đời ngắn. **Move/copy ngay** trong callback/async completion tới private staging, rồi verify/commit; không lưu URL tạm để đọc sau. |
| **C10** | **Player** thuộc VideoDetail screen (pause/release theo policy); **download** thuộc Media3 DownloadService/repository, có thể tiếp tục theo OS policy. Không hứa chạy chính xác thời điểm hoặc qua mọi force-stop. |
| **C11** | Không. Operation immutable owner U-17; callback đến muộn không commit vào U-28. Hủy/khóa/giữ asset U-17 theo logout policy, backend auth vẫn bắt buộc. |
| **C12** | Không phát vì **offline license expired**, dù bytes còn; UI yêu cầu kết nối/gia hạn quyền hợp lệ, không bypass DRM. |

### 31.3. State diagram lời giải

~~~mermaid
flowchart TD
    USER[User chọn xem hoặc tải VID-101] --> POLICY{Playback hay offline?}
    POLICY -->|Playback| PLAYER[Media3 / AVPlayer]
    PLAYER --> BUFFER[Buffering / Ready / Playing / Error]
    POLICY -->|Offline| CHECK[Owner, quota, auth, format, license]
    CHECK -->|Không đủ| WAIT[Waiting/NoSpace/Unauthorized]
    CHECK -->|Đủ| DOWNLOAD[Managed download - staging/segments]
    DOWNLOAD --> RESUME{Pause/Network error?}
    RESUME -->|Có| STATE[Persist checkpoint - retry có giới hạn]
    STATE --> CHECK
    RESUME -->|Không| VERIFY[Size, hash, version, DRM]
    VERIFY -->|Lỗi| FAILED[Failed - không OfflineReady]
    VERIFY -->|Đạt| COMMIT[Move/package + offline catalog commit]
    COMMIT --> READY[OfflineReady]
    READY --> LOCAL[Offline playback khi license + file hợp lệ]
~~~

**Ranh giới chính:** trạng thái `Ready` của player là dữ liệu đủ để phát *lúc này*; trạng thái `OfflineReady` của catalog là asset đủ điều kiện cho *mục đích offline* và có thể có expiry.

### 31.4. Bảng mapping lỗi tham khảo

| Input lỗi | Domain error/status | Hành động |
|---|---|---|
| `401` | `SessionRequired` | Auth refresh/login theo policy, không commit. |
| `403` | `AccessDenied` hoặc `SignedUrlExpired` sau xác minh backend | Không retry vô hạn; hỏi backend đúng account. |
| `200` trả về sau Range | `RepresentationChangedOrRangeIgnored` | Restart full download; không append. |
| `206` start sai | `RangeMismatch` | Abort/reconcile, không tạo file corrupt. |
| `416` | `RangeUnsatisfiable` | Reconcile bytes/version; không kết luận success tự động. |
| Hash mismatch | `IntegrityFailed` | Quarantine/xóa temp, báo lỗi. |
| No space | `StorageInsufficient` | Dừng và giải phóng reservation; không xóa bản nháp user. |
| User cancel | `CancelledByUser` | Hủy task/cleanup theo policy, không tự retry. |
| License expired | `OfflineLicenseExpired` | Yêu cầu gia hạn nếu hợp lệ, không bypass. |

### 31.5. Phân tích API tương ứng

| Nhu cầu | Android | iOS |
|---|---|---|
| Progressive online | Media3 ExoPlayer + data source phù hợp. | AVPlayer với remote URL. |
| File lớn offline | Stream bằng OkHttp vào staging + WorkManager/transfer coordinator; hoặc platform DownloadManager theo use case. | `URLSessionDownloadTask`/async download và background session khi cần, move temp file ngay. |
| HLS online | Media3 ExoPlayer HLS module. | AVPlayer HLS native. |
| DASH online | Media3 ExoPlayer DASH module. | Cần giải pháp thích hợp, AVPlayer native thường chọn HLS. |
| HLS offline | Media3 DownloadManager/DownloadService + cache/DRM contract. | AVAssetDownloadURLSession + asset package/DRM contract. |
| Local file playback | Media3 với local content/file URI theo policy. | AVPlayer với local asset URL. |

### 31.6. Sáu test quan trọng nhất

**T03** 206 hợp lệ; **T07** ETag đổi; **T11** quota thiếu; **T23/T26** process/background recovery; **T16** license hết hạn; **T31** account switching. Nên thêm `T08` integrity mismatch và `T13` crash sau file move nhưng trước DB commit để đánh giá độ tin cậy offline.

## 32. Sai lầm thường gặp khi tải và phát media lớn

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đọc cả MP4 hàng trăm MiB bằng `ByteArray`/`Data`. | OOM, tăng GC và startup latency. | Streaming to file/URLSession download task hoặc player. |
| Dùng `MediaRecorder`/`AVAudioRecorder` để phát video. | Lẫn API ghi âm với playback. | Media3 ExoPlayer/AVPlayer. |
| Tải manifest `.m3u8` rồi báo video offline. | Không có segments/keys/track index. | Offline HLS download manager/package. |
| Dùng Android platform DownloadManager để tự giải mã HLS. | Chỉ nhận một file HTTP, không có media pipeline. | Media3 DownloadManager/DownloadService. |
| Dùng `URLSession.download` để tải một playlist rồi coi là offline HLS. | File playlist không chứa toàn video. | AVAssetDownloadURLSession. |
| Dùng full-data request và gọi là “streaming”. | Đợi tải toàn file, tốn RAM. | Progressive player/data streaming hoặc file download task. |
| Cho rằng ExoPlayer `STATE_READY` nghĩa là tải xong. | UI báo OfflineReady sai. | Catalog download state riêng. |
| Cho rằng AVPlayer `readyToPlay` nghĩa file đã có offline. | Vào airplane mode bị lỗi. | Offline asset/DRM validation. |
| Nhận `200` khi resume nhưng vẫn append vào `.part`. | File ghép hai phiên bản hoặc double bytes. | Restart full representation. |
| Tin `Content-Range` mà không kiểm tra start/end/total. | Duplicate/hole trong file. | Validate range và bytes thực ghi. |
| Dùng weak ETag cho `If-Range`. | Resume không có validator đủ mạnh. | Strong ETag/điều kiện HTTP hợp lệ. |
| HTTP `416` được coi là success. | Partial file có thể dài sai hoặc corrupt. | Reconcile hash/total/version. |
| Dùng signed URL làm định danh media/domain. | URL đổi gây cache trùng, expiry làm mất identity. | `mediaId + version + owner` ổn định. |
| Redirect bearer token sang CDN host bất kỳ. | Lộ credential. | Allowlist, auth policy/short-lived signed URLs. |
| Log URL ký hoặc media title riêng tư. | Rò nội dung/token. | Redact, dùng event/category/timing. |
| Đặt offline asset bền vững vào cache eviction tự do. | App hứa offline nhưng file biến mất. | Managed private store/catalog/eviction policy rõ. |
| Đặt mọi cache vào Documents/backup. | Lãng phí backup, tăng storage. | Phân biệt cache/reconstructable vs user data. |
| Download 300 MiB khi budget chỉ 280 MiB. | Hết ổ, ảnh hưởng file khác. | Quota + reservation trước và trong download. |
| Hai concurrent downloads cùng tin còn đủ dung lượng. | Over-commit/quota race. | Shared reservation/scheduler. |
| Đánh dấu offline sau rename nhưng trước DB commit. | UI có thể không tìm thấy file sau crash. | Commit ordering + reconciliation. |
| Đánh dấu offline sau DB commit nhưng file chưa tồn tại. | Catalog trỏ vào file rỗng/mất. | Verify file và atomic-ish move trước + recovery. |
| Hash đã tính nhưng không so với trusted expected value. | Không phát hiện sai representation. | Compare checksum/validator và fail closed. |
| Decode ảnh 12.000 × 8.000 để tạo thumbnail. | Hàng trăm MiB RAM cho ảnh nhỏ. | Downsampling/ImageIO thumbnails. |
| Chọn bitrate cao nhất mọi lúc vì có Wi-Fi. | Stall, tăng data, nóng máy. | Adaptive quality/constraints + user override. |
| Prefetch mọi video của danh sách. | Tốn pin/băng thông và quota. | Prefetch có budget, đúng intent. |
| Gắn `WorkManager` vào việc phát HLS và coi là player. | Không decode/ABR hay quản lý segments theo manifest. | Media3/AVPlayer cho playback. |
| Dùng `DisposableEffect` của màn để xóa download offline. | Back làm hỏng tải user đã yêu cầu. | Tách playback owner và download owner. |
| Dùng ViewModel Boolean làm trạng thái download bền. | Process death làm mất progress/operation. | Persisted operations + backend/cache reconciliation. |
| iOS chỉ giữ temporaryURL của download. | File tạm hết hiệu lực sau callback. | Move/copy kịp thời vào staging. |
| Background URLSession dùng identifier ngẫu nhiên. | Không reattach đúng session sau relaunch. | Stable identifier + persisted task mapping. |
| Hứa background download chắc hoàn tất sau force-quit. | Trái OS scheduling/lifecycle. | UX không hứa tuyệt đối, reconcile khi mở lại. |
| Dùng một `AVPlayer` mới mỗi lần SwiftUI `body` chạy. | Nhiều players, mất position/tốn RAM. | Stable owner và explicit close. |
| Lưu private file không có account separation. | U-28 thấy asset U-17. | Owner/version namespace và access validation. |
| DRM asset đủ segments thì luôn phát được. | License có thể hết hạn/không hỗ trợ offline. | License policy, expiry và user-visible renewal. |
| Bỏ qua subtitles/captions khi offline. | Nội dung không tiếp cận được, lựa chọn tracks thiếu. | Offline track selection/captions policy. |
| Chỉ kiểm thử mạng tốt, không thử `200/206/416`. | Resume lỗi trên CDN thật. | Mock HTTP + device matrix. |

## 33. Checklist triển khai và phát hành

### 33.1. Hợp đồng media/backend

- [ ] Có **stable media ID và version**, không dùng signed URL làm identity.
- [ ] Metadata cung cấp content kind, MIME/container, codec/DRM, size/expected hash nếu có và quyền offline.
- [ ] Server/CDN hỗ trợ progressive Range nếu sản phẩm hứa resume/seek; test `200/206/416` và `Content-Range`.
- [ ] Strong `ETag`/content version có contract nhất quán để không ghép hai representations.
- [ ] Signed URL expiry/refresh có đường xử lý theo backend session, không hardcode token.
- [ ] Redirect/auth headers an toàn, không forward secrets sang host lạ.
- [ ] HLS/DASH manifests, audio/video/subtitle tracks và codecs phù hợp thiết bị mục tiêu.
- [ ] DRM/online/offline license, renewal, expiry và download rights được xác định rõ.
- [ ] Có phân biệt file người dùng tạo/chưa sync với media có thể tải lại.

### 33.2. Download và staging

- [ ] Tệp lớn được ghi theo stream/chunks xuống private staging, không giữ toàn bộ trong RAM.
- [ ] Download có `operationId, accountId, mediaId, version` và persisted state.
- [ ] Trước khi tải kiểm tra quota/free-space reserve **cùng reservation cho concurrent jobs**.
- [ ] Downloader xử lý missing/incorrect Content-Length và giới hạn bytes thực ghi.
- [ ] Resume chỉ append `206` khi range và validator hợp lệ.
- [ ] `200` khi resume dẫn tới restart, `416` dẫn tới reconcile; không tự báo completed.
- [ ] Có retry budget/backoff/jitter và chính sách 401/403/429/5xx.
- [ ] Cancellation kết nối/tệp được xử lý; callback muộn không commit asset trái owner.
- [ ] Partial/staging có cleanup/quarantine policy và TTL rõ.
- [ ] Sau download có size/optional SHA256 verification từ metadata tin cậy.
- [ ] File và DB offline catalog được commit theo thứ tự/khôi phục sau crash.
- [ ] UI chỉ báo `OfflineReady` khi asset và quyền/license thực sự hợp lệ.
- [ ] Cache eviction không xóa draft user tạo hoặc media đang giữ lease hợp lệ.

### 33.3. Android

- [ ] Media3 player có HLS/DASH/progressive modules phù hợp version.
- [ ] Có `Player.Listener`/UI state mapping cho buffering/ready/error, không dùng Ready như Downloaded.
- [ ] Playback lifecycle owner rõ; release/pause khi màn/UX yêu cầu.
- [ ] Audio focus, headphones, media session/foreground playback policy được thiết kế theo loại media.
- [ ] HLS/DASH offline dùng Media3 `DownloadManager/DownloadService` với index/cache và data source dùng chung phù hợp.
- [ ] Không nhầm Media3 DownloadManager với `android.app.DownloadManager`.
- [ ] Progressive download dài có worker/coordinator bền vững, WorkManager constraints/FGS policy phù hợp.
- [ ] Không tạo WorkRequest trùng vì recomposition/rotation.
- [ ] Dùng app-private files/cache, xuất ra shared storage qua SAF/MediaStore/FileProvider khi cần.
- [ ] Không yêu cầu quyền storage rộng chỉ để ghi vào `filesDir`.
- [ ] Background download và process restart được kiểm thử theo targetSdkVersion thực.

### 33.4. iOS/iPadOS

- [ ] Tệp lớn dùng `URLSessionDownloadTask`/`download(from:)` thay full `Data` nếu memory budget yêu cầu.
- [ ] Temporary downloaded file được move/copy vào private staging ngay khi callback/completion cho phép.
- [ ] `URLSessionConfiguration.background` có identifier ổn định, delegate mapping và AppDelegate/scene integration.
- [ ] Background session events/completion handler được xử lý đúng lifecycle và không hứa qua mọi force-quit.
- [ ] AVPlayer/VideoPlayer owner ổn định; không tạo lại trong SwiftUI `body`.
- [ ] Scene/audio focus controls, buffering/error observers và cleanup được triển khai.
- [ ] HLS offline dùng `AVAssetDownloadURLSession` và asset package đúng contract.
- [ ] FairPlay persistent content key/offline license được quản lý đúng nếu có DRM.
- [ ] Caches/Application Support/Documents được dùng theo dữ liệu, file protection/backup exclusion phù hợp.
- [ ] iPad multiple scenes không giành chung media session hoặc download operation sai account.

### 33.5. Bảo mật và riêng tư

- [ ] Backend xác minh quyền cho `mediaId/accountId` khi cấp URL/manifest/license.
- [ ] Cache key/catalog/file namespace phân vùng theo owner và version.
- [ ] Logout/account switch invalidates stale operations, private asset không lộ sang user khác.
- [ ] Không lưu token, full signed URLs, media payload hoặc raw metadata nhạy cảm trong analytics.
- [ ] Có chính sách xóa/retention/expiry cho temp, offline asset, keys/license và user-generated files.
- [ ] HTTPS/certificate validation còn nguyên; redirects/host allowlist được kiểm tra.
- [ ] Không bypass DRM hoặc dùng offline license ngoài hợp đồng.
- [ ] Notification/lock-screen preview không làm lộ tiêu đề/thumbnail riêng tư.

### 33.6. QA, accessibility và quan sát

- [ ] Mock HTTP test đúng `200/206/304/401/403/416/429/5xx`, malformed range và ETag version change.
- [ ] Test slow/unstable connection, airplane mode, data saver và metered/unmetered constraints.
- [ ] Test thiếu dung lượng trước/sau download, concurrent reservation và file corruption.
- [ ] Test iOS temporaryURL expiry và background URLSession reattachment.
- [ ] Test Android Media3 HLS offline phát được khi toàn bộ network tắt.
- [ ] Test DRM offline license hết hạn, renewal và quyền bị thu hồi.
- [ ] Test logout/đổi tài khoản trong khi callback/worker vẫn hoạt động.
- [ ] Test app/process recreation và reconciliation file/database.
- [ ] Test codec/subtitle/seek/dynamic quality trên thiết bị thật, không chỉ simulator.
- [ ] UI có caption, TalkBack/VoiceOver, nút hủy/tạm dừng/retry và thông báo progress rõ.
- [ ] Đo TTFF, rebuffer duration, offline success, retry bytes, disk occupancy và lỗi theo category.
- [ ] Kiểm tra những API/OS/SDK/DRM/Store policies của bản phát hành thực.

## 34. Câu hỏi tự kiểm tra và đáp án

### 34.1. Câu hỏi

**Câu 1.** Vì sao `URLSession.data(from:)` hoặc OkHttp `body.bytes()` có thể không phù hợp với video 300 MiB?

**Câu 2.** Phân biệt progressive playback, HLS/DASH adaptive streaming và full offline download.

**Câu 3.** Một HLS manifest `.m3u8` đã có trong cache. Có thể báo video “đã sẵn sàng offline” không?

**Câu 4.** Media3 `STATE_READY` hoặc AVPlayer `readyToPlay` có chứng minh toàn bộ media đã được tải không?

**Câu 5.** `Range: bytes=N-` dùng làm gì? Nếu server trả `200` khi đang resume thì phải làm gì?

**Câu 6.** Mục đích của `Content-Range` và strong `ETag` trong resume là gì?

**Câu 7.** Vì sao không dùng weak ETag làm validator cho `If-Range`?

**Câu 8.** Nếu server trả `416` khi client có 300 MiB staging, có thể tự kết luận file hoàn chỉnh không?

**Câu 9.** Tại sao `Cache-Control`/HTTP cache không thể thay toàn bộ offline media catalog?

**Câu 10.** Phân biệt `cacheDir` và `filesDir` trên Android, `cachesDirectory` và `applicationSupportDirectory` trên iOS.

**Câu 11.** Tại sao cần staging file và kiểm tra integrity trước commit?

**Câu 12.** Vì sao rename file và update Room/Core Data/SQLite không phải một transaction duy nhất?

**Câu 13.** Nếu thiết bị có 360 MiB trống, sản phẩm yêu cầu giữ 80 MiB dự phòng, có đủ quota tải tệp 300 MiB không?

**Câu 14.** 0,8 Mbit/s trong 720 giây là khoảng bao nhiêu MB theo đơn vị thập phân?

**Câu 15.** 300 MiB ở 10 Mbit/s lý thuyết cần khoảng bao nhiêu giây? Nếu hiệu suất còn 75%?

**Câu 16.** Vì sao không cộng kích thước ba HLS renditions 0,8/2,0/4,5 Mbit/s làm dữ liệu của một lượt xem?

**Câu 17.** Một file JPEG 12.000 × 8.000 pixel nén chỉ 20 MiB, sao decode RGBA vẫn có thể tiêu thụ khoảng 366 MiB?

**Câu 18.** Trên Android, `android.app.DownloadManager` khác `androidx.media3.exoplayer.offline.DownloadManager` thế nào?

**Câu 19.** Nếu Media3 DownloadService tải HLS xong, player mở URL manifest từ mạng thay vì cache, có chắc phát offline được không?

**Câu 20.** WorkManager có bảo đảm một download luôn chạy liên tục sau khi user khóa máy không?

**Câu 21.** `URLSession.download(from:)` trả một temporary URL. Tại sao phải move/copy kịp thời?

**Câu 22.** Background URLSession trên iOS có bảo đảm app relaunch để tiếp tục sau user force-quit không?

**Câu 23.** Tại sao HLS offline trên iOS cần `AVAssetDownloadURLSession` thay vì chỉ GET manifest?

**Câu 24.** Có thể dùng `AVPlayer` native để phát trực tiếp một MPEG-DASH `.mpd` trên mọi iPhone không?

**Câu 25.** Video bytes còn trên thiết bị nhưng FairPlay/Widevine offline license hết hạn. Trình phát nên làm gì?

**Câu 26.** Một user logout trong lúc download, download callback tới khi user khác đã login. Quy tắc commit là gì?

**Câu 27.** Nếu URL CDN ký hết hạn và trả 403, có nên retry URL đó vô hạn hoặc thay bằng URL không ký không?

**Câu 28.** Vì sao cancel một `Job` hoặc URLSessionTask không đồng nghĩa mọi callback/file handle đã biến mất ngay?

**Câu 29.** Phân biệt player Buffering với download WaitingForNetwork hoặc Verifying.

**Câu 30.** Nêu bốn metrics giúp đánh giá playback/streaming và bốn metrics đánh giá download/offline.

### 34.2. Gợi ý đáp án

1. Chúng có thể tạo `ByteArray`/`Data` giữ cả response trong RAM; dùng byte stream-to-file, URLSession download task hoặc player buffering.
2. Progressive phát từ stream byte/file, HLS/DASH phát theo manifests/segments với bitrate thích ứng, offline download xác minh và lưu asset đầy đủ theo policy/license.
3. Không. Manifest chỉ mô tả segments/tracks; phải có package/segments/keys/license cần thiết và catalog valid.
4. Không. Player đủ dữ liệu để phát hiện tại, không chứng minh tải đủ toàn video hay offline rights.
5. Yêu cầu byte từ offset N; `200` khi resume là full representation, **không append**, phải restart/replace staging.
6. `Content-Range` xác minh offset/total thực nhận; strong ETag/`If-Range` giảm nguy cơ ghép hai versions của file.
7. Weak ETag không đủ làm validator theo semantics `If-Range`; cần strong validator hoặc xử lý restart an toàn.
8. Không. Offset có thể sai, representation đổi hoặc staging corrupt; phải xác minh total/version/hash.
9. HTTP cache có thể evict hoặc chỉ có vài đoạn; offline catalog cần state, owner/version, integrity, license và retention rõ.
10. Cache directories chứa dữ liệu tái tạo/evictable, app-private files/Application Support phù hợp asset quản lý lâu hơn theo policy; không có “độ bền vĩnh viễn”.
11. Tệp partial không bị user hiểu là complete; verify length/hash/version rồi mới công bố.
12. Filesystem rename và DB transaction thuộc hai hệ thống, có crash window; cần ordering và reconciliation.
13. Không. \(360-80=280\) MiB, thiếu **20 MiB**, chưa tính overhead.
14. Khoảng **72 MB** theo công thức \(0{,}8\times720/8\), gần **68,7 MiB**, chưa tính overhead khi áp dụng thực.
15. Khoảng **252 giây** ở 10 Mbit/s và **336 giây** ở hiệu dụng 7,5 Mbit/s.
16. Adaptive player thường chọn/đổi rendition theo đoạn; không tải cả ba video tracks toàn thời lượng trừ khi offline policy đặc biệt chọn vậy.
17. Pixel decode RGBA 4 byte × 96 triệu pixels ≈ 384 MB ≈ 366 MiB, khác file nén trên đĩa.
18. Platform DownloadManager tải file HTTP do OS quản lý; Media3 DownloadManager quản lý media segments/manifest/index/cache cho offline playback.
19. Không. Player cần data source phù hợp offline cache/local URI và license; mở mạng có thể thất bại khi airplane mode.
20. Không. WorkManager có constraints, quotas, OS scheduling/background limitations; công việc bền hơn một UI coroutine nhưng không chắc chạy liên tục/đúng giờ.
21. Temporary file do URLSession quản lý có vòng đời ngắn; phải di chuyển vào app-controlled staging trước khi mất reference/callback.
22. Không. OS-initiated termination và user force-quit khác nhau; background transfer/relaunch không được bảo đảm cho mọi trường hợp.
23. Manifest không chứa video; `AVAssetDownloadURLSession` quản lý HLS assets/segments/track selection và offline package.
24. Không. AVPlayer native thường hỗ trợ HLS, không phải DASH playback trực tiếp đầy đủ; phải phục vụ format/toolchain phù hợp.
25. Không bypass DRM; hiển thị cần gia hạn quyền/không khả dụng offline, kết nối tới license service khi policy cho phép.
26. Commit phải theo **immutable operation owner/account/media/version**, không đọc current account khi callback; stale operation có thể bị dừng/khóa theo policy.
27. Không. Phân loại expiry vs access denial, xin URL mới từ backend đã auth khi hợp lệ, không tự bypass chữ ký.
28. Cancellation có thể xảy ra khi network/native task còn callback queued; invalidate generation, wait/reconcile terminal result và cleanup staging đúng owner.
29. Buffering là player cần dữ liệu để phát; WaitingForNetwork là download chưa thể truyền; Verifying là đã nhận bytes nhưng chưa kiểm tra/commit.
30. Playback: **TTFF, rebuffer count/duration, seek latency, startup/decoder errors**. Download: **OfflineReady success rate, retry bytes/count, storage insufficiency, checksum mismatch/expiry**.

## 35. Tài liệu kỹ thuật, lưu ý phiên bản và kết luận

### 35.1. HTTP và giao thức media

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — `Range`, `206`, `416`, `If-Range`, representation, validators và phương thức HTTP.
- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — `Cache-Control`, freshness, validation, shared/private cache.
- [MDN — HTTP Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Range_requests) — byte ranges, `Accept-Ranges`, `Content-Range` và client download resume.
- [Apple — HTTP Live Streaming](https://developer.apple.com/streaming/) — HLS encoding, delivery, playlist và khả năng phát trên Apple platforms.
- [MPEG — Dynamic Adaptive Streaming over HTTP overview](https://www.mpeg.org/standards/MPEG-DASH/) — cơ chế adaptive segmented playback theo MPEG-DASH.

### 35.2. Android Media3, download và lưu trữ

- [Android Developers — Media3 ExoPlayer](https://developer.android.com/media/media3/exoplayer) — player, tracks, buffering, lifecycle và networking.
- [Android Developers — Downloading media with Media3](https://developer.android.com/media/media3/exoplayer/downloading-media) — `DownloadService`, `DownloadManager`, offline cache/index.
- [Android Developers — Media3 supported formats](https://developer.android.com/media/media3/exoplayer/supported-formats) — codecs, containers, HLS/DASH support.
- [Android Developers — Media3 DRM](https://developer.android.com/media/media3/exoplayer/drm) — DRM sessions, Widevine và giới hạn.
- [Android Developers — Media playback architecture](https://developer.android.com/media/media3) — Media3 sessions, playback và các components liên quan.
- [Android Developers — DownloadManager reference](https://developer.android.com/reference/android/app/DownloadManager) — Android platform HTTP download service; khác Media3 offline manager.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — deferred/persistent background work, constraints và retry.
- [Android Developers — Data and file storage overview](https://developer.android.com/training/data-storage) — app-private storage, scoped storage, MediaStore/SAF.
- [Android Developers — Sharing files securely](https://developer.android.com/training/secure-file-sharing) — FileProvider và URI grants.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/) — response body streaming, cancellation và close.

### 35.3. Apple URLSession, AVFoundation và offline assets

- [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession) — network tasks, URLSessionConfiguration, delegates và Swift concurrency.
- [Apple — URLSessionDownloadTask](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask) — file downloads và resume data.
- [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background) — background URLSession, relaunch callbacks và file handling.
- [Apple — URLSessionDownloadDelegate](https://developer.apple.com/documentation/foundation/urlsessiondownloaddelegate) — temporary downloaded file và completion callbacks.
- [Apple — AVPlayer](https://developer.apple.com/documentation/avfoundation/avplayer) — remote/local media playback và HLS.
- [Apple — AVPlayerItem](https://developer.apple.com/documentation/avfoundation/avplayeritem) — item status, tracks, playback errors.
- [Apple — AVAssetDownloadURLSession](https://developer.apple.com/documentation/avfoundation/avassetdownloadurlsession) — download HLS media assets cho playback offline.
- [Apple — AVAssetDownloadTask](https://developer.apple.com/documentation/avfoundation/avassetdownloadtask) — HLS download tasks và trạng thái.
- [Apple — AVContentKeySession](https://developer.apple.com/documentation/avfoundation/avcontentkeysession) — content keys/DRM workflows như FairPlay Streaming.
- [Apple — VideoPlayer](https://developer.apple.com/documentation/avkit/videoplayer) — SwiftUI player integration.
- [Apple — FileManager](https://developer.apple.com/documentation/foundation/filemanager) — file storage, move/copy và directory APIs.
- [Apple — Data Protection](https://developer.apple.com/documentation/security/protecting_data_using_on-disk_encryption) — bảo vệ file trên thiết bị.
- [Apple — Image I/O](https://developer.apple.com/documentation/imageio) — decode/downsample thumbnails.

### 35.4. Những giới hạn áp dụng code mẫu

1. **API theo phiên bản:** Media3, HLS/DASH codecs, Android target SDK, WorkManager background limits, URLSession/AVAssetDownloadURLSession và iOS deployment target có thể thay đổi; kiểm tra tài liệu chính thức/SDK của dự án tại thời điểm phát hành. Một đoạn API trong bài không thay yêu cầu chạy build hoặc integration test.
2. **Mã chỉ minh họa từng lớp:** Kotlin/Swift snippets có thể lược imports, Gradle/SPM modules, UI layout, DI, download index/cache wiring, metadata DB, cancellation adapters, background AppDelegate callbacks, log redaction, auth refresh, file protection hoặc DRM keys/license. Không xem chúng là app hoàn chỉnh có thể copy nguyên rồi phát hành.
3. **Bytes và bitrate giả định:** `VID-101`, phiên bản V17/V18, 12 phút, 0,8/2,0/4,5 Mbit/s, MP4 300 MiB, free 360 MiB, reserve 80 MiB và mạng 10 Mbit/s đều là dữ kiện học tập. Bitrate là trung bình, thực tế có thể biến thiên; size HLS offline package cần đo theo lựa chọn tracks/DRM.
4. **Không có offline tuyệt đối:** Bytes đã tải đủ không bảo đảm license, quyền tài khoản, file protection, codec và cache retention vẫn hợp lệ; UI phải dựa trên offline catalog/rights hiện hành.
5. **Không có scheduler bảo đảm tuyệt đối:** Background transfers trên Android/iOS phụ thuộc OS, battery, mạng, user force-quit và chính sách; không hứa completion chính xác theo phút hoặc giữ cùng in-memory object qua process death.
6. **Quyền tác giả và privacy:** chỉ tải nội dung đã được cấp quyền, tôn trọng DRM/content license; bảo vệ signed URLs, tokens, thumbnails và media đã lưu. Không cung cấp cơ chế lách khóa nội dung bảo vệ.
7. **Giới hạn STEP 4:** bài này là Markdown kiến thức. Bước Content QA chuyên môn, biên dịch mã, device testing, đo network và chứng thực offline DRM thuộc các bước sau, không được coi là đã hoàn tất chỉ nhờ đọc bài.

### 35.5. Sáu nguyên tắc quan trọng nhất

1. **Chọn theo mục tiêu:** xem ngay dùng progressive/adaptive streaming; cần offline thực dùng managed download và asset/license catalog.
2. **Không giữ file lớn trong RAM:** stream bytes vào staging hoặc dùng player/download APIs phù hợp.
3. **Range resume phải đúng representation:** `206`/`Content-Range`/strong `ETag` đúng mới append; `200` hoặc `416` cần xử lý riêng.
4. **Cache không phải cam kết offline:** chỉ sau verify, commit, owner/rights check mới có `OfflineReady`.
5. **Tách player khỏi downloader:** màn hình có thể đóng trong khi download hợp lệ tiếp tục; phải tuân OS background scheduling và user cancellation.
6. **Chống thất thoát/rò quyền:** quota, checksum, file lifecycle, account isolation, DRM và telemetry privacy đều là yêu cầu chức năng, không phải phần bổ sung tùy ý.

**Kết luận:** tải nội dung lớn, lưu tạm và phát theo luồng là bài toán phối hợp **giao thức truyền, định dạng media, storage, lifecycle và quyền truy cập**. Với nội dung xem ngay, dùng Media3 ExoPlayer/AVPlayer và progressive hoặc HLS/DASH để phát khi đủ buffer, đồng thời theo dõi rebuffer và quality. Với nội dung user muốn mang offline, phải có operation bền vững, HTTP Range/validator đúng khi resume, private staging, quota/reservation, kiểm tra toàn vẹn, commit file/catalog và DRM/license nếu áp dụng. Trên Android, phân biệt Media3 DownloadManager/DownloadService với platform DownloadManager và WorkManager; trên iOS, phân biệt `URLSessionDownloadTask` cho tệp lớn với `AVAssetDownloadURLSession` cho HLS offline. Khi UI nói trung thực **“Đang đệm”, “Đang tải”, “Tạm dừng”, “Đang xác minh”, “Sẵn sàng ngoại tuyến” hoặc “Cần gia hạn quyền”**, khi tệp tạm được cleanup đúng, và khi callback đến muộn không trộn dữ liệu giữa các tài khoản, ứng dụng di động mới có thể phát media mượt mà mà vẫn bảo vệ bộ nhớ, dung lượng, pin và niềm tin của người dùng.









