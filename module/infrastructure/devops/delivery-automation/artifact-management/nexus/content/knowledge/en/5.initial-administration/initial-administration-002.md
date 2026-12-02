# Làm quen giao diện Browse, Search và Administration trong Nexus Repository

## 1. Vì sao cần phân biệt ba khu vực này?

Trong quá trình sử dụng **Sonatype Nexus Repository 3**, người mới thường bắt đầu từ giao diện web và tìm một tệp JAR, một npm package hoặc một Docker image. Khi tìm không thấy, họ có thể nghĩ rằng artifact chưa được publish, trong khi nguyên nhân thực sự là đang xem sai repository, dùng sai bộ lọc, tài khoản không có quyền đọc hoặc proxy chưa cache nội dung từ upstream.

Giao diện Nexus giúp thực hiện ba công việc khác nhau:

- **Browse**: đi theo cấu trúc repository để xem component, asset và thông tin chi tiết của artifact.
- **Search**: tra cứu component bằng tên, định dạng, phiên bản, repository hoặc các thuộc tính khác mà chỉ mục tìm kiếm hỗ trợ.
- **Administration**: kiểm tra và quản trị repository, blob store, tài khoản, vai trò, lịch tác vụ, cleanup và các cấu hình hệ thống được cấp quyền.

Ba khu vực phục vụ các nhu cầu khác nhau trong chuỗi **build → publish → lưu trữ → kiểm tra → tiêu thụ → phát hành**. Browse và Search thường phục vụ nhu cầu điều tra hoặc tra cứu. Administration là nơi thay đổi cách dịch vụ hoạt động, nên đòi hỏi hiểu phạm vi và quyền trước khi thao tác.

Bài thuộc chương **Quản trị ban đầu** của nội dung học về Nexus: từ làm quen giao diện, xác định hosted/proxy/group repository đến bước đầu vận hành Maven, npm, Docker registry, phân quyền và hỗ trợ CI/CD.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết chức năng của Browse, Search và Administration mà không nhầm chúng với đường dẫn repository dành cho client.
2. Dùng Browse để xác định một component, xem các asset liên quan và kiểm tra repository đang chứa artifact.
3. Dùng Search và bộ lọc phù hợp để tìm artifact khi chưa biết chính xác đường dẫn.
4. Xác định nơi xem cấu hình repository, quyền, blob store, task và cleanup trong Administration.
5. Phân tích tình huống “đã publish nhưng không thấy artifact” theo chứng cứ từ UI và client.
6. Thực hiện một lượt kiểm tra ban đầu an toàn trước khi đưa Nexus cho các nhóm dùng chung.

> **Phạm vi giao diện:** tên menu, vị trí nút, bộ lọc và tính năng có thể khác giữa các phiên bản Nexus Repository 3, bản phân phối hoặc quyền tài khoản. Hãy đối chiếu với giao diện thực tế; nếu không thấy menu, kiểm tra quyền trước khi kết luận tính năng không tồn tại.

## 2. Bản đồ tổng quan giao diện

Một Nexus Repository được triển khai thường có URL giao diện như:

~~~text
https://nexus.example.internal/
~~~

Đây là **URL minh họa**; người quản trị cần công bố hostname HTTPS thật. Ở môi trường thử nghiệm cài trực tiếp, giao diện có thể nằm ở cổng ứng dụng 8081, nhưng sau reverse proxy người dùng thường truy cập HTTPS 443.

Khi mở trang web, các khu vực quan trọng thường gồm thanh điều hướng, mục tìm kiếm, vùng duyệt kho, menu quản trị và thông tin tài khoản đang đăng nhập. Trên một số phiên bản, Browse và Search nằm dưới vùng điều hướng dành cho người dùng; Administration nằm dưới biểu tượng quản trị hoặc mục riêng. Tên hiển thị chính xác nên được kiểm tra từ phiên bản đang sử dụng.

| Khu vực | Câu hỏi cần trả lời | Dữ liệu bạn thường thấy | Hành động điển hình |
| --- | --- | --- | --- |
| **Browse** | “Kho này hiện chứa những artifact nào?” | Danh sách repository, cây thư mục hoặc danh sách component/asset | Chọn kho, đi tới artifact, xem chi tiết, tải nếu có quyền |
| **Search** | “Artifact có tên/phiên bản này nằm ở đâu?” | Kết quả phù hợp bộ lọc, repository, định dạng và metadata | Lọc, tìm component, mở chi tiết, đối chiếu phiên bản |
| **Administration** | “Kho này được cấu hình và bảo vệ thế nào?” | Repository format/type, blob store, user, role, tasks, chính sách | Kiểm tra cấu hình; thay đổi nếu được ủy quyền |
| **Account / Sign in** | “Tôi đang dùng danh tính nào?” | Tên người dùng, phiên đăng nhập, tùy chọn tài khoản | Xác định quyền và đổi tài khoản khi cần |

