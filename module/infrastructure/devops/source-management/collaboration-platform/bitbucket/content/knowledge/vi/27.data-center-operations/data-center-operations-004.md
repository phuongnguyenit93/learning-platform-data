# Sử dụng Smart Mirroring cho nhóm làm việc phân tán

## 1. Mục tiêu và bối cảnh

Một nhóm phát triển có thể làm việc ở nhiều thành phố hoặc quốc gia, trong khi **primary Bitbucket Data Center** chỉ được triển khai tại một khu vực. Khi developer ở xa phải clone một repository nhiều gigabyte qua đường truyền WAN có độ trễ cao, thời gian chờ clone/fetch có thể làm chậm onboarding, review và CI. Nếu nhiều build agents cùng tải code từ primary, tải Git còn cạnh tranh với request web, REST API và pull request của con người.

**Smart Mirroring** cho phép tổ chức đặt một hoặc nhiều **mirror** ở gần developer/build agents. Mirror giữ bản sao các Git repositories đã chọn và tự đồng bộ thay đổi từ primary. Người dùng ở khu vực gần mirror có thể clone/fetch từ endpoint địa phương; primary vẫn là nơi quản lý giao diện Bitbucket, quyền, pull request và bản ghi chính thức của repository.

Bài thuộc chương **Vận hành Data Center** của module **COLLABORATION_BITBUCKET**. Người học đã làm quen với repository Git, phân quyền, branch, pull request, code review, merge checks, webhook, runner và bảo mật. Bài này tập trung vào cách dùng Smart Mirroring để phục vụ nhóm làm việc phân tán và giảm tải Git read traffic cho primary.

Sau bài, bạn có thể:

1. Giải thích Smart Mirroring, mirror độc lập và mirror farm.
2. Phân biệt primary, mirror node, mirror farm, load balancer và CI agent.
3. Mô tả luồng đồng bộ Git từ primary đến mirror và luồng clone/fetch/push của người dùng.
4. Hiểu vì sao authentication và authorization của mirror được ủy quyền về primary.
5. Chọn project/repository phù hợp để mirror theo khu vực và nhu cầu truy cập.
6. Xác định yêu cầu HTTPS, SSH, Git, OpenSSH, H2, local home và kết nối giữa các node.
7. Thiết lập mirror hoặc mirror farm theo các bước an toàn.
8. Cấu hình Git/CI để tải code từ mirror và ghi thay đổi về primary.
9. Theo dõi sync health bằng endpoint /status, JMX, repo hashes và webhook.
10. Xử lý lỗi đăng ký, xác thực, kết nối SSH, đồng bộ và thiếu dung lượng.
11. Đánh giá rủi ro dữ liệu, hiệu năng, chi phí và trách nhiệm vận hành của mirror.

> **Phạm vi:** Bài dành cho **Bitbucket Data Center tự quản lý**, không phải Bitbucket Cloud. Smart Mirroring cần primary có **license Data Center còn hiệu lực**. Tài liệu Smart Mirroring chuyên biệt được Atlassian công bố theo các trang version 10.5; yêu cầu nền tảng, Git/OpenSSH và compatibility matrix có thể đổi theo release. Trước khi triển khai, hãy đối chiếu đúng version primary/mirror trong **Supported platforms** và tài liệu phiên bản đích. Ví dụ hostname, project, repository, số liệu và cấu hình trong bài đều là giả định.

## 2. Smart Mirroring giải quyết vấn đề gì?

### 2.1. Vấn đề khi nhóm làm việc ở xa primary

Giả sử primary đặt tại Singapore, còn các nhóm ở Hà Nội, Tokyo và Frankfurt. Một repository lớn có lịch sử dài, nhiều nhánh và binary assets. Developer ở Frankfurt phải tải dữ liệu từ primary qua WAN; CI ở Tokyo liên tục clone repository cho mỗi build. Các luồng này có thể:

- Tăng thời gian clone/fetch và thời gian chờ pipeline.
- Dùng nhiều băng thông liên vùng.
- Tăng tải Git processing trên primary.
- Làm CI traffic cạnh tranh tài nguyên với developer đang mở PR, duyệt code hoặc sử dụng REST API.
- Khi nhiều người cùng onboarding hoặc build đồng thời, tạo ra đỉnh tải khó dự đoán.

### 2.2. Cách Smart Mirroring hoạt động

Tổ chức triển khai mirror tại khu vực cần tăng tốc. Mirror tự đồng bộ repositories đã chọn từ primary. Người dùng vẫn vào giao diện primary để tìm repository và tạo pull request; trong hộp thoại **Clone**, họ chọn mirror gần nhất từ danh sách **Clone from**.

| Hoạt động | Endpoint phục vụ | Vai trò của primary |
| --- | --- | --- |
| Mở giao diện Bitbucket, xem project/repository | Primary | Phục vụ trực tiếp. |
| Xem pull request, comment, review, merge checks | Primary | Là nguồn dữ liệu và xử lý chính. |
| Clone repository | Mirror được chọn | Cung cấp metadata/ủy quyền xác thực. |
| Fetch/pull thay đổi mới | Mirror được chọn | Gửi thay đổi để mirror đồng bộ. |
| Push commit | Primary, qua cơ chế relay/redirect của mirror nếu push URL trỏ mirror | Là nơi ghi Git refs chính thức. |
| Đồng bộ mirror | Mirror fetch từ primary | Giữ repository bản sao nhất quán. |
| CI clone source code | Mirror nếu CI được cấu hình dùng mirror | CI vẫn báo build status về primary qua tích hợp đã cấu hình. |

**Lợi ích chính:** dữ liệu Git được đọc từ vị trí gần người dùng hơn; primary tập trung phục vụ trải nghiệm cộng tác và thao tác ghi.

### 2.3. Mirror không phải primary thứ hai

Mirror là bản sao **read-only của repository data**. Nó không cung cấp giao diện quản trị/PR đầy đủ như primary, không thay thế database chính và không trở thành nơi ghi Git độc lập. Khi client push vào URL mirror, mirror chuyển yêu cầu về primary:

- Với **SSH**, mirror proxy yêu cầu và mở kết nối SSH mới tới upstream.
- Với **HTTP(S)**, mirror redirect yêu cầu tới upstream; user phải được primary cho phép.

Do đó, Smart Mirroring không phải hệ thống multi-primary Git, không phải DR độc lập và không thay thế backup. Nếu primary ngừng hoạt động, mirror có thể tiếp tục xác thực một số yêu cầu trong thời gian thông tin xác thực còn trong cache, nhưng khi cache hết hiệu lực thì mirror không thể phục vụ yêu cầu cần xác thực cho tới khi primary hoạt động lại.

## 3. Thành phần và sơ đồ kiến trúc

### 3.1. Các thành phần

| Thành phần | Chức năng |
| --- | --- |
| **Primary Bitbucket Data Center** | Lưu bản chính của repositories, quản lý users/groups/permissions, PR, branch policies và giao diện web. |
| **Standalone mirror** | Một instance mirror tại một địa điểm, đồng bộ repositories được chọn và phục vụ clone/fetch. |
| **Mirror farm** | Cluster gồm nhiều mirror nodes trong cùng farm, giúp tăng năng lực phục vụ và khả năng chịu lỗi ở khu vực đó. |
| **Mirror farm load balancer** | Cung cấp hostname chung, cân bằng HTTPS/SSH traffic và health checks cho các mirror nodes. |
| **CI/build agents** | Chạy build/test/deploy bên ngoài mirror; có thể clone/fetch từ mirror để giảm tải primary. |
| **Network/security services** | DNS, HTTPS certificates, SSH, firewall, NTP/time sync, monitoring và secret management. |

### 3.2. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    subgraph PRIMARY["Primary Bitbucket Data Center"]
      P["Primary Git repositories<br/>Users, groups, permissions<br/>PR, UI, branch policies"]
    end
    subgraph REGION_A["Mirror farm - khu vực A"]
      LB["Mirror load balancer<br/>HTTPS + SSH/TCP"]
      M1["Mirror node 1"]
      M2["Mirror node 2"]
      LB --> M1
      LB --> M2
      M1 <--> M2
    end
    subgraph REGION_B["Mirror độc lập - khu vực B"]
      M3["Standalone mirror"]
    end
    DEV_A["Developer / CI - A"]
    DEV_B["Developer / CI - B"]
    WEB["Browser / PR review"]
    P -->|"SSH sync + metadata"| M1
    P -->|"SSH sync + metadata"| M2
    P -->|"SSH sync + metadata"| M3
    DEV_A -->|"Clone / fetch"| LB
    DEV_B -->|"Clone / fetch"| M3
    DEV_A -->|"Push relay / redirect"| P
    DEV_B -->|"Push relay / redirect"| P
    WEB --> P
