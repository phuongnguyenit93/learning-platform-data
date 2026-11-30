# Kiểm tra lại chức năng sau nâng cấp hoặc phục hồi

Sau khi nâng cấp hoặc phục hồi Sonatype Nexus Repository, việc tiến trình khởi động thành công mới chỉ xác nhận một phần trạng thái hệ thống. Repository có thể chưa truy cập được, blob store chưa được gắn đúng, quyền người dùng thay đổi, proxy không kết nối được upstream hoặc artifact bị thiếu dù giao diện quản trị vẫn mở.

Trước khi mở lại toàn bộ lưu lượng build và phát hành, đội vận hành cần thực hiện một quy trình kiểm chứng có thể lặp lại. Quy trình này xác nhận từ lớp dịch vụ, repository, database và blob store đến thao tác thực tế của Maven, npm, Docker và tài khoản CI/CD. Với phục hồi từ backup, cần kiểm tra thêm tính nhất quán giữa metadata và nội dung artifact.

Bài học này áp dụng cho Nexus Repository 3 self-hosted. Một số đường dẫn Status API, tác vụ repair và màn hình quản trị thay đổi theo phiên bản; hãy đối chiếu phiên bản đang chạy trước khi tự động hóa.

Sau bài học, người học có thể:

- Xây dựng checklist kiểm chứng sau nâng cấp và sau restore.
- Dùng Status API đúng mục đích và hiểu giới hạn của health check.
- Xác minh repository, blob store, database, quyền truy cập và kết nối upstream.
- Thực hiện smoke test upload/download bằng Maven, npm và Docker.
- Kiểm tra tính toàn vẹn artifact bằng kích thước và checksum.
- Phân biệt lỗi cần xử lý cấu hình với tình huống cần data repair.
- Quyết định thời điểm mở lại lưu lượng và ghi nhận bằng chứng nghiệm thu.

## 1. Phạm vi kiểm chứng và tiêu chí hoàn tất

Nâng cấp và phục hồi có mục tiêu khác nhau nhưng đều cần chứng minh dịch vụ hoạt động đúng với dữ liệu hiện có.

- **Sau nâng cấp:** xác nhận phiên bản mới khởi động hoàn chỉnh, migration không lỗi, repository và tích hợp client tiếp tục hoạt động, artifact trước nâng cấp vẫn truy cập được.
- **Sau phục hồi:** xác nhận database, blob store và cấu hình được khôi phục từ các điểm thời gian phù hợp; component, asset, quyền truy cập và thao tác đọc/ghi đáp ứng RPO/RTO.
- **Sau failover hoặc thay node:** xác nhận node khỏe nhận request, node lỗi được loại khỏi luồng truy cập, dữ liệu dùng chung vẫn đọc/ghi được và node quay lại không tạo sai lệch.

Nên chia kiểm chứng thành các lớp:

| Lớp | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Process và API | Nexus đã khởi động và có thể nhận request chưa? | Log startup, HTTP status, Status API |
| Repository | Các hosted, proxy, group cần dùng có ở trạng thái phù hợp không? | Repository status, cấu hình và URL |
| Storage và database | Nexus có đọc/ghi được metadata và blob không? | Health checks, storage metrics, upload/download test |
| Authentication và authorization | Người dùng và service account có đúng quyền không? | Đăng nhập và thao tác bằng tài khoản thử |
| Artifact integrity | Artifact cũ và mới có đúng nội dung không? | Tải file, kích thước, SHA-256/checksum |
| Client integration | Pipeline thực tế có resolve, pull, publish được không? | Maven/npm/Docker smoke test |
| Operations | Task, log, cảnh báo, backup và HA hoạt động không? | Task history, log, monitoring, failover test |

Chỉ mở lại lưu lượng khi các kiểm tra bắt buộc theo mức độ quan trọng của dịch vụ đã đạt và các sai lệch còn lại có người chịu trách nhiệm cùng thời hạn xử lý.

## 2. Kiểm tra Nexus đã khởi động hoàn chỉnh

### 2.1. Đọc log sau startup

Bắt đầu bằng log của đúng instance hoặc node vừa nâng cấp/phục hồi. Với self-hosted installation, log chính thường nằm tại:

~~~text
$NEXUS_DATA/log/nexus.log
~~~

Xem các thông báo ngay sau khi service start, đặc biệt những dòng liên quan đến:

- Database connection, schema migration và migration failure.
- Blob store initialization, quyền truy cập filesystem hoặc object storage.
- Repository initialization và cấu hình repository.
- TLS, keystore, truststore, reverse proxy và connector.
- Plugin, capability, task scheduler và thành phần mở rộng.
- Các từ khóa `FATAL`, `ERROR` và `WARN` có liên quan trực tiếp tới thành phần quan trọng.

Thông báo như `Started Jetty Server` và `Started Sonatype Nexus Repository` là dấu hiệu startup hoàn tất, nhưng chưa thay thế các bước kiểm tra chức năng. Một instance có thể mở cổng HTTP trong khi repository hoặc backend storage vẫn có vấn đề.

Với HA, thu thập log của từng node. Không chỉ đọc log node đầu tiên rồi suy ra toàn cụm đã khỏe.

### 2.2. Dùng Status API

Nexus Repository cung cấp các endpoint để kiểm tra trạng thái của instance. Gọi qua hostname/port mà hệ thống monitoring hoặc load balancer sử dụng, đồng thời có thể gọi trực tiếp từng node để khoanh vùng.

**Read status:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status
~~~

Endpoint này kiểm tra instance có thể đáp ứng request đọc hay không. HTTP 200 cho biết có thể phục vụ đọc; HTTP 503 cho biết trạng thái chưa đáp ứng.

**Writable status:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status/writable
~~~

Endpoint này kiểm tra khả năng đáp ứng đọc và ghi, tức instance không ở chế độ read-only. HTTP 200 cho biết có thể đọc/ghi; HTTP 503 cho biết không đáp ứng điều kiện này.

**System status checks:**

~~~bash
curl -i http://localhost:8081/service/rest/v1/status/check
~~~

Từ Nexus Repository 3.81 trở lên, Check endpoint dùng đường dẫn `/service/rest/v1/status/check`. Với các phiên bản trước 3.81, endpoint cũ là `/service/metrics/healthcheck`. Response chứa kết quả các system status checks và có thể đối chiếu với giao diện Settings → Support → Metric Health (hoặc Status trong Classic UI).

Cần hiểu giới hạn của các endpoint:

- Chúng xác nhận trạng thái nội bộ mà Nexus có thể báo cáo, không phải kiểm tra toàn bộ phần cứng hoặc hạ tầng.
- Status và Writable không chứng minh rằng external database hoặc blob store có độ trễ, dung lượng và khả năng phục vụ phù hợp cho tải thực tế.
- Một HTTP 200 không xác nhận client có quyền truy cập repository cụ thể, artifact tồn tại hoặc upstream proxy hoạt động.
- Check endpoint cung cấp thêm thông tin system checks, nhưng vẫn cần kiểm tra database, storage và luồng client bằng các công cụ giám sát chuyên dụng.

Không dùng duy nhất một endpoint để quyết định mở lại production traffic. Kết hợp status API với repository status, log, storage monitoring và smoke test.

## 3. Kiểm tra repository và blob store

### 3.1. Xác nhận repository status

Đăng nhập giao diện Nexus bằng tài khoản quản trị và mở **Administration → Repository → Repositories** (vị trí menu có thể khác giữa giao diện mới và Classic UI).

Kiểm tra từng repository quan trọng:

- Tên và format có đúng như trước nâng cấp/phục hồi.
- Loại repository là hosted, proxy hoặc group đúng mục đích.
- Repository được bật Online khi cần phục vụ.
- Blob Store gắn với repository đúng như thiết kế.
- Group còn đầy đủ thành viên và thứ tự thành viên phù hợp.
- Proxy có Remote Storage URL đúng và có thể truy cập upstream.

Trạng thái của repository có ý nghĩa khác nhau theo loại:

