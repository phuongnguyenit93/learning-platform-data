# Xử lý artifact đã có ở upstream nhưng còn bị negative cache

Một lỗi thường gặp khi vận hành Sonatype Nexus Repository là artifact đã được publish thành công lên kho upstream nhưng các build vẫn nhận `404 Not Found` khi tải qua proxy repository của Nexus. Lỗi có thể kéo dài dù người vận hành mở URL upstream và nhìn thấy file đã tồn tại. Một nguyên nhân cần kiểm tra sớm là **negative cache**: Nexus đã ghi nhớ kết quả “không tìm thấy” từ lần request trước và tiếp tục trả kết quả đó trong thời gian được cấu hình.

Tình huống này thường xuất hiện khi pipeline publish artifact rồi lập tức chạy build hoặc deploy ở pipeline khác; khi một version mới vừa được phát hành; hoặc khi upstream là một Nexus khác, registry riêng hay dịch vụ có CDN cần thời gian đồng bộ. Nếu không hiểu cơ chế cache, nhóm có thể retry liên tục, xóa cache diện rộng hoặc thay đổi repository URL trong lúc sự cố, làm tăng tải và khiến việc tìm nguyên nhân khó hơn.

Sau bài học, người học có thể:

- Giải thích vì sao proxy repository vẫn trả 404 sau khi artifact đã xuất hiện ở upstream.
- Phân biệt negative cache với cache component, cache metadata, group cache và cache phía client.
- Kiểm tra đúng request path, upstream response, cấu hình proxy và log của Nexus.
- Chủ động invalidate cache đúng repository và xác minh kết quả sau khi xử lý.
- Điều chỉnh TTL và thứ tự pipeline để giảm tái diễn mà không tạo tải không cần thiết lên upstream.

## 1. Negative cache hoạt động như thế nào?

Proxy repository của Nexus lưu nội dung lấy từ remote repository. Khi client yêu cầu một artifact chưa có trong cache, Nexus gửi request đến upstream. Nếu upstream trả về `404 Not Found`, Nexus có thể lưu kết quả không tìm thấy vào negative cache. Những request tiếp theo cho nội dung đó có thể nhận lại 404 từ Nexus mà không cần gửi request mới lên upstream cho đến khi mục cache hết hạn hoặc được invalidate.

Trong cấu hình proxy repository, phần **Negative Cache** có hai trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| Not Found Cache Enabled | Bật hoặc tắt việc lưu kết quả không tìm thấy từ remote repository |
| Not Found Cache TTL | Thời gian, tính bằng phút, Nexus giữ kết quả không tìm thấy trước khi thử request lại upstream |

Theo tài liệu Sonatype, giá trị mặc định của Not Found Cache TTL là **1440 phút (24 giờ)**. Ví dụ, lúc 09:00 Nexus request `com/example/payments/2.4.0/payments-2.4.0.pom` nhưng upstream chưa có file và trả 404. Nếu negative cache đang bật với TTL mặc định, artifact được publish lên upstream lúc 09:05 vẫn có thể tiếp tục bị proxy trả 404 cho đến khi cache hết hạn hoặc được xóa bằng thao tác invalidate cache.

```mermaid
sequenceDiagram
  participant CI as Pipeline publish
  participant U as Upstream repository
  participant N as Nexus proxy
  participant B as Pipeline build
  B->>N: GET artifact version 2.4.0
  N->>U: GET cùng đường dẫn
  U-->>N: 404 Not Found
  N->>N: Lưu kết quả vào negative cache
  N-->>B: 404 Not Found
  CI->>U: Publish artifact 2.4.0
  U-->>CI: Publish thành công
  B->>N: GET artifact 2.4.0 lần nữa
  N-->>B: 404 từ negative cache
  Note over N,U: Chưa hết TTL và chưa invalidate cache
```

Negative cache là một cơ chế bảo vệ upstream. Nếu một package không tồn tại mà hàng trăm build liên tục yêu cầu cùng một URL, Nexus không cần gửi hàng trăm request 404 lên remote. Điều này giảm outbound traffic, giảm độ trễ của các request lặp và hạn chế nguy cơ upstream rate limit hoặc chặn Nexus. Mặt trái là một artifact mới xuất hiện có thể chưa được nhìn thấy ngay.