~~~

Sơ đồ mô tả quan hệ khái niệm. Mirror farm có cơ chế giao tiếp nội bộ giữa các node; các node trong một farm cần network peer-to-peer nhanh và không dùng chung home directory. Mirror độc lập ở khu vực khác có thể có hostname và load balancer riêng.

### 3.3. Một farm theo vùng hay nhiều mirror độc lập?

| Mô hình | Phù hợp khi | Điểm cần cân nhắc |
| --- | --- | --- |
| **Một standalone mirror** | Một nhóm ở xa, tải vừa, cần điểm clone gần. | Một mirror là một điểm phục vụ; cần giám sát và capacity riêng. |
| **Một mirror farm** | Một khu vực có nhiều developer/CI agents, clone/fetch đồng thời cao. | Cần load balancer, Hazelcast/farm communication và capacity dự phòng. |
| **Nhiều mirror/farm theo vùng** | Nhiều khu vực địa lý, network WAN khác nhau. | Mỗi vùng cần hostname/routing, project selection và vận hành riêng. |

Atlassian mô tả mirror farm như một cluster mirror phục vụ tải trong một khu vực. Farm có thể ở các vị trí khác nhau nhưng các peer trong cùng farm phải giao tiếp nhanh. Với khoảng cách WAN lớn, cân nhắc các farm riêng theo vùng thay vì ghép mọi node ở nhiều châu lục vào một farm.

## 4. Luồng đồng bộ, xác thực và Git read/write

### 4.1. Primary là nguồn dữ liệu chính

Primary giữ bản chính của repository. Khi ref thay đổi, primary thông báo cho mirror; mirror fetch nội dung cần thiết và cập nhật refs/metadata. Hệ thống có retry với exponential backoff và cơ chế **farm vet** kiểm tra consistency giữa mirror và primary.

Atlassian mô tả farm vet kiểm tra consistency định kỳ khoảng **3 phút** trong tài liệu Mirrors. Đây là cơ chế tự phục hồi nền, không phải cam kết rằng mọi commit luôn xuất hiện trên mọi mirror đúng sau 3 phút. Thời gian thực tế phụ thuộc repository size, số thay đổi, concurrency, network và tải node.

### 4.2. Authentication và authorization

Khi user clone/fetch từ mirror:

1. Git client kết nối tới mirror bằng SSH hoặc HTTPS.
2. Mirror chuyển thông tin xác thực/ủy quyền về primary.
3. Primary xác minh user/key/credential và quyền truy cập repository.
4. Mirror phục vụ dữ liệu Git nếu user được phép.

Mirror không cần tạo lại user, group hoặc permission riêng. Users, groups và permissions của primary được phản ánh trên mirrors. Điều này giúp giữ một nguồn quản lý quyền, nhưng cũng có nghĩa mirror phụ thuộc kết nối và authentication cache với primary.

### 4.3. Push được chuyển về primary

| Push transport | Hành vi |
| --- | --- |
| SSH | Mirror proxy yêu cầu và mở kết nối SSH mới trực tiếp tới primary. |
| HTTP(S) | Mirror redirect yêu cầu về upstream; user phải có quyền trên primary. |

Mirror không giữ một nhánh ghi độc lập. PR, branch restrictions, merge checks và audit chính thức vẫn nằm ở primary.

### 4.4. Khi primary tạm thời không truy cập được

Bitbucket có authentication caching cho Smart Mirroring. Khi primary down, mirror có thể phục vụ yêu cầu xác thực nếu credential đã có trong cache và cache vẫn còn hiệu lực. Khi credential không còn trong cache hoặc hết thời hạn, mirror không thể phục vụ request cần xác thực cho tới khi primary trở lại.

**Không lập kế hoạch vận hành như thể mirror có thể thay primary khi primary mất.** Hãy xem đây là khả năng giảm gián đoạn hạn chế cho một số request đã được cache, không phải DR, failover ghi hay cam kết availability cho toàn bộ chức năng.

## 5. Chọn repositories/projects để mirror

### 5.1. Chọn theo vị trí và nhu cầu

Không nhất thiết mirror mọi project. Hãy bắt đầu bằng việc thu thập:

- Nhóm nào ở xa primary và có độ trễ Git cao?
- Repository nào có dung lượng lớn, lịch sử dài hoặc clone thường xuyên?
- Project nào có nhiều CI jobs clone source liên tục?
- Repository nào có source nhạy cảm hoặc ràng buộc vị trí lưu trữ?
- Khu vực nào có network đủ ổn định tới primary và giữa mirror peers?
- Repository nào có thay đổi refs thường xuyên và yêu cầu sync freshness cao?

Một project được chọn sẽ đưa các repositories trong project vào phạm vi mirror theo cấu hình. Admin có thể chọn một số project hoặc chọn mirror tất cả project.

### 5.2. Cẩn trọng với lựa chọn mirror all

Trong giao diện **Admin → Mirrors**, có thể chọn project riêng lẻ hoặc mirror tất cả projects. Theo hướng dẫn Atlassian, nếu chọn mirror tất cả projects thì không thể quay lại chế độ chọn từng project bằng cách đổi một tùy chọn; muốn đổi phải xóa mirror và cài đặt lại.

Vì vậy:

1. Thử với một project đại diện.
2. Đo thời gian sync, clone/fetch và tải storage.
3. Kiểm tra phân loại dữ liệu và quyền truy cập.
4. Mở rộng theo project khi đã rõ nhu cầu.
5. Chỉ chọn mirror all khi đã được data owners và security owners phê duyệt.

### 5.3. Không mirror server Git bất kỳ

Smart Mirroring chỉ mirror repositories từ một **primary Bitbucket Data Center**. Không thể dùng nó để mirror trực tiếp Git repositories từ GitHub, GitLab hoặc một server Git không phải Bitbucket. Với nhu cầu đó, cần đánh giá công cụ migration/mirroring khác và quản lý riêng quyền, lịch đồng bộ, conflict và data provenance.

## 6. Yêu cầu trước khi triển khai

### 6.1. License và version

- Primary phải có **Bitbucket Data Center license hợp lệ, còn hiệu lực và up-to-date**.
- Primary không bắt buộc phải là cluster nhiều application nodes; một instance Data Center single-node vẫn có thể dùng Smart Mirroring nếu license và yêu cầu khác đáp ứng.
- Mirror không cần một Data Center license riêng theo FAQ của Atlassian; license hợp lệ được kiểm tra ở primary.
- Primary và mirror phải dùng các version được hỗ trợ và nằm trong compatibility matrix.

Tài liệu Smart Mirroring liệt kê các ràng buộc version theo từng thế hệ, ví dụ mirror 6.7+ không thể trỏ tới primary cũ hơn 6.7; mirror 8.13+ không thể trỏ tới primary cũ hơn 8.13; mirror 9.0+ không thể trỏ tới primary cũ hơn 9.0. Đây là ngưỡng trong bảng tài liệu hiện hành, không phải lời khuyên chọn version tùy ý. Kiểm tra compatibility matrix đúng release trước khi nâng primary hoặc mirror.

### 6.2. HTTPS và SSH là yêu cầu bắt buộc

Primary và tất cả mirrors phải có **HTTPS với chứng thư TLS hợp lệ** được CA tin cậy ký và chưa hết hạn. Setup wizard không cho tiếp tục nếu primary hoặc mirror thiếu cấu hình HTTPS hợp lệ.

Primary phải bật **SSH access to Git repositories**, vì mirror đồng bộ Git từ primary qua SSH; không thể thay luồng đồng bộ này bằng HTTP/HTTPS.

### 6.3. Cổng và luồng network

| Nguồn | Đích | Cổng mặc định | Mục đích |
| --- | --- | ---: | --- |
| Mirror node | Primary | TCP 443 | HTTPS/API/metadata và các kết nối bảo mật. |
| Mirror node | Primary | TCP 7999 | SSH Git sync từ upstream. |
| Primary | Mirror node / farm load balancer | TCP 443 | Kết nối HTTPS tới mirror. |
| Developer/CI | Mirror endpoint | TCP 443 | Clone/fetch HTTPS. |
| Developer/CI | Mirror endpoint | TCP 7999 | Clone/fetch SSH nếu SSH được bật qua LB. |
| Farm node | Farm node peers | Theo cấu hình cluster | Hazelcast/farm communication nội bộ. |

