# Purge, prefetch và xử lý nội dung thay đổi trên Alibaba Cloud CDN

> **Chương:** Phân phối và xử lý nội dung
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless và tích hợp sự kiện; thực hành hạ tầng an toàn, mở rộng được, có giám sát và kiểm soát chi phí.

Một cửa hàng trực tuyến lưu ảnh sản phẩm trên Object Storage Service (OSS) và phân phối qua Alibaba Cloud CDN. Nhóm nội dung thay ảnh `products/sku-001.jpg` nhưng khách hàng vẫn nhìn thấy bản cũ. Ở lần ra mắt phần mềm khác, người dùng đầu tiên tải gói cài đặt chậm vì CDN chưa có bản sao gần họ. Hai tình huống này cần các hành động khác nhau: **purge (refresh/invalidate cache)** khi nội dung ở cùng địa chỉ đã đổi, và **prefetch (warm up cache)** khi muốn chủ động tải trước nội dung dự kiến được truy cập.

Không nên purge toàn bộ site sau mọi lần deploy, cũng không nên prefetch tất cả file sau mọi lần purge. Cần hiểu **địa chỉ URL, cache key, chính sách hết hạn, hành vi origin, phân tầng POP và thời điểm thực hiện** để cập nhật chính xác mà không làm quá tải hệ thống hoặc tăng chi phí.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả cơ chế `HIT`/`MISS`, cache TTL, origin fetch và phân tầng L1/L2 của Alibaba Cloud CDN.
2. Phân biệt **URL purge**, **directory purge**, **regex purge**, **forced purge** và **URL prefetch**.
3. Quyết định khi nào **không** cần purge, khi nào purge trước rồi mới prefetch, khi nào nên dùng tên file có hash.
4. Thực hành thao tác trong CDN console và API `RefreshObjectCaches`, `PushObjectCache`, `DescribeRefreshTasks`.
5. Kiểm tra khả năng nội dung mới thực sự có mặt ở origin, CDN POP và browser; hiểu ý nghĩa `X-Cache`, `Age`, `ETag`, `Last-Modified`.
6. Thiết kế quy trình CI/CD/OSS có kiểm soát quota, quyền RAM, chi phí origin traffic, retry và rollback.
7. Xử lý những tình huống cập nhật nội dung động, file bị xóa, signed URL, query parameters, image processing và cache HTML cũ.

## 2. Đường đi của một request qua CDN

Alibaba Cloud CDN đặt các **Points of Presence (POP)** giữa người dùng và máy chủ nguồn (**origin**) như OSS bucket, ECS, ALB hoặc một HTTP server khác. CDN có thể dùng lớp cache L1 gần người dùng và lớp L2 tập trung hơn:

```mermaid
flowchart LR
    Client["Trình duyệt / Mobile App"] -->|"HTTPS GET"| L1["CDN L1 POP gần người dùng"]
    L1 -->|"MISS / stale"| L2["CDN L2 cache / origin-pull"]
    L2 -->|"MISS / expired"| Origin["Origin: OSS / ECS / ALB"]
    Origin -->|"File mới + headers"| L2
    L2 -->|"Nội dung"| L1
    L1 -->|"Response + cache headers"| Client
```

Với tài nguyên tĩnh đủ điều kiện cache:

- **HIT:** lớp cache phù hợp đã có bản sao hợp lệ, response có thể được trả mà không truy cập origin.
- **MISS:** không có bản sao hợp lệ theo cache key hoặc chính sách, CDN phải lấy dữ liệu qua tầng tiếp theo/origin.
- **Stale/expired:** bản sao đã hết hạn, có thể cần lấy lại hoặc kiểm tra điều kiện với origin.
- **Origin fetch:** CDN chủ động yêu cầu tài nguyên từ OSS/ECS/ALB để tạo hoặc cập nhật bản sao.
- **Browser cache:** lớp cache ở thiết bị người dùng, **khác** cache tại CDN. Purge trên CDN không xóa cache đã lưu ở browser, service worker, proxy doanh nghiệp hoặc ứng dụng mobile.

Một request HTML hoặc file ảnh có thể đi qua nhiều cache. Do đó câu “đã purge nhưng vẫn nhìn thấy ảnh cũ” chưa đủ để kết luận tác vụ CDN thất bại. Có thể origin vẫn cũ, tên URL sai, request không qua CDN hoặc browser vẫn dùng bản sao riêng.

### 2.1. Cache key quan trọng hơn URL hiển thị

**Cache key** là danh tính nội bộ CDN dùng để phân biệt bản sao. Nó thường dựa trên hostname, path và các thành phần request được cấu hình, nhưng có thể thay đổi bởi **URL rewrite, parameter filtering, query-string processing hoặc rule cache key tùy chỉnh**.

Ví dụ:

```text
https://cdn.example.com/images/banner.jpg
https://cdn.example.com/images/banner.jpg?v=2
https://cdn.example.com/images/banner.jpg?size=small
```

Ba URL **không nhất thiết** có ba cache key khác nhau. Nếu rule bỏ qua query string, `?v=2` không buộc CDN lấy bản mới. Ngược lại, nếu query string được giữ trong key, hai biến thể có thể là hai đối tượng cache độc lập.

Đặc biệt với OSS image processing (`x-oss-process=image/...`), bỏ qua tham số tạo ảnh có thể khiến các kích thước khác nhau cùng nhận một object cache. Khi purge/prefetch phải dùng URL **khớp với cache key sau khi rewrite/filtering/URL signing**, không chỉ sao chép một link tùy ý trong trình duyệt.

## 3. Phân biệt purge, prefetch và TTL

| Cơ chế | Thao tác tại CDN | Khi nào origin được gọi? | Phù hợp nhất |
|---|---|---|---|
| **TTL tự hết hạn** | Cache tự hết hạn theo chính sách | Khi có request sau hết hạn, tùy cơ chế revalidation | File thay đổi không gấp |
| **URL purge** | Vô hiệu hóa/xóa cache đối tượng cụ thể | **Lần truy cập tiếp theo** sau khi purge hoàn tất | Cập nhật file dưới cùng tên |
| **Directory purge** | Đánh dấu cache dưới prefix là hết hạn (mặc định soft) | Lần truy cập tiếp theo; có thể revalidate | Thay nhiều file trong một thư mục |
| **Regex purge** | Đánh dấu các đối tượng khớp biểu thức (mặc định soft) | Lần truy cập tiếp theo | Lọc nhiều đường dẫn cùng quy luật |
| **Forced purge** | Xóa cache theo phạm vi hỗ trợ, không giữ bản cũ để xác minh 304 | Lần truy cập tiếp theo bắt buộc lấy từ origin | Nội dung thay đổi quan trọng, xóa nội dung vi phạm |
| **URL prefetch** | CDN **chủ động kéo file** từ origin lên các tầng cache | **Ngay khi tác vụ được thực thi** | Gói tải lớn, sự kiện có truy cập tập trung |