| Repository | Trạng thái | Diễn giải |
|---|---|---|
| Hosted hoặc group | Online | Repository được bật để phục vụ. |
| Hosted hoặc group | Offline | Repository bị tắt trong cấu hình. |
| Proxy | Online - Uninitialized | Proxy mới tạo, chưa khởi tạo kết nối. |
| Proxy | Online - Ready to Connect | Sẵn sàng kết nối remote. |
| Proxy | Online - Remote Available | Đã có request thành công tới remote. |
| Proxy | Online - Remote Manually Blocked | Cấu hình đang chặn request tới remote. |
| Proxy | Online - Remote Auto Blocked and Unavailable | Auto-block đang ngăn request do remote không truy cập được. |
| Proxy | Online - Remote Unavailable | Remote không truy cập được và proxy không dùng autoblock. |

Một proxy có trạng thái Online không nhất thiết có upstream sẵn sàng. Đặc biệt, Remote Manually Blocked hoặc Remote Auto Blocked and Unavailable cần được đánh giá theo chủ đích vận hành. Nếu chỉ cần artifact đã cache, một số request vẫn có thể thành công; request component chưa cache có thể thất bại.

### 3.2. Kiểm tra blob store và database

Database giữ metadata và cấu hình; blob store giữ nội dung artifact. Hai phần phải cùng phản ánh một trạng thái nhất quán. Sau restore, database có thể tham chiếu blob không tồn tại hoặc blob có thể còn nhưng metadata trong database bị thiếu.

Kiểm tra:

- Blob Store được cấu hình và repository trỏ tới đúng store.
- Dung lượng còn lại, quota, lỗi đọc/ghi và độ trễ của storage.
- Filesystem mount hoặc object storage credentials hoạt động.
- External PostgreSQL kết nối được, không có lỗi kết nối hoặc migration.
- Các repository quan trọng có thể tải artifact cũ và lưu artifact thử nghiệm.
- Node ID và cấu hình cần thiết đã được khôi phục theo đúng vị trí nếu restore hoặc chuyển máy chủ.

Giao diện Blob Stores hiển thị trạng thái và metrics của storage. Tuy nhiên, trạng thái/metrics có thể không cập nhật tức thời khi blob store mất kết nối sau startup; một số thông tin được cập nhật trong quá trình khởi động. Do đó, cần giám sát storage ở tầng filesystem/cloud và kiểm tra thao tác đọc/ghi thật.

Không chạy data repair chỉ vì giao diện hiển thị một chỉ số đáng ngờ. Trước tiên, xác định database, metadata file và binary đang lệch ở đâu, thu thập log và tạo kế hoạch sửa chữa có thể xem xét.

## 4. Kiểm tra đăng nhập và quyền truy cập

Nâng cấp hoặc restore có thể ảnh hưởng tới security realm, LDAP/SAML/OIDC integration, user mapping, role, privilege hoặc service account. Một tài khoản admin đăng nhập thành công chưa chứng minh các tài khoản CI/CD vẫn có quyền cần thiết.

Thực hiện kiểm tra theo từng loại tài khoản:

1. Đăng nhập bằng tài khoản quản trị chính và tài khoản quản trị dự phòng.
2. Nếu dùng external security realm, đăng nhập bằng một user không phải admin được quản lý bởi hệ thống ngoài.
3. Xác nhận user có thể đọc đúng repository được phép và bị từ chối ở repository không được phép.
4. Kiểm tra service account có thể thực hiện đúng thao tác build cần dùng.
5. Kiểm tra tài khoản publisher chỉ có quyền ghi vào hosted repository được chỉ định.
6. Xác minh token, certificate, secret và truststore vẫn có hiệu lực.

Nên dùng tài khoản kiểm thử hoặc service account đã được phê duyệt. Không ghi password/token vào shell history, log, tài liệu nghiệm thu hoặc ticket chia sẻ.

Kiểm tra cả hai chiều:

- **Positive test:** tài khoản hợp lệ thực hiện được thao tác được cấp quyền.
- **Negative test:** tài khoản không có quyền không thể publish, delete hoặc truy cập repository ngoài phạm vi.

Negative test giúp phát hiện role bị mở rộng ngoài ý muốn sau khi phục hồi security configuration.

## 5. Smoke test upload và download

