# Kiểm tra sai endpoint hoặc nhầm hosted, proxy và group

Khi Maven không tải được dependency, npm báo không tìm thấy package hoặc Docker không pull/push được image, một nguyên nhân thường gặp là client đang gọi sai endpoint hoặc dùng nhầm loại repository. Một URL có thể trông hợp lệ nhưng vẫn không phù hợp với thao tác: endpoint của hosted dùng để nhận artifact nội bộ, proxy dùng để truy cập nguồn bên ngoài thông qua Nexus, còn group cung cấp một địa chỉ chung để đọc từ nhiều repository thành viên.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS**, việc chọn đúng endpoint là một phần của quy trình quản lý và phân phối artifact. Cần xác định đồng thời ba yếu tố: client đang thực hiện thao tác gì, repository đích thuộc loại nào và URL thực tế mà công cụ đang sử dụng.

## 1. Phân biệt hosted, proxy và group

| Loại repository | Vai trò | Thao tác phù hợp từ client | Điểm cần kiểm tra |
|---|---|---|---|
| **Hosted** | Lưu artifact do tổ chức tạo hoặc quản lý trực tiếp. | Đọc artifact nội bộ; publish hoặc deploy artifact khi chính sách cho phép. | Format, version policy, deployment policy và quyền ghi. |
| **Proxy** | Đại diện cho một nguồn từ xa và lưu cache nội dung lấy từ nguồn đó. | Đọc package hoặc image thông qua Nexus. | Remote Storage URL, trạng thái kết nối nguồn từ xa, cache và quyền đọc. |
| **Group** | Gom nhiều repository tương thích thành một endpoint để client tra cứu thống nhất. | Đọc artifact từ các repository thành viên. | Danh sách thành viên, thứ tự thành viên, format và quyền đọc. |

Ví dụ với Maven, một hệ thống có thể có **maven-releases** và **maven-snapshots** là hosted, **maven-central** là proxy, và **maven-public** là group chứa các repository cần thiết cho việc tải dependency. Tên thực tế phụ thuộc cấu hình Nexus; không được suy ra loại repository chỉ từ tên.

Một nguyên tắc vận hành hữu ích là:

- **Đọc dependency hoặc package:** thường dùng endpoint group để client có một địa chỉ ổn định, bao gồm artifact nội bộ và artifact từ nguồn ngoài.
- **Đẩy artifact nội bộ:** dùng endpoint hosted tương ứng với loại artifact và chính sách phát hành.
- **Truy cập nguồn bên ngoài qua Nexus:** client trỏ đến proxy hoặc group có chứa proxy. Nexus mới là thành phần kết nối tới remote storage.

Group giúp đơn giản hóa việc đọc artifact, nhưng không phải đích deploy mặc định. Proxy cũng không phải nơi để publish artifact của dự án. Nếu một lệnh ghi đang trỏ vào group hoặc proxy, hãy kiểm tra lại repository hosted dành cho thao tác ghi.

## 2. Xác định endpoint đúng trước khi sửa cấu hình

Với Maven và npm, endpoint repository của Nexus Repository 3 thường có dạng:

~~~text
https://nexus.example.com/repository/<repository-name>/
~~~

Trong đó:

- **https** là giao thức mà client phải sử dụng.
- **nexus.example.com** là hostname mà client có thể phân giải và kết nối.
- **repository-name** phải khớp chính xác với tên repository được cấu hình trong Nexus.
- Cổng và context path, nếu môi trường sử dụng, phải được giữ đúng như cấu hình reverse proxy hoặc Nexus.

Không tự tạo tên như **maven-group**, **npm-public** hoặc **docker-hosted** rồi mặc định rằng repository đó tồn tại. Mở giao diện quản trị Nexus, vào danh sách Repositories và xác nhận tên, format, loại repository cùng trạng thái của repository. Sau đó đối chiếu URL đang được cấu hình trong công cụ client.