Các cổng trên là mặc định tham khảo từ hướng dẫn cài đặt; kiểm tra cấu hình SSH/HTTPS và port thực tế. Firewall chỉ cho phép đúng nguồn/đích cần thiết. Không mở SSH sync hoặc peer communication ra Internet chỉ để “dễ kết nối”.

### 6.4. Git, OpenSSH và database trên mirror

- Tài liệu mirror farm nêu Git tối thiểu **2.11.1**; nhưng platform matrix của version đích có thể yêu cầu Git mới hơn, vì vậy dùng phiên bản được hỗ trợ cho release đó.
- Mirror cần OpenSSH client để fetch từ primary. Với Bitbucket 7.9+, tài liệu yêu cầu OpenSSH **7.2 trở lên** để tránh lỗi sync repository.
- Mỗi mirror dùng **internal H2 database** theo thiết kế; không cấu hình external database cho mirror. Atlassian cảnh báo dùng external database sẽ làm giảm hiệu năng đáng kể.
- Mirror cần đủ CPU, RAM, disk I/O và network để xử lý tải peak. Không dùng mirror host quá nhỏ chỉ vì nó không chạy PR UI.

### 6.5. Storage và thời gian

- Mỗi mirror là một Bitbucket instance riêng, có home riêng.
- Không chia sẻ mirror home với primary, mirror khác hoặc node khác trong cùng farm.
- Ưu tiên local disk cho home của từng mirror node thay vì shared NFS.
- Không dùng ephemeral storage nếu không có quy trình rebuild; nếu mất toàn bộ dữ liệu local, mirror có thể mất authentication với primary và phải cài đặt lại.
- Đồng bộ đồng hồ primary/mirrors/farm nodes bằng NTP hoặc cơ chế tương đương. JWT và các giao dịch bảo mật có thể lỗi khi clock skew.

## 7. Cài đặt một standalone mirror

Các bước dưới đây là quy trình khái niệm theo tài liệu Atlassian. Chỉ chạy trong môi trường đã được cấp phép, có change window và quyền quản trị.

### 7.1. Chuẩn bị

1. Xác nhận primary đang chạy Bitbucket Data Center và license hợp lệ.
2. Xác nhận primary và mirror có HTTPS certificate hợp lệ.
3. Bật SSH access trên primary.
4. Mở luồng mirror → primary HTTPS/SSH và primary → mirror HTTPS.
5. Cấp local storage, CPU/RAM và OpenSSH/Git phù hợp.
6. Chọn hostname/DNS mirror ổn định và có thể truy cập từ primary cũng như developer ở vùng mục tiêu.
7. Chọn project pilot cần mirror.

### 7.2. Cài mirror

Dùng installer Bitbucket và chọn **Install a new mirror**. Nếu cài từ archive, dừng trước khi khởi động và đặt chế độ mirror trong file cấu hình:

~~~properties
application.mode=mirror
~~~

Đường dẫn cấu hình thường là BITBUCKET_HOME/shared/bitbucket.properties của mirror. Không dùng chung BITBUCKET_HOME với primary hoặc mirror khác.

### 7.3. Cấu hình HTTPS và khởi động

1. Cài certificate cho mirror tại reverse proxy hoặc Tomcat theo hướng dẫn bảo mật.
2. Bắt buộc secure access/HTTPS.
3. Xác nhận primary cũng dùng HTTPS với CA hợp lệ.
4. Khởi động dịch vụ Bitbucket mirror theo hướng dẫn của hệ điều hành.
5. Mở URL HTTPS đầy đủ của mirror trong browser để chạy setup wizard.

### 7.4. Khai báo thông tin mirror

Setup wizard yêu cầu:

| Trường | Ý nghĩa |
| --- | --- |
| **Mirror name** | Tên dễ nhận biết, ví dụ Hanoi Engineering Mirror. |
| **Mirror base URL** | URL public/internal mà người dùng và primary dùng để truy cập mirror. |
| **Primary server URL** | URL HTTPS của primary Bitbucket Data Center. |

**Mirror base URL được chốt khi submit setup wizard và không thể sửa trực tiếp sau đó.** Kiểm tra DNS, hostname, certificate và khả năng primary reach URL trước khi submit. Nếu nhập sai, tài liệu hướng dẫn phải dừng mirror, xóa home directory và cài đặt lại; đây là thay đổi có tính phá hủy dữ liệu mirror local.

Với cài đặt tự động, có thể cung cấp các thuộc tính ban đầu trong BITBUCKET_HOME/shared/bitbucket.properties:

~~~properties
application.mode=mirror
setup.displayName=Hanoi Engineering Mirror
setup.baseUrl=https://mirror-hanoi.example.internal
plugin.mirroring.upstream.url=https://bitbucket-primary.example.internal
plugin.mirroring.upstream.type=server
~~~

Các thuộc tính setup chỉ áp dụng trong lần khởi tạo đầu tiên của mirror mới; không dùng để đổi hostname sau khi mirror đã cấu hình.

### 7.5. Authorize mirror trên primary

1. Sau khi setup mirror, hệ thống hướng dẫn admin đăng nhập vào primary.
2. Trên primary, vào **Admin → Mirrors**.
3. Xác minh mirror/farm ID hiển thị trên trang primary khớp với ID tại base URL của mirror.
4. Chỉ authorize mirror được quản trị bởi tổ chức và đã qua security review.
5. Chọn project cần mirror.
6. Theo dõi trạng thái đồng bộ đến khi repository có thể được chọn trong Clone dropdown.

Mirror được authorize có quan hệ tin cậy với primary và lưu bản sao các project/repository được chọn. Hãy quản lý mirror với tiêu chuẩn bảo mật tương đương primary.

## 8. Cài đặt mirror farm

### 8.1. Khi nào cần farm?

Một standalone mirror phù hợp khi tải vừa và chỉ cần một endpoint gần developer. Một farm dùng nhiều mirror nodes phía sau load balancer để phục vụ tải clone/fetch lớn, đặc biệt khi nhiều CI agents hoạt động đồng thời trong một khu vực.

### 8.2. Yêu cầu riêng của farm

- Một **load balancer chuyên dụng cho mỗi mirror farm**.
- Một hostname chung cho farm; cấu hình mirror và load balancer phải cùng hostname.
- HTTPS certificate hợp lệ trên endpoint farm.
- Load balancer hỗ trợ HTTPS cho web traffic và TCP cho SSH traffic.
- Các mirror nodes trong cùng farm giao tiếp nhanh với nhau.
- Mỗi node có home directory riêng trên local disk; không dùng shared NFS/home giữa farm nodes.
- Các node dùng Hazelcast/farm communication theo hướng dẫn cluster.
- Mirror farm cần đủ CPU/RAM/disk I/O và network cho peak load.

Load balancer có thể dùng session affinity bằng cookie BITBUCKETSESSIONID; tài liệu cũng nêu lựa chọn cấu hình hazelcast.http.sessions=replicated để không cần sticky sessions. Chọn một cơ chế phù hợp với version và kiểm tra trên staging.

### 8.3. Cấu hình node đầu tiên

Cài Bitbucket trên node đầu và chọn **Install a new mirror**. Trước khi start, cấu hình các thuộc tính ban đầu:

~~~properties
application.mode=mirror
setup.displayName=Europe Mirror Farm
setup.baseUrl=https://mirror-eu.example.internal
plugin.mirroring.upstream.url=https://bitbucket-primary.example.internal
~~~

Sau đó cấu hình Hazelcast để các mirror nodes trong farm có thể tìm thấy và giao tiếp với nhau. Dùng hướng dẫn cài đặt cluster đúng version; không tự đoán multicast, discovery hoặc port.

### 8.4. Thêm node tiếp theo

1. Cài một mirror mới trên host khác.
2. Dùng cùng farm display name, base URL và upstream URL.
3. Cấu hình node tham gia đúng Hazelcast/farm cluster.
4. Dùng local home riêng.
5. Khởi động node.
6. Xác minh node đã gia nhập farm và load balancer health check nhận node.

Nếu properties không khớp, node có thể không gia nhập farm hiện tại hoặc tạo một farm khác. Nếu chuyển một standalone mirror thành farm node, Atlassian yêu cầu xóa mirror cũ trước rồi cài lại dưới dạng farm node.

### 8.5. Authorize farm và chọn project