Smoke test cần xác minh thao tác thực tế qua đúng endpoint mà CI/CD và developer đang sử dụng. Nên tạo một repository hoặc tọa độ thử nghiệm riêng để không ghi đè release đang dùng.

### 5.1. Kiểm tra hosted repository

Chọn một hosted repository phù hợp và tạo một artifact thử nghiệm có tên/version duy nhất, ví dụ:

~~~text
com.acme.validation:post-recovery-check:2026.11.30-01
~~~

Thực hiện upload bằng client tương ứng hoặc UI nếu format hỗ trợ. Xác nhận:

- Upload trả về HTTP 200 hoặc 201 theo API/client sử dụng.
- Component xuất hiện trong Browse hoặc Components.
- POM, metadata và binary hiển thị đúng.
- Tải lại artifact thành công.
- Kích thước và SHA-256 của file tải về khớp file đã upload.

Không dùng một release production đã tồn tại làm dữ liệu thử upload. Nếu repository có Disable redeploy, hãy dùng tọa độ mới cho mỗi lần test.

### 5.2. Kiểm tra group repository

Tải cùng artifact qua group mà consumer đang dùng. Nếu hosted direct download thành công nhưng group không trả về artifact, kiểm tra:

- Hosted repository có nằm trong group không.
- Group có đang Online không.
- Repository member có đúng format và thứ tự không.
- Content selector hoặc quyền đọc có chặn request không.
- Client có đang dùng đúng URL group sau nâng cấp không.

Mục tiêu là chứng minh endpoint đọc mà pipeline sử dụng hoạt động, không chỉ kiểm tra URL trực tiếp của hosted.

### 5.3. Kiểm tra proxy và upstream

Với proxy repository, chọn một dependency đã biết và một component chưa có trong cache nếu có thể kiểm thử an toàn. Xác nhận:

- Proxy truy cập được Remote Storage URL.
- Request component chưa cache có thể được tải từ upstream.
- Component xuất hiện trong cache của Nexus.
- Request tiếp theo có thể được phục vụ từ Nexus theo cache policy.
- Metadata và checksum không bị sai lệch.

Nếu chỉ kiểm tra component đã cache, test chưa chứng minh kết nối upstream đang hoạt động. Đối với proxy, kiểm tra trạng thái Remote Available và log outbound request.

## 6. Kiểm thử theo format của client

Nên chạy một CI test job tối giản sử dụng cùng endpoint, credential, TLS và công cụ như pipeline production. Các ví dụ sau dùng tên repository minh họa; thay bằng URL thực tế.

### 6.1. Maven

Kiểm tra resolve dependency qua group:

~~~bash
mvn -B -ntp -U -Dmaven.repo.local=target/validation-m2 dependency:get -Dartifact=org.apache.commons:commons-lang3:3.14.0 -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/
~~~

Nếu cần xác minh upload, deploy một tọa độ test mới vào Maven hosted repository:

~~~bash
mvn -B -ntp deploy
~~~

Lệnh deploy cần được chạy từ một project thử nghiệm có version duy nhất và `distributionManagement` trỏ đúng hosted repository. Không chạy deploy từ project production chỉ để kiểm tra endpoint.

Sau đó tải lại POM/JAR, so sánh SHA-256, kiểm tra metadata và chạy một build tiêu thụ artifact qua group.

### 6.2. npm

Kiểm tra registry hiệu lực và khả năng truy vấn package:

~~~bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
npm view lodash version --registry=https://nexus.example.com/repository/npm-group/
~~~

Nếu kiểm tra publish, dùng package test với version duy nhất và npm hosted repository. Xác minh package xuất hiện trong Nexus, cài lại qua npm group và kiểm tra nội dung package. Không publish lại tên/version production để làm smoke test.

### 6.3. Docker Registry

Kiểm tra Registry API:

~~~bash
curl -i https://docker.example.com/v2/
~~~

Phản hồi 401 kèm `WWW-Authenticate` có thể là challenge xác thực bình thường. Tiếp tục kiểm tra realm và đăng nhập bằng tài khoản thử:

~~~bash
docker login docker.example.com:18443
docker pull docker.example.com:18443/team/known-image:validation
~~~