Negative cache được cấu hình trên proxy repository. Hãy xác định repository proxy thực sự trả lời request; nếu client truy cập một group repository, request có thể đi qua một thành viên proxy và group còn có cache metadata riêng. Vì vậy, invalidate sai repository có thể không xử lý được lớp cache đang giữ kết quả cũ.

## 2. Phân biệt các loại cache trước khi xử lý

Không phải mọi lỗi “version mới chưa xuất hiện” đều do negative cache. Nexus có nhiều lớp cache với mục đích và cách làm mới khác nhau.

| Loại cache | Nội dung được lưu | Dấu hiệu thường gặp | Cách kiểm tra hoặc làm mới |
|---|---|---|---|
| Negative cache | Kết quả upstream trả về không tìm thấy, thường là 404 cho một request cụ thể | Artifact vừa publish nhưng cùng đường dẫn proxy vẫn trả 404 | Kiểm tra Not Found Cache Enabled/TTL; invalidate cache của proxy repository liên quan |
| Component cache | Artifact đã được tải và lưu tại blob store | File đã tải trước đó vẫn được phục vụ theo cache age; nội dung mới ở upstream chưa được nhận biết ngay | Kiểm tra Maximum Component Age và thao tác Invalidate Cache nếu cần kiểm tra lại upstream |
| Metadata cache | Metadata liệt kê version, snapshot, package index hoặc tag | Artifact file có thể tồn tại nhưng version mới không xuất hiện trong danh sách | Kiểm tra Maximum Metadata Age, metadata của định dạng và cache của group repository |
| Group repository cache | Kết quả tổng hợp hoặc metadata khi client truy cập group | Truy cập trực tiếp proxy thấy dữ liệu mới nhưng group vẫn trả dữ liệu cũ | Kiểm tra thành viên, thứ tự, routing rule và invalidate cache của group khi phù hợp |
| Cache phía client hoặc trung gian | Metadata hoặc response do Maven, npm, Docker client, reverse proxy hay CDN giữ | Kết quả khác nhau giữa máy cá nhân, build agent hoặc truy cập trực tiếp Nexus | So sánh request URL và response header từ nhiều điểm; thử trên build agent sạch hoặc bypass lớp trung gian có kiểm soát |

**Maximum Component Age** và **Maximum Metadata Age** không phải Not Found Cache TTL. Maximum Component Age kiểm soát khoảng thời gian Nexus có thể dùng component đã cache trước khi kiểm tra lại remote. Maximum Metadata Age kiểm soát thời gian sử dụng metadata đã cache trước khi tải metadata mới. Negative cache kiểm soát thời gian lưu kết quả không tìm thấy. Điều chỉnh một trường không nhất thiết xóa hoặc làm mới các trường còn lại.

Một dấu hiệu phân biệt hữu ích là: nếu request trực tiếp đến đường dẫn artifact qua proxy trả 404, hãy điều tra negative cache và upstream response; nếu request file cụ thể trả 200 nhưng danh sách version hoặc metadata vẫn thiếu version mới, hãy điều tra metadata age và group cache. Đừng tăng hoặc giảm tất cả TTL cùng lúc vì sẽ khó xác định thay đổi nào giải quyết vấn đề.

## 3. Quy trình chẩn đoán theo đúng request

Hãy dùng cùng một artifact path ở cả upstream và Nexus. “Artifact đã có” cần được xác nhận bằng đúng file mà client đang yêu cầu, không chỉ bằng việc nhìn thấy tên component trong giao diện hoặc tìm thấy một file có tên gần giống.

### 3.1. Xác nhận tọa độ và URL mà client thực sự yêu cầu

Ghi lại:

- Format repository: Maven, npm, Docker hay định dạng khác.
- Tên proxy repository và group repository mà client đang truy cập.
- Tọa độ hoặc định danh artifact: groupId/artifactId/version, tên package và version, hoặc image name/tag/digest.
- Đường dẫn đầy đủ, HTTP method, thời điểm request, mã phản hồi và request ID nếu có.
- Pipeline/job nào publish artifact, publish vào repository nào và thời điểm upstream xác nhận thành công.