Không nên coi một màn hình hiển thị trống là kết luận chắc chắn rằng Nexus không có dữ liệu. Một tài khoản chỉ có quyền đọc một repository có thể nhìn thấy ít nội dung hơn tài khoản quản trị.

### 2.1. Minh họa đường đi của dữ liệu và giao diện

~~~mermaid
flowchart LR
    CI["CI/CD producer"] -->|"Publish Maven/npm hoặc push Docker"| H["Hosted repository"]
    Client["Developer / build / deployment"] -->|"Resolve / pull"| G["Group repository"]
    G --> H
    G --> P["Proxy repository"]
    P --> U["Upstream registry"]
    H --> B["Blob store"]
    P --> B
    H --> M["Metadata / index"]
    P --> M
    UI1["Browse"] -->|"Duyệt nội dung kho"| M
    UI2["Search"] -->|"Lọc / tìm kiếm"| M
    UI3["Administration"] -->|"Xem và quản lý cấu hình"| A["Repository / security / tasks"]
~~~

Sơ đồ mô tả luồng logic: nội dung package được lưu trong blob store và gắn metadata phục vụ hiển thị, tra cứu. Mô hình lưu trữ, cơ sở dữ liệu và chỉ mục tìm kiếm thực tế phụ thuộc phiên bản/kiến trúc. **Màn hình Search không phải blob store**, và sửa cấu hình trong Administration có thể ảnh hưởng tới mọi consumer.

## 3. Chuẩn bị một lượt tham quan an toàn

Để học các thao tác, giả sử hệ thống thử nghiệm đã có các kho minh họa:

| Tên repository | Format | Type | Mục đích |
| --- | --- | --- | --- |
| maven-releases | maven2 | hosted | Lưu bản phát hành Maven ổn định |
| maven-snapshots | maven2 | hosted | Lưu các phiên bản Maven SNAPSHOT |
| maven-central | maven2 | proxy | Cache gói từ Maven Central |
| maven-public | maven2 | group | Điểm resolve dependency chung |
| npm-hosted | npm | hosted | Package npm nội bộ |
| npm-proxy | npm | proxy | Cache từ upstream npm |
| npm-group | npm | group | Điểm tải npm thống nhất |
| docker-hosted | docker | hosted | Image nội bộ được push lên |
| docker-group | docker | group | Điểm pull image từ các thành viên |

Không phải hệ thống nào cũng có đầy đủ các kho này. Nếu đang thực hành ở Nexus mới cài, hãy dùng những repository thực sự hiện có và ghi lại kho nào chưa được tạo.

**Tài khoản sử dụng:** ưu tiên một tài khoản đọc repository để thực hiện phần Browse/Search. Với phần Administration, chỉ quan sát bằng một tài khoản có quyền xem cấu hình phù hợp; các ví dụ tạo/xóa/sửa được trình bày để hiểu tác động, không yêu cầu thực hiện trên hệ thống đang phục vụ production.

**Ghi chép trước khi bắt đầu:**

- URL giao diện Nexus và phiên bản đang sử dụng nếu có thể xác định.
- Tên tài khoản đang đăng nhập, các repository hiển thị được.
- Một artifact đã biết có tọa độ hoặc tên chính xác, ví dụ Maven **com.example.platform:billing-client:1.4.0**.
- Tên pipeline hoặc thời điểm publish nếu cần điều tra.
- Endpoint Maven/npm/Docker client thực tế đang dùng; đừng suy từ tên menu UI.

## 4. Browse: đi từ repository tới component và asset

### 4.1. Browse giải quyết bài toán gì?

**Browse** phù hợp khi bạn biết tên repository hoặc muốn quan sát nội dung đang có trong một kho cụ thể. Chẳng hạn, bạn muốn chứng minh pipeline đã upload thư viện Java vào **maven-releases**.

Quy trình thông thường:

1. Đăng nhập vào giao diện Nexus.
2. Mở khu vực **Browse** hoặc danh sách repository có chức năng browse.
3. Chọn repository cần xem, ví dụ **maven-releases**.
4. Đi theo cấu trúc package hoặc mở component tương ứng.
5. Xem các asset và metadata liên quan; dùng chức năng tải xuống nếu được cấp quyền.
6. Đối chiếu phiên bản, đường dẫn, kích thước và định dạng với log CI.

Trong Maven, tên đường dẫn thường phản ánh tọa độ của package:

~~~text
com.example.platform:billing-client:1.4.0

com/example/platform/
  billing-client/
    1.4.0/
      billing-client-1.4.0.pom
      billing-client-1.4.0.jar
~~~

Một repository Maven có thể còn chứa các checksum, metadata, sources và Javadoc tùy cách producer publish. Giao diện có thể hiển thị dưới dạng cây, danh sách asset hoặc panel chi tiết tùy phiên bản.