Nếu cần push, build hoặc tag một image thử có tag duy nhất rồi push vào Docker hosted repository dành cho kiểm thử. Sau đó pull lại qua endpoint consumer dự kiến và kiểm tra digest. Đảm bảo connector port, hostname và TLS certificate khớp với endpoint công bố.

### 6.4. Kiểm tra các format khác

Nếu Nexus đang phục vụ NuGet, PyPI, Raw, Helm hoặc format khác, chọn ít nhất một thao tác đọc và một thao tác ghi phù hợp với repository đó. Dùng đúng client và endpoint của format; không giả định Maven URL hoặc Docker connector áp dụng cho mọi repository.

## 7. Xác minh tính toàn vẹn artifact sau restore

Sau restore, việc repository hiển thị component không đủ để chứng minh binary còn nguyên vẹn. Chọn tập artifact đại diện, ưu tiên:

- Release được production sử dụng nhiều.
- Artifact có dung lượng lớn.
- Component mới được publish trước thời điểm backup.
- Artifact nằm trên từng blob store.
- Component được truy cập qua proxy/group.
- Một số POM, JAR, npm package và Docker image quan trọng.

Tải từng artifact và so sánh với checksum đã ghi nhận trước nâng cấp/backup. Nếu chưa có baseline, so sánh với nguồn phát hành có thẩm quyền hoặc bản sao lưu độc lập.

Ví dụ SHA-256:

~~~bash
sha256sum payment-api-2.4.0.jar
~~~

Với Docker, dùng image digest để so sánh manifest/image đã pull với digest kỳ vọng. Với npm, so sánh package tarball hoặc integrity field được lockfile ghi nhận. Với Maven, kiểm tra cả POM và binary, không chỉ JAR.

Nếu database và blob store được backup ở thời điểm khác nhau, có thể phát sinh thiếu metadata hoặc thiếu binary. Không tự động xóa hoặc upload lại artifact khi chưa xác định loại sai lệch. Thu thập:

- GAV hoặc package/image coordinate.
- Repository và blob store liên quan.
- URL tải artifact.
- Kích thước, checksum/digest kỳ vọng và thực tế.
- Log client, log Nexus và thời điểm backup/restore.
- Component có tồn tại trong database, metadata file và blob binary hay không nếu quy trình hỗ trợ kiểm tra.

## 8. Data repair sau phục hồi

Data repair xử lý sai lệch giữa database row, metadata file và binary trong blob store. Đây là tác vụ phục hồi dữ liệu, không phải smoke test định kỳ.

Trong Nexus Repository 3.84.0, giao diện đổi tên các tác vụ:

| Tên cũ | Tên từ 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Các tác vụ mới thay thế luồng Reconcile Component Database From Blob Store cho những tình huống recovery được hỗ trợ. Với phiên bản cũ hơn, tên và quy trình có thể khác; cần đối chiếu tài liệu đúng phiên bản.

Quy trình an toàn:

1. Xác nhận có sai lệch database/blob store thực sự, thay vì chỉ có lỗi kết nối hoặc quyền truy cập.
2. Giữ log, backup và thông tin thời điểm phục hồi.
3. Xác định blob store, repository và khoảng thời gian component có thể bị ảnh hưởng.
4. Tạo **Repair - Data Repair Plan** để lập kế hoạch và xem xét các hành động đề xuất.
5. Đọc chi tiết plan và xác định các hành động tạo metadata, khôi phục row, báo thiếu binary hoặc xử lý soft delete.
6. Chỉ sau khi review và phê duyệt mới chạy **Repair - Execute Data Repair Plan**.
7. Đọc kết quả thực thi qua API, kiểm tra lại component và tải artifact để xác minh.
8. Lưu plan, kết quả và danh sách component cần xử lý tiếp.

Plan có thể được xem xét trước khi execute; không cần thực thi chỉ để xem hành động dự kiến. Một số trường hợp task chỉ có thể báo thiếu binary vì không còn nội dung để phục hồi. Data repair không thể tái tạo byte của artifact đã mất nếu không có bản sao hợp lệ.

