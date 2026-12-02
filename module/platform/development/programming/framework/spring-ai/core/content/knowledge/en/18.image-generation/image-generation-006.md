# Lưu trữ kết quả, thời hạn URL và quản lý dung lượng

Sau khi `ImageModel` sinh ảnh, ứng dụng cần quyết định ảnh sẽ được giữ ở đâu, ai có quyền xem, URL có thể dùng trong bao lâu và khi nào dữ liệu được xóa. Một số provider trả URL tạm thời; URL có thể hết hạn hoặc phụ thuộc vào chính sách lưu trữ của provider. Một số provider trả dữ liệu ảnh dạng Base64. Nếu chỉ lưu URL gốc vào database rồi dùng lại sau nhiều ngày, ứng dụng có thể gặp ảnh không còn truy cập được.

Một thiết kế bền vững thường lưu nội dung ảnh trong object storage hoặc kho media riêng, còn database lưu metadata và quyền sở hữu. Ứng dụng tải hoặc giải mã kết quả provider ngay sau khi sinh, kiểm tra dữ liệu, lưu vào kho do mình quản lý rồi cấp URL nội bộ hoặc signed URL có thời hạn cho người dùng. Đồng thời, cần có quota, retention policy, quy trình dọn dữ liệu và theo dõi dung lượng để chi phí không tăng ngoài dự kiến.

Bài học này trình bày vòng đời của ảnh sinh ra từ Spring AI, cách xử lý URL tạm thời và Base64, thiết kế kho media, bảo vệ endpoint tải ảnh, tính dung lượng, quản lý thời hạn và kiểm thử quá trình lưu/xóa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt URL do provider trả về với URL do ứng dụng phát hành.
- Giải thích vì sao không nên dùng URL provider làm định danh lưu trữ lâu dài.
- Thiết kế cách lưu blob ảnh tách biệt metadata trong database.
- Tải ảnh từ URL hoặc giải mã Base64 với giới hạn an toàn.
- Phòng chống SSRF và kiểm tra loại nội dung trước khi lưu.
- Phát hành signed URL có thời hạn và kiểm soát quyền truy cập.
- Ước lượng dung lượng, thiết lập quota và retention policy.
- Dọn object hết hạn, xử lý file mồ côi và kiểm thử vòng đời media.

## 1. Vòng đời của ảnh sau khi sinh

`ImageModel` trả về `ImageResponse`; mỗi kết quả trong response có thể chứa một `Image` với URL hoặc dữ liệu Base64 tùy provider và response format. Dữ liệu này mới là kết quả từ provider, chưa phải một media asset được ứng dụng quản lý lâu dài.

Một vòng đời điển hình:

```mermaid
flowchart TD
    A[ImageModel sinh ảnh] --> B[ImageResponse]
    B --> C{URL hay Base64?}
    C -->|URL| D[Tải qua ProviderImageFetcher an toàn]
    C -->|Base64| E[Giới hạn và decode]
    D --> F[Kiểm tra byte, MIME, kích thước]
    E --> F
    F --> G[Lưu blob vào object storage riêng tư]
    G --> H[Lưu metadata và quyền sở hữu]
    H --> I[Phát media ID hoặc signed URL]
    I --> J[Theo dõi quota và retention]
    J --> K[Hết hạn: xóa object và metadata]
```

Các bước có trách nhiệm khác nhau:

- Provider chịu trách nhiệm sinh ảnh và trả kết quả theo API của họ.
- Backend kiểm tra và tiếp nhận kết quả, quyết định có lưu hay từ chối.
- Object storage giữ byte ảnh.
- Database giữ metadata, chủ sở hữu, trạng thái và thời hạn.
- API media kiểm tra quyền rồi phân phối ảnh cho frontend.
- Tác vụ nền áp dụng retention policy và dọn dữ liệu hết hạn.

Không nên gộp tất cả trách nhiệm vào controller hoặc lưu ảnh lớn trực tiếp dưới dạng Base64 trong một cột database thông thường. Tách blob và metadata giúp quản lý quyền, backup, dung lượng và vòng đời rõ ràng hơn.

## 2. URL provider và URL của ứng dụng khác nhau

### URL do provider trả về

Một số API sinh ảnh trả về URL trỏ tới ảnh được lưu trên hạ tầng provider. URL đó có thể:

- Chỉ tồn tại trong một khoảng thời gian.
- Chứa chữ ký hoặc token truy cập trong query string.
- Bị giới hạn theo project, region hoặc quyền của request.
- Không được bảo đảm tồn tại lâu dài.
- Không phù hợp để làm URL công khai trong database hoặc gửi cho người dùng cuối.

Thời hạn chính xác phụ thuộc provider, model và endpoint. Không giả định mọi URL đều hết hạn sau cùng một khoảng thời gian; hãy đọc tài liệu của provider đang sử dụng. Dù thời hạn dài, URL provider vẫn là tài nguyên do bên ngoài quản lý.

### URL do ứng dụng phát hành

Sau khi ảnh đã được lưu vào kho media riêng, ứng dụng có thể phát hành:

- Media ID ổn định, ví dụ `assetId`, để frontend gọi API media.
- URL nội bộ yêu cầu đăng nhập và kiểm tra quyền ở backend.
- Signed URL có chữ ký và thời hạn ngắn để truy cập trực tiếp object storage.

Ứng dụng nên lưu object key hoặc media ID làm định danh lâu dài. Signed URL chỉ là vé truy cập tạm thời; không lưu nó làm địa chỉ chính trong database vì nó sẽ hết hạn.

### Phân biệt các loại URL

| Loại URL | Ai quản lý | Vòng đời | Nên lưu lâu dài? |
|---|---|---|---|
| Provider result URL | Provider | Theo chính sách provider | Không nên dùng làm định danh chính |
| Internal media URL | Ứng dụng | Theo vòng đời asset và API | Có thể lưu route/asset ID, vẫn cần kiểm tra quyền |
| Signed object URL | Ứng dụng/object storage | Hết hạn theo chữ ký | Không; tạo mới khi cần |
| Public CDN URL | Ứng dụng/CDN | Theo cấu hình cache và quyền công khai | Chỉ khi asset thực sự được phép công khai |

## 3. Tách blob ảnh và metadata

Một thiết kế phổ biến lưu file trong object storage và lưu metadata trong database.

### Blob storage

Object storage phù hợp với dữ liệu nhị phân lớn, có thể hỗ trợ:

- Lưu object theo key duy nhất.
- Multipart upload hoặc stream upload.
- Lifecycle rule để chuyển tầng lưu trữ hoặc xóa object.
- Encryption at rest, versioning và access policy.
- Signed URL để tải lên/tải xuống có thời hạn.

Ví dụ các dịch vụ có thể dùng là Amazon S3, Azure Blob Storage, Google Cloud Storage hoặc dịch vụ tương thích S3 tự vận hành. Lựa chọn cụ thể phụ thuộc hạ tầng và chính sách của tổ chức.

### Metadata database

Database giữ thông tin cần để tìm, phân quyền và quản lý asset, chẳng hạn:

| Trường | Mục đích |
|---|---|
| `id` | Định danh asset do ứng dụng tạo |
| `tenantId` / `ownerId` | Phân vùng và kiểm tra quyền sở hữu |
| `objectKey` | Vị trí object trong storage |
| `contentType` | MIME type đã được xác minh |
| `byteSize` | Kích thước byte thực tế |
| `width`, `height` | Kích thước ảnh sau khi đọc header/metadata an toàn |
| `sha256` | Kiểm tra tính toàn vẹn và phát hiện trùng lặp |
| `provider`, `model` | Truy vết nguồn sinh ảnh |
| `promptVersion` | Phiên bản template/policy nếu có |
| `createdAt`, `expiresAt` | Thời điểm tạo và thời điểm hết hạn theo policy |
| `status` | Trạng thái như `PENDING`, `READY`, `DELETE_PENDING`, `DELETED`, `FAILED` |

Không cần lưu nguyên văn prompt nếu prompt có thể chứa dữ liệu cá nhân hoặc bí mật. Nếu cần truy vết, ưu tiên lưu prompt version, request ID và metadata đã được lọc.

### Ví dụ kiểu dữ liệu ứng dụng

```java
public record GeneratedImageAsset(
    UUID id,
    String tenantId,
    String ownerId,
    String objectKey,
    String contentType,
    long byteSize,
    int width,
    int height,
    String sha256,
    String provider,
    String model,
    Instant createdAt,
    Instant expiresAt,
    AssetStatus status
) {}

public enum AssetStatus {
    PENDING,
    READY,
    DELETE_PENDING,
    DELETED,
    FAILED
}
```

