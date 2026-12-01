# Quản lý cache, cập nhật nội dung và dữ liệu không còn sử dụng

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Khi tài liệu đã được build và publish, đội Platform cần bảo đảm người đọc nhận được bản mới nhất, backend phản hồi nhanh và storage không tích lũy vô hạn những site đã lỗi thời.

Vận hành TechDocs có ba nhóm công việc:

- **Cache:** lưu tạm static assets để giảm thời gian đọc và tải storage.
- **Cập nhật nội dung:** phát hiện thay đổi trong source, generate lại site và publish phiên bản mới.
- **Dọn dữ liệu:** loại bỏ file cũ không còn thuộc bản site hiện tại và site của entity đã ngừng sử dụng.

Ba nhóm này liên quan nhưng không đồng nhất. Xóa cache không tạo ra bản tài liệu mới; publish site mới không tự động xử lý mọi site mồ côi; xóa entity khỏi Catalog cũng không nên được xem là bằng chứng rằng object storage đã được dọn.

Sau bài học, người học có thể phân biệt các lớp cache, cấu hình TTL/read timeout, thiết kế pipeline cập nhật, xử lý stale assets, lập quy trình cleanup site mồ côi và kiểm soát quyền storage.

## 2. Nhìn toàn bộ vòng đời của một TechDocs site

Một site được nhận diện bởi entity trong Catalog, thường dùng bộ ba namespace/kind/name làm storage key. Source documentation được prepare, generator tạo static files, publisher lưu site, rồi TechDocs backend phục vụ các file cho người đọc.

~~~mermaid
flowchart TD
  Source["Repository<br/>mkdocs.yml + docs/"]
  Trigger["Commit / pipeline trigger"]
  Generate["TechDocs generator"]
  Metadata["Static site + techdocs_metadata.json"]
  Publish["Publisher"]
  Storage["Canonical storage<br/>entity triplet"]
  Cache["Backend cache"]
  Reader["TechDocs Reader"]
  Cleanup["Cleanup / retention"]
  Catalog["Software Catalog inventory"]
  Source --> Trigger --> Generate --> Metadata --> Publish --> Storage
  Storage --> Cache
  Cache --> Reader
  Storage --> Reader
  Catalog --> Cleanup
  Cleanup --> Storage
~~~

Trong mô hình Recommended, CI/CD generate và publish site; TechDocs backend chủ yếu đọc site từ publisher. Trong mô hình Basic, backend có thể thực hiện build khi xử lý yêu cầu TechDocs. Dù dùng mô hình nào, publisher vẫn là nơi lưu static files được phục vụ cho người đọc.

TechDocs site gồm HTML, CSS, hình ảnh, tài nguyên tĩnh và metadata cần cho việc render. Storage lưu nội dung đã generate; không phải mỗi lần người dùng mở một trang thì MkDocs lại build riêng trang đó.

## 3. Phân biệt các lớp cache

| Lớp | Nội dung | Mục đích | Cách cập nhật |
| --- | --- | --- | --- |
| **Generated site storage** | Site tĩnh đã publish và metadata build | Nguồn nội dung canonical để TechDocs backend đọc | Generate rồi publish lại |
| **TechDocs backend cache** | Static assets backend lấy từ publisher | Giảm độ trễ khi đọc object storage bên ngoài | TTL và cơ chế invalidation của TechDocs |
| **Frontend/browser cache** | Tài nguyên trình duyệt giữ theo cơ chế HTTP/browser | Giảm tải khi người dùng mở lại trang | Theo response/cache policy và cơ chế frontend |
| **CDN/reverse proxy cache** | Response hoặc static assets được proxy lưu | Giảm latency ở lớp mạng | Theo cấu hình CDN/proxy của tổ chức |
| **Search index** | Nội dung đã được Search collator lập chỉ mục | Tìm kiếm tài liệu | Theo lịch hoặc quy trình reindex |

Generated site storage và backend cache là hai lớp khác nhau. Publisher lưu bản site đã publish; backend cache giữ bản sao để tăng tốc truy xuất. Search index cũng là dữ liệu dẫn xuất riêng, không phải một phần của publisher.