Với Maven, phân biệt file POM, JAR và `maven-metadata.xml`. Ví dụ một version có thể có POM nhưng thiếu JAR, hoặc file JAR tồn tại trong hosted repository nhưng metadata version list chưa được cập nhật. Đường dẫn component Maven thường phản ánh groupId bằng các thư mục, tiếp theo là artifactId, version và tên file có version.

Với npm, dùng log verbose để xác định client đang lấy packument (metadata package) hay tarball `.tgz`. Package có scope còn có cách biểu diễn tên scope trong URL; hãy lấy đúng URL mà npm thực sự gửi thay vì tự dựng từ tên package. Metadata có thể đã được cache riêng trong khi tarball đã có hoặc ngược lại.

Với Docker, phân biệt request manifest/tag với request blob/layer. Kiểm tra đầy đủ image name, registry, repository path, tag hoặc digest và cơ chế path/port mapping qua reverse proxy. Manifest tồn tại không chứng minh mọi layer đã sẵn sàng; một 404 ở blob path cần được điều tra theo digest cụ thể.

### 3.2. So sánh response từ upstream và Nexus

Từ máy có thể truy cập cả hai endpoint, gửi request GET đến đúng URL upstream và đúng URL proxy. Dùng GET để kiểm tra chính xác đường tải; một số remote xử lý HEAD khác GET. Ví dụ kiểm tra HTTP response mà không in nội dung artifact:

```bash
# Kiểm tra URL upstream bằng GET, chỉ lưu header và bỏ body
curl -sS -D - -o /dev/null \
  "https://repo.example.net/path/to/component-2.4.0.pom"

# Kiểm tra cùng đường dẫn qua Nexus proxy
curl -sS -D - -o /dev/null \
  "https://nexus.example.net/repository/maven-proxy/path/to/component-2.4.0.pom"
```

Thay URL ví dụ bằng đường dẫn chính xác đã quan sát từ client. Nếu upstream yêu cầu xác thực, thực hiện kiểm tra bằng tài khoản hoặc token có quyền đọc đúng repository và bảo vệ thông tin xác thực khỏi shell history, log CI và output chia sẻ. Một lần kiểm tra từ laptop không đủ để kết luận Nexus có thể truy cập upstream: Nexus có thể chạy trong subnet khác, dùng outbound HTTP proxy khác, DNS khác hoặc bộ credential khác.

Đọc kết quả theo các trường hợp:

| Upstream | Nexus proxy | Hướng điều tra |
|---|---|---|
| `200` | `404` | Kiểm tra negative cache, request path, repository URL, routing và group cache; xác nhận đúng proxy member |
| `404` | `404` | Upstream có thể chưa công bố đúng path, sai tọa độ/version, sai repository hoặc chưa đồng bộ xong |
| `401`/`403` | `404` hoặc lỗi khác | Kiểm tra credential, quyền đọc, token hết hạn và cách upstream biểu diễn lỗi không được phép truy cập |
| `200` | `200` ở proxy trực tiếp nhưng `404` ở group | Kiểm tra thành viên group, thứ tự, routing rule, quyền truy cập và cache group |
| `200` cho artifact file | Version không xuất hiện trong metadata | Kiểm tra metadata age, định dạng metadata, group metadata và trạng thái client cache |

Nếu upstream vừa publish, hãy đợi đến khi request đúng path trả 200 từ điểm mạng mà Nexus có thể truy cập. Nhiều registry có bước cập nhật index, CDN hoặc replication nội bộ; invalidate cache trước khi upstream thật sự nhìn thấy artifact sẽ chỉ khiến Nexus request lại và có thể lưu thêm một kết quả 404 mới.

### 3.3. Kiểm tra cấu hình proxy và log Nexus

Trong Nexus Repository, mở **Settings → Repositories**, chọn đúng proxy repository rồi kiểm tra:

1. Remote storage URL có trỏ đến đúng upstream và đúng base path hay không.
2. Repository format và version policy có phù hợp không; ví dụ Maven Release, Snapshot hoặc Mixed.
3. HTTP authentication, credential, preemptive authentication (nếu upstream yêu cầu) và outbound HTTP proxy có hợp lệ không.
4. Routing rule hoặc content selector có loại trừ đường dẫn/package đó không.
5. Not Found Cache Enabled có đang bật và Not Found Cache TTL được đặt bao nhiêu phút.
6. Maximum Component Age và Maximum Metadata Age có phù hợp với nhịp publish hay không.

Đối chiếu thời điểm request trong log Nexus với log upstream. Nếu Nexus không gửi request mới đến upstream trong thời gian negative cache còn hiệu lực, đó là dấu hiệu phù hợp với negative cache. Nếu Nexus có gửi request nhưng upstream vẫn trả 404, cần điều tra remote path, quyền truy cập, replication delay hoặc lỗi ở chính upstream. Kiểm tra log mà không ghi lại password, token hoặc URL có chứa credential.

Nếu client truy cập group repository, kiểm tra group có chứa đúng proxy repository, proxy member có đang online và routing rule có cho phép component. Thử request trực tiếp đến URL proxy member trong môi trường kiểm soát để tách lỗi ở proxy khỏi lỗi tổng hợp group. Truy cập trực tiếp chỉ dùng để chẩn đoán; sau khi xác định nguyên nhân, đưa client về endpoint group được quản trị.

## 4. Xử lý negative cache đã giữ kết quả 404

Chỉ invalidate sau khi đã xác nhận artifact có thể đọc từ upstream bằng đúng path. Việc invalidate cache không publish artifact và không sửa lỗi quyền truy cập, sai URL hay upstream chưa đồng bộ.

### 4.1. Invalidate cache trong giao diện Nexus

Với người có quyền quản trị repository:

1. Mở **Settings → Repositories**.
2. Chọn proxy repository đang giữ negative cache.
3. Dùng hành động **Invalidate Cache** trong phần Repository Actions.
4. Chờ thao tác hoàn tất; sau đó request lại đúng URL artifact qua proxy.
5. Xác minh response, nội dung và checksum trước khi chạy lại pipeline.

Theo tài liệu Sonatype, Invalidate Cache xóa các mục not-found cache và làm hết hạn các giá trị component age/metadata age đã cache để metadata hiện tại được request lại từ remote ở lần truy cập tiếp theo. Thao tác này không xóa component đã tải khỏi blob store và không tải lại toàn bộ artifact ngay lập tức.

Nếu request đi qua group repository, cần xác định cache nào đang giữ dữ liệu cũ. Invalidate trên group tác động đến các thành viên group và xóa cache tổng hợp như Maven metadata. Điều này có phạm vi ảnh hưởng lớn hơn invalidate một proxy member. Ưu tiên thao tác ở đúng proxy member khi chỉ một remote path bị negative cache; invalidate group khi đã xác định group cache cũng là nguyên nhân.

### 4.2. Invalidate cache qua REST API

Nexus Repository REST API có endpoint invalidate cache cho proxy hoặc group repository:

```http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
```

Ví dụ với proxy repository tên `maven-central-proxy`, URL API sẽ là:

```text
https://nexus.example.net/service/rest/v1/repositories/maven-central-proxy/invalidate-cache
```

Gọi API bằng danh tính có quyền quản trị phù hợp. Có thể tích hợp bước này vào pipeline publish nếu tổ chức cho phép pipeline gọi API quản trị và đã giới hạn quyền theo nguyên tắc tối thiểu. Không nhúng token trực tiếp vào file cấu hình hoặc in header xác thực trong log CI. Nếu API trả lỗi, kiểm tra quyền, tên repository, phiên bản Nexus và API reference tương ứng trước khi thử lại.

### 4.3. Xác minh sau invalidate

Sau thao tác invalidate:

- Gửi lại request đến đúng proxy URL và xác nhận Nexus đã request upstream.
- Kiểm tra response là 200 và nội dung đúng artifact/version cần dùng.
- Với Maven, kiểm tra POM và binary; nếu version list chưa đổi, kiểm tra metadata riêng.
- Với npm, kiểm tra metadata package và tarball; thử cài đặt từ registry group mà pipeline sử dụng.
- Với Docker, kiểm tra manifest/tag và từng layer được pull; không chỉ xác nhận lệnh inspect thành công trên máy đã có image local.
- Chạy lại đúng job build/deploy và lưu lại thời điểm, URL, response code và checksum.

