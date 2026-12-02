# OCI Distribution Specification và giao tiếp với registry

Một container image chỉ hữu ích khi có thể được lưu trữ, tìm thấy và chuyển từ nơi build đến nơi triển khai. Trong thực tế, nhóm phát triển thường build image trên máy cá nhân hoặc CI, đẩy image lên registry, rồi để máy chủ hoặc nền tảng điều phối tải image về khi cần chạy. Quá trình này cần một giao thức thống nhất để client và registry trao đổi manifest, layer, tag, digest, thông tin xác thực và trạng thái truyền tải.

OCI Distribution Specification định nghĩa giao diện HTTP để phân phối nội dung OCI giữa client và registry. Nó là một phần của hệ sinh thái chuẩn OCI mà module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giới thiệu: image và layer mô tả cách đóng gói nội dung; runtime sử dụng image để khởi chạy container; còn distribution cho phép lưu trữ và chuyển image đến môi trường chạy. Người học cần hiểu cách client giao tiếp với registry để có thể pull, push, xác minh nội dung, xử lý xác thực và chẩn đoán lỗi phát hành.

## 1. OCI Distribution nằm ở đâu trong hệ sinh thái OCI?

Open Container Initiative (OCI) xây dựng các đặc tả mở để các công cụ container có thể tương tác với nhau. Ba đặc tả thường được nhắc đến có trách nhiệm khác nhau:

| Đặc tả | Phạm vi | Câu hỏi được giải quyết |
|---|---|---|
| OCI Image Specification | Cấu trúc image, manifest, config, layer và layout | Image gồm những thành phần nào và được mô tả ra sao? |
| OCI Runtime Specification | Cấu hình và môi trường chạy container | Runtime cần tạo môi trường tiến trình như thế nào? |
| OCI Distribution Specification | Giao diện phân phối nội dung qua registry | Client tải và tải lên manifest, blob bằng cách nào? |

Registry là dịch vụ lưu trữ và phân phối nội dung theo giao diện này. Registry có thể do tổ chức tự vận hành hoặc do nhà cung cấp cloud cung cấp. Một registry thường chứa nhiều repository; mỗi repository lưu các manifest và blob liên quan đến một image hoặc artifact.

OCI Distribution Specification tập trung vào giao tiếp HTTP giữa client và registry. Nó không quy định toàn bộ cách một nhà cung cấp triển khai lưu trữ phía sau, giao diện quản trị, chính sách giữ dữ liệu, quét lỗ hổng hay quy trình CI/CD. Các tính năng đó có thể được bổ sung bởi sản phẩm registry.

## 2. Các khái niệm dữ liệu cần nắm

Để hiểu các request đến registry, trước tiên cần phân biệt repository, tag, digest, manifest và blob.

- **Registry:** điểm dịch vụ mà client kết nối, ví dụ **registry.example.com**.
- **Repository:** không gian tên chứa các nội dung liên quan đến một image, ví dụ **team/orders-api**.
- **Tag:** tên dễ đọc trỏ đến một manifest, ví dụ **1.4.2**, **stable** hoặc **latest**. Tag có thể được cập nhật để trỏ sang manifest khác.
- **Digest:** định danh nội dung được tính từ bytes, thường dùng thuật toán SHA-256, ví dụ **sha256:...**. Digest xác định chính xác nội dung và phù hợp để kiểm tra tính toàn vẹn.
- **Manifest:** tài liệu JSON mô tả một image hoặc artifact, tham chiếu đến config và các layer thông qua descriptor.
- **Blob:** nội dung nhị phân được lưu theo digest, thường là config hoặc layer.
- **Descriptor:** mục mô tả nội dung được tham chiếu, thường có media type, digest và kích thước bytes; có thể có thêm thông tin nền tảng hoặc annotation.

Một manifest image đơn nền tảng thường tham chiếu đến config và các layer. Với image đa nền tảng, image index tham chiếu đến nhiều manifest con, mỗi manifest có thể dành cho một nền tảng như Linux/amd64 hoặc Linux/arm64. Client chọn manifest phù hợp với nền tảng đích rồi tải các blob mà manifest đó tham chiếu.