Không nên xóa toàn bộ cache mỗi khi một repository có commit mới. TechDocs có metadata build để nhận biết phiên bản site; frontend có thể so sánh thời điểm build trong metadata đã cache với metadata canonical trong storage và tự invalidation khi phát hiện bản mới.

## 4. Cấu hình TechDocs backend cache

### 4.1. Điều kiện sử dụng

Tài liệu Backstage khuyến nghị cấu hình `techdocs.cache` khi dùng **external publisher** như GCS, S3 hoặc Azure Blob Storage. Cần có `backend.cache` được cấu hình với một cache store hợp lệ. Chỉ thêm `techdocs.cache.ttl` mà backend chưa có cache store phù hợp sẽ không tạo ra một cache backend hoàn chỉnh.

Ví dụ phần cấu hình TechDocs:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
  cache:
    ttl: 3600000
    readTimeout: 1000
~~~

Trong ví dụ, `ttl` là thời gian cache static asset tính bằng milliseconds; 3.600.000 milliseconds tương đương một giờ. `readTimeout` là thời gian tối đa backend chờ cache trả kết quả trước khi tiếp tục như thể cache miss.

Đồng thời, cấu hình `backend.cache` theo cache store được triển khai trong ứng dụng, ví dụ một cache dùng chung cho các backend replica. Cấu hình store cụ thể phụ thuộc phiên bản Backstage và hạ tầng của tổ chức; không nên sao chép cấu hình Redis hoặc memory store từ ứng dụng khác khi chưa kiểm tra schema và package tương ứng.

### 4.2. TTL

`techdocs.cache.ttl` xác định số milliseconds một static asset được giữ trong cache. Khi metadata trong cache có thời điểm build khác metadata canonical ở publisher, frontend có thể nhận biết nội dung đã thay đổi và invalidation bản cache cũ.

~~~yaml
techdocs:
  cache:
    ttl: 86400000
~~~

Giá trị trên tương đương 24 giờ. TTL dài có thể giảm số lần đọc storage; cơ chế so sánh build time giúp phát hiện bản site mới mà không phải đặt TTL cực ngắn chỉ để tránh nội dung cũ.

Chọn TTL dựa trên tần suất cập nhật tài liệu, độ trễ publisher, mức độ chia sẻ cache giữa các backend replica, yêu cầu freshness của runbook và chi phí request/dung lượng cache. Không có một TTL phù hợp cho mọi loại tài liệu.

### 4.3. Read timeout

`techdocs.cache.readTimeout` quy định thời gian backend chờ cache phản hồi. Giá trị mặc định theo tài liệu cấu hình là 1000 milliseconds.

~~~yaml
techdocs:
  cache:
    ttl: 3600000
    readTimeout: 500
~~~

Nếu cache store không phản hồi trong thời gian này, backend tiếp tục như thể object không có trong cache và có thể lấy nội dung từ publisher canonical. Timeout không phải thời gian chờ build tài liệu và cũng không phải TTL.

Giảm timeout quá thấp có thể khiến cache hit bị coi là miss khi hệ thống đang tải cao. Tăng timeout quá cao có thể làm request người dùng chậm khi cache store gặp sự cố. Theo dõi latency thực tế trước khi điều chỉnh.

### 4.4. Cache chỉ là bản sao có thể tái tạo

Publisher là nguồn static site canonical. Backend cache có thể được làm mới hoặc xây dựng lại từ publisher. Không dùng cache backend làm nơi lưu duy nhất của tài liệu và không xóa publisher storage khi muốn xử lý một lỗi cache.

Trong môi trường nhiều replica, cache store dùng chung giúp các instance có hành vi nhất quán hơn. Nếu mỗi replica có cache memory độc lập, các instance có thể có cache hit/miss và độ mới khác nhau; hãy hiểu rõ topology cache trước khi triển khai.

## 5. Cập nhật nội dung trong Basic và Recommended setup

### 5.1. Basic: backend local builder

Với `techdocs.builder: 'local'`, TechDocs backend có thể prepare source, generate và publish khi người dùng mở site hoặc khi luồng đồng bộ được gọi theo cơ chế của phiên bản đang chạy.

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Luồng vận hành:

1. Owner cập nhật Markdown, `mkdocs.yml` hoặc tài nguyên docs trong repository.
2. Thay đổi được commit và đưa vào source location của entity.
3. Khi TechDocs backend xử lý site theo local builder, backend prepare source và kiểm tra/build theo build strategy.
4. Generator tạo static site mới.
5. Publisher lưu site và metadata build.
6. Reader nhận nội dung mới theo cơ chế freshness/invalidation.

Local builder thuận tiện cho phát triển và thử nghiệm. Trong production nhiều repository hoặc nhiều backend replica, CI/CD external builder thường dễ kiểm soát hơn về tài nguyên, dependency và thời điểm phát hành.

### 5.2. Recommended: external builder và CI/CD

Với `techdocs.builder: 'external'`, backend giả định CI/CD đã generate và publish site. Backend chỉ đọc nội dung trong publisher; mở trang hoặc nhấn Refresh trong Reader không thể tạo một bản build mới nếu pipeline chưa chạy.

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

Pipeline nên kích hoạt khi tài liệu hoặc cấu hình build thay đổi, ví dụ `docs/**`, `mkdocs.yml`, file ảnh và file include mà tài liệu sử dụng. Không nhất thiết build lại khi source code không liên quan tới docs thay đổi, nếu quy tắc path filter của repository cho phép.

### 5.3. Generate và publish bằng TechDocs CLI

~~~sh
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --directory ./site --skip-if-unchanged
~~~

Pipeline phải checkout đúng source, cài engine/plugin tương thích và cấp credential cho publisher. Entity triplet cần khớp namespace/kind/name trong Catalog. Ví dụ trên dùng `commerce/Component/payments-api`.

Lệnh `generate` tính content hash (ETag) của site được tạo. Khi `publish` có `--skip-if-unchanged`, CLI so sánh ETag với phiên bản đã publish và bỏ qua upload nếu nội dung không đổi. Nhờ vậy pipeline vẫn có thể chạy theo commit mà không phải upload lại toàn bộ site nếu kết quả build giống hệt.

### 5.4. Quy trình cập nhật có kiểm soát

Một pipeline production nên checkout commit cần phát hành, cài dependency theo lockfile hoặc image generator đã khóa phiên bản, generate site, kiểm tra build và metadata, publish lên đúng entity triplet, ghi lại commit SHA/pipeline run/thời điểm publish, rồi xác minh trang TechDocs.

Chỉ publish khi bước generate thành công. Nếu build lỗi, giữ bản site thành công gần nhất trong storage và báo trạng thái pipeline; không thay thế nội dung tốt bằng một bản build dở dang.

## 6. Stale assets khi publish lại

Một site mới có thể không còn một số file tồn tại ở bản trước, ví dụ đổi tên `deployment.md` thành `release.md`, xóa hình ảnh không còn được dùng, bỏ trang khỏi navigation hoặc thay đổi cấu trúc tài liệu khiến asset cũ không còn được tham chiếu.

Khi publish phiên bản mới, publisher cần dọn những object cũ không còn thuộc site hiện tại. Nếu chỉ upload file mới mà không xóa file cũ, object storage có thể tích lũy tài nguyên không còn được tham chiếu.

### Quyền S3 liên quan

Theo tài liệu TechDocs về AWS S3, identity ghi/publish cần tối thiểu các quyền phù hợp cho:

| IAM action | Mục đích |
| --- | --- |
| `s3:ListBucket` | Đọc metadata/list object trong bucket |
| `s3:PutObject` | Upload static files |
| `s3:DeleteObject` | Xóa object cũ khi publish lại |
| `s3:DeleteObjectVersion` | Xóa phiên bản object cũ khi bucket có versioning và publisher cần dọn stale content |

Identity chỉ đọc của TechDocs backend thường cần `s3:ListBucket` và `s3:GetObject`. Tách identity CI publisher có quyền ghi/xóa khỏi backend reader có quyền đọc giúp giảm phạm vi ảnh hưởng nếu credential bị lộ.

Không cấp quyền delete cho mọi service chỉ để sửa một lỗi 404. Trước tiên xác định publisher có thực sự cần dọn stale assets trong luồng publish và giới hạn IAM resource tới bucket/prefix TechDocs.

