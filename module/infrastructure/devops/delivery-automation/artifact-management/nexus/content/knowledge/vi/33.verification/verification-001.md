# Thiết kế bộ kiểm tra tải lên và tải xuống cho từng định dạng sử dụng

Một repository trong Sonatype Nexus Repository chỉ được xem là sẵn sàng khi client có thể thực hiện đúng các thao tác mà quy trình build và phát hành cần: tải artifact, publish phiên bản mới, đọc lại nội dung, xác minh tính toàn vẹn và nhận được phản hồi phù hợp khi thiếu quyền hoặc vi phạm chính sách. Một lần đăng nhập thành công vào giao diện Nexus chưa chứng minh được các luồng Maven, npm hay Docker hoạt động.

Bộ kiểm tra cần bao phủ đúng định dạng đang sử dụng, đúng loại repository và đúng danh tính của từng pipeline. Bài này hướng dẫn thiết kế kiểm tra có thể chạy lặp lại trong CI, dùng artifact thử nghiệm riêng, xác nhận kết quả upload/download và kiểm tra các trường hợp bị từ chối mà không làm thay đổi artifact phát hành thật.

## 1. Xác định phạm vi kiểm tra

Trước khi viết test, lập danh sách định dạng và endpoint đang được sử dụng trong môi trường:

| Định dạng | Nơi publish thường dùng | Nơi tải thường dùng | Thành phần cần kiểm tra |
|---|---|---|---|
| Maven | Hosted repository dành cho release hoặc snapshot | Group repository chứa hosted và proxy Maven cần thiết | POM, JAR, metadata, dependency và quyền deploy/read |
| npm | Hosted npm repository | Group hoặc proxy npm theo cấu hình tổ chức | Package metadata, tarball, scope, token và integrity |
| Docker | Docker hosted repository/registry connector | Docker group hoặc proxy endpoint được cấu hình | Login, manifest, tag/digest, layer blob và quyền push/pull |

Không phải mọi cài đặt đều bật cả ba định dạng. Chỉ tạo test cho format mà module và môi trường thực tế sử dụng. Với mỗi format, ghi rõ:

- Tên và URL repository hosted dùng để upload.
- URL group hoặc proxy dùng để download.
- URL/port của Docker connector nếu có; Docker registry endpoint có thể khác port giao diện web Nexus.
- Danh tính CI được dùng, quyền cần có và secret được cấp từ đâu.
- Quy tắc version, redeploy, retention/cleanup và cách đặt tên artifact thử nghiệm.
- Cách xác định checksum, digest hoặc integrity mong đợi.

Phân biệt rõ luồng publish với luồng download. Hosted repository thường nhận upload; group repository thường cung cấp một URL đọc tổng hợp từ các thành viên. Không dùng quyền deploy lên group làm cách sửa lỗi upload. Repository proxy lấy nội dung từ upstream và không phải đích publish thông thường của pipeline.

## 2. Ma trận kiểm thử dùng chung

Mỗi định dạng nên có các trường hợp kiểm tra sau. Có thể triển khai thành một pipeline chung với các bước riêng cho từng client.

| Mã | Kiểm tra | Kết quả mong đợi | Bằng chứng cần lưu |
|---|---|---|---|
| T01 | Kết nối và xác thực bằng service account hợp lệ | Client truy cập đúng endpoint bằng TLS và credential được cấp | URL đã loại secret, danh tính, thời điểm, status |
| T02 | Upload artifact thử nghiệm vào hosted repository | Upload thành công và server trả phản hồi thành công phù hợp với client | Tọa độ/tên artifact, response, request ID |
| T03 | Download artifact vừa upload qua URL group được dùng trong build | Client lấy được đúng nội dung qua luồng phân phối dự kiến | URL tải, kích thước, checksum/digest |
| T04 | Download một artifact từ proxy repository | Nexus phục vụ artifact đã biết hoặc lấy được từ upstream được phép | Repository, tọa độ, log request và kết quả client |
| T05 | Đọc artifact bằng tài khoản chỉ có quyền read | Download thành công; không cần cấp quyền upload cho consumer | Danh tính và kết quả read |
| T06 | Upload bằng tài khoản chỉ có quyền read | Bị từ chối theo chính sách phân quyền | Status/response và log xác định principal |
| T07 | Truy cập đường dẫn hoặc artifact không tồn tại | Client nhận kết quả không tìm thấy phù hợp, thường là 404 | URL/path thử nghiệm và response |
| T08 | Upload lại cùng phiên bản khi redeploy bị cấm | Server từ chối theo deployment policy | Tọa độ, policy cấu hình và thông báo trả về |
| T09 | Kiểm tra dữ liệu sau khi download | Hash/digest hoặc integrity trùng với giá trị tạo trước upload | Thuật toán, giá trị hash, file kiểm tra |
| T10 | Kiểm tra quyền giữa hosted, proxy và group | Mỗi thao tác chỉ thành công trên repository và phạm vi đã cấp | Ma trận quyền và log truy cập |