**Purge không phải prefetch.** Sau purge, phần lớn nội dung chỉ được origin nạp lại khi có người truy cập; sau prefetch, CDN có thể có nội dung sẵn ở tầng cache thích hợp trước khi người dùng tới. Tuy vậy, Alibaba Cloud CDN mặc định ưu tiên prefetch vào các **L2 origin-pull nodes**: không đảm bảo mọi POP L1 trên toàn mạng đều trả `HIT` ở request đầu tiên.

**Prefetch không thay thế purge của cache cũ** khi phát hành file cùng tên. Nếu bản cũ còn hợp lệ, phải quyết định purge theo cache key trước, xác nhận hoàn tất rồi mới prefetch các file nóng cần làm ấm.

## 4. Bảng quyết định: sau khi nội dung thay đổi cần làm gì?

| Tình huống | Chiến lược đề xuất | Vì sao |
|---|---|---|
| Thêm file mới tại URL hoàn toàn mới | **Không cần purge**; prefetch nếu sắp có lưu lượng lớn | Không có cache cũ cần xóa |
| Deploy `app.a1b2c3.js`, `app.d4e5f6.css` (tên chứa hash) | Ưu tiên **không purge**; warm một vài file lớn nếu cần | URL thay đổi theo nội dung |
| Đè `/images/banner.jpg` bằng ảnh mới cùng đường dẫn | **URL purge** sau khi origin mới sẵn sàng; prefetch tùy nhu cầu | Cache cũ còn có thể được phục vụ |
| Đổi hàng trăm ảnh dưới `/campaign/2026/` | Cân nhắc **directory purge**, hoặc danh sách URL chính xác | Phạm vi cập nhật lớn, cần đánh giá tải về origin |
| Phát hành gói cài đặt lớn `/download/release-2.zip` | **Prefetch URL** sau khi upload và xác minh origin `200` | Giảm áp lực origin lúc mở tải |
| HTML `/index.html` đổi reference tới JS hashed mới | **Purge riêng HTML** hoặc TTL ngắn cho HTML; assets hashed có TTL dài | Tránh khách thấy manifest HTML cũ |
| API chứa thông tin cá nhân cập nhật liên tục | **Không cache public** trừ khi thiết kế rõ; dùng `no-store`/cache rule thích hợp | Purge không đủ ngăn rò dữ liệu động |
| Xóa file vi phạm, phản ánh không còn được phép truy cập | Xóa/chặn ở origin, xử lý **URL purge/forced purge** và biện pháp chặn khác | Purge mà origin còn file sẽ làm CDN nạp lại |
| Cấu hình cache rule thay đổi nhưng content không đổi | Chờ cấu hình phân phối; chỉ purge nếu cache/headers cũ phải thay | Purge không làm cấu hình có hiệu lực nhanh hơn |
| Nội dung cũ có TTL rất ngắn và có thể chờ | Chờ hết TTL, không submit task | Tránh tăng origin fetch, tiết kiệm quota |

**Quy tắc quan trọng:** URL có hash nội dung là cách tốt để tránh phải vô hiệu hóa hàng loạt. Tránh phát hành một file mới nhưng vẫn cho client tham chiếu URL cũ: khi đó việc “đã upload thành công” chưa tạo ra một bản phát hành nhất quán.

## 5. Cache-Control và chọn chiến lược versioning

### 5.1. Cấu hình TTL theo loại nội dung

Ví dụ các HTTP header mang ý nghĩa:

```http
# File assets có tên hash, không sửa bytes dưới URL đã phát hành
Cache-Control: public, max-age=31536000, immutable

# HTML entry point hoặc manifest thay đổi theo release
Cache-Control: public, max-age=60

# Response chứa thông tin riêng tư, không phù hợp CDN public cache
Cache-Control: private, no-store
```

Đây là các mẫu định hướng HTTP caching; **thời gian cache thực tế trên Alibaba Cloud CDN còn phụ thuộc cache TTL rules, ưu tiên rule, response headers và cấu hình domain**. Không mặc định CDN sẽ dùng chính xác `max-age` nếu có rule ghi đè. `max-age` cũng tác động browser; sửa cache tại CDN không xóa cache browser đã nhận `immutable`.

**Chỉ dùng `immutable` cho file thực sự bất biến theo URL.** Nếu hôm nay thay nội dung của `app.a1b2c3.js` mà giữ nguyên tên, browser đã cache có thể không tự kiểm tra lại dù CDN đã purge.

### 5.2. Release bằng tên file chứa content hash

Giả sử phiên bản trước:

```text
/index.html → /static/app.8f7a.js
/static/app.8f7a.js
```

Phiên bản mới:

```text
/index.html → /static/app.4b21.js
/static/app.4b21.js
```

Trình tự an toàn:

1. Build assets mới và xác nhận checksum.
2. Upload **assets mới trước**, không ghi đè assets cũ.
3. Kiểm origin trả `200` và đúng bytes/Content-Type cho file mới.
4. Có thể prefetch những file hot/lớn của release mới (không cần purge file hash mới).
5. Cập nhật `index.html` hoặc manifest để tham chiếu assets mới.
6. URL purge riêng HTML/manifest nếu cache chưa hết hạn và cần cập nhật sớm.
7. Theo dõi error rate, `404` assets, CDN cache và chỉ số người dùng.
8. Giữ assets cũ trong khoảng rollback thích hợp; xóa quá sớm có thể làm người dùng giữ HTML cũ gặp lỗi.

### 5.3. Version parameter có dùng được không?

`/banner.jpg?v=2` có thể hữu ích **chỉ khi** CDN cache key giữ tham số `v` và tất cả lớp cache được cấu hình nhất quán. Nếu CDN bật **ignore parameters**, rewrite hoặc rule đặc biệt, `v=1` và `v=2` có thể dùng chung bản cache. Content hash trong tên file đáng tin cậy hơn query-string versioning trong nhiều quy trình build.