### Bucket versioning và retention

Nếu S3 bật versioning, xóa object hiện tại có thể tạo delete marker trong khi các object version cũ vẫn còn được giữ. Quy trình cleanup cần hiểu rõ versioning, retention và yêu cầu khôi phục trước khi xóa phiên bản cũ.

Có thể dùng lifecycle policy của object storage để quản lý noncurrent versions theo thời hạn lưu trữ đã được tổ chức phê duyệt. Không đặt lifecycle quá ngắn khiến rollback hoặc điều tra sự cố không còn dữ liệu cần thiết.

## 7. Refresh và kiểm tra nội dung mới

TechDocs có metadata build đi cùng static site. Khi Reader nhận thấy thời điểm build của metadata đang cache khác với metadata canonical trong storage, frontend có thể phát hiện site đã stale và cung cấp thao tác Refresh để tải nội dung mới.

Refresh trong Reader và rebuild là hai thao tác khác nhau:

- **Refresh Reader:** tải lại nội dung đang xem sau khi có bản publish mới.
- **Generate:** chạy engine để tạo static site từ source.
- **Publish:** ghi site mới vào publisher storage.

Với external builder, người dùng nhấn Refresh không thay thế pipeline generate/publish. Nếu CI chưa chạy hoặc publish thất bại, Reader không thể tự tạo ra phiên bản mới.

Quy trình xác minh sau một lần cập nhật:

1. Xác nhận commit chứa thay đổi docs đã vào branch được pipeline theo dõi.
2. Kiểm tra pipeline đã chạy đúng repository và entity.
3. Kiểm tra bước generate và publish đều thành công.
4. Kiểm tra `techdocs_metadata.json` hoặc metadata build tương ứng trong site đã publish.
5. Mở entity page và dùng Refresh nếu Reader đang hiển thị phiên bản cũ.
6. Mở trực tiếp trang vừa sửa, kiểm tra hình ảnh, link nội bộ và navigation.

Không xóa cache thủ công trước mỗi lần refresh. Nếu metadata canonical đã đổi nhưng Reader vẫn hiển thị cũ, mới điều tra cache store, proxy/CDN và response headers.

## 8. Phân biệt cache TechDocs với cache CDN/browser

`techdocs.cache` cấu hình cache ở backend TechDocs. CDN, reverse proxy và browser có cache policy riêng. Cơ chế so sánh build metadata của TechDocs không nhất thiết điều khiển mọi cache do hạ tầng mạng của tổ chức quản lý.

Khi có CDN hoặc reverse proxy, xác định endpoint nào đang được cache, kiểm tra cache key có chứa entity triplet và asset path phù hợp không, bảo đảm metadata dùng để nhận biết bản build không bị giữ lâu hơn chính sách mong muốn, và cân nhắc purge theo entity path sau publish nếu CDN không tự revalidate theo cơ chế phù hợp.

Không purge toàn bộ CDN cho mỗi thay đổi nhỏ nếu có thể giới hạn theo entity. Khi người dùng thấy trang mới nhưng ảnh cũ, hoặc ngược lại, hãy kiểm tra từng lớp cache riêng thay vì kết luận publisher không cập nhật.

## 9. Site không còn được sử dụng và dữ liệu mồ côi

Một site có thể không còn cần thiết khi Component đã retire và entity bị unregister khỏi Catalog, repository bị archive/xóa, tài liệu chuyển sang entity khác, entity đổi namespace/kind/name hoặc site thử nghiệm hết thời hạn lưu giữ.

Catalog inventory và publisher storage là hai nguồn dữ liệu khác nhau. Khi entity bị gỡ khỏi Catalog, không nên giả định các object đã publish trong GCS/S3/Azure/local filesystem tự động được xóa. Hãy có quy trình cleanup riêng để tránh object mồ côi và tránh xóa nhầm site còn được tham chiếu.

### 9.1. Xác định storage key

Mỗi site gắn với entity triplet:

~~~text
<namespace>/<kind>/<name>/
~~~

Ví dụ:

~~~text
commerce/component/payments-api/
~~~