Khi farm được cài đặt, một request được gửi tới primary. Vào **Admin → Mirrors**, xác minh farm ID rồi **Authorize**. Sau đó chọn project hoặc mirror tất cả project.

**Không chọn mirror all trong pilot** nếu tổ chức chưa quyết định chính sách data scope. Lựa chọn mirror tất cả project không thể chuyển lại thành chọn từng project nếu không xóa và cài lại mirror/farm.

## 9. Developer clone/fetch từ mirror

### 9.1. Chọn mirror trong giao diện

1. Mở repository trên giao diện primary Bitbucket Data Center.
2. Nhấn **Clone**.
3. Trong **Clone from**, chọn mirror gần nhất hoặc phù hợp với khu vực.
4. Chọn SSH hoặc HTTPS.
5. Sao chép URL được hiển thị và dùng Git/Sourcetree/client tương thích để clone.

Ví dụ SSH URL giả định:

~~~bash
git clone ssh://git@mirror-hanoi.example.internal:7999/PROJ/checkout-api.git
~~~

Ví dụ HTTPS URL giả định:

~~~bash
git clone https://mirror-hanoi.example.internal/scm/proj/checkout-api.git
~~~

Đường dẫn thực tế phải lấy từ nút Clone của repository; không tự ghép URL theo ví dụ nếu base URL, context path hoặc SSH port của tổ chức khác.

### 9.2. Fetch từ mirror và push về primary

Mirror phục vụ clone/fetch. Khi push, Smart Mirroring chuyển yêu cầu về primary. Có hai cách vận hành:

**Cách 1 — Push qua URL mirror:** Bitbucket relay SSH push tới primary hoặc redirect HTTP(S) push tới upstream theo protocol. User vẫn phải được primary cho phép.

**Cách 2 — Đặt push URL tường minh về primary:** Nếu quy trình của nhóm yêu cầu nhìn rõ read/write endpoint, có thể giữ fetch URL ở mirror và đặt push URL về primary:

~~~bash
# Kiểm tra remote hiện tại
git remote -v

# Fetch vẫn dùng URL mirror đã clone
# Chỉ thay URL dùng cho push thành URL primary lấy từ Clone dialog của primary
git remote set-url --push origin ssh://git@bitbucket-primary.example.internal:7999/PROJ/checkout-api.git

# Kiểm tra lại hai đường URL
git remote -v
~~~

Sau khi cấu hình, origin có thể hiển thị URL fetch và URL push khác nhau. Điều này làm rõ dữ liệu được đọc từ mirror và ghi về primary.

### 9.3. Xác minh clone/fetch

Trong repo lab:

~~~bash
git remote -v
git ls-remote origin
git fetch origin
git branch -r
~~~

So sánh refs của primary và mirror trong cùng khoảng thời gian. Nếu primary vừa nhận commit mới, cần chờ mirror sync hoàn tất trước khi kết luận mirror bị lệch.

## 10. Dùng Smart Mirroring cho CI/CD

### 10.1. Chuyển tải clone/fetch sang mirror

CI thường clone/fetch repository trong mỗi build. Khi nhiều agents cùng clone một repo lớn, mirror farm có thể hấp thụ Git read traffic và giảm tải cho primary.

Ví dụ:

~~~text
Jenkins agent ở Hà Nội
  -> Git clone/fetch từ mirror-hanoi
  -> Chạy build/test trong Jenkins agent
  -> Gửi build status về primary Bitbucket
  -> Pull request và reviewer vẫn làm việc trên primary
~~~

Mirror không phải build runner. Jenkins/Bamboo/CI engine vẫn chịu trách nhiệm thực thi pipeline, quản lý artifacts, credentials và deploy.

### 10.2. Tổ chức CI theo khu vực

- Cấu hình CI agent dùng clone URL của mirror phù hợp.
- Tránh để agent ở một vùng vô tình clone qua mirror ở vùng xa.
- Theo dõi concurrency, sync lag và disk I/O của mirror farm.
- Tách clone/fetch load khỏi push/release operations.
- Nếu build cần commit/tag, gửi write operations tới primary theo policy.
- Dùng webhook **mirror synchronized** nếu muốn trigger job khi repository đã được đồng bộ lên mirror.

### 10.3. Không build trên dữ liệu chưa đồng bộ

Một job cần source mới nhất phải xác định rõ revision/commit SHA và trạng thái mirror. Nếu pipeline được trigger ngay sau push nhưng mirror chưa đồng bộ, job có thể clone thấy revision cũ. Có thể dùng:

1. Mirror synchronized webhook/event theo tài liệu.
2. Build status/revision correlation bằng commit SHA.
3. Retry có giới hạn nếu SHA chưa xuất hiện.
4. Fallback có kiểm soát sang primary cho build cần tính freshness tuyệt đối.

Không dùng một delay cố định như sleep 30 giây làm cơ chế đồng bộ chính; thời gian sync phụ thuộc kích thước repo và tải.

## 11. Git LFS và giới hạn chức năng

### 11.1. Git LFS

Smart Mirroring hỗ trợ Git LFS. Khi một LFS object lần đầu được yêu cầu từ mirror, object được stream tới user và cache tại mirror cho các lần tải sau. Điều này cân bằng hiệu năng và dung lượng: file được yêu cầu thường xuyên sẽ nhanh hơn, còn lịch sử LFS ít dùng không nhất thiết phải đồng bộ chủ động toàn bộ.

Vì vậy, khi sizing storage:

- Tính repository Git data được mirror.
- Tính thêm cache LFS có thể tăng theo nhu cầu.
- Theo dõi disk usage/eviction policy theo cấu hình được hỗ trợ.
- Không giả định mọi LFS object lịch sử đã có sẵn tại mirror ngay sau initial sync.

### 11.2. Những gì mirror không cung cấp

| Chức năng | Nơi thực hiện |
| --- | --- |
| Web UI, project/repository administration | Primary |
| Pull request, comments, approvals, merge checks | Primary |
| Branch permissions và quản lý user/group | Primary |
| Git clone/fetch read traffic | Mirror |
| Push commit/tag | Primary, có thể qua relay/redirect từ mirror |
| Marketplace apps | Không cài app trên mirror; app chạy trên primary nếu được hỗ trợ |
| CI build/test/deploy | Bamboo/Jenkins/CI service riêng |
| Artifact storage và release metadata | CI/artifact system hoặc primary integration theo thiết kế |
| Backup/DR của primary | Backup/DR platform riêng |

Mirror không có giao diện PR và không thay thế toàn bộ database/application state của primary.

### 11.3. Không dùng Smart Mirroring để mirror nguồn Git khác

Smart Mirroring không mirror trực tiếp repositories từ non-Bitbucket servers. Nếu cần đồng bộ GitHub/GitLab/other Git server, dùng migration hoặc mirroring solution phù hợp, không cấu hình upstream URL trỏ tới server Git tùy ý.

## 12. Monitoring và xác minh consistency

### 12.1. Theo dõi trạng thái tổng thể

Giám sát mirror farm ở ít nhất bốn lớp:

1. **Node health:** application đang chạy, node gia nhập farm, load balancer backend healthy.
2. **Sync health:** thời gian incremental/snapshot sync, queue/backlog, repository consistency.
3. **Resource health:** CPU, memory, disk space, I/O, network throughput và latency.
4. **User experience:** clone/fetch duration, authentication failures, CI queue time và mirror fallback.

### 12.2. /status endpoint

Load balancer có thể gọi /status để kiểm tra trạng thái mirror node. Theo tài liệu monitoring:

- HTTP 200 được trả về khi node ở trạng thái SYNCHRONIZED.
- Nếu không có node nào SYNCHRONIZED, mặc định endpoint cũng có thể trả 200 cho các trạng thái BOOTSTRAPPED, BOOTSTRAPPING hoặc METADATA_SYNCHRONIZED.
- Có thể cấu hình plugin.mirroring.strict.hosting.status=true để chỉ trả 200 khi node ở trạng thái SYNCHRONIZED.

**Dùng strict status có chủ ý:** Atlassian lưu ý cần bảo đảm ít nhất một mirror node luôn có thể truy cập từ upstream. Cấu hình load balancer chỉ dựa vào 200/503 mà không hiểu trạng thái có thể loại nhầm node đang bootstrap hoặc làm farm khó khởi tạo.

Các trạng thái thường gặp:

| State | Ý nghĩa |
| --- | --- |
| STARTING | Bitbucket application đang khởi động. |
| STOPPING | Application đang dừng. |
| BOOTSTRAPPING | Thành phần mirror đã khởi động. |
| BOOTSTRAPPED | Mirror đã gia nhập cluster; có thể đang chờ admin authorize lần đầu. |
| METADATA_SYNCHRONIZED | Metadata project/repository đã đồng bộ và Git repository sync đã bắt đầu. |
| SYNCHRONIZED | Tập repositories ban đầu được cấu hình cho farm đã đồng bộ. |
| ERROR | Lỗi khi khởi động node. |

Ví dụ response minh họa:

~~~json
{
  "state": "SYNCHRONIZED",
  "nodeCount": "3"
}
~~~

Lưu ý: trạng thái SYNCHRONIZED biểu thị tập project/repository ban đầu đã được đồng bộ; nếu sau đó thêm project/repository mới, không nên chỉ dựa vào trạng thái này để khẳng định mọi repository mới đã hoàn tất. Dùng event, sync metrics và repo-hash checks để xác minh.

### 12.3. JMX metrics

Atlassian khuyến nghị theo dõi các chỉ số:

- Hosting tickets trên mirror nodes.
- Mirror hosting tickets trên primary.
- Incremental sync time.
- Snapshot sync time.
- Disk space, CPU và memory.

Các timer/counter giúp phân biệt:

- Repository sync chậm từ primary sang farm.
- Ref changes phân phối giữa các mirror nodes chậm.
- Farm operations thất bại hoặc timeout.
- Metadata project/repository đồng bộ chậm.
- Farm vet mất nhiều thời gian để phát hiện và sửa inconsistency.

JMX remote access phải được bảo vệ bằng network restrictions, authentication và TLS theo chính sách monitoring; không mở JMX ra Internet.

### 12.4. Repo hashes và consistency

Primary và mirror cung cấp endpoint:

~~~text
GET /rest/mirroring/latest/repo-hashes
GET /rest/mirroring/latest/repo-hashes/content
GET /rest/mirroring/latest/repo-hashes/metadata
~~~

Endpoint trả các hash cho từng repository:

- **content hash:** digest của Git repository content.
- **metadata hash:** digest của metadata Bitbucket liên quan repository, ví dụ tên repository.

Khi đối chiếu, chỉ so sánh các project/repository nằm trong phạm vi mirror. Thứ tự các phần tử JSON có thể khác nhau, nên cần sort theo project/repository ID trước khi diff. Endpoint này cũng là nền tảng cho cơ chế farm vet tự phát hiện/sửa một số inconsistency, ví dụ event sync bị bỏ lỡ.

Không gọi endpoint repo-hashes liên tục trên production chỉ để tạo dashboard nếu chưa đánh giá tải; việc tính content hash có thể cần xử lý tất cả repositories và mất thời gian trên instance lớn.

### 12.5. Mirror synchronized webhook

Webhook **mirror synchronized** có thể kích hoạt build ngay khi repository đã đồng bộ xong lên mirror, đồng thời là tín hiệu monitoring cho repository trong farm. Khi sử dụng:

- Kiểm tra event payload và repository/commit SHA.
- Đảm bảo receiver xác minh nguồn event theo cơ chế bảo mật đã cấu hình.
- Thiết kế idempotency để retry không tạo nhiều build trùng.
- Không coi webhook delivery thành công là bằng chứng build đã chạy xong.
- Ghi lại thời điểm event, thời điểm clone và SHA mà build thực sự sử dụng.

## 13. Bảo mật và quản trị dữ liệu mirror

### 13.1. Mirror chứa source code thật

Mirror chứa bản sao các repositories đã chọn. Dù chỉ phục vụ clone/fetch, dữ liệu này vẫn có thể gồm source private, cấu hình, lịch sử commit, file nhạy cảm và Git LFS content được cache. Hãy áp dụng cùng mức kiểm soát như primary:

- Mã hóa ổ đĩa/storage theo chính sách tổ chức.
- Giới hạn quyền quản trị OS, Bitbucket và load balancer.
- Bảo vệ TLS certificate và private key.
- Giới hạn SSH/HTTPS ingress/egress theo network policy.
- Patch OS, Git, OpenSSH, Java và Bitbucket theo supported platforms.
- Giám sát đăng nhập, network access, disk và admin actions.
- Không đặt mirror trên host dùng chung với workload không tin cậy.

### 13.2. Trust giữa primary và mirror

Mirror được admin authorize trên primary. Farm được authorize có quan hệ tin cậy để truy cập các project/repository trong primary theo cơ chế Smart Mirroring; admin chọn project scope được mirror sau đó. Chỉ authorize farm/instance mà tổ chức kiểm soát.

Vì auth/permissions được delegate về primary:

- Thay đổi user/group/permission trên primary được áp dụng cho mirror.
- Mirror không có hệ user management độc lập để admin nới quyền cho nhanh.
- Không cấp quyền truy cập mirror trực tiếp cho mọi mạng chỉ vì mirror không có web UI.
- User vẫn cần quyền phù hợp trên primary để clone/fetch repository private.

### 13.3. HTTPS và SSH

- HTTPS phải dùng certificate hợp lệ, được CA tin cậy ký và chưa hết hạn.
- SSH phải được bật trên primary để mirror fetch/sync.
- Mở SSH 7999 từ mirror tới primary nếu dùng port mặc định; giới hạn source IP của mirror.
- Primary cần HTTPS reachability tới mirror.
- Với farm, load balancer phải bảo vệ HTTPS và TCP/SSH đúng cấu hình.
- Không tắt TLS validation, không dùng self-signed certificate không được trust chain chấp nhận để né lỗi setup.

### 13.4. Dữ liệu local và ephemeral storage

Mirror không chia sẻ filesystem hoặc database với primary. Mỗi mirror/farm node lưu dữ liệu riêng. Nếu dùng ephemeral storage và mất toàn bộ local data, mirror có thể mất authentication với primary và phải cài đặt lại. Vì vậy:

- Dùng persistent local disk phù hợp.
- Có quy trình reinstall/re-authorize/re-sync khi node mất dữ liệu.
- Bảo vệ mirror home và backup/configuration theo chính sách.
- Không copy home directory từ một mirror sang node khác để nhân bản farm nếu không theo quy trình được Atlassian hỗ trợ.
- Khi loại bỏ mirror, revoke/remove đúng trên primary và xóa dữ liệu local theo data-retention policy.

### 13.5. Rủi ro khi mirror all

Chọn mirror all có thể đưa source code của nhiều bộ phận tới khu vực mà tổ chức chưa từng lưu trữ dữ liệu. Trước khi mở rộng:

1. Phân loại repositories theo sensitivity/data residency.
2. Xác định vùng pháp lý và nhà cung cấp hạ tầng lưu mirror.
3. Kiểm tra ai có quyền truy cập host, storage và backup của mirror.
4. Xem xét Git LFS objects được cache ở đâu.
5. Phê duyệt project selection với data owners/security.
6. Ghi rõ thời gian lưu và quy trình xóa dữ liệu khi decommission.

## 14. Capacity planning và hiệu năng

### 14.1. Ước lượng tải

Thu thập dữ liệu trước khi cấp node:

- Tổng dung lượng Git repositories được chọn.
- Tốc độ tăng trưởng và số object/ref thay đổi.
- Số developer đồng thời clone/fetch.
- Số CI agents và build concurrency.
- Kích thước packfile và tỷ lệ fetch incremental/full clone.
- Tần suất Git LFS object được yêu cầu.
- Băng thông/latency giữa mirror-primary và giữa các farm nodes.
- CPU, RAM, disk IOPS và network của mirror host.

Không dùng số người dùng Bitbucket làm biến duy nhất để sizing. 100 CI agents clone đồng thời có thể tạo tải khác hoàn toàn 100 developer chỉ fetch vài lần mỗi ngày.

### 14.2. Ưu tiên vị trí mirror

Một mirror có giá trị khi đường truyền từ người dùng đến mirror tốt hơn đáng kể so với đường truyền đến primary. Đánh giá:

- RTT/latency, packet loss và throughput giữa developer/CI với mirror.
- RTT/throughput từ mirror về primary cho sync.
- Network peer latency giữa các node trong cùng farm.
- DNS resolution và routing của hostname mirror.
- Khả năng failover của load balancer trong vùng.

Không đặt mirror ở vị trí gần primary nhưng xa người dùng mục tiêu; mục tiêu là giảm thời gian Git read của nhóm phân tán.

