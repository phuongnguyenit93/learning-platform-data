# Phân biệt HTTP 401, 403, 404, lỗi chính sách và lỗi máy chủ

Khi một lệnh tải hoặc đẩy artifact lên Sonatype Nexus Repository thất bại, mã HTTP là manh mối đầu tiên để khoanh vùng nguyên nhân. Tuy nhiên, chỉ nhìn vào mã trạng thái thường chưa đủ: cùng một mã có thể được tạo bởi Nexus, reverse proxy hoặc dịch vụ phía sau; một số chính sách cũng có thể làm lệnh build thất bại mà không biểu hiện thành một mã HTTP cố định.

Bài này hướng dẫn phân biệt năm nhóm lỗi thường gặp trong quá trình sử dụng hosted, proxy và group repository; kiểm tra quyền truy cập cho Maven, npm và Docker; rồi lần theo log để xác định lớp đang từ chối yêu cầu.

## 1. Xác định yêu cầu đang thất bại

Trước khi sửa cấu hình, hãy ghi lại các thông tin sau:

- Thao tác: tải artifact, xem metadata, publish/deploy, push image hay xóa tài nguyên.
- URL đầy đủ đã bỏ thông tin bí mật, HTTP method và tên repository.
- Định dạng artifact: Maven, npm, Docker hoặc định dạng khác.
- Danh tính client đang dùng: tài khoản người dùng, service account, token hay anonymous.
- Mã HTTP, response body, thời điểm xảy ra và tên job/build tạo ra yêu cầu.
- Yêu cầu đi thẳng đến Nexus hay đi qua ingress, load balancer hoặc reverse proxy.

Phân biệt đúng thao tác rất quan trọng. Một tài khoản có thể được phép tải artifact từ group repository nhưng không được phép deploy vào hosted repository. Tương tự, quyền push Docker image không tự động có nghĩa là tài khoản có quyền xóa image hoặc thay thế tag đã tồn tại.

## 2. Nhận biết ý nghĩa của từng nhóm lỗi

| Kết quả | Lớp cần kiểm tra đầu tiên | Nguyên nhân thường gặp |
|---|---|---|
| `401 Unauthorized` | Xác thực danh tính | Thiếu thông tin đăng nhập, sai mật khẩu/token, token hết hạn hoặc client gửi thông tin xác thực sai endpoint. |
| `403 Forbidden` | Phân quyền | Đã xác thực nhưng thiếu privilege cho repository hoặc thao tác; content selector hay quy tắc truy cập chặn tài nguyên. |
| `404 Not Found` | Địa chỉ và sự tồn tại của tài nguyên | Sai URL/repository/path, artifact chưa được publish, repository không chứa artifact hoặc proxy không tìm thấy tài nguyên ở upstream. |
| Lỗi chính sách | Cấu hình và quy tắc repository/bảo mật | Repository ở chế độ read-only, không cho redeploy, sai release/snapshot policy, quy tắc định tuyến hoặc chính sách bảo mật từ chối artifact. |
| `5xx` | Nexus, proxy hoặc dịch vụ phụ thuộc | Ngoại lệ phía máy chủ, dịch vụ không sẵn sàng, timeout, lỗi blob store, cơ sở dữ liệu, tài nguyên hệ thống hoặc upstream. |

Đây là hướng khoanh vùng, không phải ánh xạ tuyệt đối giữa nguyên nhân và mã HTTP. Hãy đọc cả response body và đối chiếu log tại cùng thời điểm. Reverse proxy có thể tự trả lỗi trước khi request đến Nexus; một số chính sách có thể trả `4xx` hoặc làm pipeline bị fail tùy tính năng và cấu hình.

## 3. Lỗi 401: Nexus chưa xác thực được client

`401 Unauthorized` thường có nghĩa là request chưa cung cấp thông tin xác thực hợp lệ cho endpoint đang gọi. Kiểm tra lần lượt:

1. Client có gửi username/password hoặc token không? Kiểm tra cấu hình hiệu lực của job CI, không chỉ file cấu hình trên máy cá nhân.
2. Secret có bị rỗng, sai tên biến môi trường, xuống dòng thừa hoặc bị thay bằng giá trị cũ không? Xác minh thời hạn và trạng thái của token.
3. Client có gửi thông tin xác thực đến đúng hostname, port và repository path không? Token gắn với một registry hoặc host khác sẽ không có tác dụng ở endpoint hiện tại.
4. Cấu hình realm và phương thức xác thực của Nexus có phù hợp với client không? Nếu vừa thay đổi realm, SSO hoặc cơ chế token, hãy kiểm tra lại luồng đăng nhập.
5. Nếu anonymous access được bật, so sánh có kiểm soát một request không xác thực với request đã xác thực để xác định client có đang gửi credential hay không. Không dùng phép thử này để truy cập dữ liệu ngoài phạm vi được phép.

Các lỗi cấu hình client thường gặp:

- **Maven:** phần tử `id` trong `settings.xml` phải khớp với `id` của repository đích trong cấu hình deploy. Nếu hai giá trị không khớp, Maven có thể không chọn đúng credential.
- **npm:** registry URL và đường dẫn scope trong `.npmrc` phải trỏ đến đúng Nexus endpoint; token phải được gắn với đúng host/path theo cấu hình registry.
- **Docker:** lệnh `docker login` phải đăng nhập vào đúng hostname và port của Docker connector. Đăng nhập vào địa chỉ giao diện web của Nexus không nhất thiết tương đương đăng nhập vào registry endpoint.

Ví dụ cấu hình Maven tối giản (giá trị bí mật nên được cấp từ secret store của CI):

```xml
<servers>
  <server>
    <id>nexus-releases</id>
    <username>${env.NEXUS_USER}</username>
    <password>${env.NEXUS_PASSWORD}</password>
  </server>
</servers>
```

Nếu `distributionManagement` dùng `id` khác `nexus-releases`, Maven sẽ không ghép phần tử `<server>` này với repository deploy. Không đưa mật khẩu hoặc token thật vào source control, log build hay nội dung ticket.

## 4. Lỗi 403: đã xác thực nhưng không đủ quyền

`403 Forbidden` thường chỉ ra rằng Nexus đã nhận diện được client nhưng không cho phép thao tác. Trước tiên, xác định chính xác tài khoản hoặc principal mà request đang sử dụng. Một job CI có thể chạy dưới service account khác với tài khoản dùng để kiểm tra thủ công.

Trong Nexus Repository, quyền thường được cấp qua role và privilege. Hãy kiểm tra:

- Role được gán trực tiếp hoặc gián tiếp cho user/service account.
- Privilege có bao phủ đúng repository, format và thao tác hay không.
- Client đang gọi hosted, proxy hay group repository. Quyền đọc từ group không đồng nghĩa có quyền deploy vào một hosted member.
- Thao tác là browse/read, add/edit, delete hay quản trị. Chỉ cấp quyền cần thiết cho nhiệm vụ của service account.
- Content selector có giới hạn đường dẫn artifact hay không. User có thể đọc một phần repository nhưng bị từ chối với một groupId, package scope hoặc đường dẫn khác.
- Anonymous user có đang được áp dụng cho request vì client không gửi credential hợp lệ hay không.

Ví dụ, pipeline tải dependency từ `maven-public` nhưng deploy release vào `maven-releases`. Cần quyền đọc phù hợp trên endpoint tải và quyền deploy phù hợp trên hosted repository đích. Cấp quyền đọc rộng trên toàn Nexus không giải quyết được việc thiếu quyền deploy.

Nếu giao diện quản trị cho thấy user có role nhưng request vẫn nhận `403`, hãy xác minh tên repository và đường dẫn trong privilege, content selector, danh tính thực tế của request, cùng thời điểm thay đổi role. Đăng xuất/đăng nhập lại hoặc làm mới token khi cơ chế xác thực có cache thông tin phiên.

## 5. Lỗi 404: endpoint hoặc artifact không được tìm thấy

`404 Not Found` thường xuất hiện khi đường dẫn không trỏ đến tài nguyên tồn tại. Hãy kiểm tra từ ngoài vào trong:

1. **Base URL và context path:** hostname, port, HTTPS, context path và đường dẫn `/repository/<repository-name>/` có chính xác không? Nếu Nexus được đặt sau reverse proxy với context path riêng, URL của client phải khớp cấu hình proxy.
2. **Tên repository:** tên trong URL có đúng từng ký tự không? Phân biệt repository name với display name trong giao diện.
3. **Repository group:** nếu tải qua group, repository cần tìm có phải là member của group không? Kiểm tra thứ tự và trạng thái các member theo cấu hình hiện tại.
4. **Đường dẫn artifact:** kiểm tra groupId/artifactId/version/classifier/extension đối với Maven; package name và scope đối với npm; tên image và tag đối với Docker. Chú ý chữ hoa/chữ thường và dấu phân cách.
5. **Trạng thái lưu trữ:** artifact đã được publish thành công chưa, có bị xóa bởi cleanup task hay chưa, và có nằm trong đúng hosted repository không?
6. **Proxy repository:** xác minh upstream có thực sự chứa artifact và Nexus có kết nối được đến upstream không. Nếu upstream vừa có artifact sau một lần request trả về không tìm thấy, kiểm tra negative cache của proxy; chỉ xóa hoặc làm mới cache có mục tiêu sau khi đã xác nhận nguyên nhân.

Không nên kết luận rằng artifact bị xóa chỉ từ một response `404`. Có thể client đang hỏi nhầm repository, group chưa bao gồm repository cần thiết, hoặc proxy chưa lấy được artifact từ upstream. Nếu cùng một URL cho kết quả khác nhau khi gọi qua proxy và gọi trực tiếp Nexus, hãy kiểm tra reverse proxy, rewrite rule và context path.

## 6. Lỗi chính sách: repository hoặc quy tắc bảo mật từ chối yêu cầu

Lỗi chính sách cần được phân biệt với lỗi đăng nhập và lỗi quyền cơ bản. Client có thể đã xác thực thành công và có quyền truy cập repository, nhưng thao tác vẫn vi phạm cấu hình hoặc chính sách áp dụng cho artifact.

### Chính sách deploy của hosted repository

Với hosted repository, kiểm tra các thuộc tính:

- **Deployment policy:** `Allow redeploy`, `Disable redeploy` hoặc `Read-only`. Nếu repository không cho phép ghi hoặc thay thế asset, lệnh deploy/push có thể bị từ chối dù credential đúng.
- **Version policy:** repository có thể được cấu hình cho `Release`, `Snapshot` hoặc `Mixed`. Publish một phiên bản snapshot vào repository chỉ nhận release, hoặc ngược lại, sẽ không phù hợp với cấu hình.
- **Repository format:** client phải deploy đúng định dạng và endpoint. Ví dụ, không dùng URL Maven để push Docker image.
- **Tính bất biến của phiên bản/tag:** nếu repository cấm redeploy, pipeline phải tạo phiên bản mới hoặc dùng quy trình phát hành phù hợp thay vì ghi đè artifact đã có.

Các từ chối này có thể được biểu diễn bằng response `4xx` và thông báo cụ thể của Nexus hoặc plugin client; không có một mã HTTP duy nhất đại diện cho mọi deployment policy. Đọc response body để tìm thông tin như repository read-only, redeploy bị cấm, version policy không phù hợp hoặc định dạng không hợp lệ.

### Quy tắc định tuyến và chính sách bảo mật

Nếu môi trường dùng repository routing rule, content selector hoặc tính năng Repository Firewall, kiểm tra quy tắc nào đang áp dụng cho request và artifact. Content selector thường liên quan đến phạm vi tài nguyên mà user được phép truy cập; routing rule có thể chặn đường đi đến repository; tính năng bảo mật có thể đánh giá component theo policy và cấu hình hành động tương ứng.

Nếu pipeline bị chặn bởi chính sách bảo mật, lưu lại tọa độ component (format, namespace/group, name, version), thông tin policy/violation và quyết định của hệ thống. Phân biệt kết quả policy từ Nexus Repository Firewall hoặc công cụ Sonatype Lifecycle/IQ với response của endpoint repository: một bước kiểm tra trong CI có thể làm build thất bại ngay cả khi thao tác tải artifact trước đó trả về thành công.

Không tắt policy hoặc đổi repository sang chế độ cho phép ghi chỉ để làm pipeline xanh trở lại. Xác định policy đang bảo vệ điều gì, xác minh kết quả đánh giá và thực hiện quy trình ngoại lệ/phê duyệt của tổ chức nếu có căn cứ.

## 7. Lỗi máy chủ 5xx: kiểm tra Nexus và các dịch vụ phía trước/sau

Nhóm `5xx` cho biết một thành phần phía máy chủ không hoàn tất request. Mã cụ thể giúp xác định điểm bắt đầu:

| Mã | Cách hiểu thường gặp | Hướng kiểm tra |
|---|---|---|
| `500 Internal Server Error` | Nexus hoặc ứng dụng trung gian gặp lỗi khi xử lý request. | Tìm exception/stack trace trong log ứng dụng tại đúng thời điểm và endpoint. |
| `502 Bad Gateway` | Gateway/reverse proxy không nhận được response hợp lệ từ upstream. | Kiểm tra upstream address, kết nối, TLS, health check và log của proxy. |
| `503 Service Unavailable` | Dịch vụ tạm thời không sẵn sàng hoặc đang bị giới hạn. | Kiểm tra trạng thái Nexus, bảo trì/restart, tải hệ thống, tài nguyên và dịch vụ phụ thuộc. |
| `504 Gateway Timeout` | Gateway không nhận được response từ upstream trong thời gian cho phép. | So sánh timeout của proxy với thời gian xử lý Nexus/upstream; kiểm tra truy vấn chậm và kết nối mạng. |

Các nguyên nhân có thể gồm:

- Nexus đang khởi động lại, chưa sẵn sàng nhận request hoặc bị quá tải.
- JVM thiếu heap, garbage collection kéo dài, CPU hoặc thread pool bị bão hòa.
- Dung lượng đĩa hoặc inode gần hết; blob store không truy cập được hoặc backend lưu trữ gặp lỗi.
- Cơ sở dữ liệu nội bộ hoặc dịch vụ phụ thuộc không sẵn sàng.
- Nexus proxy không kết nối được upstream do DNS, TLS, firewall, proxy outbound hoặc upstream đang lỗi.
- Reverse proxy đóng kết nối, giới hạn kích thước request hoặc timeout trước khi Nexus hoàn tất upload/download.

Khi upload artifact lớn, kiểm tra giới hạn body size và timeout ở tất cả lớp trung gian. Tăng timeout tùy tiện có thể che giấu request bị treo; trước tiên cần xác định thời gian xử lý thực tế và thành phần đang chậm.

## 8. Quy trình kiểm tra thực tế

Thực hiện theo thứ tự dưới đây để tránh thay đổi nhiều cấu hình cùng lúc:

1. **Tái hiện một request cụ thể.** Dùng đúng URL, method, repository và loại artifact mà job gặp lỗi. Ghi lại thời điểm và mã phản hồi.
2. **Tách lỗi client khỏi lỗi server.** Nếu được phép, chạy lại cùng request từ một máy có kết nối đến Nexus bằng cùng danh tính service account. Không chia sẻ credential trong lệnh hoặc log.
3. **Kiểm tra danh tính.** Xác nhận client đang dùng đúng user/token, secret còn hiệu lực và credential được gửi đến đúng endpoint.
4. **Kiểm tra quyền.** Đối chiếu role/privilege với repository và thao tác cụ thể; xem content selector nếu chỉ một số đường dẫn bị từ chối.
5. **Kiểm tra cấu hình repository.** Xác nhận loại hosted/proxy/group, format, member, version policy, deployment policy và trạng thái read-only.
6. **Kiểm tra upstream và cache.** Với proxy repository, xác minh artifact ở upstream, kết nối TLS/DNS và negative cache nếu lỗi chỉ xảy ra với một tọa độ.
7. **Đối chiếu log theo timestamp.** Kiểm tra request log, application log và audit log nếu môi trường có bật các log này. So sánh log của reverse proxy/load balancer để xác định request đã đến Nexus hay chưa.
8. **Thay đổi một nguyên nhân đã xác định rồi thử lại.** Ghi lại cấu hình trước/sau, kết quả mới và phạm vi ảnh hưởng.

Có thể dùng `curl` để lấy status, response header và response body mà không bật chế độ verbose. Để tránh đưa mật khẩu trực tiếp vào tham số dòng lệnh, cấp thông tin xác thực qua một file `.netrc` tạm thời do secret store của CI tạo và giới hạn quyền đọc:

```bash
curl --silent --show-error \
  --output response-body.txt \
  --dump-header response-headers.txt \
  --write-out 'HTTP %{http_code}\n' \
  --netrc-file "$NEXUS_NETRC" \
  'https://nexus.example.com/repository/maven-public/org/example/app/1.2.3/app-1.2.3.pom'
```