Không chạy tác vụ repair như lịch bảo trì thông thường. Với database failure hoặc sai lệch lớn, làm theo hướng dẫn Sonatype Support trước khi execute. Tác vụ sửa dữ liệu có thể thay đổi metadata/component state; cần backup và kế hoạch phục hồi trước khi áp dụng.

## 9. Kiểm tra task, log và tích hợp vận hành

Sau nâng cấp/phục hồi, rà soát **Settings → Tasks**:

- Task quan trọng vẫn tồn tại và có lịch chạy đúng.
- Task không bị vô hiệu hóa hoặc chạy lỗi do cấu hình/credential.
- Cleanup policy không xóa nhầm artifact cần giữ.
- Task backup, compact, repair hoặc maintenance phù hợp với phiên bản mới.
- Không còn task cũ hoặc task trùng lặp sau migration.

Không chạy lại mọi task chỉ để kiểm tra. Với tác vụ có thể xóa dữ liệu hoặc thay đổi metadata, xem cấu hình, lịch sử và phạm vi trước khi thực thi.

Kiểm tra các log và metric liên quan:

| Thành phần | Tín hiệu cần theo dõi |
|---|---|
| Nexus application | Startup, exception, thread, request error, thời gian phản hồi |
| PostgreSQL | Kết nối, số connection, latency, lỗi transaction và dung lượng |
| Blob store | Read/write error, latency, quota, available space và replication |
| Proxy/upstream | Remote availability, timeout, DNS, TLS và HTTP error |
| Reverse proxy/load balancer | Backend health, TLS, redirect, timeout và status code |
| CI/CD | Tỷ lệ resolve/publish/pull thành công, retry và thời gian job |

Với HA, mở Settings → Support → Status và kiểm tra Node Status table. Xác nhận mỗi node có trạng thái phù hợp, không có lỗi backend và node còn lại đủ khả năng phục vụ khi một node bị loại. Nếu triển khai qua load balancer, kiểm tra health check, session/routing và thử failover trong cửa sổ kiểm thử có kiểm soát.

## 10. Mở lại lưu lượng theo từng giai đoạn

Không cần mở đồng loạt toàn bộ publisher ngay khi smoke test đầu tiên thành công. Dùng một quy trình mở lại có kiểm soát:

~~~mermaid
flowchart TD
    A["Nexus startup hoàn tất"] --> B["Status API và log đạt"]
    B --> C["Repository, database, blob store đạt"]
    C --> D["Kiểm tra auth và quyền"]
    D --> E["Smoke test upload/download"]
    E --> F["Checksum và dữ liệu đạt"]
    F --> G["CI/CD canary thành công"]
    G --> H["Mở lại lưu lượng production"]
    H --> I["Theo dõi và đóng biên bản"]
~~~

Một thứ tự thực tế:

1. Cho phép truy cập quản trị và monitoring.
2. Chạy read test với tài khoản consumer.
3. Chạy upload/download canary trên repository thử nghiệm.
4. Chạy CI test job với Maven/npm/Docker theo format đang sử dụng.
5. Mở lại consumer theo nhóm hoặc theo môi trường.
6. Mở publisher sau khi xác minh quyền và deployment policy.
7. Theo dõi lỗi, latency và dung lượng trong khoảng thời gian ổn định đã thống nhất.
8. Đóng cửa sổ thay đổi khi các chỉ số trở lại baseline.

Nếu một kiểm tra bắt buộc thất bại, giữ nguyên trạng thái hạn chế lưu lượng tương ứng, ghi nhận phạm vi ảnh hưởng và xử lý nguyên nhân. Không đánh dấu nghiệm thu chỉ vì UI đăng nhập được hoặc Status API trả 200.