## 6. URL purge, directory purge, regex và Force

### 6.1. URL purge: chính xác một hoặc vài file

Với URL CDN đang phục vụ:

```text
https://cdn.example.com/images/banner.jpg
https://cdn.example.com/static/app.js
```

Purge URL làm các bản cache tương ứng trên CDN không còn hợp lệ; sau khi tác vụ hoàn tất, request mới sẽ lấy dữ liệu mới từ origin rồi cache lại. Trình duyệt đã có file cũ vẫn có thể tiếp tục dùng browser cache.

**Chọn URL purge** khi biết chính xác danh sách file đã đổi, nhằm giảm số lần origin fetch và tránh quét vô tình sang thư mục khác.

### 6.2. Directory purge: nhiều file cùng prefix

Ví dụ:

```text
https://cdn.example.com/campaign/2026/
```

Khi chọn **Directory**, URL phải kết thúc bằng dấu `/`. Tác vụ bao gồm các file và thư mục con bên dưới prefix. Console dùng **soft purge** cho directory: edge đánh dấu bản cũ hết hạn, sau đó có thể gửi điều kiện `If-Modified-Since` hoặc `If-None-Match` tới origin.

Nếu origin trả `304 Not Modified` khi file đã đổi nhưng metadata/ETag chưa chính xác, CDN có thể giữ bản sao cũ. Khi có yêu cầu phải thay bytes chắc chắn, cân nhắc **forced purge** trên phạm vi hẹp và xác minh origin metadata/ETag.

### 6.3. Regex purge: dùng đúng pattern hỗ trợ

Regex purge chỉ hỗ trợ một tập con cú pháp, ví dụ `[0-9]`, `[a-z]`, `[^/]*`, `.*` theo tài liệu CDN. Không giả định mọi biểu thức PCRE đều được hỗ trợ. Đây là thao tác có phạm vi rộng và quota thấp, cần kiểm tra trước các URL có thể khớp.

### 6.4. Force purge: khác soft purge

API `RefreshObjectCaches` có tham số `Force=true` cho **directory**, **regex** và **IgnoreParams**. Khi bật, POP xóa cache thay vì chỉ đánh dấu hết hạn và revalidate. Với `ObjectType=File` (URL purge) API đã xóa trực tiếp resource, nên `Force` không tạo ý nghĩa bổ sung cho kiểu này.

| Phương án | Xử lý ETag/Last-Modified khi request tiếp theo | Rủi ro |
|---|---|---|
| **Soft purge** | Có thể dùng conditional fetch và origin trả `304` | Nếu metadata ở origin sai, nội dung có thể vẫn cũ |
| **Force purge** | Yêu cầu tải lại nội dung do cache bị xóa | Origin tăng tải đột ngột; nhiều request MISS |
| **Chỉ hết TTL** | Cache tự làm mới theo quy tắc | Không bảo đảm nội dung thay ngay |

Lưu ý: **Force không phải nút có sẵn trong form console** ở mọi chế độ; tài liệu chỉ dẫn dùng API/SDK khi cần ép xóa. Các tác vụ được thực hiện **bất đồng bộ**, không có hiệu lực tức thời chỉ vì API trả HTTP 200.

## 7. Prefetch: warm cache có chọn lọc

**Prefetch** là cơ chế CDN **kéo** nội dung từ origin về cache, không phải ứng dụng/OSS trực tiếp đẩy bytes đến POP.

Ví dụ các URL được chọn:

```text
https://cdn.example.com/download/client-2.4.0.zip
https://cdn.example.com/videos/launch-hero.mp4
https://cdn.example.com/campaign/landing-cover.webp
```

Chỉ định **full URL của file thuộc accelerated domain** đã khai báo trong CDN. Không nhập URL trực tiếp của OSS bucket hay một thư mục `/campaign/`.

Trước khi chạy:

1. Origin phải có bản mới, trả **HTTP 200** và nội dung chính xác.
2. Kiểm tra redirect: prefetch có thể thất bại ở một số mã redirect hoặc cấu hình không theo dõi redirect; dùng URL cuối cùng, trực tiếp trả `200`.
3. Nếu dùng private OSS bucket, xác minh cấu hình origin access authorization để CDN lấy được file. **Không nhét OSS presigned URL/token tạm thời vào ObjectPath**.
4. Xác nhận URL signing/cache key và query parameters khớp cấu hình CDN.
5. Chỉ chọn file có khả năng được truy cập cao sau phát hành hoặc file lớn gây tải đột biến.
6. Giới hạn batch và theo dõi origin bandwidth, requests, latency, `5xx`.

**Không prefetch cả directory**: Alibaba Cloud CDN chỉ hỗ trợ prefetch **URL file cụ thể**. Muốn warm nhiều file, tạo manifest URL từ artefact build hoặc danh sách object, rồi gửi theo batch có giới hạn.

### 7.1. Prefetch không bảo đảm HIT trên mọi L1

CDN có phân tầng cache; prefetch mặc định chủ yếu làm ấm **L2/origin-pull cache**. Người dùng lần đầu ở một POP L1 chưa có bản sao có thể vẫn thấy `MISS` ở L1 nhưng file được lấy từ L2 nhanh hơn và giảm lưu lượng về OSS/ECS.

Do đó đánh giá prefetch dựa trên **task status, origin bandwidth, user latency, tỷ lệ cache hit theo thời gian**, không chỉ từ một lần `curl -I` tại một máy.

## 8. Thực hành 1 — Purge một ảnh sản phẩm đã thay đổi

### 8.1. Môi trường

Cần một tài khoản Alibaba Cloud được phép dùng cho lab, một domain đã cấu hình Alibaba Cloud CDN, CNAME đang hoạt động và một origin được CDN đọc hợp lệ (OSS hoặc ECS). Dùng URL do bạn quản lý, ví dụ:

```text
https://cdn.example.com/lab/product/banner.jpg
```

Domain `cdn.example.com` chỉ là ví dụ, phải thay bằng accelerated domain thật của lab. Dùng file không nhạy cảm và kiểm soát chi phí; không purge các URL production khi chưa có phê duyệt.

### 8.2. Bước 1 — Kiểm tra bản cũ tại origin và CDN