Đây là DTO minh họa cho metadata; trong ứng dụng thực tế có thể dùng JPA entity, JDBC hoặc document store. `objectKey` nên do backend tạo bằng UUID hoặc mã ngẫu nhiên khó đoán, không dùng trực tiếp tên file do người dùng cung cấp.

## 4. Lưu ảnh từ URL provider

Khi provider trả URL, backend thường cần tải ảnh về kho riêng trước khi URL hết hạn. Không nên để frontend gọi URL provider trực tiếp rồi coi đó là media của ứng dụng.

### Quy trình tải an toàn

1. Lấy URL từ response provider đã được nhận diện.
2. Chỉ cho phép HTTPS và host nằm trong allowlist phù hợp với provider.
3. Từ chối địa chỉ loopback, private, link-local, multicast, reserved và địa chỉ metadata service.
4. Kiểm soát DNS resolution và kết nối thực tế để tránh DNS rebinding.
5. Tắt redirect tự động hoặc kiểm tra lại scheme/host/IP của từng redirect.
6. Đặt timeout kết nối và timeout đọc.
7. Giới hạn số byte được tải, không tin `Content-Length` từ xa.
8. Kiểm tra chữ ký file, MIME type thực tế và khả năng decode ảnh.
9. Lưu object bằng key do backend tạo.
10. Không ghi URL có chữ ký vào log vì query string có thể chứa credential tạm thời.

Đây là một trường hợp có nguy cơ SSRF (Server-Side Request Forgery): backend đang tải một URL do dịch vụ bên ngoài trả về. Dù URL đến từ provider đã cấu hình, vẫn cần chính sách egress và kiểm tra đích đến. Không viết một hàm `WebClient.get()` nhận URL tùy ý rồi dùng cho mọi nguồn.

### Tách downloader thành một cổng có policy

Có thể định nghĩa interface để service sinh ảnh không tự thực hiện HTTP tùy tiện:

```java
public interface ProviderImageFetcher {
    Mono<DownloadedImage> fetch(URI providerUri, long maxBytes);
}

public record DownloadedImage(
    byte[] bytes,
    String declaredContentType
) {}
```

Implementation của `ProviderImageFetcher` chịu trách nhiệm allowlist host, kiểm tra IP, redirect, timeout và giới hạn byte. Ví dụ interface không phải downloader hoàn chỉnh; không được triển khai bằng cách tải URL bất kỳ mà bỏ qua các kiểm tra ở trên.

Với file lớn, nên dùng streaming download tới temporary file hoặc storage multipart upload thay vì giữ toàn bộ byte array trong RAM. Giới hạn byte phải được áp dụng trong lúc đọc stream, kể cả khi server không gửi hoặc khai sai `Content-Length`.

## 5. Lưu ảnh từ Base64

Nếu provider trả Base64, backend có thể giải mã thành byte rồi lưu vào object storage. Cần giới hạn độ dài chuỗi trước khi decode để tránh cấp phát một mảng quá lớn.

```java
public byte[] decodeImage(String encoded, int maxBytes) {
    if (encoded == null || encoded.isBlank()) {
        throw new InvalidImageDataException("Image data is empty");
    }

    long maxEncodedChars = 4L * ((maxBytes + 2L) / 3L);
    if (encoded.length() > maxEncodedChars) {
        throw new ImageTooLargeException();
    }

    byte[] bytes;
    try {
        bytes = Base64.getDecoder().decode(encoded);
    } catch (IllegalArgumentException ex) {
        throw new InvalidImageDataException("Invalid Base64 image data", ex);
    }

    if (bytes.length == 0 || bytes.length > maxBytes) {
        throw new ImageTooLargeException();
    }
    return bytes;
}
```

Đoạn code dùng Base64 decoder chuẩn của Java; nếu provider dùng biến thể Base64 URL-safe hoặc format data URI, cần xử lý đúng hợp đồng provider trước khi decode. Giới hạn kích thước sau decode vẫn cần thiết vì kiểm tra độ dài chuỗi chỉ là bước bảo vệ cấp phát ban đầu.

### Xác minh định dạng ảnh