Nếu request đầu tiên sau invalidate vẫn trả 404, đừng lặp invalidate liên tục. Ghi nhận request mới đến upstream hay không. Nếu có request, xem upstream response và path; nếu không có, xác minh đã invalidate đúng repository và group member. Một lần invalidate có thể chỉ làm cache hết hạn; request tiếp theo mới thực sự kích hoạt fetch từ upstream.

## 5. Điều chỉnh TTL để giảm lỗi tái diễn

TTL nên phản ánh nhịp xuất bản và độ ổn định của upstream. Giá trị mặc định 1440 phút có thể phù hợp với proxy các repository public ít khi xuất hiện lại một artifact vừa 404. Với upstream nội bộ mà pipeline thường xuyên publish version mới, 24 giờ có thể quá dài.

| Đặc điểm upstream | Cách cân nhắc cấu hình |
|---|---|
| Registry public, dependency ít thay đổi, nhiều request tìm package không tồn tại | Giữ negative cache để hạn chế request lặp; theo dõi tỷ lệ 404 và rate limit |
| Nexus nội bộ, version mới được publish thường xuyên | Giảm Not Found Cache TTL ở proxy phục vụ kho nội bộ; phối hợp với bước invalidate sau publish khi cần sẵn sàng ngay |
| Repository test có publish/xóa artifact liên tục | TTL ngắn hơn có thể giúp phản ánh thay đổi nhanh; theo dõi tải outbound và độ trễ |
| Upstream chậm hoặc có giới hạn request nghiêm ngặt | Tránh tắt negative cache toàn bộ; xử lý thứ tự pipeline và invalidation có chọn lọc |

Tắt Not Found Cache Enabled có nghĩa Nexus phải kiểm tra upstream mỗi lần gặp request không có trong cache. Cách này có thể phù hợp với một số repository nội bộ có nhịp publish cao và upstream chịu được tải, nhưng sẽ tăng outbound traffic, độ trễ và khả năng bị rate limit. Không nên tắt negative cache đồng loạt cho mọi proxy chỉ để xử lý một artifact cụ thể.

Giảm Not Found Cache TTL chỉ rút ngắn khoảng thời gian lưu kết quả không tìm thấy. Nó không bảo đảm version mới xuất hiện tức thì nếu upstream chưa đồng bộ, metadata chưa cập nhật hoặc group repository còn giữ metadata cũ. Hãy thay đổi từng proxy có lý do rõ ràng, ghi nhận giá trị trước/sau và theo dõi số request upstream sau thay đổi.

## 6. Các tình huống riêng theo định dạng

### 6.1. Maven

Với Maven, phân biệt request đến POM/JAR cụ thể với request `maven-metadata.xml`. Một component có thể được publish nhưng metadata version list chưa phản ánh version mới. Với SNAPSHOT, metadata còn tham gia ánh xạ phiên bản SNAPSHOT logic sang tên file có timestamp/build number. Nếu artifact file trực tiếp đã tải được qua proxy nhưng Maven vẫn không chọn version mới, kiểm tra metadata age và cache ở group repository.

Một số điểm kiểm tra:

- Xác minh đúng groupId, artifactId, version, packaging/classifier và repository release/snapshot.
- Kiểm tra POM và JAR riêng; đừng kết luận component đầy đủ chỉ vì một trong hai trả 200.
- Kiểm tra `maven-metadata.xml` ở proxy member và group URL.
- Dùng tùy chọn Maven `-U` trong lần xác minh phù hợp để yêu cầu Maven kiểm tra lại metadata/dependency theo hành vi của Maven; tùy chọn này không xóa negative cache phía Nexus.
- Nếu proxy trực tiếp thấy metadata mới nhưng group không thấy, invalidate cache group sau khi đánh giá tác động.