### 4.2. Component khác asset như thế nào?

Đây là phân biệt quan trọng khi đọc màn hình Browse:

| Khái niệm | Ý nghĩa | Ví dụ Maven |
| --- | --- | --- |
| **Component** | Một đơn vị package/phiên bản mà Nexus quản lý theo định dạng tương ứng | billing-client phiên bản 1.4.0 |
| **Asset** | Một đối tượng nội dung cụ thể gắn với component hoặc đường dẫn trong repository | billing-client-1.4.0.jar hoặc POM |
| **Repository** | Không gian lưu và truy xuất component/asset cùng chính sách định dạng | maven-releases |
| **Blob store** | Nơi lưu byte nội dung được repository tham chiếu | File hoặc object lưu JAR/POM theo cấu hình hệ thống |

Một component có thể có nhiều asset. Với Maven, chỉ thấy JAR mà thiếu POM hoặc metadata cần thiết có thể làm consumer không resolve được như kỳ vọng. Với Docker, image, manifest, tag và layer có cách tổ chức khác Maven; không áp đặt mẫu thư mục JAR cho Docker.

Vì Nexus dùng metadata để mô tả package, cấu trúc hiển thị trong UI cũng không luôn tương đương cây thư mục vật lý trên blob store. **Không chỉnh trực tiếp file blob store** để tạo, đổi tên hoặc xóa artifact.

### 4.3. Browse các kho hosted, proxy và group

Cùng một chức năng Browse có ý nghĩa khác nhau tùy repository:

- **Hosted:** xem những artifact đã được publish hoặc upload vào kho của tổ chức.
- **Proxy:** xem các thành phần đã được Nexus tải/cache từ upstream, tùy cách hiển thị và quyền. Một gói tồn tại trên Maven Central hoặc npm registry không nhất thiết đã nằm trong proxy cache.
- **Group:** điểm nhìn kết hợp các repository thành viên, thuận tiện cho client đọc. Thành phần hiển thị qua group và cách Browse có thể phụ thuộc chức năng/phiên bản; không suy ra group có bản sao vật lý độc lập của mọi asset.

Ví dụ: Maven Central có package **org.apache.commons:commons-lang3:3.14.0**, nhưng một proxy Nexus mới chưa từng được truy vấn có thể chưa có asset tương ứng trong cache. Client Maven tải qua **maven-public** lần đầu, Nexus proxy chuyển tiếp upstream và cache theo chính sách. Sau đó Browse proxy có thể cho thấy nội dung đã cache.

### 4.4. Thông tin nên ghi khi mở chi tiết artifact

Đối với một bản release cần kiểm tra, thu thập những thông tin có sẵn:

| Thuộc tính | Câu hỏi vận hành |
| --- | --- |
| Repository và format | Đúng kho Maven/npm/Docker dự kiến chưa? |
| Component name/group/version | Có đúng tọa độ client khai báo không? |
| Assets | Có POM/JAR, tarball hoặc manifest/layer cần thiết không? |
| Asset path | Đường dẫn chính xác client sẽ tải là gì? |
| Size / timestamps | Nội dung có độ lớn và thời gian phù hợp lần publish không? |
| Checksum / digest | Có thể đối chiếu tính toàn vẹn theo cơ chế định dạng không? |
| Download link | Endpoint có nằm dưới hostname, scheme và kho đúng không? |

Không phải mọi trường đều xuất hiện trong UI ở mọi định dạng hoặc phiên bản. Khi cần bằng chứng xác thực cuối cùng, hãy kiểm tra trực tiếp với Maven/npm/Docker client và log pipeline.

## 5. Search: tra cứu khi chưa biết vị trí artifact

### 5.1. Khi nào dùng Search?

**Search** phù hợp nếu bạn biết tên, phiên bản hoặc một phần metadata nhưng không biết repository nào chứa package. Ví dụ, nhóm ứng dụng gửi thông tin:

~~~text
Không resolve được:
com.example.platform:billing-client:1.4.0
~~~

Bạn có thể tìm theo **name = billing-client**, **group = com.example.platform**, **version = 1.4.0**, rồi giới hạn format hoặc repository nếu giao diện cung cấp bộ lọc tương ứng.

Quy trình chung:

1. Mở **Search** từ khu vực điều hướng phù hợp.
2. Chọn định dạng hoặc hình thức tìm kiếm nếu phiên bản UI yêu cầu.
3. Nhập tên package hoặc các thuộc tính đã biết.
4. Thêm bộ lọc **repository**, **group**, **version**, **format** nếu có.
5. Mở kết quả phù hợp để kiểm tra component và asset.
6. So sánh với endpoint và tọa độ client thực tế sử dụng.