File `.netrc` được tham chiếu bởi `NEXUS_NETRC` có dạng `machine nexus.example.com login ci-reader password <token>`. Hãy tạo file từ secret, giới hạn quyền truy cập và xóa sau khi kiểm tra; không commit file này vào repository. Ví dụ minh họa request tải Maven artifact; thay URL bằng endpoint thực tế và dùng đúng method cho thao tác cần chẩn đoán. Không đính kèm file header/body chưa rà soát vào ticket công khai vì response có thể chứa thông tin nội bộ.

### Đọc log của Nexus

Vị trí log phụ thuộc cách cài đặt và cấu hình data directory. Trong các bản triển khai Nexus Repository 3, thường cần xem:

- `request.log`: dấu vết request, đường dẫn, thời gian và status để ghép với lần tái hiện.
- `nexus.log`: thông tin xử lý ứng dụng, cảnh báo, lỗi và stack trace.
- `audit.log`: hoạt động quản trị/bảo mật nếu audit logging được bật và phiên bản/cấu hình có cung cấp.

Với triển khai container, kiểm tra log của container và volume chứa Nexus data. Nếu response được tạo bởi ingress hoặc reverse proxy, đối chiếu access/error log của lớp đó. Dùng timestamp, request path và correlation/request ID (nếu có) để ghép các bản ghi; không chỉ tìm theo tên artifact vì nhiều job có thể tải cùng một tọa độ.

## 9. Ví dụ phân tích theo tình huống

| Tình huống | Dấu hiệu | Cách xử lý phù hợp |
|---|---|---|
| Maven deploy trả `401` | Tải dependency thành công nhưng deploy release thất bại khi chạy CI. | Kiểm tra `<server><id>` trong `settings.xml` có khớp repository ID trong `distributionManagement` không; xác minh secret của job. |
| npm install trả `403` với một scope | Package public tải được nhưng package thuộc scope nội bộ bị từ chối. | Kiểm tra token được gắn đúng registry path, quyền đọc và content selector cho namespace đó. |
| Docker push không ghi đè được tag | `docker login` thành công nhưng push tag đã tồn tại bị từ chối. | Kiểm tra deployment policy của Docker hosted repository và quy tắc phát hành tag; tạo tag/version mới theo quy trình. |
| Maven download trả `404` qua group | Artifact có trên một repository nhưng không tìm thấy qua group URL. | Kiểm tra member của group, URL, đường dẫn artifact và negative cache của proxy nếu có. |
| Upload trả `502` hoặc `504` | Upload lớn thất bại sau một khoảng thời gian, trong khi request nhỏ thành công. | Đối chiếu proxy timeout/body-size limit, log Nexus, dung lượng blob store và thời gian xử lý upload. |

## 10. Nguyên tắc khắc phục và ghi nhận sự cố

Khi đã xác định nguyên nhân, sửa đúng lớp gây lỗi và xác minh lại bằng cùng request. Với lỗi xác thực, cập nhật secret hoặc cơ chế đăng nhập; với lỗi phân quyền, bổ sung privilege tối thiểu; với lỗi `404`, sửa URL/member/path hoặc xử lý cache có mục tiêu; với lỗi chính sách, điều chỉnh quy trình phát hành hoặc xin ngoại lệ theo quy trình; với lỗi `5xx`, khôi phục thành phần bị lỗi và xử lý nguyên nhân về tài nguyên, lưu trữ, mạng hoặc dịch vụ phụ thuộc.

Một bản ghi sự cố hữu ích nên có: thời điểm, môi trường, repository, format, thao tác, client/version, mã HTTP, response message đã loại bỏ dữ liệu nhạy cảm, request/correlation ID, log liên quan, nguyên nhân gốc, thay đổi đã thực hiện và kết quả xác minh. Không ghi mật khẩu, token, header `Authorization`, URL có thông tin xác thực hoặc nội dung artifact nhạy cảm vào báo cáo.

Khi nhiều client cùng gặp lỗi trên một repository, ưu tiên kiểm tra Nexus, reverse proxy và dịch vụ phụ thuộc. Nếu chỉ một client hoặc một pipeline gặp lỗi, bắt đầu từ credential, URL và cấu hình client của pipeline đó. Cách so sánh phạm vi ảnh hưởng này giúp rút ngắn thời gian xác định thành phần chịu trách nhiệm và giảm các thay đổi cấu hình không cần thiết.