Đối với Nexus Repository 3.90.x–3.92.x, Sonatype đã công bố một lỗi ảnh hưởng một số Maven group repository có proxy repository là thành viên trực tiếp: group có thể phục vụ merged `maven-metadata.xml` đã cache mà không recheck proxy members như mong đợi. Lỗi được ghi nhận đã sửa trong 3.93.0. Khi gặp đúng triệu chứng và phiên bản bị ảnh hưởng, cần đối chiếu release notes và kế hoạch nâng cấp; đặt metadata age của proxy về 0 không nhất thiết khắc phục cache metadata ở group.

### 6.2. npm

Với npm, xác định lỗi xảy ra khi lấy metadata package (packument) hay tarball. Dùng `npm --loglevel verbose` để xem URL mà npm gọi và mã phản hồi. Kiểm tra package scope, registry URL trong `.npmrc`, proxy repository và group repository. Có thể thử truy cập trực tiếp URL metadata/tarball qua Nexus để tách lỗi client khỏi lỗi repository.

Nếu upstream là registry nội bộ và vừa publish package, xác nhận cả metadata và tarball đã sẵn sàng trước khi invalidate cache. Sonatype lưu ý không thay đổi Remote Storage URL của npm proxy repository sau khi tạo; thay đổi URL remote có thể dẫn đến 404 khi Nexus cố truy xuất dữ liệu đã cache. Nếu cần đổi upstream URL, tạo proxy repository mới, kiểm tra trên endpoint mới rồi chuyển group/client theo quy trình thay đổi có kiểm soát.

Sonatype cũng đã ghi nhận lỗi cache metadata npm trong một số bản 3.90.x, với trường hợp stale package metadata được sửa ở bản 3.92.0. Nếu proxy trả dữ liệu khác với upstream sau khi đã invalidate, kiểm tra release notes đúng phiên bản thay vì chỉ tiếp tục giảm TTL.

### 6.3. Docker Registry

Với Docker, kiểm tra URL request theo Registry HTTP API: manifest của image/tag hoặc digest, và blob theo digest của layer. Xác minh đúng hostname/port mapping, image path, tag và Docker index được cấu hình trên proxy. Nếu manifest tồn tại ở upstream nhưng Nexus trả 404, kiểm tra đường dẫn proxy, negative cache và quyền đọc registry. Nếu manifest trả 200 nhưng một layer trả 404, điều tra riêng blob digest và trạng thái đồng bộ của upstream.

Docker daemon có thể đã lưu image local nên `docker images` không chứng minh Nexus đang phục vụ được artifact. Hãy thực hiện pull trên agent sạch hoặc kiểm tra request thực tế qua endpoint Nexus. Tránh xóa toàn bộ cache Docker trên runner đang dùng chung nếu chưa đánh giá tác động đến các workload khác.

## 7. Những nguyên nhân khác có thể giống negative cache

Một HTTP 404 từ proxy chưa đủ để kết luận negative cache. Kiểm tra các nguyên nhân sau trước khi thay đổi cấu hình:

1. **Sai tọa độ hoặc path:** khác chữ hoa/chữ thường, version, classifier, tag, digest, scope hoặc base path.
2. **Publish vào repository khác:** pipeline publish vào hosted repository A nhưng proxy lại trỏ đến repository/group B không chứa A.
3. **Upstream chưa đồng bộ:** CDN, mirror, registry index hoặc replication nội bộ chưa cập nhật tại endpoint mà Nexus truy cập.
4. **Credential hoặc quyền truy cập:** token hết hạn, thiếu quyền đọc, remote che giấu tài nguyên không được phép bằng response 404.
5. **Routing rule hoặc content selector:** đường dẫn bị chặn hoặc không được phép phân phối qua repository đó.
6. **Sai cấu hình remote URL:** URL gốc, context path hoặc repository format không khớp với upstream.
7. **Group repository:** thiếu proxy member, thứ tự thành viên, metadata merge hoặc group cache tạo ra kết quả khác với proxy trực tiếp.
8. **Cache trung gian:** reverse proxy, CDN hoặc client có thể giữ response/metadata cũ ngoài Nexus.
9. **Lỗi theo phiên bản:** một số release có lỗi riêng với cache metadata hoặc invalidation của một định dạng; kiểm tra release notes theo phiên bản đang chạy.