Tag và digest có mục đích khác nhau. Tag tiện cho con người và quy trình phát hành, nhưng có thể thay đổi. Digest phù hợp để xác định nội dung bất biến. Vì vậy, khi cần bảo đảm môi trường staging và production chạy đúng cùng một image, nên ghi nhận và triển khai theo digest thay vì chỉ dựa vào tag.

## 3. Cấu trúc endpoint và cách định địa chỉ

API registry thường có tiền tố **/v2/**. Một repository được đặt trong đường dẫn và tài nguyên được xác định bởi loại nội dung:

~~~text
https://registry.example.com/v2/<repository>/manifests/<reference>
https://registry.example.com/v2/<repository>/blobs/<digest>
~~~

Trong đó **<reference>** có thể là tag hoặc digest. Ví dụ, manifest của tag **1.4.2** trong repository **team/orders-api** được truy cập tại:

~~~text
https://registry.example.com/v2/team/orders-api/manifests/1.4.2
~~~

Các endpoint quan trọng thường gặp:

| HTTP method và đường dẫn | Mục đích | Kết quả thường gặp |
|---|---|---|
| **GET /v2/** | Kiểm tra endpoint registry và phiên bản API | **200 OK** hoặc phản hồi xác thực như **401 Unauthorized** |
| **GET** hoặc **HEAD /v2/<name>/manifests/<reference>** | Lấy hoặc kiểm tra manifest | **200 OK** |
| **GET** hoặc **HEAD /v2/<name>/blobs/<digest>** | Tải hoặc kiểm tra blob | **200 OK** |
| **POST /v2/<name>/blobs/uploads/** | Khởi tạo một phiên upload blob | **202 Accepted** cùng thông tin phiên upload |
| **PATCH /v2/<name>/blobs/uploads/<reference>** | Gửi một phần dữ liệu blob | Thường là **202 Accepted** |
| **PUT /v2/<name>/blobs/uploads/<reference>?digest=<digest>** | Hoàn tất upload và xác nhận digest | Thường là **201 Created** |
| **POST /v2/<name>/blobs/uploads/?mount=<digest>&from=<source>** | Yêu cầu mount blob đã có từ repository khác | **201 Created** nếu mount thành công; nếu không, có thể bắt đầu phiên upload |
| **PUT /v2/<name>/manifests/<reference>** | Đẩy manifest và gắn với tag hoặc reference | Thường là **201 Created** |
| **GET /v2/<name>/tags/list** | Liệt kê tag của repository nếu registry hỗ trợ | **200 OK** |
| **GET /v2/<name>/referrers/<digest>** | Tìm artifact tham chiếu đến subject digest theo OCI 1.1 | Danh sách descriptor trong OCI index nếu được hỗ trợ |

Các thao tác liệt kê, xóa và một số phần mở rộng có thể bị giới hạn bởi cấu hình hoặc quyền của registry. Client không nên giả định mọi registry đều bật mọi endpoint tùy chọn. Endpoint **/v2/** là điểm kiểm tra ban đầu hữu ích, nhưng phản hồi **401** vẫn có thể cho biết registry đang hoạt động và yêu cầu xác thực.

## 4. Client pull image từ registry như thế nào?

Pull là quá trình tải manifest và các blob mà manifest tham chiếu về máy client. Một quy trình phổ biến gồm các bước:

1. Client gửi request đến **/v2/** để kiểm tra registry. Nếu registry yêu cầu xác thực, client xử lý challenge và lấy token phù hợp.
2. Client gửi **GET** hoặc **HEAD** đến endpoint manifest theo tag hoặc digest. Request **GET** thường kèm header **Accept** liệt kê các media type manifest mà client hiểu.
3. Registry trả về manifest. Header **Content-Type** cho biết loại tài liệu; **Docker-Content-Digest** có thể cung cấp digest của manifest. Client đọc các descriptor để biết digest, kích thước và media type của config/layer.
4. Nếu manifest là image index, client chọn manifest con tương thích với hệ điều hành và kiến trúc đích.
5. Client tải config và từng layer qua endpoint blob. Có thể dùng **HEAD** trước để kiểm tra blob đã có trong cache cục bộ hay chưa.
6. Client xác minh kích thước và digest của nội dung nhận được trước khi sử dụng image.

Ví dụ request lấy manifest:

~~~http
GET /v2/team/orders-api/manifests/1.4.2 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json,
        application/vnd.oci.image.manifest.v1+json
Authorization: Bearer <access-token>
~~~

Nếu registry trả về image index, client đọc danh sách descriptor để chọn manifest đúng nền tảng. Nếu trả về image manifest trực tiếp, client tải các blob được tham chiếu. Việc gửi header **Accept** rất quan trọng vì cùng một tag có thể được phân phối dưới những định dạng manifest khác nhau.

Lệnh CLI minh họa:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/orders-api:1.4.2
~~~

Lệnh **docker pull** thực hiện nhiều request HTTP phía dưới, xử lý xác thực, tải các layer và kiểm tra nội dung. Người vận hành thường không cần tự gửi từng request, nhưng hiểu luồng này giúp đọc log và chẩn đoán lỗi.

## 5. Client push image lên registry như thế nào?

Push chuyển manifest và blob từ client đến registry. Thứ tự thông thường là tải các blob trước, sau đó mới đẩy manifest tham chiếu đến chúng. Nhờ vậy, registry có thể xác nhận các nội dung được manifest sử dụng đã tồn tại.

Quy trình push điển hình:

1. Client build image và tính digest cho config, layer cùng manifest.
2. Với từng blob, client có thể gửi **HEAD** để kiểm tra blob đã tồn tại trong repository hay chưa.
3. Nếu blob chưa có, client khởi tạo phiên upload bằng **POST /v2/<name>/blobs/uploads/**. Registry trả về **202 Accepted** và header **Location** chỉ đến URL tiếp tục upload.
4. Client gửi dữ liệu lên URL trong **Location**. Với upload chia khối, client dùng **PATCH** cho từng phần và theo dõi vị trí dữ liệu đã nhận theo phản hồi của registry.
5. Client hoàn tất upload bằng **PUT** tới URL phiên upload, kèm query **digest** xác định digest cuối cùng. Registry kiểm tra nội dung rồi trả về phản hồi thành công.
6. Sau khi các blob cần thiết đã có, client gửi manifest bằng **PUT /v2/<name>/manifests/<reference>**, với **Content-Type** phù hợp và nội dung JSON manifest.
7. Registry kiểm tra các tham chiếu, lưu manifest và gắn reference (thường là tag) với manifest vừa nhận.

Upload chia khối hữu ích khi layer lớn hoặc kết nối không ổn định. Nếu kết nối bị ngắt, client có thể tiếp tục theo URL phiên upload và trạng thái mà registry cung cấp, thay vì phải luôn truyền lại toàn bộ blob. URL **Location** có thể là đường dẫn tương đối hoặc URL tuyệt đối; client cần dùng đúng URL được trả về và giữ các tham số truy vấn cần thiết.

Một số registry hỗ trợ mount blob từ repository khác trong cùng registry. Client gửi **POST** với **mount=<digest>** và **from=<source-repository>**. Nếu blob đã tồn tại và chính sách cho phép, registry có thể gắn blob vào repository đích mà không cần truyền lại bytes. Nếu không thể mount, registry có thể trả về trạng thái để client tiếp tục quy trình upload bình thường.

Ví dụ thao tác qua CLI:

~~~bash
docker tag orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2
~~~

Tag cục bộ được gắn thêm tên registry và repository đích. **docker push** sau đó thực hiện kiểm tra blob, upload layer còn thiếu và đẩy manifest. Nếu tag đã tồn tại trên registry, chính sách ghi đè tag của registry sẽ quyết định liệu tag có được cập nhật hay không.

## 6. Xác thực và phân quyền khi giao tiếp với registry

Nhiều registry dùng cơ chế Bearer token. Client thường bắt đầu bằng request chưa có token. Registry phản hồi **401 Unauthorized** cùng header **WWW-Authenticate**, trong đó có thể chỉ ra:

- **realm:** địa chỉ dịch vụ cấp token;
- **service:** tên dịch vụ registry;
- **scope:** phạm vi repository và hành động được yêu cầu.

Ví dụ challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.com/token",
                  service="registry.example.com",
                  scope="repository:team/orders-api:pull,push"
~~~

Client dùng thông tin challenge để yêu cầu token từ **realm**, có thể gửi thông tin đăng nhập theo cơ chế mà nhà cung cấp quy định. Dịch vụ cấp token kiểm tra danh tính và quyền, rồi trả token có phạm vi truy cập tương ứng. Client gửi lại request đến registry với header **Authorization: Bearer <token>**.

Phạm vi quyền thường được mô tả theo repository và hành động, chẳng hạn **pull**, **push** hoặc **delete**. Có thông tin đăng nhập không đồng nghĩa được phép thực hiện mọi thao tác: tài khoản có thể chỉ được pull một repository và không được push. Token cũng có thể hết hạn, vì vậy client cần biết cách yêu cầu token mới khi nhận challenge phù hợp.

**docker login** giúp CLI lưu thông tin xác thực hoặc cấu hình credential helper. Trong môi trường CI, nên dùng tài khoản hoặc token có quyền tối thiểu, thời hạn phù hợp và cơ chế lưu secret an toàn. Không ghi token, mật khẩu hoặc header **Authorization** vào log công khai. Giao tiếp với registry và dịch vụ cấp token cần dùng HTTPS để bảo vệ thông tin xác thực và dữ liệu truyền tải.

## 7. Media type, digest và tính toàn vẹn nội dung

OCI Distribution truyền tài liệu và blob có media type xác định. Một số media type thường gặp:

| Media type | Nội dung |
|---|---|
| **application/vnd.oci.image.index.v1+json** | Image index, thường dùng cho image đa nền tảng |
| **application/vnd.oci.image.manifest.v1+json** | Image manifest |
| **application/vnd.oci.image.config.v1+json** | Image configuration |
| **application/vnd.oci.image.layer.v1.tar** | Layer dạng tar không nén |
| **application/vnd.oci.image.layer.v1.tar+gzip** | Layer tar được nén gzip |
| **application/vnd.oci.artifact.manifest.v1+json** | Manifest dành cho OCI artifact |

Khi lấy manifest, client khai báo các định dạng chấp nhận qua **Accept**. Khi đẩy manifest, client gửi **Content-Type** phù hợp với nội dung. Client cũng cần đọc **Content-Type** của phản hồi thay vì chỉ suy đoán định dạng từ tag.

Digest là căn cứ kiểm tra tính toàn vẹn. Descriptor trong manifest cung cấp digest và kích thước dự kiến của blob. Sau khi tải, client tính digest từ bytes nhận được và so sánh với descriptor. Nếu khác nhau, nội dung không khớp với manifest và không được xem là blob hợp lệ. Khi xác minh digest của manifest, cần tính trên đúng bytes của tài liệu nhận được; việc parse rồi serialize lại JSON có thể tạo bytes khác.

Tag như **stable** hoặc **latest** có thể được cập nhật để trỏ sang manifest mới. Với triển khai cần tái lập, nên ghi nhận digest của manifest đã kiểm thử và triển khai bằng digest đó. Tag vẫn hữu ích cho việc tìm phiên bản, nhưng digest mới là định danh nội dung chính xác.

## 8. Artifact và Referrers trong OCI Distribution

Registry có thể lưu các nội dung liên quan đến image ngoài config và layer dùng để chạy container. Ví dụ: chữ ký, SBOM, kết quả quét lỗ hổng hoặc metadata provenance. Các nội dung này thường được biểu diễn dưới dạng OCI artifact và liên kết với một subject, thường là digest của image hoặc manifest.

OCI Distribution Specification phiên bản 1.1 bổ sung API Referrers để client truy vấn các artifact tham chiếu đến một subject digest:

~~~text
GET /v2/<repository>/referrers/<subject-digest>
~~~

Phản hồi là một OCI image index chứa các descriptor của artifact liên quan. Client có thể lọc theo artifact type bằng tham số phù hợp nếu registry hỗ trợ. Cơ chế này giúp công cụ phát hành hoặc kiểm tra bảo mật tìm chữ ký, SBOM và attestation gắn với đúng nội dung image.

Khả năng hỗ trợ Referrers và cách tương thích ngược có thể khác giữa các registry. Client cần kiểm tra hỗ trợ của registry và tuân theo cơ chế fallback mà công cụ hoặc nền tảng sử dụng. Không nên suy ra một image đã có chữ ký hoặc SBOM chỉ vì registry lưu được image; cần truy vấn và xác minh artifact cụ thể.

## 9. Phản hồi lỗi và cách chẩn đoán

Registry trả mã trạng thái HTTP và thường kèm nội dung JSON mô tả lỗi. Một số lỗi phổ biến:

| Mã HTTP hoặc mã lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| **401 Unauthorized** | Thiếu token, token hết hạn hoặc challenge chưa được xử lý | Đọc **WWW-Authenticate**, kiểm tra token và scope |
| **403 Forbidden** hoặc **DENIED** | Danh tính đã xác thực nhưng không có quyền thao tác | Kiểm tra quyền pull/push/delete trên repository |
| **404 Not Found**, **NAME_UNKNOWN**, **MANIFEST_UNKNOWN** | Repository hoặc manifest không tồn tại hay không được phép hiển thị | Kiểm tra hostname, tên repository, tag và digest |
| **BLOB_UNKNOWN** | Blob được manifest tham chiếu không tồn tại trong repository | Kiểm tra thứ tự upload và các descriptor |
| **DIGEST_INVALID** hoặc **SIZE_INVALID** | Bytes nhận được không khớp digest hoặc kích thước | Kiểm tra dữ liệu upload, proxy và quá trình truyền |
| **BLOB_UPLOAD_UNKNOWN** hoặc **BLOB_UPLOAD_INVALID** | Phiên upload không còn hợp lệ hoặc dữ liệu gửi không phù hợp | Khởi tạo phiên mới, kiểm tra URL **Location** và offset |
| **MANIFEST_INVALID** hoặc **MANIFEST_BLOB_UNKNOWN** | Manifest sai định dạng hoặc tham chiếu blob chưa có | Kiểm tra JSON, media type và các blob đã push |
| **429 Too Many Requests** | Bị giới hạn tốc độ hoặc quota | Tuân theo **Retry-After**, giảm tần suất và dùng backoff |
| **5xx** | Registry, proxy hoặc dịch vụ lưu trữ gặp lỗi phía máy chủ | Thử lại có giới hạn, kiểm tra trạng thái dịch vụ và log |

Khi gặp lỗi, nên kiểm tra theo thứ tự: hostname và TLS; endpoint **/v2/**; xác thực và scope; tên repository/reference; media type; trạng thái upload; cuối cùng là digest và kích thước. Với lỗi tạm thời như **429** hoặc **5xx**, client nên retry có giới hạn với exponential backoff và jitter, đồng thời tôn trọng **Retry-After** nếu có. Không retry vô hạn với lỗi quyền hoặc dữ liệu không hợp lệ vì thao tác đó không tự sửa được nguyên nhân.

Registry có thể trả header **Location** chuyển hướng blob sang hệ thống lưu trữ khác. Client phải theo redirect theo đúng quy tắc HTTP và xử lý thông tin xác thực cẩn thận. Không tự động gửi credential của registry đến một host khác nếu không có bảo đảm về phạm vi tin cậy. Proxy hoặc firewall cũng có thể làm hỏng upload lớn nếu giới hạn body, timeout hoặc header không phù hợp.

## 10. Liệt kê, xóa và các khác biệt giữa registry

Một số registry cung cấp endpoint liệt kê tag cho repository. API này hữu ích để khám phá các phiên bản đang có, nhưng không nên dùng tag list làm nguồn duy nhất để quyết định image nào đang chạy. Tag có thể thay đổi giữa lúc liệt kê và lúc pull; digest vẫn là định danh ổn định hơn.

Khả năng liệt kê toàn bộ repository, xóa manifest hoặc xóa blob thường phụ thuộc sản phẩm và cấu hình. Nếu registry cho phép xóa manifest, request thường định danh manifest bằng digest. Xóa một tag và xóa nội dung theo digest là hai thao tác khác nhau; xóa manifest có thể chưa giải phóng dung lượng ngay vì blob có thể còn được manifest khác tham chiếu hoặc được giữ bởi chính sách retention. Việc thu hồi dữ liệu vật lý thường do garbage collection và chính sách vận hành của registry xử lý.

Vì vậy, công cụ tự động cần kiểm tra khả năng hỗ trợ thay vì giả định mọi registry có cùng tập tính năng. Khi di chuyển giữa các nhà cung cấp, hãy xác minh endpoint tùy chọn, chính sách tag bất biến, retention, quota, giới hạn kích thước, cơ chế xác thực và hỗ trợ OCI artifact.

## 11. Ví dụ quy trình build, push và triển khai

Giả sử nhóm phát triển build image cho dịch vụ **orders-api**. Quy trình cơ bản có thể thực hiện bằng CLI:

~~~bash
# Đăng nhập vào registry bằng credential đã được cấp
docker login registry.example.com

# Build image cục bộ
docker build -t orders-api:1.4.2 .

# Gắn tên repository trên registry
docker tag orders-api:1.4.2 registry.example.com/team/orders-api:1.4.2

# Đẩy image lên registry
docker push registry.example.com/team/orders-api:1.4.2

# Tải image trên máy triển khai
docker pull registry.example.com/team/orders-api:1.4.2
~~~

Trong pipeline production, nên bổ sung các bước kiểm thử, quét image, tạo SBOM hoặc provenance theo chính sách nhóm, và ghi nhận digest của manifest sau khi push. Bước triển khai sử dụng digest đã được kiểm tra để bảo đảm staging và production nhận cùng một nội dung. Secret dùng để push cần được cấp riêng cho pipeline và chỉ có quyền cần thiết trên repository đích.

Một quy trình vận hành tốt cũng theo dõi dung lượng registry, quota, tỷ lệ pull lỗi, thời gian tải layer, trạng thái xác thực và các lần retry. Với hệ thống có nhiều node, cache hoặc mirror registry có thể giảm tải cho registry trung tâm và rút ngắn thời gian khởi chạy workload, nhưng cần bảo đảm chính sách xác minh digest vẫn được thực hiện.

## 12. Checklist khi tích hợp client với registry

Trước khi đưa quy trình pull/push vào CI/CD hoặc nền tảng chạy container, hãy kiểm tra:

- Client sử dụng endpoint HTTPS đúng và kiểm tra được **/v2/**.
- Tên registry, repository, tag và digest được tạo đúng quy tắc.
- Client gửi **Accept** và **Content-Type** tương thích với manifest cần trao đổi.
- Luồng Bearer challenge được xử lý; token có scope tối thiểu cần thiết.
- Client theo đúng URL **Location**, trạng thái upload và redirect của registry.
- Upload được hoàn tất với digest chính xác; manifest chỉ được push sau khi blob cần thiết đã có.
- Client kiểm tra digest và kích thước của nội dung nhận về.
- Pipeline ghi nhận digest để triển khai nhất quán giữa các môi trường.
- Lỗi **401**, **403**, **404**, **429** và **5xx** được xử lý theo nguyên nhân và chính sách retry phù hợp.
- Quyền xóa, retention, quota và hỗ trợ artifact được xác minh theo registry thực tế.

## Kết luận

OCI Distribution Specification chuẩn hóa cách client trao đổi manifest và blob với registry qua HTTP. Pull lấy manifest rồi tải các blob được tham chiếu; push tải blob trước và gửi manifest sau. Tag giúp tìm phiên bản thuận tiện, trong khi digest xác định chính xác nội dung. Để giao tiếp tin cậy, client cần hiểu endpoint, media type, Bearer token, upload nhiều phần, redirect, kiểm tra tính toàn vẹn và phản hồi lỗi. Khi tích hợp đúng các cơ chế này vào pipeline, nhóm phát triển có thể phân phối image và artifact nhất quán từ lúc build đến môi trường triển khai.