## 11. Tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khoanh vùng |
|---|---|---|
| Nexus trả 200 nhưng build vẫn thất bại | Status endpoint chỉ kiểm tra khả năng phục vụ request, chưa xác nhận repository, quyền hoặc artifact | Chạy client test bằng đúng endpoint và service account. |
| Repository hiển thị Offline | Repository bị tắt hoặc cấu hình không được khôi phục đúng | Kiểm tra Online checkbox, log và cấu hình repository trước khi bật. |
| Proxy Online nhưng không lấy được package mới | Remote unavailable, auto-block, TLS/DNS hoặc cache | Kiểm tra trạng thái Remote, Remote Storage URL, outbound network và log. |
| Hosted upload thành công nhưng group không tải được | Hosted không nằm trong group, group offline hoặc quyền đọc bị chặn | Kiểm tra membership, thứ tự và quyền trên group. |
| Admin đăng nhập được nhưng CI bị 401/403 | External realm, service account, token hoặc role chưa đúng | Thử service account và đối chiếu privilege theo repository. |
| Component xuất hiện nhưng tải binary lỗi | Blob store chưa gắn đúng, thiếu blob hoặc metadata/database lệch | Kiểm tra storage, tải artifact mẫu và đối chiếu hash. |
| Restore thiếu một số component mới | Database và blob store backup không cùng thời điểm | Lập Data Repair Plan, xem báo cáo và thực hiện theo hướng dẫn recovery. |
| Health check đỏ dù API đọc trả 200 | Một system check hoặc dependency đang có vấn đề | Đọc chi tiết status/check, log và monitoring database/storage. |
| HA có node xanh nhưng request chập chờn | Load balancer, network, DB hoặc blob store có vấn đề | Kiểm tra từng node, backend health và latency của phụ thuộc dùng chung. |
| Task lỗi sau nâng cấp | Cấu hình, quyền hoặc task type thay đổi theo version | Đọc task log và release documentation, không chạy lặp lại thiếu kiểm soát. |

## 12. Checklist nghiệm thu sau nâng cấp hoặc phục hồi

**Dịch vụ và hạ tầng**

- [ ] Nexus đã khởi động hoàn chỉnh; log không có lỗi migration hoặc storage nghiêm trọng.
- [ ] Status API read và writable phản ánh đúng trạng thái mong đợi.
- [ ] Status/check không còn lỗi chưa được đánh giá.
- [ ] PostgreSQL và blob store truy cập được; dung lượng và latency đạt baseline.
- [ ] Từng node HA và load balancer ở trạng thái phù hợp.

**Repository và bảo mật**

- [ ] Hosted, proxy và group quan trọng ở trạng thái phù hợp.
- [ ] Group có đúng thành viên và thứ tự.
- [ ] Proxy kết nối được upstream cần thiết.
- [ ] Admin, external user và service account đăng nhập được.
- [ ] Quyền đọc/ghi/xóa đúng với vai trò.

**Artifact và client**

- [ ] Upload canary vào hosted repository thành công.
- [ ] Download canary qua hosted và group thành công.
- [ ] Proxy tải được component chưa cache.
- [ ] Maven resolve và deploy test thành công.
- [ ] npm install và publish test thành công nếu format được sử dụng.
- [ ] Docker pull/push test thành công nếu format được sử dụng.
- [ ] Artifact quan trọng có kích thước và checksum/digest khớp baseline.

**Vận hành**

- [ ] Task quan trọng có lịch và trạng thái phù hợp.
- [ ] Backup sau thay đổi đã được lên lịch và xác minh.
- [ ] Data repair chỉ được lập plan và execute khi có sai lệch đã xác định.
- [ ] Monitoring, cảnh báo và log tập trung hoạt động.
- [ ] CI/CD canary đạt và có biên bản nghiệm thu.
- [ ] Người chịu trách nhiệm, thời điểm mở lại traffic và các ngoại lệ đã được ghi nhận.

## Tài liệu tham khảo

- [Sonatype: Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — checklist post-upgrade, repository status, upload/download, xác thực người dùng và kiểm tra log.
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html) — Status, Writable và Check endpoint; khác biệt đường dẫn trước và sau phiên bản 3.81.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — repository status và trạng thái proxy remote.
- [Sonatype: Blob Stores](https://help.sonatype.com/en/blob-stores.html) — blob store status, metrics và giới hạn cập nhật trạng thái.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — phạm vi backup database, blob store, node ID và filesystem.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — khôi phục dữ liệu theo loại database/storage và yêu cầu nhất quán.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — lập plan và thực thi repair khi database, metadata và binary không đồng bộ.
- [Sonatype: Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html) — node status, system information và support zip trong HA.