Hãy xác định lớp đầu tiên tạo ra 404. Nếu Nexus không gửi request đến upstream và đã có not-found cache entry, negative cache là giả thuyết mạnh. Nếu Nexus gửi request và upstream trả 404, nguyên nhân nằm ở remote path, quyền truy cập hoặc trạng thái upstream. Nếu proxy member trả 200 nhưng group trả 404 hoặc metadata cũ, điều tra group và quyền truy cập. Cách phân tầng này giúp chọn đúng hành động khắc phục.

## 8. Ngăn lỗi trong pipeline publish và build

Lỗi thường bắt nguồn từ race condition: pipeline A publish artifact, pipeline B lập tức request artifact qua proxy trước khi upstream hoàn tất cập nhật. Nếu request đầu tiên xảy ra quá sớm và nhận 404, negative cache có thể giữ lỗi lâu hơn thời gian đồng bộ của upstream.

Một luồng phát hành ổn định nên có các bước:

1. Publish artifact vào repository hosted hoặc upstream có thẩm quyền.
2. Xác nhận publish thành công và kiểm tra đúng URL artifact trực tiếp ở upstream.
3. Nếu build downstream cần dùng ngay qua proxy, gọi invalidate cache có phạm vi giới hạn trên proxy repository liên quan (và group nếu cache group cũng cần làm mới).
4. Gửi một request kiểm tra qua endpoint Nexus mà client sẽ dùng; xác nhận 200 và checksum mong đợi.
5. Chỉ sau khi bước kiểm tra đạt, cho phép pipeline downstream build hoặc deploy.

Không dùng retry dày đặc như giải pháp chính. Nếu negative cache đang còn hiệu lực, hàng chục lần retry có thể nhận cùng một 404 mà không tạo request mới đến upstream. Dùng retry có backoff cho lỗi tạm thời, nhưng cần có bước xác minh upstream và invalidate có kiểm soát khi lỗi được xác nhận là stale negative cache.

Với pipeline tự động gọi REST API invalidate cache, giới hạn quyền của token ở repository cần thiết, lưu secret trong secret manager/CI credential store, không log header xác thực và ghi audit event để truy vết. Nên có điều kiện bảo vệ để tránh invalidate liên tục khi upstream thực sự đang lỗi hoặc artifact chưa publish xong.

## 9. Runbook xử lý nhanh

Khi nhận báo cáo “artifact có ở upstream nhưng Nexus vẫn trả 404”, người trực vận hành có thể làm theo trình tự này:

| Bước | Hành động | Điều kiện chuyển bước |
|---|---|---|
| 1 | Thu thập format, repository/group, tọa độ, URL, method, thời điểm và job publish | Có một request path cụ thể để tái hiện |
| 2 | GET đúng URL upstream từ môi trường có đường mạng tương đương Nexus | Upstream trả 200 với đúng nội dung; nếu chưa, xử lý publish/replication/permission ở upstream |
| 3 | GET cùng artifact qua proxy member và group URL | Xác định lớp nào trả 404 hoặc metadata cũ |
| 4 | Kiểm tra Not Found Cache, TTL, remote URL, credential, routing và log | Xác nhận đúng proxy repository đang giữ cache |
| 5 | Invalidate cache ở proxy member; chỉ invalidate group nếu group cache liên quan | Thao tác hoàn tất và request kế tiếp được gửi lại upstream |
| 6 | Kiểm tra response 200, checksum, metadata và tải qua đúng endpoint client | Artifact đọc được qua Nexus và pipeline mẫu chạy thành công |
| 7 | Ghi nguyên nhân, thời gian ảnh hưởng và thay đổi TTL/pipeline nếu cần | Có hành động phòng ngừa và chỉ số theo dõi |

Trong quá trình xử lý, lưu bằng chứng tối thiểu gồm URL đã che thông tin nhạy cảm, status code, timestamp, repository name, cấu hình TTL trước/sau, log tương ứng và checksum. Không lưu token, password hoặc header Authorization vào ticket hay log build.

## 10. Kiểm thử và theo dõi sau khắc phục