Không buộc mọi lỗi chính sách phải trả về cùng một mã HTTP. Hãy xác định hành vi kỳ vọng dựa trên cấu hình Nexus, phiên bản, realm và client; lưu cả response body đã loại bỏ thông tin nhạy cảm. Một số hệ thống có thể che giấu sự tồn tại của tài nguyên hoặc trả mã khác để tránh tiết lộ thông tin.

## 3. Chuẩn bị dữ liệu và môi trường test

### Dùng repository và namespace thử nghiệm riêng

Tạo hoặc chọn hosted repository chuyên dùng cho kiểm chứng, ví dụ `maven-verification`, `npm-verification` và `docker-verification`. Repository tải nên là group riêng, ví dụ `maven-verification-group`, có chứa hosted test và proxy cần thiết. Cấu hình repository test gần với production về format, quyền và deployment policy để kết quả có ý nghĩa.

Không upload test artifact vào namespace phát hành thật. Dùng groupId/package scope/image name dành riêng cho test và version duy nhất theo mỗi lần chạy, chẳng hạn thêm build number hoặc commit ID. Việc này tránh xung đột giữa các job chạy đồng thời và không phụ thuộc vào redeploy.

Chuẩn bị hai danh tính:

- **Publisher:** có quyền upload vào hosted test repository và quyền đọc cần thiết để kiểm chứng.
- **Consumer:** chỉ có quyền đọc từ group/proxy; không có quyền upload hoặc delete.

Nếu cần test từ chối, dùng một danh tính thứ ba không có quyền publish hoặc một token test được cấu hình rõ. Không cố tình dùng tài khoản quản trị để chạy toàn bộ test vì sẽ che giấu lỗi thiếu privilege của service account thực tế.

### Quản lý secret và dữ liệu thử nghiệm

Credential phải lấy từ secret store của CI. Không đặt token, mật khẩu hoặc header `Authorization` trực tiếp trong script, log, URL hay tham số được lưu trong artifact pipeline. Hạn chế quyền đọc file cấu hình tạm và xóa file chứa secret sau khi job kết thúc.

Mỗi lần chạy cần ghi nhận:

- Commit/build ID và thời điểm chạy.
- Nexus endpoint, repository name và format.
- Phiên bản Maven/npm/Docker client.
- Danh tính service account, không ghi secret.
- Tọa độ hoặc image tag/digest thử nghiệm.
- Kết quả upload, download, status, checksum và request/correlation ID nếu có.

Đặt TTL hoặc cleanup policy cho dữ liệu test. Cleanup nên nhắm đúng namespace và phiên bản do job tạo, có kiểm tra trước khi xóa. Không dùng thao tác delete trong test cơ bản nếu quyền xóa không thuộc yêu cầu của service account.

## 4. Kiểm tra Maven

### Kiểm tra upload lên hosted repository

Tạo một artifact thử nghiệm nhỏ, có tọa độ duy nhất, ví dụ:

```text
groupId:    com.example.nexuscheck
artifactId: upload-smoke
version:    1.0.0-ci.12345
packaging:  jar
```

Có thể dùng Maven Deploy Plugin để publish một file JAR và POM lên hosted repository:

```bash
mvn deploy:deploy-file -DgroupId=com.example.nexuscheck -DartifactId=upload-smoke -Dversion=1.0.0-ci.12345 -Dpackaging=jar -Dfile=target/upload-smoke.jar -DgeneratePom=true -DrepositoryId=nexus-verification -Durl=https://nexus.example.com/repository/maven-verification/
```

Trong `settings.xml`, khai báo `<server><id>nexus-verification</id></server>` cùng credential lấy từ secret CI. Đảm bảo phiên bản Maven Deploy Plugin được quản lý và có thể tải qua repository plugin đã cấu hình. Thay tọa độ, file và URL ví dụ bằng giá trị test của môi trường.

Kết quả upload phải bao gồm phản hồi thành công từ client và artifact xuất hiện tại hosted repository. Kiểm tra cả POM và JAR, không chỉ kiểm tra file chính. Nếu publish release, dùng version mới cho mỗi lần chạy; nếu kiểm tra snapshot, kiểm tra thêm metadata snapshot và hành vi cập nhật đúng với snapshot policy.