### 14.3. Kích thước storage

Mirror cần lưu repository data của các project được chọn và cache LFS khi có request. Lập budget gồm:

- Git repository data hiện tại.
- Tăng trưởng theo thời gian và thay đổi lịch sử.
- Cache LFS theo mức sử dụng.
- Dung lượng tạm cho snapshot/incremental sync.
- Headroom để rebuild/resync khi lỗi.
- Log retention và operating system.

Trong farm, mỗi node có local storage riêng theo thiết kế. Không giả định các node chia sẻ một disk pool; tính dung lượng và IOPS cho từng node theo cơ chế replication/farm.

### 14.4. Tối ưu có kiểm soát

- Dùng mirror farm để scale ngang tải clone/fetch.
- Chọn project scope hợp lý thay vì mirror toàn bộ khi không cần.
- Đặt CI agents ở gần mirror và dùng clone URL đúng vùng.
- Theo dõi incremental/snapshot sync latency và queue.
- Không thay đổi plugin.mirroring properties tùy tiện; thay đổi concurrency/interval có thể tăng CPU, SCM load trên primary và tải mạng.
- Thử mọi thay đổi cấu hình trong staging trước khi rollout.

## 15. Vận hành, nâng cấp và thay đổi

### 15.1. Daily checks

- Kiểm tra mirror/farm nodes đã online và load balancer health.
- Theo dõi /status và trạng thái SYNCHRONIZED.
- Kiểm tra sync latency, snapshot/incremental queue và JMX.
- Theo dõi CPU, memory, disk, IOPS và network.
- So sánh clone/fetch duration ở vùng có mirror.
- Kiểm tra lỗi auth/SSH/TLS và webhook synchronized.
- Theo dõi primary load trước/sau khi chuyển CI traffic.

### 15.2. Thêm project hoặc repository

Khi thêm project vào scope:

1. Admin thêm project trong **Admin → Mirrors**.
2. Mirror nhận metadata và bắt đầu sync Git repositories.
3. Theo dõi queue và trạng thái sync cho project mới.
4. Xác minh Clone dropdown hiển thị mirror.
5. Thử clone/fetch bằng user có quyền và xác minh commit SHA.
6. Cập nhật CI agents/routing nếu cần.

Không chỉ dựa vào trạng thái SYNCHRONIZED ban đầu vì trạng thái đó không nhất thiết phản ánh tất cả project mới được thêm sau đó.

### 15.3. Nâng cấp primary và mirrors

Trước khi nâng cấp:

- Kiểm tra version compatibility giữa primary và tất cả mirror nodes.
- Xác minh Git/OpenSSH/Java/platform requirements.
- Đọc release notes, upgrade notes và known issues về Smart Mirroring.
- Kiểm tra mirror farm health và sync lag trước change.
- Có kế hoạch nâng cấp mirror/primary theo thứ tự được tài liệu version chỉ định.
- Kiểm tra clone/fetch/push relay và webhook sau change.

Không giả định primary và mirror luôn phải cùng version; Atlassian cho phép một số version khác nhau trong compatibility matrix. Cũng không giả định mọi cặp version đều tương thích.

### 15.4. Decommission một mirror

1. Xác định developer/CI nào đang dùng mirror endpoint.
2. Chuyển routing sang mirror khác hoặc primary.
3. Chờ các job đang chạy kết thúc.
4. Xóa node khỏi load balancer.
5. Thực hiện remove/deauthorize mirror/farm theo hướng dẫn quản trị của version.
6. Thu hồi DNS/certificate/SSH/network rules không còn dùng.
7. Xóa dữ liệu local theo retention/security policy.
8. Cập nhật inventory, monitoring và CI configuration.

Không xóa home directory hoặc VM trước khi xác định mirror đã được gỡ đúng khỏi primary/farm.

## 16. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Mirror đăng ký thất bại, primary trả **409 Conflict** | Primary thiếu Data Center license hợp lệ hoặc license không được nhận diện. | Kiểm tra license trên primary và trạng thái subscription; Smart Mirroring là tính năng Data Center. |
| Setup wizard báo HTTPS không hợp lệ | Certificate hết hạn, chain không trust, URL primary thiếu https:// hoặc reverse proxy sai. | Kiểm tra TLS chain, hostname/SAN, expiry và Base URL; không bỏ validation. |
| Farm node không gia nhập farm | Hazelcast discovery/peer communication không khớp, hostname/properties khác nhau hoặc network bị chặn. | So sánh cấu hình farm, local home, hostname và network peer. |
| Mirror admin panel quay spinner mãi | Request user→mirror hoặc primary→mirror thất bại; JWT hết hạn do clock skew. | Thu HAR/browser console; kiểm tra 401 và đồng bộ NTP giữa primary/mirror. |
| Mirror được authorize nhưng không sync | SSH bị chặn, primary SSH chưa bật hoặc SSH base URL/port sai. | Từ mirror kiểm tra kết nối tới primary HTTPS 443 và SSH 7999; thử Git connectivity trong môi trường được phép. |
| Clone dropdown không hiển thị mirror | Project chưa được chọn để mirror, mirror chưa sync hoặc base URL chưa hợp lệ. | Kiểm tra Admin → Mirrors, project scope, /status và mirror synchronized state. |
| Repository metadata có nhưng Git objects thiếu | Mirror tạo repo metadata nhưng fetch không lấy được dữ liệu. | Kiểm tra SSH từ mirror tới primary, permissions/service logs và sync queue. |
| Clone từ mirror bị 401/403 | User credentials không hợp lệ, permission trên primary thiếu hoặc authentication cache hết hiệu lực khi primary unreachable. | Kiểm tra user/key/permission trên primary; khôi phục kết nối primary. |
| Push qua HTTPS mirror bị từ chối | Redirect về primary nhưng user không có quyền upstream hoặc credential không được gửi/ủy quyền đúng. | Xác minh push URL/credentials và quyền write trên primary. |
| SSH push relay thất bại | Mirror không mở được SSH connection tới primary hoặc primary SSH host/port sai. | Kiểm tra SSH service, base URL, port và firewall. |
| /status trả 200 nhưng repository mới chưa clone được | Endpoint có thể chấp nhận BOOTSTRAPPED, BOOTSTRAPPING hoặc METADATA_SYNCHRONIZED; status không khẳng định mọi repo mới đã sync. | Kiểm tra trạng thái sync của project/repository, webhook và repo hashes. |
| Farm sync chậm | Repo lớn, nhiều ref changes, upstream/peer network chậm, CPU/disk I/O thấp hoặc queue quá tải. | So sánh JMX incremental/snapshot timers, hosting tickets, disk/CPU/network và primary load. |
| Repository content hash khác primary | Event bị lỡ, sync queue backlog hoặc mirror đang repair. | Chờ farm vet/repair, kiểm tra repo-hashes và logs; không tự sửa Git objects trên mirror. |
| LFS download lần đầu chậm | LFS object được stream lần đầu và chưa có cache tại mirror. | Theo dõi LFS traffic/storage; các lần request sau có thể dùng cache local. |
| Mirror mất toàn bộ dữ liệu local | Ephemeral disk/host bị thay hoặc home bị xóa; auth relationship có thể mất. | Cài lại mirror, authorize và resync theo runbook; không copy home từ mirror khác. |
| Mirror node hết disk | Git data/cache/logs tăng hoặc sync snapshot cần dung lượng tạm. | Tăng storage, xử lý log/cache theo hướng dẫn; không xóa repository objects thủ công. |
| CI build chạy với commit cũ | Job clone trước khi mirror nhận ref change. | Correlate commit SHA, chờ mirror-synchronized event hoặc fallback primary cho job freshness-critical. |

### 16.1. Kiểm tra network từ mirror

Từ mirror host, xác minh:

~~~bash
# Kiểm tra HTTPS endpoint primary (dùng hostname của môi trường lab)
curl -I https://bitbucket-primary.example.internal

# Kiểm tra SSH port có thể kết nối tới primary
nc -vz bitbucket-primary.example.internal 7999

# Đọc refs của một repository qua primary/mirror để so sánh
git ls-remote ssh://git@bitbucket-primary.example.internal:7999/PROJ/repo.git
git ls-remote ssh://git@mirror-hanoi.example.internal:7999/PROJ/repo.git
~~~

Các lệnh trên là ví dụ cho Linux/Unix-like shell; thay hostname, project/repository path và SSH port theo môi trường. curl -I chỉ kiểm tra HTTP response cơ bản, không chứng minh mirror sync thành công. nc có thể không được cài; dùng công cụ network được tổ chức phê duyệt.