Định dạng đường dẫn thực tế phụ thuộc phiên bản TechDocs. Các phiên bản mới hỗ trợ đường dẫn entity triplet không phân biệt hoa thường; các hệ thống nâng cấp từ phiên bản cũ có thể còn object theo định dạng case-sensitive. Không xóa prefix dựa trên suy đoán; kiểm tra version và cấu hình `legacyUseCaseSensitiveTripletPaths` trước.

### 9.2. Quy trình dọn site mồ côi

Một quy trình an toàn có thể chia thành các bước:

1. **Inventory:** lấy danh sách entity đang tồn tại và entity có TechDocs reference.
2. **Candidate discovery:** liệt kê các site triplet trong storage và so sánh với inventory.
3. **Owner validation:** kiểm tra entity đã retire/unregister thật, không phải tạm thời lỗi ingestion hoặc đổi namespace.
4. **Grace period:** đánh dấu candidate và chờ thời hạn lưu giữ trước khi xóa.
5. **Dry run:** liệt kê chính xác prefix/object, dung lượng và số lượng file sẽ bị xóa.
6. **Approval:** yêu cầu owner hoặc Platform xác nhận theo chính sách tổ chức.
7. **Backup/archive:** giữ bản snapshot nếu retention hoặc audit yêu cầu.
8. **Delete:** xóa đúng entity prefix qua API/storage tooling của provider.
9. **Verify:** kiểm tra object đã biến mất và TechDocs không còn trả site cũ.
10. **Search cleanup:** kiểm tra TechDocs search index và chạy lại indexing theo lịch/cơ chế được cấu hình nếu cần.

~~~mermaid
flowchart TD
  Inventory["Catalog entity inventory"]
  Storage["Publisher storage inventory"]
  Compare["So sánh entity triplet"]
  Candidate["Orphan candidate"]
  Owner["Xác nhận owner / trạng thái retire"]
  Wait["Grace period + dry run"]
  Approve{"Được duyệt xóa?"}
  Archive["Archive / backup nếu cần"]
  Delete["Delete đúng entity prefix"]
  Verify["Verify storage, Reader và Search"]
  Keep["Giữ site và rà soát lại"]
  Inventory --> Compare
  Storage --> Compare
  Compare --> Candidate --> Owner --> Wait --> Approve
  Approve -->|Có| Archive --> Delete --> Verify
  Approve -->|Không| Keep
~~~

Không dùng một thao tác xóa đệ quy trên toàn bucket để dọn một entity. Luôn xác định chính xác namespace/kind/name và giới hạn thao tác ở prefix của site được phê duyệt.

### 9.3. Dọn site cũ khi entity đổi tên

Nếu entity được đổi tên hoặc namespace, Catalog có thể xem đó là một entity reference khác. Pipeline mới publish site dưới triplet mới, còn object của triplet cũ có thể vẫn nằm trong storage.

Xác định entity cũ và entity mới; xác nhận tài liệu đã được publish và đọc thành công tại triplet mới; cập nhật link/relation; giữ site cũ trong grace period để hỗ trợ rollback; sau khi owner xác nhận, dọn prefix cũ và kiểm tra Search.

Không xóa prefix cũ ngay sau lần publish đầu tiên ở entity mới; trước hết phải xác minh site mới có đầy đủ nội dung và người dùng đã chuyển sang đường dẫn mới.

## 10. CLI cleanup và migration: dùng đúng mục đích

TechDocs CLI cung cấp các lệnh như `generate`, `publish`, `serve` và `migrate`. Không nên nhầm lệnh migration với lệnh dọn mọi site đã retire.

### 10.1. Tùy chọn --skip-if-unchanged

Tùy chọn này dùng khi publish để bỏ qua upload nếu content hash/ETag của site được generate không thay đổi so với phiên bản đã publish:

~~~sh
npx @techdocs/cli generate --no-docker
npx @techdocs/cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --skip-if-unchanged
~~~

Đây là tối ưu publish, không phải cleanup orphan site. Khi nội dung thay đổi, CLI publish site mới; publisher cần quyền xóa stale assets theo provider.

### 10.2. migrate --removeOriginal