### Kiểm tra download qua group repository

Thực hiện download bằng một local repository Maven mới để tránh artifact cũ trong `~/.m2` làm test thành công giả:

```bash
mvn -Dmaven.repo.local=/tmp/m2-nexus-verification org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get -Dartifact=com.example.nexuscheck:upload-smoke:1.0.0-ci.12345 -Dtransitive=false
```

Đảm bảo Maven settings đang mirror repository tải về endpoint group thử nghiệm. Kiểm tra request log của Nexus để xác nhận artifact được phục vụ qua group, và kiểm tra file JAR/POM trong local repository tạm. Nếu test chỉ tải trực tiếp từ hosted URL, nó chưa xác minh được đường đi mà consumer thực tế sử dụng.

Để kiểm tra nội dung, tính SHA-256 của file gốc trước upload và file tải về sau đó:

```bash
sha256sum target/upload-smoke.jar
sha256sum /tmp/m2-nexus-verification/com/example/nexuscheck/upload-smoke/1.0.0-ci.12345/upload-smoke-1.0.0-ci.12345.jar
```

Hai giá trị phải giống nhau. Trên Windows có thể dùng `Get-FileHash -Algorithm SHA256`. Lưu ý file cần so sánh là đúng artifact được upload, không phải file được build lại lần nữa.

### Kiểm tra proxy và quyền

Chọn một dependency Maven đã được phép tải từ upstream, nhưng không dùng dependency không ổn định hoặc bị thay đổi thường xuyên làm fixture. Tải nó qua group và xác nhận log proxy cho thấy Nexus truy cập upstream khi cần. Sau đó thử với consumer chỉ có quyền read. Dùng publisher để xác nhận upload vào hosted test hoạt động; dùng consumer để xác nhận upload bị từ chối.

## 5. Kiểm tra npm

### Cấu hình registry và scope

Xác định endpoint npm hosted để publish và endpoint group/proxy để cài package. Với package scoped, kiểm tra cấu hình scope trỏ đúng URL Nexus. File `.npmrc` có thể chứa token, vì vậy tạo nó trong workspace tạm và lấy token từ secret store.

Ví dụ cấu hình publish cho job:

```ini
registry=https://nexus.example.com/repository/npm-verification/
//nexus.example.com/repository/npm-verification/:_authToken=${NEXUS_NPM_TOKEN}
always-auth=true
```

Đường dẫn xác thực trong `.npmrc` phải khớp host và path của registry endpoint. Với download qua group, dùng URL group làm `registry` cho consumer và cấu hình token đọc tương ứng nếu repository yêu cầu xác thực. Không dùng token publish trong pipeline chỉ cài dependency.

### Kiểm tra upload package

Chuẩn bị package thử nghiệm với tên và version duy nhất, ví dụ `@nexus-check/smoke-12345@1.0.0`. Kiểm tra `name`, `version` và nội dung trong `package.json`, sau đó publish vào hosted npm repository:

```bash
npm publish --registry=https://nexus.example.com/repository/npm-verification/
```

Client phải báo publish thành công. Xác nhận metadata của package xuất hiện trong hosted repository bằng giao diện hoặc lệnh đọc metadata phù hợp. Không tái sử dụng version cũ nếu deployment policy không cho phép thay thế.

### Kiểm tra download và integrity

Tạo thư mục test mới, không có `node_modules` và dùng cache npm tạm:

```bash
npm view @nexus-check/smoke-12345@1.0.0 --registry=https://nexus.example.com/repository/npm-verification-group/

npm pack @nexus-check/smoke-12345@1.0.0 --registry=https://nexus.example.com/repository/npm-verification-group/ --cache=/tmp/npm-nexus-verification-cache
```

Kiểm tra tarball được tạo và log Nexus ghi nhận request tới group repository. `npm pack` giúp kiểm tra lấy tarball cụ thể; để xác minh luồng cài dependency, tạo một project thử nghiệm có dependency này rồi chạy `npm install` hoặc `npm ci` với registry group và cache mới. So sánh `integrity` trong lockfile hoặc metadata với tarball nhận được.

Nếu `npm view` thành công nhưng `npm pack` thất bại, metadata có thể đã có nhưng tarball không tải được hoặc URL tarball trong metadata không phù hợp với endpoint hiện tại. Kiểm tra URL trả về, quyền đọc và log proxy; không kết luận package đã sẵn sàng chỉ từ metadata.