Thực hiện bài kiểm tra trong staging trước khi thay đổi TTL hoặc quy trình publish ở production:

1. Tạo một proxy repository trỏ đến upstream thử nghiệm có thể kiểm soát.
2. Yêu cầu một path chưa tồn tại để upstream trả 404; xác nhận Nexus trả 404.
3. Publish artifact vào đúng path upstream và xác nhận trực tiếp upstream trả 200.
4. Yêu cầu lại qua proxy trước khi TTL hết hạn; quan sát liệu Nexus tiếp tục trả negative cache.
5. Invalidate cache ở proxy, request lại và xác nhận artifact được tải về.
6. Lặp lại với một group repository để kiểm tra ảnh hưởng của group cache.
7. Thử TTL ngắn hơn và theo dõi request outbound để đánh giá trade-off giữa độ mới dữ liệu và tải upstream.

Các chỉ số nên theo dõi:

- Số lượng và tỷ lệ 404 từ proxy repository theo format và repository name.
- Số request outbound đến upstream, tỷ lệ 2xx/4xx/5xx và latency.
- Thời gian từ lúc publish thành công đến lúc artifact tải được qua Nexus group.
- Số lần invalidate cache, người hoặc pipeline thực hiện và kết quả sau invalidate.
- Tỷ lệ pipeline thất bại do artifact/version không tìm thấy.
- Các cảnh báo upstream rate limit, authentication failure và replication delay.

Một tín hiệu vận hành có giá trị là “upstream đã trả 200 nhưng proxy tiếp tục trả 404”. Có thể ghi nhận thời điểm đầu tiên upstream trả 200 và thời điểm proxy trả 200 sau invalidate hoặc sau TTL; khoảng chênh lệch này phản ánh mức độ ảnh hưởng thực tế đến chuỗi build và phát hành.

## 11. Nguyên tắc cần ghi nhớ

- Negative cache ghi nhớ kết quả không tìm thấy để giảm request lặp lên upstream; nó có thể khiến artifact mới publish vẫn bị trả 404 trong TTL.
- Not Found Cache TTL được tính bằng phút; tài liệu Sonatype hiện mô tả mặc định là 1440 phút (24 giờ).
- Xác minh đúng artifact path và upstream trả 200 trước khi invalidate cache.
- Invalidate cache xóa not-found cache và làm hết hạn cache age/metadata age; request tiếp theo mới lấy dữ liệu từ remote.
- Invalidate proxy member và invalidate group có phạm vi ảnh hưởng khác nhau.
- Metadata age, component age, group cache và client cache là các cơ chế riêng; chọn đúng lớp cần xử lý.
- Giảm TTL hoặc tắt negative cache làm tăng request đến upstream; điều chỉnh có chọn lọc và đo tải.
- Đồng bộ thứ tự publish → xác minh upstream → invalidate khi cần → xác minh qua Nexus → downstream build.
- Nếu đã xử lý cache mà lỗi còn tồn tại, kiểm tra quyền, routing, remote URL, CDN, group repository và release notes của phiên bản Nexus.

## Tài liệu tham khảo

- [Sonatype - Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Not Found Cache Enabled, Not Found Cache TTL, Maximum Component Age và Maximum Metadata Age.
- [Sonatype - Repository Actions](https://help.sonatype.com/en/repository-actions.html): hành động Invalidate Cache, tác động lên not-found cache và group members.
- [Sonatype - Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API `POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache`.
- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): cách proxy repository cache nội dung từ remote repository.
- [Sonatype - Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): cấu hình Maven proxy và version policy.
- [Sonatype - Configuring npm](https://help.sonatype.com/en/configuring-npm.html): endpoint registry, package metadata và lưu ý khi thay đổi remote URL của npm proxy.
- [Sonatype - Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html): cấu hình Docker proxy, registry path và index.
- [Sonatype - Nexus Repository 3.90.0–3.90.7 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): lỗi stale npm metadata trong một số phiên bản và hướng dẫn nâng cấp.
- [Sonatype - Nexus Repository 3.91.0–3.91.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html): các vấn đề tương thích và cache metadata theo phiên bản.