1. Upload ảnh version A lên origin, kiểm tra object path/Content-Type đúng.
2. Truy cập bằng domain CDN cho POP nạp cache nếu cần.
3. Ghi `ETag`/`Last-Modified`/`Age`/`X-Cache` (nếu có), body checksum hoặc nhận diện ảnh.
4. Xác minh domain thật sự được CNAME đến CDN; request trực tiếp đến origin không kiểm tra được CDN cache.
5. Tạo bản ảnh B rõ ràng khác A và cập nhật **cùng một object path** tại origin.
6. Kiểm tra origin đã trả bản B, không chỉ kiểm tra màn hình OSS console báo upload thành công.

Trước khi purge phải chắc chắn origin trả bản mới. Nếu origin vẫn trả A, purge chỉ khiến CDN tải lại A.

### 8.3. Bước 2 — Gửi URL purge qua console

1. Mở **Alibaba Cloud CDN console → Purge and Prefetch**.
2. Chọn **Purge** và **URL**.
3. Nhập full URL của accelerated domain, ví dụ `https://cdn.example.com/lab/product/banner.jpg`.
4. Xác minh đúng hostname, path, query/cache key; dùng percent-encoded URL nếu có ký tự không phải ASCII.
5. Submit và **ghi lại task ID hoặc record**. Tác vụ đã gửi không thể hủy.
6. Ở tab **Records/Operation Records**, chờ trạng thái hoàn tất; thường khoảng **5–6 phút** để phát tán trên toàn mạng, thời gian thực tế thay đổi.

**Không thay `https://cdn.example.com/...` bằng `https://my-bucket.oss-.../...`**: purge là thao tác trên CDN domain/cache, không thao tác xóa cache trong bucket OSS.

### 8.4. Bước 3 — Kiểm tra kết quả

```bash
# URL mẫu - thay hostname/path bằng domain CDN thực tế bạn sở hữu
curl -I 'https://cdn.example.com/lab/product/banner.jpg'

# So sánh bytes với bản mới (chỉ tải file lab, không chứa dữ liệu nhạy cảm)
curl -fsSL 'https://cdn.example.com/lab/product/banner.jpg' \
  -o banner-from-cdn.jpg
sha256sum banner-from-cdn.jpg
```

Quan sát:

- Body/checksum phải tương ứng **version B** sau khi purge hoàn tất và request đã lấy dữ liệu mới.
- `X-Cache: MISS` ở lần đầu sau purge có thể bình thường; sau đó có thể chuyển thành HIT tại POP vừa được gọi.
- `Age` có thể giảm hoặc reset nhưng không đủ chứng minh đúng bytes.
- Browser có thể giữ version A theo browser cache. Dùng cửa sổ ẩn danh/clear local cache và kiểm tra lại.
- Khi CDN thiếu `X-Cache`, xác nhận CNAME và đường request; không kết luận ngay CDN tắt hoặc purge thất bại.

### 8.5. Bước 4 — Thử trường hợp không cần purge

Upload ảnh mới với tên chứa hash, ví dụ `banner.91bc2.webp`, sau đó đổi HTML tham chiếu tới URL này. Nếu chưa từng tồn tại cache cho URL mới, **không cần URL purge ảnh mới**. Chỉ xử lý HTML/manifest còn cache nếu cần.

## 9. Thực hành 2 — Prefetch file nóng trước chiến dịch

**Kịch bản:** sản phẩm sắp mở tải gói cài đặt lớn `client-2.4.0.zip` trên CDN. Thời điểm công bố có thể có nhiều người truy cập đồng thời.

1. Upload gói lên origin theo URL **mới**, xác minh kích thước và checksum.
2. Xác nhận CDN có thể lấy từ origin; yêu cầu trả `HTTP 200`. Nếu có OSS private bucket, cấu hình quyền origin hợp lệ.
3. Đăng nhập **CDN console → Purge and Prefetch → Prefetch**.
4. Dán URL file, không dùng tên thư mục: `https://cdn.example.com/download/client-2.4.0.zip`.

5. Submit và theo dõi **Records**, có thể mất khoảng **5–30 phút** tùy file và origin.
6. Ghi tác động lên lượng request/bandwidth origin, tình trạng hàng đợi và các lần truy cập sau khi phát hành.
7. Chỉ phát hành link khi nội dung và quyền đã sẵn sàng; không coi task “đã tạo” là bảo đảm tất cả POP L1 nóng cache.

**Không purge khi URL mới chưa có bản cũ.** Nếu cần cập nhật file cùng tên, xác minh purge hoàn tất trước rồi mới prefetch URL đó. Chạy hai việc ngược thứ tự có thể prefetch lại nội dung trước khi cache cũ bị xóa.

## 10. Dùng API và Alibaba Cloud CLI để tự động hóa

Ba API của **Alibaba Cloud CDN**:

| API | Chức năng | Kết quả |
|---|---|---|
| `RefreshObjectCaches` | Purge file/directory/regex/IgnoreParams | `RefreshTaskId` |
| `PushObjectCache` | Prefetch file URLs | `PushTaskId` |
| `DescribeRefreshTasks` | Kiểm tra tình trạng purge/prefetch theo ID, URL hoặc bộ lọc | `Tasks.CDNTask[].Status` |
| `DescribeRefreshQuota` | Xem quota còn lại | Giúp kiểm soát lượng submit |

Các lệnh sau là **cú pháp minh họa** theo Alibaba Cloud CLI, không thực thi trong tài liệu. Thay domain và profile; kiểm phiên bản CLI/API trước khi dùng cho môi trường thật.

### 10.1. Purge một file

```bash
aliyun cdn RefreshObjectCaches \
  --ObjectType File \
  --ObjectPath 'https://cdn.example.com/lab/product/banner.jpg' \
  --profile lab-cdn
```

`ObjectType=File` là kiểu mặc định nếu bỏ tham số, nhưng ghi rõ giúp người đọc tránh nhầm với Directory. Khi API nhận yêu cầu, kết quả có dạng:

```json
{
  "RefreshTaskId": "704222901",
  "RequestId": "D61E4801-EAFF-4A63-AAE1-FBF6CE1CFD1C"
}
```

`RefreshTaskId` **không có nghĩa toàn bộ POP đã cập nhật**; cần truy vấn status và xác nhận nội dung.

### 10.2. Forced purge cho directory