## 6. Kiểm tra Docker registry

Docker sử dụng registry connector có thể chạy trên port riêng. Xác định đúng hostname/port cho Docker client; không mặc định URL giao diện web Nexus là registry endpoint.

### Kiểm tra login và push

Tạo image thử nghiệm nhỏ, dùng tag duy nhất:

```bash
docker build -t nexus.example.com:18443/verification/smoke:ci-12345 .
docker login nexus.example.com:18443
docker push nexus.example.com:18443/verification/smoke:ci-12345
```

Trong CI, truyền password qua stdin hoặc cơ chế credential helper thay vì ghi trực tiếp vào lệnh hay log. Ví dụ:

```bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" | docker login nexus.example.com:18443 --username "$NEXUS_DOCKER_USER" --password-stdin
```

Đảm bảo publisher có quyền push vào Docker hosted repository và repository cho phép tag theo policy. Kiểm tra push thành công qua response client và log của Nexus. Không dùng tag phát hành thật cho smoke test.

### Kiểm tra pull và digest

Sau khi push, kéo image qua Docker group/proxy endpoint mà workload sẽ dùng:

```bash
docker pull nexus.example.com:18444/verification/smoke:ci-12345
docker image inspect nexus.example.com:18444/verification/smoke:ci-12345
```

Đối chiếu digest được registry trả về với digest của image đã push. Có thể dùng `docker buildx imagetools inspect` để xem manifest và digest từ registry nếu client/plugin phù hợp. Với image đa kiến trúc, kiểm tra manifest list và từng platform cần triển khai; việc pull thành công trên một kiến trúc không chứng minh mọi platform đều có layer cần thiết.

Để xác minh nội dung độc lập với tag có thể thay đổi, lưu digest và thực hiện pull bằng digest khi endpoint hỗ trợ. Ghi nhận digest từ kết quả registry/client và đảm bảo các node runtime có thể truy cập cùng endpoint.

## 7. Kiểm tra âm và kiểm soát quyền

Kiểm tra âm xác nhận Nexus từ chối đúng thao tác. Thực hiện trong repository test và dùng account riêng:

| Trường hợp | Cách thử | Kết quả cần xác nhận |
|---|---|---|
| Credential sai hoặc hết hạn | Gọi endpoint bằng token test không hợp lệ | Client không được xác thực; ghi status/challenge và log xác định principal |
| Consumer chỉ có quyền read | Thử upload một artifact mới bằng consumer | Upload bị từ chối, trong khi download hợp lệ vẫn thành công |
| Repository không cho redeploy | Upload lại cùng tọa độ/version đã publish | Nexus từ chối theo deployment policy và artifact gốc vẫn nguyên vẹn |
| Artifact không tồn tại | Download một tọa độ/path ngẫu nhiên trong namespace test | Nhận phản hồi không tìm thấy phù hợp; không nhầm với lỗi xác thực hoặc kết nối |
| Sai repository/format | Dùng endpoint sai có kiểm soát | Request bị từ chối hoặc không tìm thấy; log cho thấy endpoint thực tế |

Không chạy kiểm tra sai credential với tài khoản quản trị đang dùng cho tác vụ khác; không thử redeploy lên artifact phát hành thật; không dùng thao tác xóa để chứng minh quyền nếu không có phê duyệt. Nếu hệ thống dùng reverse proxy hoặc SSO, response có thể được tạo ở lớp trước Nexus. Đối chiếu log để biết thành phần từ chối.

Một kiểm tra quyền tốt cũng xác minh các ranh giới: consumer đọc được group, publisher ghi được hosted, consumer không ghi được hosted, và người dùng không được cấp quyền quản trị không thể thay đổi cấu hình repository. Chỉ kiểm tra thao tác thành công bằng tài khoản admin sẽ không chứng minh mô hình quyền hoạt động đúng.

## 8. Tích hợp bộ kiểm tra vào CI/CD

Tổ chức các bước theo thứ tự để lỗi được phát hiện ở lớp gần nhất:

1. **Preflight:** kiểm tra DNS/TLS tới Nexus, xác nhận endpoint và lấy credential từ secret store.
2. **Upload smoke artifact:** publisher tạo artifact/package/image có tên hoặc version duy nhất và publish vào repository test hosted.
3. **Download qua consumer path:** dùng consumer và endpoint group/proxy giống cấu hình build/runtime.
4. **Integrity:** so sánh SHA-256, npm integrity hoặc Docker digest với giá trị tạo trước khi upload.
5. **Permission checks:** chạy các phép thử âm trong job kiểm chứng quyền riêng; không bắt buộc mọi build ứng dụng đều phải thử sai credential.
6. **Evidence:** lưu status, tọa độ, URL đã loại secret, checksum/digest, request ID và thời gian.
7. **Cleanup:** dọn đúng dữ liệu test theo namespace/version do job tạo và retention đã cấu hình.