Không tin `Content-Type`, tên file hoặc phần mở rộng do bên ngoài cung cấp. Hãy kiểm tra magic bytes/chữ ký file, xác nhận định dạng được phép và đọc metadata ảnh bằng thư viện phù hợp. Giới hạn cả chiều rộng, chiều cao và tổng số pixel để giảm nguy cơ ảnh nén nhỏ nhưng giải nén thành dữ liệu khổng lồ.

Nếu cần xử lý ảnh không tin cậy, cân nhắc decode trong worker có giới hạn CPU/RAM và cập nhật thư viện xử lý ảnh thường xuyên. Từ chối định dạng không được hỗ trợ thay vì cố gắng xử lý tùy tiện.

## 6. Lưu object và metadata một cách nhất quán

Object storage và database thường không nằm trong cùng một transaction. Vì vậy, ứng dụng cần xử lý trường hợp một thao tác thành công còn thao tác kia thất bại.

Một quy trình có thể là:

1. Tạo asset ID và metadata trạng thái `PENDING`.
2. Ghi blob vào object storage bằng key duy nhất.
3. Xác minh object đã được ghi và lấy kích thước/hash thực tế.
4. Cập nhật metadata thành `READY`.
5. Chỉ trả asset cho người dùng sau khi trạng thái `READY` được xác nhận.

Nếu bước ghi database thất bại sau khi object đã được lưu, object có thể trở thành file mồ côi. Có thể xóa bù ngay trong luồng lỗi và chạy thêm tác vụ định kỳ tìm object không có metadata. Nếu object upload thất bại, cập nhật asset sang `FAILED` hoặc xóa bản ghi `PENDING` theo policy.

Không nên giả định transaction database có thể rollback object storage. Với quy trình phức tạp hoặc nhiều service, dùng outbox/job state và thao tác bù (compensation) để đảm bảo cuối cùng hệ thống hội tụ về trạng thái nhất quán.

### Xóa asset cũng cần xử lý hai hệ thống

Một cách an toàn là đánh dấu `DELETE_PENDING`, xóa object, rồi cập nhật metadata thành `DELETED`. Nếu xóa object thất bại, giữ trạng thái để worker retry. Nếu object đã mất nhưng metadata vẫn còn, tác vụ đối soát có thể đánh dấu lỗi hoặc hoàn tất xóa metadata theo policy.

## 7. URL hết hạn và signed URL

### Provider URL hết hạn

Nếu ứng dụng cần giữ ảnh lâu hơn thời hạn provider URL, hãy tải ảnh và lưu vào storage do ứng dụng quản lý ngay sau khi nhận response. Không đợi đến lúc người dùng mở ảnh mới tải từ URL gốc; lúc đó URL có thể đã hết hạn.

Nếu provider URL hết hạn trước khi backend tải, có thể cần sinh lại ảnh hoặc yêu cầu provider tạo lại URL nếu API hỗ trợ. Việc sinh lại có thể tốn phí và tạo ảnh khác; không giả định kết quả mới giống byte với ảnh cũ.

### Signed URL cho object storage

Với bucket private, backend có thể tạo signed URL có thời hạn ngắn sau khi kiểm tra người dùng có quyền truy cập asset. Signed URL thường là bearer capability: ai có URL có thể truy cập trong thời hạn và phạm vi được ký. Vì vậy:

- Chọn TTL ngắn theo nhu cầu, không đặt quá dài.
- Không ghi URL đầy đủ vào log hoặc analytics.
- Không lưu signed URL trong database làm địa chỉ asset chính.
- Chỉ ký đúng object key và HTTP method cần thiết.
- Không cho người dùng tự chọn bucket hoặc object key.
- Có thể đặt `Content-Disposition` và `Content-Type` phù hợp khi ký URL tải xuống.

Nếu cần quyền thu hồi tức thời, URL nội bộ qua backend có thể phù hợp hơn signed URL, vì signed URL đã phát hành thường còn dùng được tới khi hết hạn hoặc bị vô hiệu hóa ở tầng storage.

### URL nội bộ qua backend

Một endpoint như `GET /api/media/{assetId}` có thể xác thực người dùng, kiểm tra tenant/owner và stream object về client. Cách này giúp kiểm tra quyền ở mỗi lần tải, nhưng backend phải chịu băng thông và tải phân phối. Có thể kết hợp CDN hoặc signed URL sau bước authorize.