Bộ lọc mang tính định dạng: **groupId/artifactId** là khái niệm Maven; **scope/name** là khái niệm npm; **repository/image/tag** phục vụ cách nhận diện Docker. Tên trường trên màn hình Search có thể khác nhau. Nếu không có bộ lọc cần dùng, thử tìm đơn giản theo tên và mở chi tiết kết quả.

### 5.2. Browse và Search: lựa chọn đúng

| Tình huống | Khu vực ưu tiên | Vì sao? |
| --- | --- | --- |
| Biết chắc artifact ở maven-releases | Browse | Đi thẳng vào đúng repository và asset |
| Chỉ biết tên billing-client | Search | Tìm trong tập repository/tập chỉ mục có quyền truy cập |
| Muốn so sánh các phiên bản của một package | Search, rồi Browse chi tiết | Lọc tên trước, đối chiếu từng phiên bản |
| Kiểm tra proxy đã cache một bản cụ thể chưa | Browse proxy và kiểm tra client | Search có thể không phản ánh ngay trạng thái upstream/cache |
| Cần biết vì sao repo là hosted hay group | Administration | Đây là cấu hình, không phải thuộc tính tìm kiếm thuần túy |
| Muốn thay cleanup policy | Administration | Là thay đổi cấu hình quản trị, không thực hiện qua Search |

**Ví dụ đối chiếu:** Search cho thấy **billing-client:1.4.0** ở **maven-releases**, nhưng consumer Maven báo 404. Lúc này Search đã trả lời được câu hỏi package có hiện trong chỉ mục; bạn vẫn phải kiểm tra consumer dùng URL **maven-public** nào, group có chứa **maven-releases** hay không, quyền đọc, sai tọa độ hoặc cache Maven cục bộ.

### 5.3. Tìm kiếm không phải phép kiểm chứng cuối cùng

Có bốn điểm cần cẩn trọng:

1. **Quyền:** người dùng chỉ thấy nội dung mà vai trò của họ cho phép; cùng từ khóa có thể cho kết quả khác nhau giữa hai tài khoản.
2. **Tình trạng chỉ mục:** dữ liệu mới publish, thay đổi index hoặc tác vụ bảo trì có thể làm kết quả Search chưa phản ánh ngay những gì client tải được.
3. **Phạm vi repository:** bộ lọc quá hẹp hoặc chọn nhầm hosted/proxy/group có thể che mất kết quả.
4. **Tọa độ và định dạng:** tên gần giống chưa chắc là artifact đúng phiên bản, classifier, scope hoặc image digest mong muốn.

Khi Search không thấy gói, đừng xóa hoặc tái publish ngay. Kiểm tra trạng thái CI, URL publish, repository đích, Browse, quyền và phép thử tải cụ thể trước khi kết luận artifact bị thiếu.

### 5.4. Ví dụ tra cứu qua REST API

Ngoài UI, Nexus Repository 3 thường cung cấp REST API để tìm component và asset. Một ví dụ truy vấn minh họa:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=com.example.platform&name=billing-client&version=1.4.0
Host: nexus.example.internal
Accept: application/json
~~~

API thực tế, tham số định dạng và yêu cầu xác thực cần đối chiếu với **API documentation** của bản Nexus đang chạy. Không coi giao diện Search và REST API có cùng tất cả bộ lọc hoặc cùng cách cập nhật chỉ mục.

Phản hồi tìm kiếm có thể chứa danh sách item/asset và token phân trang. Khi viết automation, cần xử lý phân trang nếu có, giới hạn quyền của tài khoản dịch vụ và không ghi token đăng nhập vào log. Nếu muốn chỉ tải artifact, hãy dùng endpoint repository của Maven/npm/Docker thay vì tải tùy tiện qua API quản trị.

## 6. Administration: bảng điều khiển cấu hình dịch vụ

### 6.1. Mục đích và ranh giới

**Administration** là nơi người có quyền quản trị xem và thay đổi cấu hình Nexus, chẳng hạn tạo repository, sửa policy, cấp quyền, lên lịch tác vụ hoặc kiểm tra blob store. Những thay đổi ở đây có thể ảnh hưởng đến tất cả pipeline và môi trường triển khai.

Trong lượt làm quen đầu tiên, hãy ưu tiên các thao tác **đọc và ghi chú**:

- Xem danh sách repository, loại/định dạng và endpoint.
- Kiểm tra repository nào trỏ tới blob store nào.
- Quan sát nhóm người dùng và role, không cần mở secrets.
- Xem các scheduled task và thời gian chạy gần nhất.
- Xem cleanup policy nào được áp dụng cho repository nào.
- Xác định vị trí cấu hình mạng, logging và thông tin hệ thống khi có quyền.

Các nhóm chức năng có thể hiển thị khác nhau theo phiên bản và license; người dùng thiếu privilege có thể không thấy toàn bộ.

### 6.2. Repository configuration

Một đường điều hướng điển hình là vào Administration, chọn nhóm chức năng **Repository**, rồi mở danh sách **Repositories**. Tại đây, mỗi repository thường có thông tin:

| Trường | Ý nghĩa với người vận hành |
| --- | --- |
| Name | Định danh repository xuất hiện trong URL |
| Format | maven2, npm, docker... |
| Type | hosted, proxy hoặc group |
| Blob store | Vị trí logic lưu nội dung |
| Online | Repository có ở trạng thái hoạt động theo cấu hình hay không |
| Version/deployment policy | Ví dụ hosted Maven chấp nhận Release hay Snapshot và có cho redeploy không |
| Remote storage URL | Với proxy: upstream mà Nexus lấy package |
| Members / order | Với group: danh sách và thứ tự các repository thành viên |
| Cleanup policy | Quy tắc dọn nội dung nếu đã gán |
| Docker connector | Nếu là Docker: HTTP/HTTPS listener riêng theo cấu hình |

Tùy format/type mà một số trường không áp dụng. Ví dụ **remote storage URL** không có ý nghĩa như nhau cho hosted và proxy; group chú trọng tập member, còn Maven hosted có version/deployment policy.

**Tình huống thường gặp:** một nhóm khai báo Maven mirror tới **maven-public** nhưng không tải được thư viện nội bộ dù thư viện có trong **maven-releases**. Cần kiểm tra **maven-public** có chứa **maven-releases** không, và tài khoản đọc có quyền cần thiết không. Cách sửa phụ thuộc kết quả kiểm tra; không nên sao chép JAR trực tiếp vào blob store.

### 6.3. Blob stores: nơi lưu nội dung artifact

Từ Administration, mục **Blob Stores** (thường trong nhóm Repository) cho phép xem các blob store đã cấu hình và dữ liệu/dung lượng mà giao diện công bố. Với một repository hosted, payload thực như JAR, tarball hoặc Docker layer được lưu theo cơ chế blob store.

Một số nguyên tắc:

- Repository là lớp **logic và giao thức**; blob store là lớp **lưu nội dung**.
- Hai repository có thể dùng cùng blob store nếu thiết kế cho phép, nhưng không được suy ra mỗi repository có một thư mục vật lý độc lập.
- Việc xóa component khỏi repository và thu hồi dung lượng lưu trữ có thể qua các bước/tác vụ khác nhau.
- Sao lưu và khôi phục Nexus phải tính tới tính nhất quán giữa blob store và metadata/database theo tài liệu của phiên bản triển khai.

Trong lượt làm quen UI, chỉ cần ghi lại kho nào dùng blob store nào và dấu hiệu tăng dung lượng. Không xóa file blob hoặc đổi vị trí lưu để “giải phóng nhanh” khi chưa có quy trình hỗ trợ.

### 6.4. Security: users, roles, privileges

Khu vực **Security** trong Administration giúp người vận hành hiểu ai được làm gì. Nexus thường tổ chức quyền theo **privilege** và gộp vào **role**, sau đó cấp cho **user** hoặc danh tính tích hợp được hỗ trợ.

| Vai trò minh họa | Quyền cần thiết | Hành động không nên có |
| --- | --- | --- |
| Maven consumer | Đọc/browse kho Maven được cấp | Tạo/xóa artifact |
| CI publisher | Đọc dependency; publish vào hosted được giao | Ghi vào hosted của nhóm khác, thay cấu hình toàn hệ thống |
| Release maintainer | Thao tác phát hành được ủy quyền | Quyền admin không cần thiết |
| Nexus administrator | Cấu hình repository, bảo mật, bảo trì và backup | Dùng tài khoản admin làm credential cho build thông thường |

Nexus có thể tích hợp hệ thống định danh theo cơ chế, phiên bản và cấu hình tổ chức hỗ trợ. Không giả định mọi tính năng SSO/LDAP đều có sẵn trong mọi môi trường.

Một thử nghiệm quyền có ý nghĩa là đăng nhập bằng hai tài khoản **consumer** và **publisher** trong môi trường thử nghiệm: consumer thấy/tải được gói đã cho phép, nhưng không thể publish hoặc thay chính sách repository. Không kết luận chỉ bằng việc nút “Upload” có hiển thị hay không; xác minh qua phép thử client thực tế và các log liên quan.

### 6.5. System, tasks, cleanup và tình trạng vận hành

Administration còn thường cung cấp khu vực **System**, **Tasks** và các cấu hình bảo trì. Tùy phiên bản, cleanup policy có thể đặt trong nhóm repository hoặc nơi cấu hình liên quan.

Các mục đáng kiểm tra khi tiếp nhận dịch vụ:

- Có những scheduled task nào, nhiệm vụ của từng task, lần chạy gần nhất và kết quả?
- Repository nào được áp dụng **cleanup policy**, đặc biệt là snapshots, cache hoặc image cũ?
- Có chính sách giữ release phục vụ rollback hay không?
- Có thông tin phiên bản, log, cảnh báo dung lượng hoặc hệ thống giám sát ngoài UI không?
- Ai sở hữu lịch bảo trì, backup và quy trình restore test?