Docker Registry có cách định tuyến khác. Với Docker, endpoint thường được gắn vào một connector port hoặc hostname do Nexus/reverse proxy cung cấp. Client gọi registry tại root của hostname và kiểm tra API ở đường dẫn **/v2/**; không ghép thêm **/repository/<repository-name>/** như Maven hoặc npm.

Ví dụ, nếu Docker hosted repository được gắn connector tại cổng **18443**, image có thể được tham chiếu theo dạng:

~~~text
docker.example.com:18443/team/service:1.2.0
~~~

Nếu dùng hostname riêng qua reverse proxy, ví dụ **docker.example.com**, endpoint client vẫn bắt đầu từ hostname đó. Việc ánh xạ hostname hoặc port tới repository Docker cụ thể được cấu hình ở phía Nexus/reverse proxy. Kiểm tra đúng connector port của repository trước khi sửa lệnh **docker login**, **pull** hoặc **push**.

Khi có reverse proxy, xác minh proxy chuyển tiếp đúng hostname, scheme, port và đường dẫn tới Nexus. Sai cấu hình có thể tạo redirect sang hostname nội bộ, đổi HTTPS thành HTTP, làm mất context path hoặc khiến Docker không truy cập được đường dẫn xác thực. Với Docker, nên ưu tiên hostname hoặc connector riêng cho registry; cấu hình proxy theo path prefix đòi hỏi xử lý chính xác API **/v2/** và luồng xác thực.

## 3. Quy trình khoanh vùng lỗi endpoint

Thực hiện theo thứ tự sau để tránh thay đổi nhiều cấu hình cùng lúc.

### Bước 1: Xác định thao tác và URL mà client thực sự gọi

Ghi lại công cụ, thao tác, repository URL và thông báo lỗi đầy đủ. Phân biệt rõ:

- Maven đang tải dependency hay chạy **deploy**.
- npm đang cài package hay **publish**.
- Docker đang **pull** hay **push**, đồng thời xác định registry hostname và port.

Đọc cấu hình hiệu lực của công cụ. Ví dụ, npm có thể lấy registry từ tham số dòng lệnh, cấu hình project, cấu hình user hoặc cấu hình mặc định. Maven có thể chịu ảnh hưởng của **settings.xml**, **pom.xml** và mirror. Docker sử dụng registry được chỉ ra trong tên image và cấu hình daemon. Đừng chỉ kiểm tra một file cấu hình nếu công cụ còn có nguồn cấu hình ưu tiên cao hơn.

### Bước 2: Kiểm tra kết nối, TLS và redirect

Có thể dùng curl để quan sát kết nối và phản hồi HTTP:

~~~bash
curl -v "https://nexus.example.com/repository/maven-public/"
~~~

Lệnh trên giúp kiểm tra DNS, kết nối TCP, TLS, redirect và phản hồi từ endpoint. Nếu cần xác thực, thực hiện bằng tài khoản được cấp quyền và tránh ghi mật khẩu hoặc token trực tiếp vào tài liệu, log chia sẻ hay lịch sử lệnh.

Với Docker Registry:

~~~bash
curl -i "https://docker.example.com/v2/"
~~~

Phản hồi **401 Unauthorized** kèm header **WWW-Authenticate** ở bước kiểm tra **/v2/** có thể là hành vi bình thường của Docker Registry: registry đang yêu cầu client thực hiện bước xác thực tiếp theo. Cần xem hostname trong challenge, realm xác thực và khả năng truy cập tới URL được chỉ ra. Không kết luận endpoint sai chỉ dựa vào mã **401** này.

Nếu phản hồi có redirect, kiểm tra URL đích. Client cần dùng hostname, scheme và đường dẫn mà Nexus công bố ở phía ngoài. Redirect tới địa chỉ nội bộ hoặc hostname không thể phân giải thường cho thấy cấu hình reverse proxy hoặc URL cơ sở chưa đúng.

### Bước 3: Đối chiếu endpoint với repository trong Nexus

Trong danh sách Repositories của Nexus, xác nhận các thông tin:

1. Repository có tồn tại và đang ở trạng thái hoạt động.
2. Format là Maven, npm, Docker hoặc format tương ứng với client.
3. Loại repository là hosted, proxy hay group đúng với mục đích thao tác.
4. Tên repository khớp với URL client đang gọi.
5. Nếu là group, các repository thành viên cần thiết đã được thêm vào và có thứ tự phù hợp.
6. Nếu là proxy, Remote Storage URL trỏ đến nguồn dự kiến và Nexus có thể kết nối tới nguồn đó.
7. Nếu là Docker, connector port hoặc hostname được gán cho đúng Docker repository.

Nếu repository group không trả về artifact, kiểm tra cả group lẫn repository thành viên. Một package không xuất hiện có thể do proxy chưa truy cập được upstream, group chưa chứa repository đó hoặc artifact chưa tồn tại ở nguồn được cấu hình.

### Bước 4: Kiểm tra quyền và chính sách

Sau khi xác nhận URL và loại repository, kiểm tra quyền của tài khoản đang dùng. Quyền đọc/browse và quyền thêm hoặc cập nhật artifact có thể được cấp riêng theo repository. Người dùng đọc được group không có nghĩa là có quyền deploy vào hosted.

Với hosted, kiểm tra thêm version policy (release, snapshot hoặc mixed) và deployment policy. Ví dụ, repository có thể từ chối ghi đè một release đã tồn tại dù endpoint hoàn toàn chính xác. Với proxy, kiểm tra trạng thái remote và chính sách cache. Với group, xác nhận quyền đọc trên endpoint group và các repository thành viên theo cấu hình bảo mật.

### Bước 5: Thử lại đúng một thao tác

Sau khi sửa URL hoặc quyền, chạy lại đúng thao tác ban đầu và lưu kết quả. Nếu lỗi xảy ra khi deploy, thử đọc một artifact đã biết trên endpoint group để phân biệt lỗi ghi với lỗi kết nối chung. Nếu lỗi xảy ra khi đọc, thử kiểm tra repository thành viên và remote storage để xác định vấn đề nằm ở group, proxy hay nguồn bên ngoài.

## 4. Đọc mã HTTP để định hướng kiểm tra

| Mã hoặc biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| **200** | Endpoint đã phản hồi thành công cho request hiện tại. | Xác nhận nội dung trả về đúng format và đúng repository; **200** ở trang gốc chưa chứng minh thao tác publish sẽ thành công. |
| **301** hoặc **302** | HTTP/HTTPS, hostname, context path hoặc reverse proxy tạo redirect. | Theo dõi URL đích; sửa endpoint client hoặc cấu hình URL phía trước Nexus. |
| **400** | Request không phù hợp với endpoint, protocol hoặc cấu hình connector. | Xác nhận format, đường dẫn, scheme và connector port; với Docker, kiểm tra request có tới đúng Registry API không. |
| **401** | Thiếu thông tin xác thực hoặc thông tin xác thực không hợp lệ. | Kiểm tra tài khoản, token, cách client gửi thông tin xác thực và header challenge. Riêng Docker **/v2/** có thể trả **401** như một bước challenge bình thường. |
| **403** | Tài khoản đã được nhận diện nhưng không có quyền thực hiện thao tác, hoặc thao tác bị chính sách chặn. | Kiểm tra quyền đọc/ghi, content selector, quyền repository và deployment policy. |
| **404** | Sai hostname/path/repository name, artifact không tồn tại hoặc nội dung không có trong các nguồn thành viên. | Xác nhận repository tồn tại, đúng format, group membership, tọa độ artifact và trạng thái proxy. |
| **405** | HTTP method không được endpoint hỗ trợ hoặc client đang gửi loại request không phù hợp. | Kiểm tra thao tác đọc/ghi và loại repository; đặc biệt tránh dùng group/proxy làm đích deploy. |
| **407** | Proxy mạng trung gian yêu cầu xác thực. | Kiểm tra cấu hình proxy outbound của máy client hoặc máy chủ Nexus, tùy nơi phát sinh request. |
| **502** hoặc **503** | Reverse proxy, Nexus hoặc upstream không sẵn sàng; proxy repository có thể không kết nối được nguồn từ xa. | Xác định lớp trả lỗi, kiểm tra log Nexus/reverse proxy và kết nối từ Nexus tới remote storage. |

Mã HTTP chỉ là dấu hiệu ban đầu. Cùng một mã có thể xuất hiện ở nhiều lớp, vì vậy cần ghép mã phản hồi với URL cuối cùng, header, log client và trạng thái repository trong Nexus.

## 5. Kiểm tra theo từng công cụ

### Maven: dùng group để tải và hosted để deploy

Một cấu hình thường gặp là dùng group **maven-public** để tải dependency, còn hai hosted repository riêng nhận release và snapshot. Tên trong ví dụ chỉ minh họa; hãy thay bằng tên repository thực tế.

Trong **settings.xml**, mirror có thể trỏ các yêu cầu tải dependency tới group:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-maven-group</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Trong **pom.xml**, cấu hình đích deploy là hosted repository:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Nếu Maven báo không tải được dependency, kiểm tra mirror URL và repository group. Nếu **mvn deploy** bị từ chối, kiểm tra URL trong **distributionManagement**, ID tương ứng với cấu hình server trong **settings.xml**, quyền ghi và deployment policy của hosted repository. Đọc log **mvn -X** để tìm repository URL mà Maven thực sự dùng, dòng thông tin mirror và đích upload.

Không đổi URL deploy sang group chỉ để dùng chung một URL tải dependency. Hai luồng này có mục đích khác nhau và thường cần hai endpoint riêng.

### npm: dùng group để cài và hosted để publish

Đặt registry đọc package trong cấu hình npm:

~~~ini
registry=https://nexus.example.com/repository/npm-group/
~~~

Với package có scope, có thể cấu hình registry riêng:

~~~ini
@company:registry=https://nexus.example.com/repository/npm-group/
~~~

Kiểm tra registry hiệu lực và khả năng truy cập:

~~~bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
npm view lodash version --registry=https://nexus.example.com/repository/npm-group/
~~~

Khi publish package nội bộ, chỉ rõ hosted repository:

~~~bash
npm publish --registry=https://nexus.example.com/repository/npm-hosted/
~~~

Nếu **npm install** trả về **404**, xác nhận registry đang trỏ tới group có chứa npm proxy và npm hosted cần thiết. Nếu **npm publish** bị từ chối, xác nhận lệnh đang trỏ tới npm hosted, tài khoản đã đăng nhập đúng registry và được cấp quyền publish. Kiểm tra **.npmrc** ở cấp project và user để phát hiện cấu hình cũ ghi đè registry mong muốn.

### Docker: kiểm tra connector và Registry API

Với Docker, tên registry trong image phải chứa hostname và port mà Nexus công bố:

~~~bash
docker login docker.example.com:18443
docker pull docker.example.com:18443/team/service:1.2.0
docker push docker.example.com:18443/team/service:1.2.0
~~~

Trong ví dụ này, port **18443** phải được cấu hình làm connector của Docker repository tương ứng. Nếu cần pull từ nhiều nguồn, có thể cấu hình Docker group và connector riêng cho group; nếu push image nội bộ, dùng connector của Docker hosted.

Các điểm cần đối chiếu:

- Hostname và port trong **docker login** phải trùng với hostname và port trong tên image.
- TLS certificate phải hợp lệ với hostname bên ngoài mà Docker client sử dụng.
- Request **/v2/** phải được chuyển tới Docker Registry API của đúng repository.
- Nếu dùng reverse proxy, header và challenge xác thực phải công bố URL bên ngoài có thể truy cập được.
- Đường dẫn image, namespace và tag phải đúng; lỗi **manifest unknown** thường cho thấy image hoặc tag được yêu cầu không tồn tại tại registry đó.

Thông báo **server gave HTTP response to HTTPS client** thường chỉ ra client đang dùng HTTPS trong khi connector được truy cập qua HTTP, hoặc TLS termination/reverse proxy cấu hình sai. Ưu tiên cấu hình HTTPS đúng ở lớp công bố registry. Chỉ cấu hình insecure registry trong môi trường thử nghiệm được kiểm soát và theo chính sách bảo mật của tổ chức.

## 6. Một số tình huống thường gặp

**Tình huống A — Maven tải được dependency nhưng deploy thất bại.**  
Maven đang dùng group để tải dependency, nhưng **distributionManagement** cũng trỏ vào group. Kiểm tra log upload và đổi đích deploy sang hosted release hoặc snapshot phù hợp. Sau đó xác nhận server ID, quyền ghi và deployment policy.

**Tình huống B — npm cài package nội bộ được nhưng không tìm thấy package từ npm công cộng.**  
Client có thể đang trỏ thẳng vào hosted repository hoặc group chưa chứa npm proxy. Xác nhận registry hiệu lực, mở cấu hình group và kiểm tra thành viên proxy cùng Remote Storage URL. Kiểm tra kết nối từ máy chủ Nexus tới upstream nếu proxy không lấy được metadata.

**Tình huống C — Docker đăng nhập thành công nhưng pull image thất bại.**  
Đăng nhập thành công chỉ xác nhận một phần luồng xác thực. Kiểm tra image reference, hostname/port, namespace, tên image và tag. Nếu endpoint là Docker group, xác nhận group chứa repository có image cần lấy; nếu dùng hosted, xác nhận image đã được push vào đúng repository.

**Tình huống D — Docker trả 401 khi kiểm tra /v2/.**  
Đọc header **WWW-Authenticate**. Nếu challenge trỏ tới realm có hostname nội bộ, sai scheme hoặc không truy cập được từ client, sửa cấu hình reverse proxy và URL công bố của Nexus. Sau đó thử **docker login** và pull lại.

## 7. Checklist trước khi kết luận lỗi Nexus

- [ ] Đã xác định client đang đọc hay ghi artifact.
- [ ] Đã lấy được URL hiệu lực từ log hoặc cấu hình thực tế của client.
- [ ] Hostname, port, scheme, context path và repository name đều chính xác.
- [ ] Repository tồn tại, đúng format và đúng loại hosted/proxy/group.
- [ ] Luồng đọc đang dùng group hoặc proxy phù hợp; luồng ghi đang dùng hosted.
- [ ] Group có đủ thành viên; proxy có Remote Storage URL và kết nối upstream hợp lệ.
- [ ] Docker connector và đường dẫn **/v2/** được chuyển tiếp đúng.
- [ ] Tài khoản có quyền cần thiết và thao tác phù hợp với deployment policy.
- [ ] Redirect, TLS certificate và header xác thực không làm lộ hostname nội bộ hoặc URL sai.
- [ ] Đã thử lại đúng thao tác và ghi nhận URL cùng phản hồi sau khi sửa.

Để giảm lỗi lặp lại, duy trì danh mục endpoint chính thức theo format và mục đích sử dụng: endpoint group dành cho đọc, endpoint hosted dành cho publish/deploy, và endpoint Docker đi kèm hostname/port của connector. Khi đổi tên repository, connector hoặc reverse proxy, cập nhật đồng bộ cấu hình client và tài liệu CI/CD. Cách này giúp phân biệt nhanh lỗi cấu hình endpoint với lỗi quyền, chính sách lưu trữ hoặc sự cố kết nối upstream.