Lệnh migrate được dùng cho một trường hợp cụ thể: chuyển các object TechDocs cũ có entity triplet phân biệt hoa thường sang đường dẫn lowercase của các phiên bản mới.

~~~sh
npx @techdocs/cli migrate --publisher-type awsS3 --storage-name backstage-techdocs --verbose
~~~

Sau khi xác minh site mới hoạt động và Backstage đã được nâng cấp phù hợp, có thể chạy lại với tùy chọn `--removeOriginal` để loại bỏ object ở đường dẫn cũ:

~~~sh
npx @techdocs/cli migrate --publisher-type awsS3 --storage-name backstage-techdocs --removeOriginal --verbose
~~~

`--removeOriginal` là thao tác xóa dữ liệu cũ, cần backup, kiểm tra version, xác minh quyền và thực hiện có kiểm soát. Nó không phải lệnh xóa site TechDocs bất kỳ khi entity bị unregister.

### 10.3. Cleanup tổng quát

Không có một lệnh `techdocs-cli delete` tổng quát được mô tả trong CLI reference để tự động tìm mọi entity đã retire và dọn site. Với cleanup thông thường, dùng quy trình inventory/dry-run/approval và công cụ quản lý object của publisher tương ứng, hoặc xây dựng job nội bộ có kiểm soát.

Nếu dùng custom cleanup job, chỉ nhận danh sách entity đã được xác minh, chuẩn hóa entity triplet theo phiên bản TechDocs, chỉ xóa prefix được tạo từ entity reference đã xác thực, có chế độ dry-run mặc định, ghi audit log và giới hạn số object/xóa mỗi lần.

## 11. Search index và dữ liệu dẫn xuất

Nếu Backstage Search có TechDocs collator, nội dung TechDocs được lập chỉ mục để người dùng tìm kiếm. Đây là dữ liệu dẫn xuất khác với site trong publisher.

Khi cập nhật hoặc xóa site, kiểm tra lịch chạy TechDocs search collator, xác nhận nội dung mới được index sau khi publish, và xác minh kết quả tìm kiếm cũ không còn xuất hiện sau lần indexing phù hợp. Nếu Search có backend hoặc scheduler tùy chỉnh, theo dõi trạng thái task và lỗi indexing riêng.

Không xóa search index để sửa lỗi Reader đang đọc site cũ; trước tiên kiểm tra publisher, metadata build và backend cache. Ngược lại, xóa object storage không đảm bảo mọi kết quả tìm kiếm đã được loại bỏ ngay tại thời điểm đó.

## 12. Bảo mật và quyền khi publish/cleanup

| Principal | Quyền thường cần | Không nên mặc định có |
| --- | --- | --- |
| CI publisher | Đọc source, generate, list và ghi object; xóa stale object khi republish nếu publisher yêu cầu | Xóa toàn bộ bucket hoặc quản trị cloud account |
| TechDocs backend reader | Đọc metadata và static assets từ publisher | Ghi/xóa object trong mô hình external builder |
| Cleanup job | List và xóa đúng prefix đã được duyệt | Quyền xóa toàn bộ storage |
| Developer/owner | Cập nhật docs source qua SCM workflow | Credential cloud storage trực tiếp |

Với AWS S3, tài liệu TechDocs nêu rõ quyền `DeleteObject` và `DeleteObjectVersion` phục vụ việc xóa stale content trong quá trình republish. Với các provider khác, cấp quyền delete tương ứng cho identity publisher/cleanup theo đúng container/bucket và chính sách của provider.

Các nguyên tắc:

- Dùng IAM role/workload identity hoặc secret manager thay cho access key tĩnh khi có thể.
- Tách reader, publisher và cleanup identity.
- Hạn chế scope theo bucket/prefix và môi trường.
- Bật audit log cho thao tác xóa object.
- Dùng object versioning/backup/retention nếu cần khả năng phục hồi.
- Không dùng cache invalidation như một cơ chế kiểm soát quyền truy cập.

## 13. Giám sát freshness, cache và storage

