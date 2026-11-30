# Kiểm tra tính toàn vẹn và metadata của artifact xuất bản

Một artifact chỉ sẵn sàng để phát hành khi nhóm có thể xác nhận hai điều: nội dung tải xuống đúng là những byte đã được tạo và metadata mô tả đúng artifact đó. Trong Sonatype Nexus Repository, việc kiểm tra cần bao phủ cả repository, component, asset, định dạng gói và đường dẫn mà hệ thống tiêu thụ thực tế sử dụng.

Bài này trình bày quy trình kiểm chứng cho artifact được lưu trong Nexus Repository Manager (Nexus). Ví dụ dùng Maven, npm và Docker vì mỗi định dạng biểu diễn metadata khác nhau. Tên repository, tọa độ và URL trong ví dụ là dữ liệu minh họa; thay chúng bằng cấu hình của môi trường triển khai.

## 1. Mục tiêu và khái niệm

**Tính toàn vẹn (integrity)** cho biết nội dung artifact có bị thay đổi, thiếu byte hoặc hỏng trong quá trình đóng gói, tải lên, lưu trữ hay tải xuống hay không. Cách kiểm tra phổ biến là tính checksum trên file và so sánh với giá trị được tạo từ một nguồn đáng tin cậy trước khi xuất bản.

**Metadata** là dữ liệu mô tả artifact và cách định danh nó. Metadata có thể gồm tên, phiên bản, định dạng, tọa độ package, repository, tên file, kích thước, checksum, thời điểm xuất bản, người tải lên và thông tin build. Với một số định dạng, metadata còn nằm bên trong gói hoặc manifest.

**Tính xác thực (authenticity)** trả lời artifact có thực sự do bên phát hành dự kiến tạo ra hay không. Checksum chỉ chứng minh hai nội dung giống nhau khi giá trị tham chiếu được tin cậy. Chữ ký số và provenance giúp xác minh danh tính bên ký, nguồn mã và quy trình build.

Ba khái niệm này liên quan nhưng không thay thế nhau:

| Cơ chế | Có thể xác nhận | Không tự chứng minh |
|---|---|---|
| SHA-256 hoặc SHA-512 | Hai bản nội dung có cùng giá trị băm | Ai tạo artifact hoặc artifact có an toàn hay không |
| HTTPS/TLS | Kết nối tới máy chủ được xác thực và dữ liệu được bảo vệ trên đường truyền | Nội dung artifact có đúng với bản build dự kiến hay không |
| Chữ ký số | Nội dung khớp với chữ ký và khóa công khai được tin cậy | Mã nguồn hoặc quy trình build không có lỗi |
| Provenance/attestation | Các thuộc tính nguồn và quy trình build được khai báo, có thể kiểm chứng theo định dạng tương ứng | Artifact không có lỗ hổng |
| Metadata repository | Artifact được lưu và định danh theo thông tin repository trả về | Metadata đó luôn phản ánh đúng ý định phát hành |

Vì vậy, một lượt kiểm chứng tốt kết hợp checksum độc lập, metadata định danh, chữ ký hoặc provenance khi có, và thử tải bằng chính đường dẫn mà consumer sẽ sử dụng.

## 2. Mô hình artifact trong Nexus

Trong Nexus Repository Manager, cần phân biệt ba lớp:

- **Repository** là vùng lưu trữ hoặc điểm truy cập theo định dạng và chính sách. Hosted repository lưu artifact do tổ chức xuất bản; proxy repository lưu/cache nội dung lấy từ upstream; group repository hợp nhất nhiều repository thành một endpoint cho client.
- **Component** là đơn vị logic mà người dùng thường nhìn thấy trong giao diện Browse hoặc Components. Ví dụ một phiên bản Maven hoặc npm package.
- **Asset** là file cụ thể được lưu trong component. Một component Maven có thể có POM, JAR, sources JAR, javadoc JAR và các file checksum. Một Docker image có thể có manifest, config và các layer.

Một component có thể chứa nhiều asset. Vì thế, kiểm tra component xuất hiện trong Nexus chưa đủ để kết luận mọi file cần thiết đều có mặt và chính xác. Cần kiểm tra asset cụ thể, gồm đường dẫn, kích thước, checksum và khả năng tải xuống.