```bash
aliyun cdn RefreshObjectCaches \
  --ObjectType Directory \
  --ObjectPath 'https://cdn.example.com/lab/product/' \
  --Force true \
  --profile lab-cdn
```

`Force=true` hỗ trợ trường hợp không muốn giữ bản cũ do conditional request/`304`. **Không chạy trên root URL của domain** trừ khi thực sự có yêu cầu làm mới toàn bộ site và đã đánh giá tải origin/quota.

### 10.3. Prefetch URL file

```bash
aliyun cdn PushObjectCache \
  --ObjectPath 'https://cdn.example.com/download/client-2.4.0.zip' \
  --profile lab-cdn
```

Kết quả chứa `PushTaskId` và `RequestId`. Nếu URL yêu cầu authentication không tương thích, origin trả `403/404` hoặc redirect không được hỗ trợ, task có thể thất bại. Không thêm thông tin bí mật vào query chỉ để lách xác thực CDN/OSS.

### 10.4. Kiểm tra task status

```bash
aliyun cdn DescribeRefreshTasks \
  --TaskId '704222901' \
  --profile lab-cdn
```

Thao tác này hỗ trợ query theo ID hoặc URL. Các status thường gặp: `Refreshing`, `Complete`, `Failed`, một số thời điểm có thể thấy `Timeout`/`Canceled` theo API. API mặc định truy vấn dữ liệu **ba ngày gần nhất**; nên lưu ID và kết quả trong pipeline/observability của hệ thống.

Khi cần query nhiều task, **không thăm dò quá dày**: `DescribeRefreshTasks` có rate limit thường là **5 lần/giây/người dùng**; cân nhắc `DescribeRefreshTaskById` cho luồng truy vấn nhiều task. Công việc tự động cần có giới hạn retry, backoff và timeout; không lặp vô hạn khi origin hoặc CDN quá tải.

### 10.5. Ví dụ RAM policy giới hạn đúng CDN domain

Để cấp cho một RAM user/role quyền purge/prefetch và đọc trạng thái task trên domain `cdn.example.com` thuộc account ví dụ `1234567890123456`:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "cdn:RefreshObjectCaches",
        "cdn:PushObjectCache",
        "cdn:DescribeRefreshTasks",
        "cdn:DescribeRefreshQuota"
      ],
      "Resource": "acs:cdn:*:1234567890123456:domain/cdn.example.com"
    }
  ]
}
```

Đây là **mẫu cần đối chiếu với bảng RAM authorization của từng API**, đặc biệt nếu một hành động query/quota yêu cầu `Resource: "*"` theo API hoặc scope khác. Trong triển khai thật phải tạo custom policy dựa trên API chính thức và kiểm thử quyền `ALLOW/DENY` trước khi dùng; không gắn quyền CDN quản trị toàn tài khoản nếu pipeline chỉ phục vụ một domain.

**Ưu tiên RAM role + STS temporary credentials** trong CI/CD. Không hardcode AccessKey vào script, repository, YAML hoặc log. Tách role của release pipeline khỏi quyền thay đổi domain configuration nếu không cần.

## 11. Quota, giới hạn tác vụ và tác động tới origin

Các quota mặc định được tài liệu Alibaba Cloud CDN công bố ở thời điểm biên soạn; **kiểm tra Quota Center trước khi chạy** vì hạn mức có thể khác theo account và gói:

| Loại thao tác | Giới hạn mặc định đáng chú ý |
|---|---|
| URL purge | Tối đa **10.000 URL/account/ngày**, **1.000 URL/request** |
| Directory purge | Tối đa **100 directory/request**, **100 directory/domain/phút**; quota theo account cần kiểm tra |
| Regex purge | Tối đa **20 biểu thức/account/ngày**, giới hạn cú pháp và request |
| URL prefetch | Tối đa **1.000 URL/account/ngày**, **100 URL/request** |
| Hàng đợi prefetch | Tối đa **100.000 URL** đang chờ theo account |
| Tốc độ gọi API purge/prefetch | Thường **50 lần/giây/user**, còn có quota/phút của domain |
| Thời gian thực thi tham khảo | Purge khoảng **5–6 phút**; prefetch khoảng **5–30 phút** |

Những giá trị trên không phải SLA chắc chắn. Khi cần tăng quota, kiểm tra cơ chế xét duyệt trên **Quota Center** và lập kế hoạch sớm trước sự kiện.

**Tác động tài nguyên và chi phí:**

- Tính năng submit purge/prefetch của CDN thường **không thu phí thao tác riêng**.
- Nhưng mỗi origin fetch có thể phát sinh **OSS request/traffic**, ECS/ALB egress, băng thông hoặc chi phí mạng theo loại origin.
- Prefetch lượng lớn file tạo yêu cầu **chủ động**, có thể làm origin quá tải ngay trước sự kiện.
- Purge cả thư mục/site làm nhiều request kế tiếp MISS, gây đột biến origin fetch.
- Quy trình có nhiều Region/POP và file lớn cần đánh giá peak concurrency, không ước tính phí bằng một “số POP cố định” không có cơ sở.

### 11.1. Ước lượng sơ bộ tải origin

Giả sử một URL file kích thước 100 MiB bị tải 30 lần từ origin qua các origin-pull nodes trong một đợt prefetch. Traffic lý thuyết chỉ xét body là:

```text
100 MiB × 30 = 3000 MiB ≈ 2.93 GiB
```

Con số là **ví dụ toán học**, không phải số lần fetch mặc định của Alibaba Cloud CDN. Số lần thực tế phụ thuộc mô hình cache L1/L2, khu vực prefetch, lưu lượng, phân phối nút, cache hit và chính sách domain. Muốn dự toán phải lấy số liệu origin thực tế và đơn giá OSS/ECS/traffic ở Region tương ứng.

## 12. Quy trình phát hành nội dung thay đổi trong CI/CD

Một pipeline đáng tin cậy không chỉ gọi API rồi kết luận “deploy xong”. Cần kiểm tra từng ranh giới:

```mermaid
flowchart TD
    A["Build + test + version manifest"] --> B["Upload/replace origin"]
    B --> C{"Origin đã có bytes mới\nHTTP 200 + checksum đúng?"}
    C -->|"Không"| X["Dừng, không purge/prefetch"]
    C -->|"Có"| D{"URL/cache key đã đổi?"}
    D -->|"Có"| E["Không cần purge URL mới"]
    D -->|"Không"| F{"Cache cũ chưa hết hạn\nvà cần cập nhật sớm?"}
    F -->|"Có"| G["Purge URL/directory đã thay"]
    F -->|"Không"| H["Chờ TTL hoặc kiểm cache"]
    G --> I["Chờ task hoàn tất"]
    E --> J{"Có hot file cần warm cache?"}
    H --> J
    I --> J
    J -->|"Có"| K["Prefetch file URLs có chọn lọc"]
    J -->|"Không"| L["Kiểm tra CDN/body/header"]
    K --> M["Chờ task + đo origin load"]
    M --> L
    L --> N{"Bytes mới, URL/signature,\napp smoke test đạt?"}
    N -->|"Có"| O["Phát hành link/traffic + giám sát"]
    N -->|"Không"| P["Khoanh vùng origin/CDN/browser,\nrollback theo kịch bản"]