**Cảnh báo thực tế:** chính sách xóa/gỡ một package có thể làm hỏng build hoặc rollback của nhóm khác. Không chạy cleanup thủ công chỉ vì Browse thấy nhiều phiên bản; cần đánh giá consumer, chính sách retention và kế hoạch khôi phục trước.

## 7. Bài thực hành có hướng dẫn: lần theo một Maven release

**Bối cảnh:** một pipeline đã publish package có tọa độ:

~~~text
groupId    = com.example.platform
artifactId = billing-client
version    = 1.4.0
target     = maven-releases
~~~

Một nhóm khác cần biết package có tồn tại và có thể tải được qua **maven-public** hay không.

### Bước A — Dùng Browse

1. Vào Browse và chọn **maven-releases**.
2. Tìm nhóm **com/example/platform/billing-client/1.4.0** hoặc component tương ứng.
3. Ghi lại tên version, đường dẫn asset và sự hiện diện của POM/JAR.
4. Nếu UI cung cấp checksum, đối chiếu với kết quả publish được lưu bởi CI.
5. Ghi lại repo thực sự chứa artifact, không nhầm với group chỉ phục vụ điểm đọc.

### Bước B — Dùng Search

1. Tìm **billing-client**, sau đó giới hạn **version = 1.4.0**.
2. Nếu hỗ trợ, lọc **repository = maven-releases** và **group = com.example.platform**.
3. Mở kết quả đúng, so khớp component và asset đã ghi từ Browse.
4. Nếu Search không thấy nhưng Browse có, ghi nhận sự chênh lệch để điều tra chỉ mục/bộ lọc/quyền thay vì publish lại ngay.

### Bước C — Xác minh cấu hình trong Administration

Dùng tài khoản được phép **xem** thông tin cấu hình:

1. Kiểm tra **maven-releases** là hosted, format **maven2**, version policy phù hợp release.
2. Kiểm tra **maven-public** là group maven2 và chứa **maven-releases**.
3. Xác nhận tài khoản consumer được quyền tải qua group theo cơ chế của bản triển khai.
4. Ghi lại URL công khai của group, tránh dùng URL giao diện hoặc trang REST API.

### Bước D — Thử bằng Maven client

Cấu hình mirror Maven trỏ tới group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Trong một project consumer, khai báo dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.4.0</version>
</dependency>
~~~

Dùng Maven từ môi trường có mạng và quyền phù hợp để thực hiện build hoặc resolve dependency. Nếu repository không cho phép anonymous read, bổ sung thông tin server có ID khớp với mirror vào settings theo cơ chế secrets của môi trường; không đưa mật khẩu thật vào Git hoặc log.

**Kết quả đạt:** Browse và Search xác định đúng artifact, Administration cho thấy group đọc chứa hosted phù hợp, và Maven consumer tải thành công theo tọa độ đã công bố. Nếu bước nào thất bại, giữ lại HTTP status, endpoint, tài khoản kiểm thử và log liên quan để điều tra.

## 8. Tìm npm package và Docker image từ giao diện

Không áp dụng nguyên xi đường dẫn thư mục Maven cho các định dạng khác.

### 8.1. npm: tên, scope, version và registry

Giả sử tổ chức phát hành:

~~~text
@company/ui-kit@2.3.1
~~~

Thử trong Search bằng tên package hoặc scope nếu bộ lọc hỗ trợ, rồi mở component trong **npm-hosted**. Browse cho thấy các asset và metadata mà Nexus lưu cho package đó. Kiểm tra version **2.3.1** và repository **npm-hosted**.

Consumer npm thường cấu hình registry group:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Producer publish vào hosted:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Lệnh publish cần danh tính và quyền phù hợp; đây là ví dụ minh họa endpoint, không phải yêu cầu phát hành package trên môi trường đang vận hành. Nếu UI thấy package nhưng `npm install` lỗi, phải so sánh registry URL, scope mapping, token, group members và phiên bản package chính xác.

### 8.2. Docker: repository, image, tag và digest

Giả sử pipeline đã push image:

~~~text
registry-push.example.internal/team/billing-api:1.2.3
~~~

Trong Nexus, Docker **hosted** lưu image đã push; Docker **group** thường là điểm pull. Browse hoặc Search có thể hiển thị component/asset theo định dạng Docker và metadata phù hợp; cách biểu diễn manifest, layer và tag khác với Maven JAR.

Để kiểm chứng bằng Docker client, dùng đúng registry endpoint được cấu hình:

~~~bash
docker login registry-read.example.internal
docker pull registry-read.example.internal/team/billing-api:1.2.3
~~~