## 8. Quản lý dung lượng và quota

### Ước lượng dung lượng lưu trữ

Dung lượng tăng thêm có thể ước lượng từ số ảnh, kích thước trung bình và thời gian giữ:

\[
S_{GB} \approx \frac{N_{day} \times B_{MB} \times R_{days}}{1000}
\]

Trong đó:

- `N_day`: số ảnh lưu mỗi ngày.
- `B_MB`: kích thước trung bình mỗi ảnh tính theo MB thập phân.
- `R_days`: số ngày giữ ảnh.
- `S_GB`: dung lượng gần đúng theo GB thập phân.

Ví dụ, hệ thống lưu 2.000 ảnh mỗi ngày, mỗi ảnh trung bình 1,5 MB và giữ 60 ngày:

\[
S_{GB} \approx \frac{2.000 \times 1,5 \times 60}{1000} = 180\ GB
\]

Đây là dung lượng blob ước lượng, chưa gồm metadata, object versioning, bản sao, backup, temporary files và overhead của storage. Cần dùng đơn vị nhất quán khi so sánh với hóa đơn cloud (GB thập phân hoặc GiB nhị phân).

### Tính thêm băng thông và request

Storage không phải chi phí duy nhất. Hãy theo dõi:

- Dung lượng đang lưu và tốc độ tăng mỗi ngày.
- Số lần PUT/GET/LIST và request storage khác.
- Băng thông tải xuống và phí egress.
- Dung lượng backup, version cũ và bản sao vùng.
- Chi phí sinh ảnh từ provider.
- Temporary objects và file mồ côi.

Ảnh được xem lại nhiều lần có thể tạo phí egress đáng kể ngay cả khi dung lượng lưu trữ không tăng.

### Quota theo người dùng hoặc tenant

Có thể áp dụng nhiều loại giới hạn:

- Số ảnh được sinh trong một ngày/tháng.
- Tổng byte đang lưu.
- Số ảnh tối đa cho mỗi tác vụ hoặc album.
- Số generation đồng thời.
- Thời hạn giữ ảnh theo gói dịch vụ.

Nên có cả quota cứng và cảnh báo gần ngưỡng. Khi nhiều request đồng thời, việc kiểm tra quota và ghi nhận dung lượng phải có tính nguyên tử hoặc cơ chế reservation để tránh hai request cùng vượt giới hạn.

Ví dụ, trước khi gọi provider, ứng dụng có thể reserve một đơn vị generation và giới hạn số ảnh tối đa. Sau khi nhận output, cập nhật quota theo byte thực tế. Nếu generation thất bại, giải phóng reservation. Tránh chỉ kiểm tra quota sau khi đã sinh và lưu ảnh vì khi đó chi phí đã phát sinh.

## 9. Retention policy và dọn dữ liệu hết hạn

Retention policy quy định asset được giữ trong bao lâu, khi nào chuyển trạng thái và khi nào xóa vật lý. Policy có thể khác nhau theo loại ảnh, tenant, gói dịch vụ hoặc yêu cầu pháp lý.

Một vòng đời đơn giản:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> READY: Blob và metadata đã lưu
    PENDING --> FAILED: Generation hoặc storage thất bại
    READY --> DELETE_PENDING: Hết hạn hoặc chủ sở hữu yêu cầu xóa
    DELETE_PENDING --> DELETED: Object và metadata đã xử lý
    DELETE_PENDING --> DELETE_PENDING: Xóa lỗi, chờ retry
    FAILED --> DELETED: Dọn dữ liệu tạm
    DELETED --> [*]