| Chỉ số | Ý nghĩa | Tín hiệu cần điều tra |
| --- | --- | --- |
| Thời điểm publish cuối cùng theo entity | Độ mới của site | Entity production lâu không publish |
| Tuổi bản build | Thời gian từ lần generate thành công gần nhất | Runbook cũ hơn ngưỡng vận hành |
| Tỷ lệ pipeline generate thành công | Độ ổn định của build | Tăng lỗi MkDocs/plugin |
| Tỷ lệ publish thành công | Khả năng cập nhật storage | AccessDenied, timeout, quota |
| Cache hit ratio và latency | Hiệu quả cache backend | Cache miss hoặc read timeout tăng |
| Publisher read latency | Thời gian backend lấy asset | Storage/network chậm |
| Số object và dung lượng theo entity | Quy mô storage | Tăng bất thường hoặc site mồ côi |
| Số orphan candidates | Dữ liệu có thể cần cleanup | Tăng liên tục theo thời gian |
| TechDocs search indexing lag | Độ mới của dữ liệu tìm kiếm | Search trả nội dung cũ |

Nên phân loại theo entity owner, namespace, môi trường và mức độ quan trọng. Một trang tài liệu onboarding ít thay đổi không cần cùng ngưỡng freshness với runbook xử lý sự cố production.

### Quy tắc freshness tham khảo

- Tài liệu production critical: có owner và thời điểm review định kỳ.
- Runbook: review sau thay đổi vận hành hoặc incident lớn.
- Tài liệu development: cập nhật cùng pull request thay đổi API/config.
- Tài liệu thử nghiệm: có ngày hết hạn và quy trình archive.

Đây là chính sách nội bộ cần thống nhất với service owner; TechDocs không tự xác định nội dung nào đã lỗi thời về mặt nghiệp vụ chỉ dựa trên thời gian.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Người dùng vẫn thấy trang cũ sau commit | Pipeline chưa publish hoặc Reader đang dùng cache cũ | Kiểm tra pipeline, metadata build và Refresh |
| Refresh không làm nội dung mới xuất hiện | Bản mới chưa được generate/publish | Kiểm tra CI khi dùng external builder |
| Cache luôn miss | Backend cache store không cấu hình/không hoạt động hoặc key không ổn định | Kiểm tra `backend.cache`, log và cache topology |
| Request chậm khi cache lỗi | Read timeout quá cao hoặc cache service không phản hồi | Đo latency và điều chỉnh `readTimeout` |
| Cache cũ không được invalidation | Metadata canonical không đổi hoặc proxy/CDN cache độc lập | Kiểm tra metadata build và từng lớp cache |
| Publish thất bại khi xóa file cũ | CI identity thiếu quyền delete | Kiểm tra quyền DeleteObject/DeleteObjectVersion hoặc quyền tương ứng |
| Site mới có trang nhưng thiếu ảnh | Asset path hoặc publish không đầy đủ | Kiểm tra generate output, storage prefix và publish logs |
| Storage tăng dù site đã cập nhật | Stale assets, object versions hoặc orphan site | Kiểm tra versioning, quyền delete và inventory |
| Entity đã xóa nhưng object vẫn còn | Catalog và publisher storage được quản lý riêng | Đưa entity vào cleanup inventory |
| Site mới sau rename nhưng site cũ còn tồn tại | Triplet cũ chưa được cleanup | Chờ grace period, xác minh site mới rồi dọn prefix cũ |
| Search vẫn trả tài liệu cũ | TechDocs collator chưa index lại | Kiểm tra scheduler và lần indexing gần nhất |
| migrate --removeOriginal báo AccessDenied | Identity thiếu quyền đọc/copy/delete theo migration | Cấp quyền migration có phạm vi giới hạn và chạy quy trình backup phù hợp |

### Quy trình chẩn đoán nhanh

1. Xác định entity triplet và source commit.
2. Kiểm tra local builder hay external builder.
3. Xác nhận lần generate/publish mới nhất.
4. So sánh metadata build trong publisher với metadata Reader đang dùng.
5. Kiểm tra backend cache và `readTimeout`.
6. Nếu có CDN/proxy, kiểm tra cache riêng của lớp đó.
7. Xác minh storage object và quyền reader/publisher.
8. Kiểm tra TechDocs search index nếu chỉ kết quả tìm kiếm bị cũ.