Docker Registry API sử dụng đường dẫn **/v2/** qua connector hoặc reverse proxy tương thích. Không dùng URL dạng **/repository/docker-hosted/** làm tên registry trong lệnh Docker theo cách Maven sử dụng. Cổng HTTP/HTTPS Docker connector, tên miền và chứng chỉ TLS phải được cấu hình theo kiến trúc thực tế.

Tag có thể thay đổi tùy chính sách; **digest** hỗ trợ xác định chính xác nội dung image. Nếu đang điều tra nhầm version, đối chiếu digest đã triển khai với thông tin CI và registry, không chỉ xem tên tag trong UI.

## 9. Phân biệt sự cố “không thấy artifact” theo từng lớp

Một lỗi phổ biến là gộp mọi trường hợp thành “Nexus bị thiếu gói”. Hãy phân loại:

| Hiện tượng | Nơi bắt đầu kiểm tra | Câu hỏi kế tiếp |
| --- | --- | --- |
| Không vào được UI | Mạng, DNS, TLS, reverse proxy | Hostname/port public đã đúng? |
| Vào UI được nhưng không thấy Browse/Search | Tài khoản, quyền, phiên bản UI | Người dùng có privilege cần thiết? |
| Browse không thấy repository | Quyền hoặc danh sách kho | Tên repo có thực, có online và user có quyền? |
| Search trống nhưng Browse có artifact | Bộ lọc, index, quyền, định dạng | Có lọc nhầm group/version hoặc dữ liệu Search chưa cập nhật? |
| Search thấy nhưng Maven resolve 404 | Endpoint group, members, tọa độ | Consumer dùng đúng URL và version chưa? |
| Proxy không thấy gói mới trên upstream | Cache, upstream, mạng hoặc chính sách proxy | Client đã yêu cầu đúng gói? Proxy có thể kết nối upstream? |
| npm install được nhưng publish 403 | Hosted endpoint, token và quyền | Có đang cố publish qua group không? |
| Docker UI thấy image nhưng pull 404 | Registry hostname, group member, tag/digest | Client có tới đúng Docker endpoint /v2/ không? |
| CI báo 401 | Credentials hoặc token | Bí mật có hết hạn, sai ID/mapping không? |
| CI báo 403 | Privilege trên repository | Tài khoản publisher có quyền ghi hosted đích không? |
| Release upload báo 400/409 | Version/deployment policy hoặc xung đột | Có đang ghi đè bản release bất biến? |

**Phép kiểm chứng quan trọng:** một gói **hiển thị trong UI** chưa bảo đảm mọi client đều tải được, bởi client còn phụ thuộc URL, quyền, metadata, group, network và giao thức. Ngược lại, Search không hiển thị chưa đủ chứng minh artifact đã mất khỏi hệ thống.

Khi đối chiếu log, ghi thời điểm, repository, group/name/version hoặc image:tag, loại request, trạng thái HTTP và pipeline run. Không chia sẻ header **Authorization**, token hay mật khẩu cùng log.

## 10. Các thao tác quản trị cần thận trọng trong buổi làm quen

Trong một buổi tham quan, thao tác quan sát giúp hiểu dịch vụ mà không ảnh hưởng dữ liệu. Một số nút trong Administration có tác dụng trực tiếp tới hệ thống:

| Thao tác | Tác động tiềm năng | Cách tiếp cận khi học |
| --- | --- | --- |
| Tạo/sửa repository | Thay URL, group members, upstream hoặc publish policy | Ghi cấu hình đề xuất; thử trên môi trường lab |
| Thay role/privilege | Người dùng hoặc CI mất hay có thêm quyền | Đánh giá theo nguyên tắc ít quyền nhất |
| Xóa component/asset | Consumer hoặc deployment không còn tải được bản cũ | Xác minh retention và quyền sở hữu |
| Bật cleanup policy / chạy task | Xóa nhiều artifact hoặc làm tăng tải hệ thống | Rà soát tiêu chí và lịch chạy, thử có kiểm soát |
| Đổi blob store | Ảnh hưởng nơi lưu dữ liệu và backup/restore | Theo quy trình thay đổi hạ tầng phù hợp |
| Thay proxy upstream | Kết quả resolve và cache có thể thay đổi | Kiểm tra upstream, chứng chỉ và tác động tới CI |
| Đổi Docker connector | Client push/pull có thể mất kết nối | Ghi lại port, hostname, TLS, proxy và firewall |
| Thay anonymous access | Thay khả năng tải của mọi client chưa đăng nhập | Xác định consumer, secrets và thử quyền |

Đặc biệt, **xóa component** và **xóa/cleanup blob** không phải giải pháp mặc định cho lỗi Search hoặc lỗi 404; quyết định xóa cần bằng chứng về nơi package đang được sử dụng.

## 11. Checklist kiểm tra ban đầu khi nhận bàn giao Nexus

Đây là bộ ghi chép gọn cho một người quản trị mới. Dùng các ô sau để lưu tình trạng và dẫn chứng từ giao diện thực tế:

| Hạng mục | Kết quả cần xác nhận |
| --- | --- |
| Truy cập giao diện | URL public, HTTPS/TLS, danh tính đăng nhập |
| Các repository đang có | Name, format, type và vai trò |
| Hosted/proxy/group | Group members, upstream, deployment policy |
| Browse một release Maven | Có component và các asset cần thiết |
| Search một package đã biết | Lọc đúng tên/phiên bản và mở chi tiết được |
| Maven consumer | Resolve qua group endpoint thành công |
| npm consumer/publisher (nếu có) | Registry đọc/ghi trỏ đúng group/hosted |
| Docker consumer/publisher (nếu có) | Endpoint registry, connector/hostname, quyền pull/push |
| Quản lý quyền | Consumer đọc, publisher ghi đúng kho, admin tách biệt |
| Blob store | Kho nào đang sử dụng blob store nào, dấu hiệu dung lượng |
| Cleanup và scheduled tasks | Policy đang áp dụng, lịch và kết quả chạy |
| Backup/restore | Có quy trình và bằng chứng thử khôi phục |
| Giám sát và hỗ trợ | Log/metrics/cảnh báo, nhóm liên hệ và thời gian xử lý |

Checklist là hướng dẫn tiếp nhận dịch vụ, không thay thế tài liệu cấu hình thật. Khi hoàn tất, lưu các điểm chưa xác nhận thành hạng mục cần kiểm chứng với chủ sở hữu và bằng chứng cụ thể.

## 12. Tình huống tổng hợp để tự luyện tập

**Bối cảnh:** nhóm Checkout báo không dùng được phiên bản **com.example.platform:billing-client:1.4.0**. Trên Nexus, nhóm Billing nói rằng pipeline đã publish thành công vào **maven-releases**. Một tài khoản người dùng nhìn thấy artifact trong Browse, nhưng tài khoản của Checkout tìm trên Search không ra kết quả. Checkout đang cấu hình Maven mirror tới **maven-public**.

Hãy giải quyết theo trình tự:

1. **Đối chiếu danh tính:** hai người dùng có cùng quyền đọc các repository liên quan không? Checkout có thấy các repository khác bằng cùng tài khoản?
2. **Kiểm tra Browse:** release **1.4.0** có thật trong **maven-releases**, bao gồm POM/JAR hoặc các asset cần thiết, với tọa độ chính xác không?
3. **Kiểm tra Search:** người dùng có lọc sai repository, format, tên hoặc version? Có dấu hiệu Search chưa cập nhật dữ liệu không?
4. **Kiểm tra Administration:** **maven-public** có chứa **maven-releases**? Repository có online và policy/privilege phù hợp không?
5. **Kiểm tra consumer:** Maven settings đã dùng đúng URL group, server ID và credential chưa? Có log HTTP 401, 403 hay 404?
6. **Kiểm chứng:** chạy resolve từ CI runner hoặc một môi trường sạch đại diện, ghi kết quả và phạm vi quyền thực tế.

**Kết quả mong muốn:** phân biệt được ít nhất ba giả thuyết: artifact thật sự thiếu, kết quả UI bị giới hạn bởi quyền/bộ lọc/chỉ mục, hoặc client đang truy cập sai group/endpoint. Chỉ đề xuất thay đổi cấu hình sau khi có bằng chứng.

### Câu hỏi tự đánh giá

1. Khi đã biết tên repository và muốn xem chính xác một JAR, bạn ưu tiên Browse hay Search? Vì sao?
2. Một Maven component có thể gồm những asset nào? Vì sao thiếu POM có thể làm consumer gặp vấn đề?
3. Search trả về bản **1.4.0**, nhưng Maven vẫn báo 404: bạn cần kiểm tra thêm những thông tin nào?
4. Những cấu hình nào cần tìm trong Administration để xác định **maven-public** hoạt động như group?
5. Vì sao tài khoản CI publisher không nên dùng quyền admin khi chỉ cần upload artifact?
6. Tại sao một gói trên upstream registry chưa chắc đã xuất hiện trong Browse của proxy repository?
7. Làm thế nào phân biệt Docker registry endpoint với URL repository Maven/npm khi giao diện Nexus chỉ có một hostname chính?
8. Vì sao không nên chạy cleanup hoặc xóa asset để khắc phục một kết quả Search trống?

### Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể **mở Browse để kiểm chứng một artifact**, **dùng Search với bộ lọc hợp lý**, **tìm đúng mục trong Administration để kiểm tra cấu hình và quyền**, sau đó xác minh bằng Maven/npm/Docker client trong bối cảnh thực tế. Khả năng liên kết các màn hình với đường đi artifact từ CI đến consumer là nền tảng để vận hành Nexus Repository như một dịch vụ dùng chung có kiểm soát.