Với group repository, kết quả client nhận được có thể đến từ một thành viên hosted hoặc proxy. Khi điều tra, hãy ghi nhận repository thực tế được API trả về và kiểm tra chính sách của repository thành viên. Với proxy repository, cần xem xét cả metadata và cache từ upstream. Với hosted repository, cần kiểm tra chính sách redeploy và quyền ghi để tránh phiên bản đã phát hành bị thay thế ngoài quy trình.

## 3. Xác định metadata mong đợi

Trước khi upload, pipeline nên tạo một manifest phát hành hoặc lưu lại kết quả build làm nguồn tham chiếu độc lập. Manifest tối thiểu cần xác định được:

- Repository đích và định dạng package.
- Tên, phiên bản, tọa độ hoặc đường dẫn asset.
- Kích thước file và SHA-256.
- Mã commit, build ID và thời điểm build.
- Chữ ký, provenance hoặc SBOM nếu quy trình phát hành yêu cầu.

Ví dụ manifest đơn giản:

~~~json
{
  "repository": "maven-releases",
  "format": "maven2",
  "coordinates": {
    "groupId": "com.acme",
    "artifactId": "orders-api",
    "version": "1.4.2"
  },
  "asset": "com/acme/orders-api/1.4.2/orders-api-1.4.2.jar",
  "sizeBytes": 1843200,
  "sha256": "REPLACE_WITH_64_HEX_CHARACTERS",
  "sourceCommit": "a1b2c3d4",
  "buildId": "release-1842"
}
~~~

Giá trị SHA-256 trong manifest phải được tính từ file đầu ra đã được pipeline xác nhận. Nếu manifest được lưu cùng artifact trong Nexus, hãy giữ thêm bản ghi hoặc chữ ký của manifest ở nơi có mức tin cậy phù hợp. Nếu lấy cả file và checksum từ cùng một vị trí có thể bị thay đổi, việc so sánh không tạo ra một điểm xác minh độc lập.

Không nên dùng MD5 hoặc SHA-1 làm bằng chứng tin cậy về tính toàn vẹn chống giả mạo. Có thể gặp các checksum cũ này trong metadata của hệ sinh thái hoặc repository; hãy ưu tiên SHA-256 hoặc SHA-512 cho kiểm chứng do pipeline quản lý.

## 4. Quy trình kiểm chứng sau khi xuất bản

### Bước 1: Ghi nhận bản gốc trước upload

Từ thư mục build, xác định đúng file cần phát hành. Ghi lại tên, kích thước và SHA-256. Kiểm tra tọa độ hoặc package name/version trong metadata của gói trước khi upload. Nếu một component gồm nhiều asset, lập danh sách tất cả file bắt buộc, chẳng hạn POM và JAR đối với Maven.

Ví dụ trên Linux:

~~~bash
sha256sum orders-api-1.4.2.jar
stat -c '%s' orders-api-1.4.2.jar
~~~

Ví dụ trên Windows PowerShell:

~~~powershell
Get-FileHash .\orders-api-1.4.2.jar -Algorithm SHA256
(Get-Item .\orders-api-1.4.2.jar).Length
~~~

Lưu kết quả vào manifest của pipeline hoặc log phát hành có kiểm soát truy cập. Không ghi mật khẩu, token hay thông tin xác thực vào manifest.

### Bước 2: Xác nhận artifact được lưu đúng repository

Trong giao diện Nexus, mở **Browse** hoặc **Components**, chọn repository đích rồi tìm component theo tọa độ hoặc tên và phiên bản. Mở component để xem danh sách asset. Đối chiếu:

- Repository và định dạng có đúng với kế hoạch phát hành không.
- Tên package, group, artifact, version hoặc đường dẫn có chính xác không.
- Đủ các asset bắt buộc chưa.
- Tên file, kích thước và checksum có khớp với dữ liệu trước upload không.
- Thời điểm và tài khoản upload có phù hợp với pipeline dự kiến không, nếu các trường này được hiển thị.

Tên menu, trường metadata và khả năng hiển thị có thể khác theo phiên bản Nexus và định dạng repository. Nếu cần kiểm tra tự động, dùng REST API của phiên bản đang triển khai và tham khảo tài liệu API được cung cấp trong chính instance đó.

### Bước 3: Truy vấn asset bằng REST API