```

### Xác định thời hạn

`expiresAt` nên được tính theo policy có tên rõ ràng, ví dụ:

- Ảnh tạm phục vụ preview: giữ vài giờ hoặc vài ngày.
- Ảnh người dùng lưu trong thư viện: giữ tới khi người dùng xóa hoặc hết gói dịch vụ.
- Ảnh phục vụ tác vụ nội bộ: giữ theo thời gian cần thiết và lịch lưu trữ của tổ chức.

Không dùng cùng một TTL cho mọi loại asset nếu yêu cầu sản phẩm khác nhau. Cần phân biệt thời hạn URL truy cập với thời hạn lưu object: signed URL có thể hết hạn sau vài phút trong khi ảnh được giữ nhiều tháng.

### Tác vụ dọn định kỳ

Một scheduled worker có thể:

1. Tìm asset `READY` có `expiresAt` đã qua.
2. Chuyển trạng thái sang `DELETE_PENDING` một cách an toàn khi có nhiều worker.
3. Xóa object khỏi storage.
4. Cập nhật metadata thành `DELETED` hoặc xóa metadata theo chính sách.
5. Retry các bản ghi `DELETE_PENDING` bị lỗi.
6. Đối soát object không có metadata và metadata trỏ tới object không tồn tại.

Có thể dùng lifecycle rule của object storage làm lớp dọn bổ sung, nhưng phải bảo đảm rule không xóa nhầm asset còn hiệu lực. Nếu object storage tự xóa object theo prefix/age, database cũng cần được đồng bộ hoặc có job đối soát.

### Xóa theo yêu cầu người dùng

Khi người dùng xóa ảnh, backend phải xác thực quyền sở hữu hoặc quyền tenant, đánh dấu trạng thái xóa và thực hiện xóa object. Nếu có CDN cache, cần invalidate hoặc chờ TTL phù hợp. Nếu có versioning/backup, cần hiểu chính sách xóa phiên bản và thời hạn backup; xóa object hiện hành không nhất thiết xóa mọi bản sao ngay lập tức.

## 10. Bảo mật kho media

Ảnh sinh ra có thể chứa dữ liệu nội bộ, hình ảnh cá nhân hoặc nội dung riêng tư. Các biện pháp cơ bản:

- Dùng bucket/container private mặc định.
- Phân quyền service account theo nguyên tắc tối thiểu.
- Bật encryption at rest và TLS khi truyền tải.
- Kiểm tra tenant/owner ở mọi API đọc, tải xuống và xóa.
- Dùng object key ngẫu nhiên, không chứa email hoặc dữ liệu định danh.
- Giới hạn loại file, byte size, chiều rộng, chiều cao và pixel count.
- Không tin MIME type, extension hoặc URL từ bên ngoài.
- Ghi audit event cho thao tác đọc/xóa quan trọng nhưng tránh log signed URL.
- Có retention và quy trình xử lý yêu cầu xóa dữ liệu.

Signed URL cần được coi như một secret tạm thời. Nếu URL bị lộ qua log, referrer hoặc analytics, người khác có thể dùng nó cho tới khi hết hạn. Với trang web, cân nhắc chính sách `Referrer-Policy` phù hợp và tránh đưa signed URL vào nơi có thể bị chia sẻ ngoài ý muốn.

## 11. Kiểm thử vòng đời lưu trữ

### Unit test cho URL và Base64

Kiểm tra:

- Provider trả URL hợp lệ và fetcher tải được ảnh.
- URL không nằm trong allowlist bị từ chối.
- Redirect tới host khác hoặc địa chỉ private bị chặn.
- Timeout, response quá lớn và thiếu `Content-Length` được xử lý.
- Base64 lỗi, quá dài hoặc giải mã ra file vượt giới hạn bị từ chối.
- MIME type khai báo không khớp chữ ký file bị từ chối.

### Unit test cho metadata và quyền

- Object key được backend tạo, không dùng filename tùy ý.
- Metadata lưu đúng tenant, owner, byte size, hash và expiration.
- Người dùng khác tenant không đọc hoặc xóa được asset.
- Signed URL chỉ được phát hành sau khi kiểm tra quyền.
- URL đã phát hành không được lưu làm định danh lâu dài.

### Integration test storage

Với storage emulator hoặc bucket test, xác nhận upload, download, delete, signed URL và lifecycle behavior. Test trường hợp upload thành công nhưng database update thất bại; xác nhận compensation hoặc orphan cleanup có thể xử lý.

### Kiểm thử retention và quota

- Asset đã hết hạn chuyển sang `DELETE_PENDING`.
- Worker retry khi storage tạm thời không khả dụng.
- Worker chạy đồng thời không xóa trùng hoặc làm sai trạng thái.
- Quota không bị vượt khi nhiều request đồng thời.
- Xóa asset cập nhật đúng dung lượng đang sử dụng.
- Versioning/backup và CDN cache tuân thủ policy đã chọn.

## 12. Quan sát và cảnh báo dung lượng

Nên theo dõi các metric có tập nhãn giới hạn:

- Tổng byte đang lưu và số object.
- Byte ảnh trung bình, p95 và p99.
- Tốc độ tăng dung lượng theo ngày/tuần.
- Số asset `PENDING`, `DELETE_PENDING` và `FAILED`.
- Số object mồ côi và metadata thiếu object.
- Tỷ lệ fetch provider URL thất bại hoặc URL hết hạn.
- Tỷ lệ lỗi upload/download/delete.
- Dung lượng theo tenant hoặc gói dịch vụ ở dashboard phân quyền.
- Số signed URL được phát hành và thời hạn TTL đã chọn.

Đặt cảnh báo khi storage gần quota, tốc độ tăng bất thường, backlog xóa tăng hoặc object mồ côi tồn tại quá lâu. Không dùng user ID, object key hay asset ID làm nhãn metric có cardinality cao; dùng log/trace có kiểm soát cho định danh cụ thể.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chỉ lưu URL provider | Ảnh có thể mất khi URL hết hạn | Tải và lưu blob vào kho do ứng dụng quản lý |
| Lưu signed URL vào database | Link hết hạn và không còn dùng được | Lưu object key/asset ID, ký URL mới khi truy cập |
| Để bucket public mặc định | Ảnh riêng tư bị truy cập ngoài ý muốn | Bucket private và authorize trước khi phát URL |
| Tải URL không kiểm tra | SSRF hoặc truy cập mạng nội bộ | Allowlist, IP policy, redirect validation, timeout và byte limit |
| Tin Content-Type/filename | Lưu file sai định dạng hoặc độc hại | Kiểm tra chữ ký file và decode an toàn |
| Decode Base64 không giới hạn | Cạn RAM | Giới hạn encoded length và decoded bytes |
| Chỉ xóa metadata | Blob vẫn chiếm dung lượng | Xóa object và đối soát hai hệ thống |
| Chỉ xóa object | Database còn bản ghi hỏng | Trạng thái xóa, retry và reconciliation |
| Không có retention policy | Dung lượng tăng không giới hạn | TTL theo loại asset và lifecycle worker |
| Kiểm tra quota không nguyên tử | Nhiều request đồng thời vượt quota | Reservation/transaction hoặc atomic counter |

## 14. Quy trình triển khai lưu trữ kết quả sinh ảnh

Khi tích hợp `ImageModel` vào sản phẩm, có thể thực hiện theo trình tự:

1. Xác định ảnh cần giữ tạm hay lâu dài và ai có quyền truy cập.
2. Chọn object storage và thiết kế metadata database.
3. Đọc `ImageResponse`, xác định URL hoặc Base64 của từng kết quả.
4. Với URL, dùng fetcher có allowlist, kiểm soát IP/redirect, timeout và byte limit.
5. Với Base64, giới hạn chuỗi trước khi decode và xác minh định dạng ảnh.
6. Kiểm tra kích thước, pixel count, MIME type và nội dung theo policy.
7. Lưu blob bằng object key do backend tạo; cập nhật metadata sang `READY`.
8. Phát media ID, internal URL hoặc signed URL ngắn hạn sau khi authorize.
9. Áp dụng quota, retention, retry xóa và đối soát file mồ côi.
10. Theo dõi dung lượng, băng thông, lỗi và chi phí; kiểm thử upload, download, delete và expiration.

## Kết luận

Ảnh sinh ra từ Spring AI cần một vòng đời lưu trữ rõ ràng. URL provider có thể tạm thời; signed URL của object storage cũng có thời hạn. Ứng dụng nên lưu blob vào kho media do mình quản lý, lưu object key và metadata trong database, rồi phát URL truy cập mới sau khi kiểm tra quyền.

Để kiểm soát an toàn và chi phí, hãy giới hạn tải URL/Base64, phòng chống SSRF, xác minh định dạng ảnh, đặt quota và retention policy, xử lý nhất quán việc lưu/xóa giữa object storage và database, đồng thời theo dõi dung lượng và file mồ côi. Khi tách rõ nội dung ảnh, metadata và quyền truy cập, hệ thống có thể giữ ảnh lâu dài mà không phụ thuộc vào thời hạn URL của provider.