### 16.2. Thu thập logs an toàn

- Kiểm tra logs mirror và primary quanh thời điểm sync.
- Với Bitbucket 9.5+, có thể bật debug/profiling qua UI theo tài liệu; một số version hỗ trợ REST logging settings.
- Với version cũ, logging properties có thể cần restart và có thể không tồn tại trên mọi version.
- Thu HAR/browser console khi lỗi mirror admin panel.
- Redact token, JWT, usernames nhạy cảm, private URLs và dữ liệu source trước khi chia sẻ logs.
- Tắt debug/profiling sau khi điều tra để tránh log volume và chi phí I/O không cần thiết.

Không tăng đồng thời nhiều timeout/thread/queue properties để thử xem có hết lỗi không; thay đổi từng biến có kiểm soát và ghi lại baseline.

## 17. Case study: nhóm phát triển ở ba khu vực

### 17.1. Bối cảnh giả định

Một công ty có primary ở Singapore và ba nhóm:

| Nhóm | Khu vực | Đặc điểm |
| --- | --- | --- |
| Core platform | Singapore | Dùng primary, review và merge nhiều PR. |
| Product engineering | Hà Nội | Clone/fetch repository lớn, CI agents hoạt động giờ cao điểm. |
| Release engineering | Frankfurt | Cần clone nhiều repository và tải LFS assets. |

Repository payments-platform có lịch sử lớn; CI ở Hà Nội thường xuyên clone lại source cho build matrix.

### 17.2. Thiết kế đề xuất

1. Giữ primary tại Singapore làm nơi quản lý PR, permissions và push.
2. Dựng standalone mirror pilot ở Hà Nội.
3. Đo clone/fetch time và sync lag trong hai tuần.
4. Nếu clone concurrency vượt capacity một node, mở rộng thành mirror farm với dedicated load balancer.
5. Dựng mirror riêng ở Frankfurt nếu network latency tới farm Hà Nội không đáp ứng.
6. Chỉ mirror project payments-platform và project phụ thuộc đã được data owner duyệt.
7. Chuyển CI agents Hà Nội sang clone URL của mirror Hà Nội.
8. Giữ build status, PR và merge checks trên primary.

### 17.3. Chỉ số trước và sau

| Chỉ số | Trước mirror | Sau mirror | Cách đánh giá |
| --- | --- | --- | --- |
| Median full clone time | Đo baseline | Đo lại theo cùng repo/agent | So sánh cùng network window. |
| Fetch time | Đo baseline | Đo lại | Kiểm tra incremental fetch. |
| Mirror sync lag | Không áp dụng | Đo p50/p95 | Theo dõi JMX và event timestamps. |
| Primary Git CPU/IO | Đo baseline | Đo lại | Xác minh read load giảm. |
| CI queue/build time | Đo baseline | Đo lại | Phân biệt clone time với test/runtime. |
| Disk usage mirror | Không áp dụng | Theo dõi tăng trưởng | Bao gồm Git data và LFS cache. |

Không điền số liệu hiệu năng giả. Mục tiêu là đo cùng điều kiện và chứng minh mirror cải thiện luồng Git read mà không tạo sync lag quá lớn.

### 17.4. Rủi ro và quyết định

- Nếu Frankfurt mirror không có network peer đủ nhanh với farm Hà Nội, dùng standalone mirror hoặc farm riêng.
- Nếu một project chứa dữ liệu không được phép sao chép ra vùng khác, không đưa project đó vào mirror scope.
- Nếu CI cần commit SHA mới ngay sau push, dùng primary hoặc chờ mirror synchronized event.
- Nếu primary down, mirror không thay thế PR UI và không bảo đảm write operations; kích hoạt primary DR plan riêng.

## 18. Bài thực hành: thiết kế và kiểm chứng Smart Mirroring

### 18.1. Mục tiêu lab

Thiết kế và kiểm tra một mirror cho nhóm phân tán với dữ liệu giả:

~~~text
Primary: https://bitbucket-primary.lab.example
Mirror: https://mirror-hanoi.lab.example
Project: DEVTOOLS
Repository: sample-monorepo
Protocol: SSH
Git user: lab-developer
Data: synthetic code, no secrets
CI agent: hanoi-ci-01
Expected writes: primary only
~~~

Chỉ dùng Bitbucket Data Center lab có license và quyền admin phù hợp. Nếu không có môi trường lab, hoàn thành bằng sơ đồ, cấu hình giả và tabletop review; ghi NOT RUN cho các bước chưa thực thi. Không tự cài mirror trên production hoặc thay đổi license/network/firewall thật khi chưa có change approval.

### 18.2. Phần A — Kiểm tra điều kiện tiên quyết

1. Xác nhận primary là Bitbucket Data Center và license hợp lệ.
2. Xác nhận primary SSH enabled.
3. Kiểm tra primary/mirror HTTPS certificate chain, hostname và expiry.
4. Kiểm tra network từ mirror tới primary TCP 443 và 7999.
5. Kiểm tra primary tới mirror HTTPS.
6. Kiểm tra Git/OpenSSH/platform version theo supported matrix.
7. Xác nhận mirror có local home riêng, local disk và internal H2 database.
8. Ghi lại version primary/mirror và compatibility evidence.

### 18.3. Phần B — Cài standalone mirror

1. Chạy installer và chọn **Install a new mirror** trong lab.
2. Cấu hình HTTPS và secure access.
3. Mở setup wizard bằng FQDN đã định.
4. Nhập Mirror name, Mirror base URL và Primary server URL.
5. Submit và ghi lại cấu hình.
6. Trên primary, mở **Admin → Mirrors**, xác minh mirror ID rồi Authorize.
7. Chọn project DEVTOOLS.
8. Chờ metadata và Git repositories sync.

Không dùng project thật chứa source nhạy cảm. Nếu chọn sai Base URL trong wizard, ghi nhận cách khôi phục theo tài liệu thay vì xóa dữ liệu trên môi trường dùng chung.

### 18.4. Phần C — Kiểm tra clone/fetch/push

1. Mở repository DEVTOOLS/sample-monorepo trên primary.
2. Nhấn Clone và chọn mirror Hanoi trong **Clone from**.
3. Clone bằng SSH URL được giao diện sinh ra.
4. Chạy git remote -v để ghi nhận fetch/push URL.
5. Chạy git ls-remote và git fetch.
6. So sánh refs/commit SHA giữa primary và mirror.
7. Trong branch lab, tạo một commit vô hại và push về primary theo quy trình được phê duyệt.
8. Xác nhận commit xuất hiện trên primary rồi kiểm tra mirror nhận ref change.

Không push vào protected branch hoặc repository production.

### 18.5. Phần D — Kiểm tra farm

Nếu có sandbox farm:

1. Tạo load balancer riêng với HTTPS certificate và TCP SSH support.
2. Cấu hình sticky session hoặc cơ chế replicated sessions theo hướng dẫn version.
3. Cài node đầu tiên và cấu hình Hazelcast/farm properties.
4. Cài node tiếp theo với cùng farm identity và local home riêng.
5. Authorize farm trên primary.
6. Thêm project pilot và kiểm tra Clone dropdown.
7. Kiểm tra load balancer /status và nodeCount.
8. Mô phỏng node không khỏe trong sandbox, xác nhận LB ngừng gửi traffic tới node đó.

Không chuyển standalone mirror production thành farm bằng cách tái sử dụng home directory nếu chưa thực hiện quy trình remove/reinstall theo tài liệu.

### 18.6. Phần E — Monitoring và consistency

1. Thu JMX metrics về incremental/snapshot sync time, hosting tickets, CPU/RAM/disk.
2. Theo dõi /status state.
3. So sánh repo-hashes content/metadata giữa primary và mirror.
4. Kiểm tra mirror synchronized webhook có phát khi repository sync xong.
5. Ghi commit SHA, event time, clone time và sync lag.
6. Nếu lệch hash, kiểm tra queue/logs và chờ farm vet/repair trước khi kết luận cần rebuild.

### 18.7. Phần F — Kiểm thử tình huống lỗi bằng tabletop