Nexus 3 cung cấp API tìm kiếm component và asset. Ví dụ sau tìm asset Maven theo repository và tọa độ:

~~~bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=com.acme" \
  --data-urlencode "name=orders-api" \
  --data-urlencode "version=1.4.2" |
jq '.items[] | {
  repository,
  format,
  path,
  downloadUrl,
  fileSize,
  checksum
}'
~~~

Các biến `NEXUS_USER` và `NEXUS_PASSWORD` cần được cấp từ secret store của pipeline hoặc môi trường chạy an toàn. Không đưa thông tin xác thực trực tiếp vào mã nguồn hay log lệnh.

Kết quả tìm kiếm có thể phân trang bằng `continuationToken`. Với kết quả lớn, tiếp tục truy vấn bằng token cho đến khi hết trang; không kết luận asset không tồn tại chỉ từ trang đầu tiên. Các trường checksum hoặc metadata chi tiết có thể khác nhau theo định dạng và phiên bản Nexus. Hãy kiểm tra schema API thực tế trước khi cố định đường dẫn JSON trong pipeline.

Khi dùng group repository, ghi nhận repository được trả về trong kết quả và kiểm tra nguồn thành viên tương ứng nếu cần truy vết. Không giả định tên endpoint group cho biết asset được lưu trong hosted repository nào.

### Bước 4: Tải lại và so sánh checksum

Lấy `downloadUrl` của đúng asset từ kết quả API hoặc giao diện Nexus. Tải file xuống một thư mục kiểm chứng riêng, sau đó tính SHA-256 trên file vừa tải. So sánh với giá trị được ghi nhận trước upload trong manifest đáng tin cậy.

~~~bash
curl --fail --silent --show-error --location \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$DOWNLOAD_URL" \
  --output downloaded-orders-api-1.4.2.jar

ACTUAL_SHA256=$(sha256sum downloaded-orders-api-1.4.2.jar | awk '{print $1}')

printf 'Expected: %s\n' "$EXPECTED_SHA256"
printf 'Actual:   %s\n' "$ACTUAL_SHA256"

test "$ACTUAL_SHA256" = "$EXPECTED_SHA256"
~~~

Lệnh `test` trả mã thoát khác 0 khi hai giá trị không khớp, giúp pipeline chặn bước phát hành tiếp theo. Trên Windows, dùng `Get-FileHash` để tính hash của file tải xuống rồi so sánh chuỗi hash sau khi chuẩn hóa về chữ thường.

Không xem `ETag` hoặc `Last-Modified` là checksum SHA-256 nếu tài liệu của endpoint không cam kết như vậy. `Content-Length` có thể giúp phát hiện file bị cắt ngắn, nhưng kích thước giống nhau không chứng minh nội dung giống nhau.

### Bước 5: Kiểm tra metadata bên trong gói

Metadata do Nexus hiển thị phản ánh thông tin repository lưu hoặc suy ra. Cần kiểm tra metadata bên trong artifact khi định dạng có chứa thông tin đó.

- Với Maven, kiểm tra POM, tọa độ `groupId`, `artifactId`, `version`, `packaging`, dependency và classifier. Đối chiếu tên file với tọa độ dự kiến. Kiểm tra riêng POM, JAR, sources và javadoc nếu chúng thuộc danh sách phát hành.
- Với npm, kiểm tra `name`, `version`, `dist.tarball` và `dist.integrity` trong metadata package. Trường `dist.integrity` thường biểu diễn Subresource Integrity, chẳng hạn SHA-512 ở dạng Base64. Dùng npm client để tải hoặc cài package từ đúng registry cũng giúp kiểm tra luồng phân phối mà consumer sẽ sử dụng.
- Với Docker/OCI, kiểm tra image name, tag, manifest, architecture/platform và digest. Tag có thể được cập nhật theo chính sách repository; digest là định danh nội dung phù hợp hơn để ghim phiên bản khi triển khai.

Ví dụ kiểm tra metadata npm từ registry Nexus:

~~~bash
npm view @acme/orders-client@1.4.2 \
  name version dist.tarball dist.integrity \
  --registry="https://nexus.example.com/repository/npm-group/"
~~~

Ví dụ kiểm tra image và digest:

~~~bash
docker buildx imagetools inspect \
  nexus.example.com:8443/team/orders-api:1.4.2
~~~

Kết quả cần được đối chiếu với manifest phát hành. Với Docker, hãy lưu digest mà pipeline đã xác nhận và dùng tham chiếu dạng `image@sha256:...` khi cần triển khai đúng nội dung bất biến. Không chỉ dựa vào tag như `latest` hoặc tag release nếu chính sách cho phép ghi đè tag.

### Bước 6: Xác minh chữ ký và provenance

Nếu tổ chức ký artifact, tải cả artifact và chữ ký từ đúng nguồn, sau đó xác minh bằng khóa công khai hoặc trust root được quản lý độc lập. Không tải một khóa công khai chưa xác thực từ cùng vị trí đang bị nghi ngờ rồi mặc nhiên tin khóa đó.

Nếu pipeline tạo provenance hoặc attestation, kiểm tra ít nhất danh tính builder, repository nguồn, commit, tham số build và liên kết giữa digest trong attestation với digest artifact vừa tải. Nếu có SBOM, kiểm tra SBOM gắn với đúng digest hoặc phiên bản đang phát hành. SBOM mô tả thành phần phần mềm; bản thân SBOM không chứng minh file không bị thay đổi.

### Bước 7: Thử tiêu thụ qua endpoint thực tế

Cuối cùng, xác nhận client tải artifact qua URL mà ứng dụng hoặc pipeline downstream sẽ dùng. Với Maven hoặc npm, chạy một thao tác resolve/download từ endpoint repository tương ứng. Với Docker, pull image và xác nhận digest. Bước này phát hiện lỗi cấu hình quyền, group membership, routing, cache hoặc metadata mà thao tác xem trực tiếp trong hosted repository có thể bỏ sót.

Nếu phát hành qua group repository, kiểm tra bằng chính URL group. Nếu consumer dùng proxy, kiểm tra cả kết quả sau cache và nguồn upstream theo quy trình vận hành. Ghi lại endpoint, thời điểm kiểm tra, digest và phiên bản client để có thể tái hiện.

## 5. Những metadata cần đối chiếu theo định dạng

| Định dạng | Định danh chính | Asset thường gặp | Kiểm tra trọng tâm |
|---|---|---|---|
| Maven | `groupId`, `artifactId`, `version`, classifier | POM, JAR, sources, javadoc, checksum | Tọa độ trong POM, tên đường dẫn, đủ classifier và checksum |
| npm | package name và version | metadata package, tarball | `name`, `version`, `dist.tarball`, `dist.integrity` |
| Docker/OCI | image repository, tag, manifest digest | manifest, config, layer | Digest, platform, manifest và tag có trỏ đúng nội dung |
| Raw/generic | repository và asset path | file bất kỳ | Đường dẫn, tên, kích thước, SHA-256 và metadata phát hành đi kèm |

Một số repository format tự tạo hoặc cập nhật metadata khi upload. Với các định dạng này, cần dùng đúng cơ chế publish của package manager hoặc API tương ứng để Nexus nhận diện component. Upload một file vào đường dẫn tùy ý có thể khiến file tải xuống được nhưng không tạo ra metadata component như mong đợi.

## 6. Tự động hóa kiểm chứng trong CI/CD

Có thể đặt kiểm chứng thành một gate bắt buộc giữa bước publish và bước promote/deploy:

1. Build artifact từ commit đã xác định.
2. Tạo manifest chứa tọa độ, asset, kích thước và SHA-256; lưu build ID và commit.
3. Upload vào hosted repository đích bằng tài khoản có quyền tối thiểu.
4. Truy vấn Nexus để xác nhận component và toàn bộ asset bắt buộc đã xuất hiện.
5. Tải lại từng asset qua `downloadUrl`; so sánh kích thước và SHA-256 với manifest.
6. Xác minh chữ ký, provenance và SBOM theo chính sách phát hành.
7. Thử tải qua endpoint mà consumer sẽ sử dụng.
8. Chỉ promote hoặc cho phép deploy khi tất cả bước bắt buộc đều thành công; lưu kết quả kiểm chứng gắn với build ID và digest.

Ví dụ điều kiện gate ở mức logic:

~~~text
publish_succeeded
AND component_metadata_matches
AND required_assets_present
AND downloaded_sha256_matches
AND signature_valid
AND provenance_matches
AND consumer_endpoint_resolves
=> allow_release
~~~

Trong đó, `signature_valid` hoặc `provenance_matches` có thể là điều kiện bắt buộc hoặc không tùy chính sách tổ chức. Nếu chưa triển khai chữ ký/provenance, cần ghi rõ phần kiểm chứng chưa được thực hiện thay vì biểu diễn nó như đã đạt.

Nên dùng tài khoản CI riêng, chỉ có quyền cần thiết trên repository đích. Tách quyền publish khỏi quyền quản trị repository. Tránh cho pipeline quyền xóa hoặc sửa artifact release đã phát hành nếu không cần thiết. Với phiên bản release, áp dụng chính sách hạn chế redeploy và quy trình phát hành phiên bản mới khi cần sửa nội dung. Quản lý token bằng secret store, giới hạn thời hạn và tránh in header xác thực ra log.

## 7. Xử lý kết quả không đạt

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| SHA-256 sau tải khác bản gốc | Upload nhầm file, file bị thay thế, lỗi pipeline hoặc lấy sai asset | Dừng promote/deploy; xác minh lại file build, repository, path và digest; tải lại để loại trừ lỗi truyền tải |
| Component có nhưng thiếu asset | Upload chưa đủ file, sai classifier/extension hoặc publish metadata không hoàn tất | Đối chiếu manifest asset; kiểm tra log publish và cơ chế upload theo định dạng |
| Tọa độ hoặc version sai | Cấu hình build sai, metadata bên trong gói không khớp hoặc publish vào nhầm repository | Chặn phát hành; xác định nguồn tạo metadata; phát hành phiên bản đúng theo quy trình |
| API tìm thấy nhiều kết quả | Tìm kiếm thiếu điều kiện, có nhiều repository hoặc nhiều asset cùng component | Lọc theo repository, format, path, version và classifier; không chọn kết quả chỉ theo tên |
| Tải trực tiếp được nhưng consumer không tải được | Quyền truy cập, group membership, URL, routing hoặc cache | Thử bằng tài khoản và endpoint consumer; kiểm tra quyền đọc và thành viên group |
| Docker tag trả digest khác | Tag đã bị cập nhật hoặc trỏ tới manifest khác | So sánh digest với manifest phát hành; dùng digest để ghim image; điều tra lịch sử publish |
| Chữ ký không hợp lệ | Sai file chữ ký, khóa không đúng, artifact thay đổi hoặc trust store lỗi | Dừng phát hành; xác minh fingerprint khóa qua kênh tin cậy và kiểm tra digest của artifact |

Khi phát hiện mismatch, giữ lại manifest, log pipeline, kết quả API, URL tải và digest thực tế để điều tra. Không ghi đè artifact release tại chỗ nhằm làm cho checksum khớp. Sau khi xác định nguyên nhân, phát hành phiên bản mới hoặc xử lý cache theo quy trình được phê duyệt. Nếu nghi ngờ credential hoặc quyền ghi bị lạm dụng, chuyển sự cố cho người quản trị Nexus và nhóm bảo mật để rà soát audit log, tài khoản và phạm vi ảnh hưởng.

## 8. Checklist trước khi xác nhận artifact đã xuất bản

- [ ] Repository và format đúng với kế hoạch phát hành.
- [ ] Component có đúng tên, version và tọa độ.
- [ ] Tất cả asset bắt buộc đều tồn tại.
- [ ] Đường dẫn và kích thước từng asset khớp manifest.
- [ ] SHA-256 của file tải lại khớp giá trị được tạo trước upload.
- [ ] Metadata bên trong package hoặc OCI manifest khớp thông tin phát hành.
- [ ] Chữ ký và provenance đã được xác minh nếu chính sách yêu cầu.
- [ ] Consumer tải được artifact qua endpoint thực tế.
- [ ] Digest, build ID, commit và kết quả kiểm chứng đã được lưu để truy vết.

Chỉ đánh dấu kiểm chứng đạt khi mọi điều kiện bắt buộc của chính sách phát hành đều hoàn tất. Kết quả cần chỉ rõ artifact, repository, asset, digest, build ID và thời điểm kiểm tra để người vận hành có thể xác nhận lại khi xảy ra sự cố.