Không xóa bucket, cache store hoặc toàn bộ search index chỉ vì một entity đang hiển thị bản cũ. Xác định lớp nào đang giữ nội dung sai trước khi thực hiện thao tác có ảnh hưởng rộng.

## 15. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có 120 Component dùng external builder và AWS S3 publisher. Các nhóm báo rằng đôi lúc TechDocs vẫn hiển thị nội dung cũ sau khi merge pull request. Bucket cũng tăng dung lượng dù nhiều Component đã retire.

**Yêu cầu:**

1. Phân biệt publisher storage, backend cache, browser/CDN cache và Search index.
2. Cấu hình `techdocs.cache.ttl` và `readTimeout`; giải thích vì sao phải có `backend.cache`.
3. Thiết kế workflow chỉ chạy khi `docs/**`, `mkdocs.yml` hoặc asset tài liệu thay đổi.
4. Dùng `techdocs-cli generate` và `publish --skip-if-unchanged`.
5. Xác định metadata build và cách Reader nhận biết nội dung stale.
6. Thiết kế kiểm tra sau publish và quy trình dùng Refresh.
7. Xác định IAM permission cần cho reader, publisher và stale object cleanup.
8. Tạo inventory so sánh entity đang tồn tại với storage triplet.
9. Thiết kế dry-run, grace period, approval và cleanup job cho orphan sites.
10. Giải thích vì sao `migrate --removeOriginal` chỉ dùng trong migration case-sensitive triplet.
11. Kiểm tra Search index sau khi publish hoặc dọn một site.
12. Xây dashboard freshness, cache latency, publish failures và storage growth.

**Tiêu chí hoàn thành:** Người học xác định đúng nguyên nhân nội dung cũ; pipeline tạo và publish đúng site; cache invalidation hoạt động; stale assets được dọn khi republish; orphan cleanup có kiểm soát và audit; dữ liệu còn cần giữ được bảo vệ theo retention.

## 16. Checklist trước production

- [ ] Đã phân biệt publisher storage với backend cache.
- [ ] `techdocs.cache` chỉ được bật khi dùng external publisher phù hợp.
- [ ] `backend.cache` có cache store hợp lệ và được giám sát.
- [ ] TTL và read timeout được chọn dựa trên latency/freshness thực tế.
- [ ] Pipeline generate/publish chạy khi docs source thay đổi.
- [ ] Có kiểm tra build trước khi publish.
- [ ] Có dùng `--skip-if-unchanged` khi phù hợp.
- [ ] Publisher có quyền xóa stale assets cần thiết.
- [ ] Reader identity chỉ có quyền đọc storage trong mô hình external.
- [ ] Browser/CDN cache được xem là lớp độc lập nếu có sử dụng.
- [ ] Có kiểm tra thời điểm build và xác minh sau publish.
- [ ] Có inventory entity triplet và publisher site.
- [ ] Cleanup có dry-run, owner validation, grace period và approval.
- [ ] Có backup/retention và audit log cho thao tác xóa.
- [ ] Không dùng `migrate --removeOriginal` như lệnh cleanup tổng quát.
- [ ] Search index được kiểm tra sau cập nhật hoặc cleanup.
- [ ] Có dashboard freshness, cache, publish và storage growth.

## 17. Ghi nhớ

Cache giúp TechDocs đọc static assets nhanh hơn; pipeline generate/publish mới là nơi tạo phiên bản tài liệu mới. Với external publisher, `techdocs.cache` cần một `backend.cache` store hợp lệ; TTL tính bằng milliseconds và frontend dùng metadata build để phát hiện cache stale. Khi publish lại, publisher cần quyền dọn stale assets của site cũ. Site của entity đã retire là một vấn đề cleanup riêng: hãy so sánh Catalog inventory với storage, xác minh owner, chờ grace period, dry-run, backup và xóa đúng entity prefix. Tách rõ cache, publish và cleanup giúp DEVOPS_BACKSTAGE giữ tài liệu mới, giảm chi phí storage và tránh mất dữ liệu còn cần thiết.

## Tài liệu tham khảo

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — Using Cloud Storage for TechDocs Generated Files](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