Ví dụ điều kiện pass cho một format:

```text
PASS nếu:
  upload_to_hosted == success
  download_from_group == success
  downloaded_integrity == uploaded_integrity
  consumer_upload == denied
  nexus_request_log_contains_expected_requests == true
```

Không đánh dấu pass chỉ vì lệnh upload trả mã 0. Cần hoàn thành download và xác minh nội dung. Với pipeline kiểm tra định kỳ, nên chạy đủ bộ test sau khi nâng cấp Nexus, thay đổi quyền, thay đổi reverse proxy/TLS, sửa repository group hoặc cập nhật client. Các smoke test nhẹ có thể chạy thường xuyên hơn, còn kiểm tra âm và kiểm tra cleanup nên chạy trong lịch riêng để tránh tạo tải hoặc tác động không cần thiết.

## 9. Xử lý lỗi thường gặp trong bộ kiểm tra

| Dấu hiệu | Khả năng nguyên nhân | Cách điều tra |
|---|---|---|
| Upload thất bại nhưng download thành công | Consumer endpoint đang đúng; publisher thiếu quyền hoặc dùng sai hosted URL | Kiểm tra credential, role/privilege, server ID, deployment policy và repository format |
| Upload thành công nhưng download qua group thất bại | Hosted chưa nằm trong group, sai member order/path hoặc consumer thiếu quyền | Kiểm tra group membership, URL client và privilege đọc |
| Metadata npm có nhưng tarball không tải được | Tarball chưa có, URL tarball sai hoặc proxy/upstream lỗi | Kiểm tra metadata dist/tarball, request log và content của hosted/proxy |
| Docker push được nhưng pull từ group thất bại | Group/connector khác endpoint, thiếu quyền pull hoặc manifest/layer chưa sẵn sàng | Kiểm tra connector, repository group, digest và log manifest/blob |
| Hash tải về không khớp | Artifact bị thay đổi, tải nhầm version/path hoặc dữ liệu không toàn vẹn | Dừng phát hành, giữ bằng chứng, kiểm tra tọa độ/digest và log; không tự động chấp nhận file |
| Test pass trên máy developer nhưng fail trên CI | Khác settings, `.npmrc`, Docker credential helper, cache hoặc biến môi trường | So sánh user, cấu hình thực tế, network route và phiên bản client của runner |

Khi checksum hoặc digest không khớp, coi đây là lỗi nghiêm trọng về tính toàn vẹn. Không tiếp tục publish artifact phụ thuộc vào dữ liệu sai; giữ lại hash, request ID và log để điều tra. Nếu nguyên nhân là tải nhầm phiên bản, sửa tọa độ hoặc endpoint rồi chạy lại từ đầu với artifact thử nghiệm mới.

## 10. Tiêu chí hoàn tất và báo cáo

Bộ kiểm tra được xem là có thể vận hành khi mỗi format đang sử dụng có:

- Endpoint upload hosted và endpoint download group/proxy được ghi rõ.
- Publisher và consumer riêng với quyền tối thiểu.
- Test upload, download, integrity và các trường hợp từ chối theo policy.
- Artifact test có định danh duy nhất, retention và cleanup có kiểm soát.
- Log đủ để truy vết request mà không chứa secret.
- Kết quả CI phân biệt rõ lỗi xác thực, phân quyền, repository/path, policy, upstream và lỗi máy chủ.

Báo cáo mỗi lần chạy nên nêu format, repository, phiên bản client, build ID, tọa độ/tag/digest, kết quả từng test, hash mong đợi/thực tế, request ID và liên kết tới log đã được lọc dữ liệu nhạy cảm. Theo dõi xu hướng thời gian upload/download và tỷ lệ lỗi để phát hiện suy giảm trước khi pipeline phát hành bị ảnh hưởng.

Với Sonatype Nexus Repository, kiểm chứng end-to-end phải đi qua đúng hosted, proxy hoặc group repository mà pipeline thực tế sử dụng. Một lần upload thành công chỉ xác nhận publisher ghi được dữ liệu; chỉ khi consumer tải lại đúng nội dung và các kiểm tra quyền/tính toàn vẹn đạt yêu cầu, luồng phân phối artifact mới có bằng chứng vận hành đầy đủ.