| Tình huống | Câu hỏi | Đáp án mong đợi |
| --- | --- | --- |
| Primary mất kết nối | Mirror còn phục vụ mọi user không? | Chỉ một số auth đã cache; không coi là full failover. |
| SSH 7999 bị chặn | Mirror có sync Git objects được không? | Không; cần mở luồng mirror→primary SSH theo policy. |
| HTTPS certificate hết hạn | Setup/sync hoạt động không? | HTTPS trust failure; gia hạn/khắc phục certificate. |
| Node farm bị dừng | Farm còn phục vụ không? | LB loại node lỗi; capacity còn lại phải đủ. |
| Project mới được thêm | /status 200 có chứng minh project đã sync? | Không; cần repo-level sync/hash/event evidence. |
| LFS object chưa cache | Lần tải đầu có thể ra sao? | Object stream lần đầu, cache local sau đó. |
| Local disk bị mất | Mirror tự tái xác thực không? | Có thể phải reinstall/re-authorize/resync. |
| CI build ngay sau push | Có chắc clone thấy SHA mới? | Chỉ khi mirror đã sync; dùng event/SHA check hoặc fallback primary. |

### 18.8. Mẫu báo cáo lab

~~~text
Primary version / license status: ...
Mirror version / compatibility check: ...
Mirror type: standalone / farm
Region / DNS / base URL: ...
HTTPS certificate: PASS / FAIL / NOT RUN
Primary SSH enabled: PASS / FAIL / NOT RUN
Network mirror->primary 443: PASS / FAIL / NOT RUN
Network mirror->primary 7999: PASS / FAIL / NOT RUN
Network primary->mirror 443: PASS / FAIL / NOT RUN
Git / OpenSSH versions: ...
Mirror home local and isolated: PASS / FAIL / NOT RUN
Internal H2 database: PASS / FAIL / NOT RUN
Mirror/farm authorized: YES / NO / NOT RUN
Projects selected: ...
Clone from mirror: PASS / FAIL / NOT RUN
Fetch refs/content: PASS / FAIL / NOT RUN
Push relayed/redirected to primary: PASS / FAIL / NOT RUN
Mirror sync lag: ...
JMX sync metrics: ...
repo-hashes comparison: PASS / FAIL / NOT RUN
Mirror synchronized webhook: PASS / FAIL / NOT RUN
LFS first request/cache: PASS / FAIL / NOT RUN
Security review / data owner approval: ...
Issues / owner / remediation: ...
Final decision: lab complete / blocked / remediation pending
~~~

### 18.9. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Concept** | Phân biệt primary, mirror, mirror farm và CI agent. |
| **Read/write flow** | Giải thích clone/fetch từ mirror và push về primary. |
| **Identity** | Hiểu auth/permissions được delegate về primary. |
| **Prerequisites** | Kiểm tra license, HTTPS, SSH, Git/OpenSSH và storage. |
| **Deployment** | Mô tả được setup/authorize/project selection. |
| **Routing** | Clone dropdown và URL mirror được kiểm tra. |
| **Monitoring** | Biết dùng /status, JMX, repo hashes và webhook. |
| **Security** | Mirror được bảo vệ như nơi chứa source code private. |
| **Limitations** | Không nhầm mirror với PR UI, DR hoặc writable primary. |
| **Evidence** | Có SHA, sync state, test result và ghi NOT RUN trung thực. |

## 19. Checklist vận hành Smart Mirroring

- [ ] Primary có license Bitbucket Data Center hợp lệ và SSH access enabled.
- [ ] Version primary/mirror nằm trong compatibility matrix hiện hành.
- [ ] HTTPS certificates trên primary và mọi mirror hợp lệ, đúng hostname và chưa hết hạn.
- [ ] Mirror có kết nối tới primary qua HTTPS 443 và SSH 7999 theo port thực tế.
- [ ] Primary có thể kết nối HTTPS tới mirror/load balancer.
- [ ] Git/OpenSSH/Java/OS đáp ứng Supported platforms; OpenSSH client đủ phiên bản.
- [ ] Mỗi mirror có internal H2 database và home directory riêng.
- [ ] Không chia sẻ mirror home giữa primary, farm nodes hoặc farm khác.
- [ ] Mirror storage là persistent và có capacity cho repositories/LFS cache.
- [ ] Farm có dedicated load balancer, hostname, certificate và health checks.
- [ ] Farm peer communication nhanh; Hazelcast/farm config nhất quán.
- [ ] Session affinity hoặc replicated sessions được cấu hình đúng.
- [ ] Mirror/farm ID đã được xác minh trước khi Authorize trên primary.
- [ ] Project scope được data owner/security owner phê duyệt.
- [ ] Không chọn mirror all nếu chưa chấp nhận phạm vi dữ liệu và tác động reinstall.
- [ ] Developer clone/fetch từ mirror gần nhất qua Clone dropdown.
- [ ] Push được chuyển về primary và vẫn tuân thủ quyền/branch policy.
- [ ] CI agents dùng mirror cho clone/fetch và build status gắn đúng commit SHA.
- [ ] LFS first-request behavior và cache storage được tính đến.
- [ ] /status, JMX sync timers/tickets, CPU/RAM/disk và network được giám sát.
- [ ] Repo-hash checks và mirror synchronized webhook được dùng phù hợp.
- [ ] Primary outage không bị hiểu nhầm là mirror có full failover; auth cache được hiểu đúng giới hạn.
- [ ] Có runbook cho registration, TLS, SSH, clock skew, sync lag, disk-full và reinstall.
- [ ] Debug/profiling chỉ bật khi điều tra và được tắt sau đó.
- [ ] Có quy trình decommission/revoke mirror và xóa dữ liệu local.

## 20. Ghi nhớ

- **Smart Mirroring** đặt bản sao Git gần developer/CI để tăng tốc clone/fetch và giảm Git read load trên primary.
- **Primary Bitbucket Data Center vẫn là nguồn chính** cho PR, review, permissions, merge checks, giao diện web và push.
- Mirror tự đồng bộ repositories đã chọn; user authentication/authorization được delegate về primary.
- SSH push được proxy tới primary; HTTP(S) push được redirect tới upstream. Mirror không phải nơi ghi độc lập.
- Smart Mirroring cần primary có license Data Center hợp lệ; primary không nhất thiết phải là multi-node cluster.
- Primary và mirrors cần HTTPS certificate hợp lệ; primary phải bật SSH để mirror sync Git.
- Mirror dùng internal H2, OpenSSH client, Git/platform phù hợp và home directory riêng; không chia sẻ filesystem với primary hoặc mirror khác.
- **Mirror farm** là cluster mirror trong một vùng, cần dedicated load balancer, hostname, HTTPS/TCP support, peer communication nhanh và local home riêng cho từng node.
- Chọn project scope có chủ đích; mirror all có thể buộc phải remove/reinstall nếu muốn quay lại chọn project riêng.
- Git LFS object được stream ở lần yêu cầu đầu tiên và cache tại mirror; không mặc định toàn bộ LFS lịch sử đã được pre-sync.
- Theo dõi /status, JMX, repo hashes và mirror synchronized webhook; trạng thái SYNCHRONIZED ban đầu không chứng minh mọi project mới đã sync.
- Mirror không có PR UI, không cài Marketplace apps và không thay backup/DR. Khi primary down, auth cache chỉ hỗ trợ trong giới hạn cache.
- Bảo vệ mirror với cùng tiêu chuẩn như primary vì nó chứa bản sao source code private và dữ liệu LFS.

## Tài liệu tham khảo chính thức

- [Atlassian — Mirrors (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/mirrors-1904481465.html)
- [Atlassian — Set up a mirror (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/set-up-a-mirror-1904481480.html)
- [Atlassian — Set up and configure a mirror farm (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-a-mirror-farm-978205589.html)
- [Atlassian — Monitoring your mirror farm (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver105/monitoring-your-mirror-farm-1904481494.html)
- [Atlassian — Clone a repository (Bitbucket Data Center 10.5)](https://confluence.atlassian.com/bitbucketserver/clone-a-repository-790632786.html)
- [Atlassian — Bitbucket Data Center FAQ: Smart Mirroring](https://confluence.atlassian.com/enterprise/bitbucket-data-center-faq-776663707.html)
- [Atlassian — Troubleshooting Smart Mirroring](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-smart-mirroring-838407670.html)
- [Atlassian — Configuration properties: Mirroring](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html)
- [Atlassian — Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Atlassian — Enable SSH access to Git repositories](https://confluence.atlassian.com/bitbucketserver/enable-ssh-access-to-git-repositories-776640099.html)
- [Atlassian — Proxy and secure Bitbucket](https://confluence.atlassian.com/bitbucketserver/proxy-and-secure-bitbucket-1680279253.html)