```

### 12.1. Manifest thay đổi làm đầu vào

Sử dụng danh sách file thay đổi do build/release tạo ra (không quét mọi object rồi purge đại trà):

```json
{
  "release": "2026-11-29-r1",
  "acceleratedDomain": "cdn.example.com",
  "updatedSameUrl": [
    "/index.html",
    "/images/banner.jpg"
  ],
  "newImmutableFiles": [
    "/static/app.91bc2.js",
    "/download/client-2.4.0.zip"
  ],
  "prefetchCandidates": [
    "/download/client-2.4.0.zip"
  ]
}
```

Quy trình phải:

1. **Validate allowlist domain, path, scheme** trước khi gửi API. Chỉ dùng URL của accelerated domain được sở hữu; không cho URL tùy ý từ input bên ngoài trở thành đối tượng purge.
2. **Publish origin trước**; kiểm checksum và MIME. Với OSS, không dùng file tạm đang upload dở làm bản phát hành công khai.
3. **Phân loại cache key**: cùng URL, tên hash mới, query params bị ignore, file nóng.
4. **Purge chính xác** `updatedSameUrl` cần thay sớm; không xóa cache assets hashed cũ nếu vẫn cần rollback.
5. **Chờ task** theo ID; khi `Failed`/`Timeout`, điều tra, retry có giới hạn, không tiếp tục prefetch vô điều kiện.
6. **Prefetch được chọn** sau khi origin đã ổn và purge liên quan đã xong.
7. **Verify bytes/header** của URL CDN và một số khu vực truy cập; ghi kết quả và tổng số origin fetch.
8. **Phát hành/canary** và giám sát response status, cache hit, origin bandwidth, latency, `5xx`.
9. **Rollback**: đổi manifest/HTML/URL trỏ bản ổn định; purge đúng HTML/manifest nếu cần. Tránh dựa vào khả năng khôi phục file đã xóa khỏi cache.

### 12.2. Retry có trách nhiệm

Khi API báo vượt quota, queue đầy hoặc rate limit, không gửi vòng lặp liên tục. Ghi task ID và phân biệt:

- **Task submission failed:** API không nhận; sửa authorization, quota, URL hoặc retry có backoff khi lỗi tạm.
- **Task accepted but Refreshing:** đợi, không submit trùng nếu chưa có lý do rõ.
- **Task Complete:** tác vụ đã báo hoàn tất; tiếp tục kiểm nội dung thực tế/đường browser nếu kết quả người dùng vẫn cũ.
- **Task Failed/Timeout:** kiểm origin `200`, cache key, CDN configuration, queue, quyền và chi phí; xác định có cần submit lại không.

Tạo giới hạn mỗi batch và chiến lược dừng nếu origin error rate tăng. Không nên chạy purge toàn domain để “khắc phục” lỗi một file.

## 13. OSS tự động purge và sự kiện nội dung thay đổi

Với origin OSS, có thể dùng **automatic cache purge** từ OSS console để làm mới CDN khi object thay đổi, với điều kiện và tính năng mà Alibaba Cloud hỗ trợ. Phương án này phù hợp trường hợp nội dung được upload thường xuyên nhưng phải hiểu giới hạn:

- OSS bucket và accelerated CDN domain phải thuộc **cùng Alibaba Cloud account** để dùng cơ chế tích hợp này theo hướng dẫn.
- Tác vụ purge tự động kích hoạt từ OSS **không hiển thị hoặc không truy vấn được như task thường** trong CDN console/`DescribeRefreshTasks`.
- Kích hoạt tự động **không đảm bảo tác vụ luôn thành công hoặc hoàn tất đúng một thời điểm**.
- Nếu release pipeline bắt buộc xác nhận task success, nên gọi API purge rõ ràng và query theo ID.
- Tác vụ chỉ làm mới **cache CDN**, không nhất thiết giải quyết browser cache, app CDN key rewriting hoặc nguồn dữ liệu khác.

Với ứng dụng upload ảnh/video qua Spring Boot vào OSS:

1. Upload và xác minh object (và các biến thể xử lý ảnh nếu có).
2. Ghi sự kiện thay đổi vào log/bảng release với object key + version/chchecksum.
3. Ánh xạ **object key → URL CDN thực tế**, chú ý path rewrite, URL signing và query-string image processing.
4. Nếu URL đã tồn tại, quyết định purge theo chính sách; nếu URL hash mới, không purge.
5. Chỉ prefetch biến thể/file hot và chờ khi origin trả nội dung hợp lệ.
6. Theo dõi failed task và số lượng event lặp để tránh việc upload nhiều lần tạo hàng trăm purge giống nhau.

Nếu dùng OSS event notification, EventBridge hoặc Function Compute để tự động hóa, cần áp dụng **idempotency, deduplication, retry/backoff và giới hạn đồng thời**. Cấu hình trigger chỉ cho đúng bucket/prefix; tuyệt đối không cấp role event consumer quyền purge mọi domain nếu chỉ cần một domain.

## 14. Nội dung cần gỡ bỏ khẩn cấp và yếu tố bảo mật

Một ảnh chứa dữ liệu cá nhân bị upload nhầm lên đường dẫn `/public/report.pdf`. Chỉ xóa object ở OSS **không đủ** vì CDN POP hoặc browser vẫn có thể lưu bản sao. Xử lý khẩn cấp cần nhiều lớp:

1. Chặn khả năng truy cập mới tại origin và xác minh file đã bị xóa/hạn chế quyền (bucket ACL/RAM policy/URL signing).
2. Áp dụng biện pháp **block URL** hoặc cơ chế access-control của CDN nếu sự cố yêu cầu ngăn truy cập ngay; xem khả năng sản phẩm và tác động.
3. Purge **đúng URL/cache key**, cần forced purge cho phạm vi phù hợp nếu soft purge có nguy cơ giữ bản cũ do `304`.
4. Chờ trạng thái hoàn tất, kiểm từ nhiều client/POP khả dĩ, xác minh không còn bytes nhạy cảm được phục vụ.
5. Thu hồi signed URL/token, kiểm browser/service worker/third-party proxy và bản sao đã được người khác tải xuống; purge CDN **không thể thu hồi nội dung đã phân phối đến thiết bị**.
6. Ghi lại timeline, đối tượng ảnh hưởng, hành động khắc phục và thông báo theo quy trình sự cố của tổ chức.

**Không dùng URL purge để bảo vệ một API chứa thông tin tài khoản cá nhân.** Phòng ngừa phải ở cache policy: không lưu public cache cho response phụ thuộc cookie, bearer token, session hoặc dữ liệu nhạy cảm trừ khi có thiết kế cache key và kiểm soát nghiêm ngặt đã được thẩm định.

## 15. Xử lý các lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm chứng |
|---|---|---|
| API purge trả thành công nhưng người dùng còn thấy bản cũ | Task đang chạy, browser cache, origin cũ, sai cache key | Xem task ID/`Complete`, kiểm origin riêng và `curl` CDN |
| Directory soft purge nhưng bytes vẫn cũ | Origin trả `304` dù nội dung/ETag không đổi đúng | Kiểm `ETag`/`Last-Modified`, thử URL purge hoặc forced directory có kiểm soát |
| Prefetch task thành công nhưng `X-Cache: MISS` | Prefetch vào L2, POP L1 chưa cache, key khác hoặc cache hết hạn | Kiểm task, origin fetch, test HIT theo vùng; không kết luận từ một MISS |
| `X-Cache` không có | Request bypass CDN, header không được trả theo cấu hình | Kiểm CNAME và đường DNS tới CDN; không chỉ dựa header |
| `banner.jpg?v=2` vẫn là ảnh cũ | CDN ignore query params hoặc browser cache | Kiểm cache-key rule và params; ưu tiên tên file chứa hash |
| Ảnh resize OSS trả về bản gốc | `x-oss-process` bị loại khỏi cache key | Kiểm parameter filtering, image processing URL |
| Prefetch `Failed` trên OSS private bucket | CDN origin không có quyền, URL redirect/`403`, object chưa có | Kiểm quyền origin access, response `200`, dùng CDN URL |
| Prefetch xong mà người dùng bị `404` | Upload origin chưa hoàn tất hoặc URL/path sai | Xác nhận object thực, path rewrite và region/hostname |
| API báo `QuotaExceeded.Refresh` hoặc `QuotaExceeded.Preload` | Vượt quota/ngày hoặc quá nhiều task | Xem Quota Center, batch nhỏ và tăng quota theo quy trình |
| API báo `TooManyRequests` / queue full | Tần suất gọi cao hoặc backlog | Backoff, monitor task/queue, dừng submit trùng |
| Gỡ file khỏi OSS nhưng người dùng còn tải được | POP/browser/proxy giữ bản sao | Chặn tại origin và edge, purge, kiểm client cache, xử lý sự cố |
| HTML mới tham chiếu assets chưa tồn tại | Sai thứ tự deploy hoặc thiếu đồng bộ origin | Upload assets trước, publish HTML sau |
| Bật cache rule mới mà purge không giúp | Configuration chưa triển khai xong hoặc rule sai | Chờ cấu hình success, kiểm cache rules/origin headers |
| Nguồn tăng đột biến sau purge | Purge quá rộng gây MISS tập trung | Giảm phạm vi, rate-limit release, prefetch hot files hợp lý |
| Bản cũ chỉ xuất hiện trên một trình duyệt | Browser cache, service worker hoặc cache app | So sánh với `curl`/ẩn danh, phân biệt tầng cache |

### 15.1. Quy trình chẩn đoán sáu bước

1. **URL đúng chưa?** Domain accelerated, path, chữ hoa/thường, scheme, ký tự percent-encode, query params.
2. **Origin đúng chưa?** Dữ liệu mới đã tồn tại, HTTP `200`, checksum đúng, ETag/Last-Modified không sai.
3. **Cache key đúng chưa?** Rewrite, ignore params, URL signing, image processing, biến thể content encoding.
4. **Task đúng chưa?** Purge hay prefetch, File/Directory/Regex, task ID, `Refreshing`/`Complete`/`Failed`.
5. **CDN đang phục vụ gì?** CNAME, `X-Cache`, `Age`, response bytes và so sánh nhiều khu vực.
6. **Client có giữ cache riêng không?** Browser, service worker, app, proxy; kiểm cách đổi URL/versioning.

Không chữa lỗi origin `403` bằng cách cho bucket OSS thành public tùy tiện. Cấu hình quyền origin truy cập đúng là giải pháp cần thiết.

## 16. Bài thực hành tổng hợp

**Tình huống:** nhóm triển khai một ứng dụng bán hàng trên Spring Boot ở ECS, sản phẩm lưu ảnh trong OSS và tăng tốc bằng Alibaba Cloud CDN. Chiến dịch tới sẽ thay ảnh `banner.jpg` cùng tên, phát hành file JavaScript chứa hash mới và tung gói cài đặt 150 MiB. Yêu cầu giảm khả năng người dùng nhận bản cũ, không dồn tải lên OSS và quan sát được trạng thái tác vụ.

**Nhiệm vụ:**

1. Vẽ đường đi từ browser qua CDN L1/L2 tới OSS; đánh dấu nơi tồn tại browser cache khác CDN cache.
2. Lập manifest gồm URL thay cùng tên, assets hash mới và các URL cần prefetch.
3. Giải thích file nào cần purge, file nào không cần và vì sao prefetch không bắt buộc với mọi file.
4. Tạo/tải bản mới lên origin, xác nhận `HTTP 200`, Content-Type và checksum trước khi thao tác CDN.
5. Thực hiện **URL purge** cho `banner.jpg` và HTML/manifest nếu cần; ghi task ID, quan sát `Complete`.
6. Gọi **prefetch** cho gói cài đặt 150 MiB sau khi origin sẵn sàng; quan sát origin fetch.
7. Dùng `curl -I` và checksum để so sánh bản trả từ CDN với origin, ghi `X-Cache`/`Age`/`ETag`.
8. Mô phỏng trường hợp sai cache key bằng query string được bỏ qua (trên lab có quyền thay cấu hình); sửa lại bằng tên hash hoặc rule phù hợp.
9. Lập kế hoạch rollback HTML/manifest, giữ assets cũ và hạn chế phạm vi purge.
10. Viết RAM policy cho role phát hành chỉ có quyền purge/prefetch và đọc task trên domain lab; kiểm tra với quyền tối thiểu.
11. Ước tính origin fetch có thể phát sinh từ file lớn, nêu cách kiểm soát tần suất/quota/chi phí.
12. Đề xuất cơ chế tự động từ OSS event hoặc CI/CD có idempotency, giám sát và báo lỗi.

**Ma trận kiểm thử tham khảo:**

| ID | Tác vụ | Kết quả mong đợi |
|---|---|---|
| P1 | Origin chưa có ảnh mới nhưng request purge được gửi | **Không đạt quy trình**; phải publish origin trước |
| P2 | Origin có B, URL purge A cùng tên, task Complete | CDN trả B sau khi cập nhật và request lại |
| P3 | Assets hash mới chưa từng cache | Không cần purge |
| P4 | Prefetch một URL file trả `200` | Task có thể hoàn tất, origin fetch có thể phát sinh |
| P5 | Prefetch một directory URL kết thúc `/` | Không hỗ trợ |
| P6 | Browser có cache ảnh A | Có thể còn thấy A dù CDN đã có B |
| P7 | CDN ignore `?v=2` | Query version không chắc tạo key mới |
| P8 | Forced directory purge trên lab, có xác nhận quyền và origin | Không giữ cache cũ qua `304`; origin tăng tải có thể đo được |
| P9 | API role không có `cdn:PushObjectCache` | Prefetch bị từ chối |
| P10 | Request URL sai domain hoặc quota đầy | Submit không thành công, ghi lỗi và không retry vô hạn |

**Tiêu chí đạt:** giải thích đúng purge/prefetch/TTL; lựa chọn chính xác URL và cache key; có bằng chứng origin mới trước task; đã kiểm tra task status; phân biệt CDN/browser; có kế hoạch chi phí và rollback; không làm thay đổi production ngoài phạm vi được cấp phép.

### Câu hỏi tự kiểm tra

1. **Purge có tự nạp toàn bộ file mới lên mọi POP không?** Không; nó làm cache cũ mất hiệu lực, dữ liệu thường được lấy theo request sau đó.
2. **Prefetch có xóa bản cache cũ của file cùng tên không?** Không nên coi prefetch thay thế purge; cần đánh giá cache key và purge khi có bản cũ cần thay.
3. **Tại sao prefetch Complete vẫn thấy MISS ở L1?** CDN prefetch thường làm ấm lớp L2/origin-pull, L1 chưa chắc đã có bản sao.
4. **Sửa query `?v=2` có luôn tránh purge không?** Không; CDN có thể ignore params hoặc rewrite về cùng key.
5. **Đã purge CDN, browser có tự xóa file cũ không?** Không.
6. **Có thể prefetch cả `/downloads/` bằng một thao tác không?** Không; prefetch nhận danh sách URL file.
7. **Forced purge khác directory soft purge thế nào?** Forced xóa cache thay vì chỉ revalidate theo ETag/Last-Modified.
8. **Origin chưa cập nhật thì purge có làm CDN trả nội dung mới không?** Không; CDN sẽ lại lấy nội dung cũ từ origin.
9. **Purge/prefetch có luôn miễn chi phí hoàn toàn không?** Thao tác CDN không thu phí riêng, nhưng origin fetch có thể tính traffic/requests.
10. **Thao tác nào phù hợp file có hash mới?** Thường không cần purge; có thể prefetch nếu file hot và origin cần được bảo vệ.

## 17. Tài liệu Alibaba Cloud chính thức

Các link dưới đây là tài liệu tham khảo chính cho Alibaba Cloud **CDN**. **DCDN/ESA** có tính năng, console và API riêng; không áp dụng máy móc các tham số API của CDN cho sản phẩm khác. Kiểm tra quota và bản cập nhật của Region/account trước khi chạy production.

1. [CDN — Purge and prefetch resources](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-prefetch-resources): cơ chế URL/directory/regex/Force, quy trình console, tính phí và xác minh.
2. [CDN — Purge and prefetch FAQ](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-warm-up-related-faq): khi nào cần purge/prefetch, release mới, origin OSS và cấu hình thay đổi.
3. [CDN API — RefreshObjectCaches](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-refreshobjectcaches): `ObjectPath`, `ObjectType`, `Force`, quota và `RefreshTaskId`.
4. [CDN API — PushObjectCache](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-pushobjectcache): prefetch, `WithHeader`, queue, origin fetch và `PushTaskId`.
5. [CDN API — DescribeRefreshTasks](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-describerefreshtasks): tình trạng tác vụ, loại `file`/`directory`/`preload`, bộ lọc và giới hạn truy vấn.
6. [CDN — Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting): `X-Cache`, CNAME, cache headers, cache hit và content không cập nhật.
7. [CDN — Purge and prefetch troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-preload-troubleshooting): queue, quota, AccessDenied, cache key và xử lý sự cố.
8. [CDN — Manage quotas](https://www.alibabacloud.com/help/en/cdn/user-guide/quota-management): giới hạn tác vụ và xin tăng quota.
9. [CDN — Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching): phân tầng L1/L2 và origin fetch.
10. [CDN — Scripts for refresh and prefetch](https://www.alibabacloud.com/help/en/cdn/user-guide/run-scripts-to-refresh-and-prefetch-content): tự động hóa batch bằng SDK và query status.

**Kết luận:** với nội dung tĩnh trên Alibaba Cloud, **URL có version/hash là lựa chọn mặc định giúp giảm purge**; chỉ purge những cache key cũ cần làm mới trước TTL, và chỉ prefetch những file mà việc lấy trước thực sự đem lại lợi ích. Luôn **publish origin trước → xác nhận → purge có chọn lọc → chờ hoàn tất → prefetch nếu cần → kiểm chứng CDN và client**, đồng thời quản lý RAM permission, origin load và chi phí.
