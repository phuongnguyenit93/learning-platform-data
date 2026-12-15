# Nâng cấp trên môi trường thử nghiệm và kiểm tra tương thích plugin

Một nhóm vận hành Bitbucket Data Center muốn nâng cấp từ phiên bản đang chạy lên một bản phát hành mới. Ngoài thay đổi của chính Bitbucket, hệ thống còn có các ứng dụng Marketplace, plugin nội bộ, webhook, reverse proxy, Git clients, CI server và công cụ quản trị phụ thuộc vào instance. Một bản nâng cấp có thể khởi động thành công nhưng vẫn làm hỏng quy trình review, kiểm tra merge, xác thực hoặc phát hành nếu một plugin không tương thích.

**Staging upgrade** là lần nâng cấp diễn tập trên một bản sao production được cô lập. Nhóm dùng nó để xác minh phiên bản đích, nền tảng được hỗ trợ, khả năng tương thích của từng plugin và hành vi thực tế của các luồng làm việc. Kết quả staging tạo căn cứ để quyết định tiếp tục, hoãn hoặc điều chỉnh kế hoạch production.

Bài thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã/phát hành theo nhóm. Bài này tập trung vào **Bitbucket Data Center tự quản lý**, quy trình nâng cấp trên staging và kiểm tra ứng dụng cài thêm. Các hostname, phiên bản và ứng dụng trong ví dụ là giả định; luôn đối chiếu tài liệu đúng phiên bản triển khai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao phải diễn tập nâng cấp trên staging trước khi thay đổi production.
2. Lập kế hoạch nâng cấp dựa trên release notes, supported platforms, end-of-support announcements và license.
3. Kiểm tra tương thích hệ điều hành, Java, database, Git, OpenSearch, proxy và các thành phần tích hợp.
4. Kiểm kê Marketplace apps, plugin nội bộ, phiên bản, owner, mức độ quan trọng và phụ thuộc.
5. Chạy Bitbucket update check trong Universal Plugin Manager (UPM) và diễn giải các trạng thái tương thích.
6. Kiểm tra lại kết quả trên Atlassian Marketplace và xác nhận với vendor khi cần.
7. Kiểm tra app signature verification và trusted certificates trước khi cài/cập nhật app.
8. Tạo bản sao staging có dữ liệu/cấu hình đủ đại diện nhưng cô lập khỏi các tác động production.
9. Thực hiện nâng cấp diễn tập, kiểm tra plugin và các quy trình Git/PR/CI thực tế.
10. Xây dựng ma trận kiểm thử, tiêu chí Go/No-Go và kế hoạch khôi phục.
11. Phối hợp nâng cấp cluster và Smart Mirrors theo bảng tương thích phiên bản.
12. Ghi lại bằng chứng để đưa ra quyết định nâng cấp có thể kiểm tra lại.

## 2. Staging upgrade là gì?

**Staging** là môi trường thử nghiệm được dựng từ một bản sao có kiểm soát của production. Mục tiêu là tái hiện các yếu tố có thể ảnh hưởng đến nâng cấp:

- Phiên bản Bitbucket, cấu hình instance và license.
- Cấu trúc project/repository, quyền truy cập và branch restrictions.
- Dữ liệu Git, pull request, merge checks, webhook và cấu hình Pipelines.
- Danh sách app, phiên bản app, license app và cấu hình tích hợp.
- Topology Data Center, local home, shared home, database và load balancer.
- Phiên bản Git server/client, Java, database, search engine và các thành phần liên quan.

Staging không nhất thiết phải có cùng tải người dùng với production, nhưng phải đủ giống để thử được những luồng quan trọng. Nếu production có nhiều node, shared home, external database, Mesh hoặc mirrors, staging nên tái hiện các thành phần đó ở quy mô phù hợp hoặc ghi rõ phần nào chưa được kiểm thử.

### 2.1. Staging trả lời những câu hỏi nào?

1. Bitbucket khởi động được trên nền tảng đích không?
2. Database migration và các tác vụ khởi động hoàn tất không?
3. App nào tương thích, cần cập nhật, cần cập nhật sau product upgrade hoặc chưa có bản tương thích?
4. Plugin nội bộ có chạy được với API/runtime mới không?
5. Cấu hình proxy, SSH/HTTP clone, Git LFS, webhook và CI còn hoạt động không?
6. Người dùng có thể tạo branch, mở/review/merge PR, chạy merge checks và truy cập repository không?
7. Thời gian nâng cấp, indexing, startup và các tác vụ nền có nằm trong cửa sổ bảo trì dự kiến không?
8. Có thể khôi phục một bản backup nhất quán nếu nâng cấp thất bại không?

### 2.2. Không dùng staging như một bản production thứ hai

Bản sao staging có thể chứa source code, thông tin tài khoản, URL nội bộ, cấu hình tích hợp và dữ liệu nhạy cảm. Vì vậy:

- Giới hạn quyền truy cập staging theo nhóm thử nghiệm.
- Thực hiện masking/anonymization dữ liệu khi chính sách yêu cầu.
- Dùng hostname, database, home directory và secret riêng cho staging.
- Tắt hoặc chuyển hướng webhook, email, scheduled jobs và pipeline trigger có thể tạo tác động production.
- Không dùng lại token/SSH private key production trong staging nếu không có phê duyệt rõ ràng.
- Đảm bảo app thử nghiệm không gửi dữ liệu sang hệ thống production hoặc dịch vụ bên thứ ba ngoài phạm vi thử nghiệm.

## 3. Lập kế hoạch phiên bản nâng cấp

Trước khi tải bộ cài, xác định phiên bản hiện tại và phiên bản đích:

| Thông tin | Ví dụ giả định | Nguồn xác minh |
| --- | --- | --- |
| Phiên bản hiện tại | Bitbucket Data Center 9.x | Administration/About và inventory. |
| Phiên bản đích | Một bản 10.x đã được phê duyệt | Release notes và Download Archives. |
| Topology | 3 node, shared home, external database | Cấu hình triển khai. |
| Search | External OpenSearch | Cấu hình search và supported platforms. |
| App quan trọng | Pull request policy app, security scanner, reporting app | Manage apps và Marketplace. |
| Tích hợp | Jenkins/Bamboo, SSO, webhooks, Git LFS | Inventory tích hợp và chủ hệ thống. |

### 3.1. Đọc tài liệu theo đúng phiên bản

Thu thập và đọc:

1. Bitbucket Data Center upgrade guide của phiên bản đích.
2. Release notes của phiên bản đích và các bản trung gian có thay đổi liên quan.
3. Supported platforms của đúng phiên bản đích.
4. End-of-support announcements cho hệ điều hành, Java, database, Git và các nền tảng khác.
5. Hướng dẫn migration cho các thay đổi kiến trúc hoặc cấu hình.
6. Marketplace app compatibility và ghi chú từ vendor của app.

Atlassian nêu rằng có thể cập nhật từ phiên bản Bitbucket Data Center trước đó lên phiên bản mới nhất mà không có upgrade path bắt buộc. Điều này không loại bỏ yêu cầu đọc release notes, kiểm tra nền tảng và diễn tập. Nếu có mirrors, hãy kiểm tra bảng tương thích giữa primary và mirror theo từng phiên bản. 

### 3.2. Phân biệt loại nâng cấp

| Loại thay đổi | Đặc điểm | Cách chuẩn bị |
| --- | --- | --- |
| Bug-fix update | Bản sửa lỗi trong cùng dòng phát hành. | Đọc release notes, kiểm tra app và quy trình triển khai. Với một số cluster nâng cấp lên bug-fix kế tiếp, Atlassian có quy trình zero-downtime riêng; phải đáp ứng đúng điều kiện của hướng dẫn đó. |
| Minor/platform update | Có thể thay đổi hành vi, cấu hình hoặc yêu cầu nền tảng. | Diễn tập đầy đủ, kiểm tra plugin và tích hợp. |
| Major upgrade | Có thể có breaking changes, migration và hành vi UPM/app khác. | Backup đầy đủ, staging rehearsal, kiểm tra app signature và app re-enable. |

Không suy luận rằng mọi bản nâng cấp đều có thể zero downtime. Hướng dẫn upgrade cluster thông thường yêu cầu downtime; chỉ dùng quy trình zero-downtime khi đúng loại update và phiên bản nằm trong phạm vi hướng dẫn.

### 3.3. Ví dụ về thay đổi cần rà soát theo phiên bản

Bitbucket Data Center 10.0 là ví dụ về một major upgrade có thay đổi đáng kể:

- User-installed apps bị vô hiệu hóa khi nâng cấp từ phiên bản cũ hơn Bitbucket 10.x; cần đánh giá và bật lại các app tương thích sau khi product upgrade hoàn tất.
- OpenSearch không còn được bundle từ Bitbucket 10.0. Single-node installation trước đó dùng bundled search phải chuẩn bị remote OpenSearch riêng; cluster vốn đã dùng external OpenSearch.
- Atlassian yêu cầu kiểm tra app compatibility, đọc release notes, backup đầy đủ và thử nâng cấp trong non-production trước production.

Đây là ví dụ gắn với dòng phiên bản 10.x, không phải quy tắc áp dụng cho mọi bản phát hành tương lai. Với target khác, tra tài liệu target cụ thể thay vì sao chép checklist phiên bản cũ.

## 4. Kiểm tra supported platforms và phụ thuộc hạ tầng

Plugin không thể được xem là tương thích nếu chính môi trường Bitbucket không đáp ứng yêu cầu của phiên bản đích. Dùng supported platforms làm nguồn chuẩn cho từng thành phần.

| Thành phần | Nội dung cần kiểm tra | Bằng chứng cần lưu |
| --- | --- | --- |
| Operating system | Bản phân phối, kernel, thư viện hệ thống, architecture và trạng thái support. | Phiên bản OS trên từng node và mục tương ứng trong supported platforms. |
| Java/JRE | Phiên bản Java được hỗ trợ và cách Bitbucket sử dụng JRE bundled/pre-installed. | Phiên bản runtime thực tế và tài liệu phiên bản đích. |
| Database | Engine, version, driver, collation/encoding, connection pool, backup/restore. | Database version, driver và kết quả kiểm thử kết nối. |
| Git server | Git version mà Bitbucket sử dụng; các version có regression hoặc bị loại trừ. | Git version trên từng node và compatibility notes. |
| Git clients | Git trên workstation, CI agents, runners, build tools. | Danh sách version client và thử clone/fetch/push. |
| Git LFS | Client version, endpoint, authentication và storage. | Test upload/download LFS object. |
| Search | OpenSearch version, endpoint, TLS, auth, indexing và migration. | Search health, kết quả reindex và query thử. |
| Load balancer/proxy | TLS, headers, context path, timeout, sticky/session behavior và WebSocket nếu dùng. | Cấu hình được review và kết quả truy cập qua URL thật. |
| Shared home/storage | NFS hoặc storage được hỗ trợ, mount, permission, latency, capacity. | Mount options, permission và health metrics. |
| CI/CD và app links | Phiên bản Jenkins/Bamboo, Application Links, webhook và REST integration. | Ma trận tương thích và test end-to-end. |
| Mirrors/Mesh | Phiên bản primary/mirror, topology, network và authorization. | Bảng version pair và trạng thái node. |

**Không sao chép số phiên bản từ ví dụ trong bài thành yêu cầu production.** Supported platforms thay đổi theo release. Ví dụ, tài liệu Bitbucket Data Center 10.5 có bảng riêng cho Java, database, Git, OpenSearch, Git LFS và tích hợp CI; hãy tra bảng của đúng phiên bản mục tiêu.

## 5. Kiểm kê ứng dụng và plugin trước khi nâng cấp

Trong Bitbucket, các plugin cài thêm thường được gọi là **apps**, **add-ons** hoặc **plugins**. Kiểm kê cả Marketplace apps và ứng dụng nội bộ.

### 5.1. Lập inventory

Mỗi ứng dụng cần có ít nhất các trường:

| Trường | Ý nghĩa |
| --- | --- |
| App key / tên | Định danh app chính xác trong Manage apps. |
| Vendor / owner | Atlassian Marketplace vendor hoặc nhóm nội bộ sở hữu. |
| Installed version | Phiên bản đang chạy trong production. |
| Target-compatible version | Bản app được xác nhận tương thích với Bitbucket đích. |
| App type | Marketplace, bundled/system app, custom app hoặc integration. |
| Criticality | Critical, high, medium hoặc low theo tác động nghiệp vụ. |
| Feature owner | Nhóm/người xác nhận tính năng của app. |
| Dependencies | App khác, REST API, database, SSO, CI hoặc dịch vụ ngoài. |
| License | Trạng thái license và ngày hết hạn nếu có. |
| Configuration/data | Cấu hình, dữ liệu app, scheduled jobs, secrets và cách backup. |
| Compatibility evidence | UPM check, Marketplace listing, vendor confirmation, staging test. |
| Decision | Keep, update, temporarily disable, replace hoặc retire. |

### 5.2. Xác định mức độ quan trọng

Ví dụ:

| Mức | Ví dụ | Tiêu chí |
| --- | --- | --- |
| Critical | App áp dụng policy bắt buộc cho pull request hoặc kiểm soát phát hành. | Nếu không hoạt động, nhóm không thể đáp ứng kiểm soát thay đổi. |
| High | Security scanning, compliance report, đồng bộ ticket. | Có thể tiếp tục hạn chế trong thời gian ngắn nhưng cần phương án thay thế. |
| Medium | Reporting, dashboard hoặc cải tiến giao diện review. | Có thể tạm hoãn nếu quy trình cốt lõi vẫn hoạt động. |
| Low | Tiện ích cá nhân hoặc tính năng ít dùng. | Có thể tắt/loại bỏ sau khi owner xác nhận. |

Không đánh giá criticality chỉ theo số lượt cài đặt. Một app ít người dùng nhưng giữ merge gate hoặc audit evidence có thể là Critical.

### 5.3. Phát hiện app không còn owner

Nếu không có người chịu trách nhiệm xác nhận:

- Xác định app có đang được dùng bởi project/repository nào.
- Xem log/audit và hỏi owner quy trình nghiệp vụ.
- Kiểm tra vendor còn hỗ trợ và có release tương thích không.
- Ghi rủi ro và quyết định rõ: giữ, thay thế, tạm tắt hay retire.

Không tự động xóa app chỉ vì không tìm thấy owner; trước hết cần xác định tác động tới các workflow hiện tại.

## 6. Kiểm tra tương thích bằng Universal Plugin Manager

Bitbucket cung cấp **Bitbucket update check** trong Universal Plugin Manager (UPM) để so sánh phiên bản app đang cài với phiên bản Bitbucket mục tiêu.

### 6.1. Các bước thực hiện

1. Đăng nhập Bitbucket bằng tài khoản có quyền quản trị app.
2. Mở **Administration → Manage apps**.
3. Chọn **Bitbucket update check**.
4. Chọn phiên bản Bitbucket dự kiến nâng cấp.
5. Chọn **Check**.
6. Lưu kết quả, đối chiếu với inventory và đánh dấu app cần hành động.
7. Lặp lại khi phiên bản mục tiêu thay đổi hoặc vendor phát hành bản app mới.

UPM update check chỉ hoạt động khi host application ở **online mode** và có thể kết nối Atlassian Marketplace. Nếu instance offline hoặc không thể truy cập Marketplace, kết quả trống/không khả dụng không có nghĩa tất cả app đều tương thích. Khi đó phải kiểm tra thủ công Marketplace, release notes của vendor và xác nhận bằng staging.

### 6.2. Diễn giải kết quả

UPM phân loại ứng dụng như sau:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Compatible** | Phiên bản app hiện tại tương thích với phiên bản Bitbucket đích. | Ghi nhận bằng chứng; vẫn phải kiểm thử chức năng trên staging. |
| **Compatible, if updated** | App đang cài chưa tương thích, nhưng có bản cập nhật sẽ tương thích với phiên bản đích. | Xác định phiên bản app cần cập nhật và thứ tự cập nhật; thử trên staging. |
| **Compatible once both are updated** | App hiện tại không tương thích với Bitbucket đích; có bản app tương thích với bản Bitbucket mới, nhưng bản app đó không tương thích với Bitbucket hiện tại. | Diễn tập product upgrade trước, sau đó cập nhật app theo thứ tự vendor yêu cầu. |
| **Incompatible** | Phiên bản app đã cài không tương thích và chưa có bản tương thích được cung cấp cho phiên bản Bitbucket mục tiêu. | Hoãn upgrade nếu app thiết yếu; hoặc thiết kế phương án thay thế/disable có phê duyệt. |

UPM cho biết trạng thái tương thích được công bố, không xác nhận mọi luồng runtime, dữ liệu app hay tích hợp ngoài. Một app có trạng thái Compatible vẫn có thể lỗi do cấu hình, license, quyền, API bên ngoài hoặc tương tác với app khác.

### 6.3. Ví dụ đọc kết quả

Giả sử nhóm nâng cấp lên một bản Bitbucket mới và UPM trả về:

| App | Trạng thái | Quyết định thử nghiệm |
| --- | --- | --- |
| PR Policy | Compatible | Giữ bản hiện tại, kiểm tra merge checks trên staging. |
| Security Scanner | Compatible, if updated | Cài bản vendor chỉ định trong staging, xác minh scan và report. |
| Release Dashboard | Compatible once both are updated | Nâng Bitbucket trên staging, sau đó cập nhật app; kiểm tra migration/config. |
| Legacy Report | Incompatible | Xác nhận owner có thể thay thế; không bật trong staging nếu vendor chưa hỗ trợ. |

Đây là dữ liệu minh họa. Không suy ra rằng một app cụ thể có các trạng thái này trong Marketplace.

## 7. Đối chiếu Atlassian Marketplace và xác nhận vendor

Với từng app, đối chiếu:

1. App key và tên chính xác.
2. Vendor và kênh hỗ trợ.
3. Phiên bản app đang cài.
4. Phiên bản Bitbucket Data Center đích được hỗ trợ.
5. Phiên bản app tối thiểu cần cài hoặc thứ tự product/app upgrade.
6. Known issues, migration notes và yêu cầu Java/API/runtime.
7. License, entitlement và khả năng tải app trong môi trường offline.
8. Hướng dẫn backup/restore hoặc migration dữ liệu riêng của app.

Nếu Marketplace không ghi rõ hoặc app là custom app, liên hệ vendor/nhóm phát triển và yêu cầu xác nhận bằng văn bản:

- App version nào hỗ trợ Bitbucket target version?
- Có thay đổi database schema hoặc cần migration không?
- Cần nâng app trước hay sau product upgrade?
- Có API/permission/scope nào thay đổi?
- Có known issue với cluster, search, Git LFS, proxy hoặc CI không?
- Nếu app không khởi động, cách disable/rollback và phục hồi dữ liệu là gì?

**Lưu lại bằng chứng** gồm URL Marketplace, ngày kiểm tra, phiên bản được vendor xác nhận, ticket/vendor response và người ra quyết định. Không dùng một email xác nhận chung chung nếu chưa xác định rõ app key và phiên bản.

## 8. Kiểm tra plugin nội bộ và custom apps

Custom app có thể không xuất hiện trong Marketplace hoặc UPM update check không đủ thông tin. Owner phải kiểm tra:

- Source repository và branch/tag dùng để build.
- Bitbucket plugin descriptor, app key và version.
- Các API Bitbucket/Atlassian mà app gọi.
- Java/runtime và thư viện được bundle.
- Event listeners, REST modules, web panels, merge checks và hooks.
- Cách app lưu dữ liệu, migration, background jobs và cache.
- Quy trình build, ký app, phân phối và cài đặt.

### 8.1. Quy trình xác nhận custom app

1. Xác định đúng source revision và artifact hiện được cài trong production.
2. Đọc breaking changes trong release notes/API docs của Bitbucket đích.
3. Build/test custom app với SDK/toolchain phù hợp phiên bản mục tiêu.
4. Cài artifact vào staging sau khi product upgrade theo đúng thứ tự.
5. Xem log startup và UPM để phát hiện lỗi module, dependency hoặc signature.
6. Kiểm tra các endpoint, listener, merge check và giao diện app.
7. Chạy kiểm thử nghiệp vụ với dữ liệu đại diện.
8. Lưu artifact, checksum, cấu hình và quyết định tương thích.

Nếu custom app không có owner hoặc source không còn build được, xem đây là rủi ro nâng cấp cần giải quyết trước khi production.

## 9. App signature verification và cài đặt app

Từ UPM 8.0, app signature check được bật mặc định cho các cài đặt app mới. Bitbucket 10 trở lên đi kèm UPM 8.0 hoặc mới hơn theo bảng phiên bản UPM của Atlassian. Khi signature check bật nhưng trust store chưa có certificate tin cậy, app mới có thể không cài được và UPM hiển thị lỗi signature verification.

Trước khi nâng cấp hoặc cài app trong staging:

1. Xác định UPM version đi cùng phiên bản Bitbucket mục tiêu.
2. Kiểm tra app signature check đang bật hay tắt.
3. Kiểm tra vị trí trust store trong UPM configuration.
4. Cài certificate tin cậy do Atlassian cung cấp theo hướng dẫn UPM.
5. Xác nhận owner và permission của cấu hình/trust store đáp ứng safety checks.
6. Thử cài/cập nhật app hợp lệ trên staging và xem UPM audit/log.

Không tắt signature verification như cách xử lý mặc định cho lỗi cài app. Trước hết kiểm tra certificate bundle, trust store path, quyền đọc và trạng thái chữ ký của app. Nếu cần thay đổi chính sách signature, phải có phê duyệt bảo mật và hiểu tác động tới app Marketplace, app upload và các nguồn cài đặt khác.

## 10. Chuẩn bị bản sao staging

### 10.1. Thành phần cần tái tạo

| Thành phần | Yêu cầu cho staging |
| --- | --- |
| Bitbucket home | Bản sao nhất quán hoặc được phục hồi theo quy trình backup/restore. |
| Shared home | Tách khỏi shared home production; giữ cấu trúc dữ liệu cần thiết để thử. |
| Database | Database staging riêng, không trỏ về production. |
| Installation | Bản cài cùng phiên bản hiện tại trước khi diễn tập; thư mục nâng cấp riêng. |
| Load balancer/proxy | Hostname staging và route riêng; tái hiện TLS/header/timeout quan trọng. |
| OpenSearch | Dịch vụ staging riêng hoặc cụm thử nghiệm được cấu hình tương ứng. |
| Apps/plugins | Cùng app versions và cấu hình cần thử; license được xác minh. |
| CI/webhooks/SSO | Endpoint staging hoặc integration mock; không kích hoạt side effect production. |
| Mirrors/Mesh | Bản thử nghiệm hoặc kế hoạch test riêng cho topology này. |

### 10.2. Quy trình dựng staging

1. Ghi nhận phiên bản Bitbucket, app, Java, database, Git và search của production.
2. Tạo backup/snapshot nhất quán theo hướng dẫn Atlassian.
3. Phục hồi database và home vào hạ tầng staging tách biệt.
4. Cấu hình hostname, context path, TLS, proxy và storage của staging.
5. Thay secret/credential bằng giá trị thử nghiệm; hạn chế dữ liệu cá nhân nếu cần.
6. Tắt webhook outbound, email, scheduled jobs và CI trigger hướng về production hoặc chuyển sang endpoint sandbox.
7. Kiểm tra staging chạy ổn định ở phiên bản hiện tại trước khi bắt đầu upgrade rehearsal.
8. Ghi lại mọi sai khác giữa staging và production.

### 10.3. Kiểm tra staging trước nâng cấp

- Đăng nhập bằng nhóm tài khoản thử nghiệm.
- Clone/fetch một repository đại diện qua HTTPS và SSH.
- Mở pull request, xem diff, comment và merge check.
- Xác nhận app đang hoạt động ở baseline.
- Kiểm tra webhook/CI test endpoint không tác động production.
- Kiểm tra search, indexing và Git LFS nếu có.
- Xác nhận log và monitoring đang thu thập đúng.

Nếu staging baseline đã lỗi trước khi nâng cấp, sửa hoặc ghi nhận lỗi đó trước. Không gán lỗi cũ cho phiên bản mới.

## 11. Thực hiện nâng cấp diễn tập trên staging

Thứ tự dưới đây là khung tham khảo. Với Docker, Kubernetes, AWS Quick Starts hoặc deployment automation, dùng hướng dẫn chuyên biệt cho mô hình triển khai đó.

### 11.1. Pre-upgrade gate

1. Chọn phiên bản đích đã được phê duyệt.
2. Xác nhận supported platforms cho mọi node và dịch vụ phụ thuộc.
3. Kiểm tra release notes và version-specific upgrade notes.
4. Lưu kết quả UPM update check và vendor confirmations.
5. Chuẩn bị app versions và thứ tự cài đặt.
6. Xác nhận UPM signature trust store.
7. Kiểm tra Log Analyzer trong Support Tools và xử lý vấn đề hiện có.
8. Xác nhận backup staging có thể khôi phục.
9. Ghi lại baseline metrics và thời gian tác vụ.

### 11.2. Thực hiện product upgrade

Với cluster Data Center theo quy trình cài đặt trực tiếp, hướng dẫn Atlassian thường yêu cầu:

1. Backup Bitbucket home và external database.
2. Dừng tất cả node trong cluster.
3. Chuyển traffic khỏi Bitbucket qua load balancer trong thời gian nâng cấp.
4. Tải bộ cài đúng hệ điều hành/phiên bản.
5. Giải nén vào installation directory mới, khác installation directory cũ.
6. Cấu hình bản cài mới trỏ tới đúng `BITBUCKET_HOME` của staging.
7. Chuyển các customizations cần thiết và cập nhật service configuration.
8. Cài/cập nhật phần mềm trên các node còn lại.
9. Khi tất cả node đã được nâng cấp, khởi động từng node theo thứ tự được tài liệu hướng dẫn; không khởi động đồng thời tất cả node.
10. Kiểm tra cluster connectivity, node health và application logs.

Đây là quy trình cho kiểu triển khai phù hợp với hướng dẫn cluster; không áp dụng nguyên xi cho Helm chart, container hoặc AWS Quick Starts. Không thực hiện bước nâng cấp production chỉ dựa trên bài học này.

### 11.3. Kiểm tra sau khi Bitbucket khởi động

- Trang About hiển thị đúng phiên bản đích.
- Tất cả node xuất hiện trong Cluster monitoring console.
- Database migration hoàn tất; không còn lỗi migration trong log.
- Shared home, storage, search và Git repositories truy cập được.
- URL web, HTTPS clone, SSH clone và REST API hoạt động.
- Log Analyzer không báo lỗi mới nghiêm trọng.
- Các app có trạng thái disable sau major upgrade được ghi nhận để bật lại có kiểm soát.

## 12. Cập nhật và bật lại apps trên staging

### 12.1. Xác định thứ tự app/product

Với từng app, chọn một trong các cách:

- Cập nhật app trên phiên bản Bitbucket hiện tại trước, nếu vendor yêu cầu app version trung gian.
- Nâng product trước rồi cập nhật app, nếu trạng thái UPM là **Compatible once both are updated**.
- Nâng product và giữ app tắt nếu app chưa có bản tương thích.
- Giữ product upgrade ở trạng thái chờ nếu app Critical chưa có bản tương thích và không có phương án thay thế được chấp nhận.

Không cập nhật toàn bộ app hàng loạt mà không kiểm tra dependency và hướng dẫn vendor. Nếu nhiều app phụ thuộc lẫn nhau, thử theo một chuỗi có kiểm soát và lưu trạng thái sau mỗi bước.

### 12.2. Bật lại app sau major upgrade

Trong major upgrade, user-installed apps có thể bị vô hiệu hóa. Sau khi Bitbucket đã khởi động ổn định:

1. Xem danh sách app bị disable.
2. Đối chiếu compatibility evidence và phiên bản app.
3. Cập nhật app tới bản tương thích theo thứ tự đã diễn tập.
4. Bật từng app đã được xác nhận.
5. Kiểm tra log, UPM và chức năng ngay sau mỗi lần bật.
6. Giữ app Incompatible ở trạng thái disable và theo dõi phương án thay thế.

Không bật tất cả app cùng lúc rồi mới kiểm tra. Nếu một app làm startup chậm, lỗi background job hoặc ảnh hưởng workflow, bật lần lượt sẽ giúp khoanh vùng nguyên nhân.

### 12.3. Kiểm tra dữ liệu và license app

Một app có thể khởi động nhưng chưa hoàn tất migration hoặc không còn license hợp lệ. Kiểm tra:

- App license và entitlement.
- Cấu hình, custom fields, project settings và permission scheme riêng của app.
- Dữ liệu lưu trong database/app tables.
- Background jobs, queue, scheduler và indexing.
- REST endpoint, webhook và Application Links.
- App log, warning và lỗi sau khi bật.

Không uninstall app để khắc phục lỗi tạm thời nếu chưa hiểu dữ liệu app được lưu/backup như thế nào. Disable và uninstall có tác động khác nhau.

## 13. Ma trận kiểm thử tương thích plugin

Kiểm thử phải xác minh **hành vi**, không chỉ việc app có hiện trạng thái Enabled.

| Nhóm kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| App lifecycle | Enable, disable, restart node và xem app state. | App khởi động ổn định, không lặp lỗi. |
| Permission | Dùng user/group với vai trò khác nhau. | App tuân theo quyền Bitbucket và permission riêng. |
| Pull request | Tạo PR, comment, approve, request changes. | App hiển thị và xử lý đúng các trạng thái. |
| Merge checks | Thử điều kiện đạt và không đạt. | Check block/allow merge đúng policy. |
| Branch restrictions | Push vào branch được bảo vệ và branch thử nghiệm. | Quyền và restriction giữ đúng. |
| Code browsing | Mở source, diff, blame, file lớn. | Không lỗi UI/API, nội dung nhất quán. |
| REST API | Gọi endpoint app và endpoint Bitbucket liên quan. | Status code, response và permission đúng. |
| Webhook | Gửi event thử tới endpoint staging. | Payload, retry và signature/secret hoạt động. |
| CI/CD | Chạy pipeline/build status integration. | Build status và commit/PR association đúng. |
| Search/index | Tìm project, repo, code hoặc dữ liệu app. | Kết quả xuất hiện và không bị thiếu. |
| Git LFS | Clone/pull/push object thử nghiệm. | LFS authentication và transfer thành công. |
| Cluster | Truy cập qua từng node và load balancer. | App hoạt động nhất quán trên các node. |
| Performance | Đo response, startup và background tasks. | Không có suy giảm bất thường so với baseline. |
| Security | Kiểm tra audit, permission boundary và secrets. | App không mở rộng quyền hoặc lộ credential. |

### 13.1. Positive và negative tests

Với app kiểm soát merge, cần cả hai loại:

- **Positive:** PR đáp ứng mọi điều kiện được phép merge sau khi hoàn tất review.
- **Negative:** PR thiếu approval, build fail hoặc vi phạm branch rule phải bị chặn.

Với app phân quyền:

- User được phép truy cập phải thấy đúng tính năng.
- User không có quyền phải bị từ chối.
- Token hết hạn hoặc bị revoke không được tiếp tục dùng.

Với app webhook:

- Event hợp lệ được xử lý một lần theo thiết kế.
- Secret sai, chữ ký sai hoặc payload không hợp lệ bị từ chối.
- Retry không tạo side effect trùng lặp nếu app yêu cầu idempotency.

### 13.2. Kiểm tra tương tác giữa các app

Một app có thể tương thích độc lập nhưng xung đột với app khác. Ví dụ:

- Hai app cùng thêm merge checks hoặc thay đổi PR workflow.
- App security scan ghi build status mà app policy khác đọc.
- App reporting phụ thuộc custom field do app khác tạo.
- Hai app cùng đăng ký event listener hoặc thay đổi giao diện.

Chọn các tổ hợp app quan trọng và kiểm thử chung trên staging. Ghi rõ app pair, phiên bản, test case và kết quả.

## 14. Backup, restore và kế hoạch khôi phục

Nâng cấp có thể thay đổi database schema, dữ liệu app và cấu trúc cấu hình. Một bản backup chỉ có database hoặc chỉ có home directory không đủ để khôi phục toàn bộ instance nhất quán.

### 14.1. Những thành phần cần bảo vệ

| Thành phần | Nội dung cần backup |
| --- | --- |
| External database | Database Bitbucket tại thời điểm nhất quán. |
| Shared home | Repository data, encryption keys trong `shared/keys`, secured configuration trong `shared/secured` và `shared/secrets-config.yaml`. |
| Mesh node homes | Home directory của từng Mesh node nếu instance dùng Bitbucket Mesh. |
| Local home từng node | Cấu hình/local data theo hướng dẫn phiên bản và mô hình triển khai. |
| Installation directory từng node | Binary, cấu hình cài đặt và file tùy chỉnh cần thiết. |
| Cấu hình hệ thống | `bitbucket.properties`, service configuration, proxy/TLS, SSH host keys và cấu hình liên quan. |
| Search | Cấu hình OpenSearch, index strategy và hướng dẫn tái tạo/reindex. |
| Apps | Danh sách app, version, license, cấu hình và dữ liệu riêng của app. |
| Secrets/integrations | Tham chiếu secret, endpoint CI, webhook, SSO và cấu hình kết nối. |

Atlassian hướng dẫn backup Bitbucket home directory và external database; với cluster cần dùng backup strategy phù hợp, như Zero Downtime Backup/DIY Backup hoặc snapshot shared home và database khi các node đã dừng theo đúng hướng dẫn. Nếu dùng Mesh, phải bảo vệ home directory của từng Mesh node. Backup cả encryption keys và secured configuration là thiết yếu vì Bitbucket cần chúng để giải mã secrets khi khôi phục. Search index trên remote OpenSearch có thể được tái tạo từ home và database theo hướng dẫn Atlassian.

**Không dùng Bitbucket Server Backup Client cho một cluster Data Center.** Atlassian ghi rõ Backup Client không tương thích với clustered Data Center, kể cả khi tạm chuyển cluster về một node. Chọn chiến lược backup được hỗ trợ cho topology thực tế.

### 14.2. Kiểm tra khả năng restore

Trước khi production upgrade:

1. Xác nhận backup hoàn tất và có checksum/metadata.
2. Ghi thời điểm, version, node list và database snapshot identifier.
3. Phục hồi backup vào một môi trường độc lập.
4. Khởi động Bitbucket theo hướng dẫn restore.
5. Kiểm tra repository clone, PR, permissions, app data và search.
6. Ghi thời gian restore thực tế và vấn đề phát sinh.

**Backup chỉ được coi là đạt khi đã chứng minh có thể restore.** Một file backup tồn tại không chứng minh rằng dữ liệu có thể phục hồi.

### 14.3. Nguyên tắc rollback

- Không giả định có thể hạ version bằng cách thay binary cũ sau khi database đã migration.
- Chuẩn bị phương án khôi phục **database và home từ cùng một thời điểm nhất quán**.
- Dừng ghi dữ liệu vào instance mới trước khi bắt đầu restore.
- Không trộn database đã migration với home cũ hoặc ngược lại.
- Xác định ai có quyền ra quyết định rollback và điều kiện kích hoạt.
- Sau restore, xác minh clone/fetch, PR, permissions, app và webhook trước khi mở traffic.

Staging rehearsal phải thử ít nhất một lần quy trình restore/rollback ở quy mô đủ để đo thời gian và phát hiện thiếu sót.

## 15. Kiểm tra cluster và các thành phần liên quan

### 15.1. Cluster nodes

Sau khi nâng cấp staging:

- Kiểm tra mỗi node đang chạy đúng version.
- Kiểm tra Cluster monitoring console và node connectivity.
- Kiểm tra shared home mount, database connectivity và cache/lock behavior.
- Truy cập qua load balancer nhiều lần để xác nhận request được phục vụ ổn định.
- Kiểm tra logs của từng node, không chỉ node đầu tiên.
- Xác nhận các app hoạt động nhất quán trên các node.

Theo hướng dẫn upgrade cluster của Atlassian, sau khi nâng cấp tất cả node, khởi động từng node một. Khởi động đồng thời nhiều node có thể gây lỗi nghiêm trọng.

### 15.2. Smart Mirrors

Nếu tổ chức dùng Smart Mirrors hoặc mirror farms:

1. Xem bảng tương thích version giữa primary và mirrors.
2. Kiểm tra phiên bản Git, cấu hình mirror, network và authorization.
3. Nâng cấp primary theo thứ tự được hướng dẫn.
4. Nâng cấp mirrors/mirror farms theo trình tự tương ứng.
5. Authorize lại mirrors nếu được yêu cầu.
6. Xác nhận trạng thái Online và thử clone/fetch từ mirror.

Ví dụ, hướng dẫn Atlassian nêu Bitbucket 8.x mirrors không tương thích với primary Bitbucket 9.0+. Luôn tra bảng version pair của target release, không dùng một quy tắc tương thích cũ cho các bản phát hành mới.

### 15.3. OpenSearch, Mesh và Git

Kiểm tra các dịch vụ này như một phần của upgrade:

- Search endpoint, TLS/authentication, index health và khả năng reindex.
- Nếu nâng lên Bitbucket 10.0 từ single-node dùng bundled OpenSearch, chuẩn bị remote OpenSearch riêng.
- Mesh node version, cấu hình metrics và các property đã đổi tên.
- Git server version trên từng node và Git client version trên workstation/CI.
- Git LFS endpoint, authentication và storage.

Nếu search chưa sẵn sàng hoặc Git server version không được hỗ trợ, không mở traffic production chỉ vì trang web Bitbucket đã tải được.

## 16. Đánh giá kết quả staging và quyết định Go/No-Go

### 16.1. Phân loại kết quả

| Kết quả | Ý nghĩa | Quyết định |
| --- | --- | --- |
| **Pass** | App/flow hoạt động theo expected result, có log/bằng chứng. | Đủ điều kiện đi tiếp nếu tất cả gate khác cũng đạt. |
| **Pass with action** | Có vấn đề nhỏ nhưng đã có owner, workaround và deadline được chấp thuận. | Chỉ đi tiếp khi risk owner phê duyệt. |
| **Blocked** | App Critical hoặc nền tảng chưa tương thích; không có workaround được chấp nhận. | No-Go; chờ vendor fix hoặc thay đổi kế hoạch. |
| **Failed** | Upgrade, migration, restore hoặc workflow cốt lõi thất bại. | No-Go; điều tra và diễn tập lại. |
| **Not tested** | Chưa có bằng chứng cho một thành phần quan trọng. | Không đánh dấu Pass; quyết định dựa trên risk owner và mức độ thiết yếu. |

### 16.2. Go criteria

Chỉ đề xuất Go khi:

- Phiên bản đích và upgrade path được phê duyệt.
- Tất cả platform components đáp ứng supported platforms.
- Không còn app Critical ở trạng thái Incompatible.
- Các app cần thiết đã được cập nhật và kiểm thử thành công.
- Custom apps có artifact/version và owner chịu trách nhiệm.
- App signature verification/trust store hoạt động theo policy.
- Git, PR, merge checks, permissions, CI, webhooks, search và LFS đã được kiểm thử.
- Cluster/mirrors/mesh đạt trạng thái dự kiến.
- Backup đã được restore thử và rollback plan được phê duyệt.
- Downtime window, người trực và kênh thông báo đã được thống nhất.

### 16.3. No-Go triggers

Hoãn production upgrade nếu:

- Database migration thất bại hoặc không thể restore.
- App Critical chưa có bản tương thích và không có phương án thay thế.
- App policy/merge checks bị bỏ qua hoặc hoạt động sai.
- CI/webhook/security integration cốt lõi không chạy.
- Cluster node không đồng bộ hoặc search/repository storage không ổn định.
- Có lỗi nghiêm trọng mới trong logs chưa được giải thích.
- Chưa xác nhận backup, thời gian khôi phục hoặc owner on-call.

### 16.4. Bảng bằng chứng phê duyệt

| Hạng mục | Bằng chứng | Owner | Kết quả |
| --- | --- | --- | --- |
| Product upgrade | Version, release notes, rehearsal log. | Platform admin | Pass/Fail |
| Platform compatibility | Supported platforms matrix. | Infrastructure | Pass/Fail |
| Marketplace apps | UPM report, Marketplace/vendor confirmation. | App owner | Pass/Fail |
| Custom apps | Build artifact, test report, checksum. | Development team | Pass/Fail |
| Git/PR/CI | Test cases, build logs, PR screenshots/logs. | DevOps | Pass/Fail |
| Cluster/mirrors | Node status, mirror authorization, health. | Operations | Pass/Fail |
| Backup/restore | Backup metadata và restore evidence. | DBA/Operations | Pass/Fail |
| Rollback | Runbook, restore duration và approver. | Change owner | Pass/Fail |

Một record máy đọc được giúp so sánh kết quả giữa các lần diễn tập. Ví dụ dưới đây dùng dữ liệu giả:

```yaml
upgrade_rehearsal:
  environment: staging
  source_version: "9.6.x"
  target_version: "10.5.x"
  apps:
    - app_key: "com.example.pr-policy"
      compatibility: compatible
      staging_test: pass
      owner: platform-team
    - app_key: "com.example.legacy-report"
      compatibility: incompatible
      staging_test: blocked
      owner: reporting-team
  gates:
    platform_support: pass
    database_migration: pass
    git_clone: pass
    pull_request: pass
    merge_checks: pass
    backup_restore: pass
  decision: no-go
  reason: "A critical app has no accepted compatibility path."
```

Trong môi trường thật, thay version, app key, owner và kết quả bằng bằng chứng của lần rehearsal tương ứng.

## 17. Troubleshooting khi nâng cấp và kiểm tra app

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| UPM update check không hiển thị kết quả. | Instance offline hoặc không truy cập Atlassian Marketplace. | Kiểm tra network/proxy; đối chiếu Marketplace và hỏi vendor thủ công. |
| App hiển thị Incompatible. | App version chưa hỗ trợ target hoặc chưa có bản mới. | Xác nhận vendor, hoãn upgrade nếu app Critical hoặc lập phương án thay thế. |
| App không cài được, báo signature check failed. | Trust store thiếu certificate, certificate không được tin cậy hoặc file permission sai. | Kiểm tra UPM version, trust store, Atlassian certificates và safety checks. |
| App bị disable sau major upgrade. | Product upgrade có hành vi disable user-installed apps. | Xác minh app version, cập nhật theo thứ tự và bật lại từng app tương thích. |
| App Enabled nhưng chức năng không hoạt động. | API, permission, license, background job hoặc external endpoint lỗi. | Xem app log, audit, license, app settings và gọi test case chức năng. |
| App migration chạy lâu hoặc lỗi. | Dữ liệu lớn, schema change hoặc migration không hoàn tất. | Kiểm tra vendor migration guide, database/logs và thời gian thực tế trên staging. |
| Bitbucket khởi động nhưng search lỗi. | OpenSearch chưa sẵn sàng, cấu hình endpoint hoặc index chưa đúng. | Kiểm tra supported version, connectivity, auth và reindex procedure. |
| Clone/fetch qua proxy thất bại. | Proxy/TLS/header/timeout/context path thay đổi. | So sánh cấu hình trước/sau, test trực tiếp và qua load balancer. |
| Một node lỗi trong khi node khác hoạt động. | Version/config khác nhau, shared home hoặc service config lệch. | So sánh node versions, properties, mounts, logs và service state. |
| Mirror không Online sau upgrade. | Version pair không tương thích hoặc chưa authorize lại. | Kiểm tra compatibility matrix, mirror logs và authorize theo hướng dẫn. |
| Webhook hoặc CI tạo tác động production từ staging. | Staging copy còn outbound endpoint/secret production. | Tắt integration, thay secret và cô lập staging ngay. |
| App xung đột với app khác. | Cùng hook/event/PR extension hoặc dependency version. | Disable theo từng app trên staging, kiểm tra pair và làm việc với vendor. |
| App hoạt động nhưng license không hợp lệ. | License hết hạn hoặc entitlement không bao phủ version mới. | Xác nhận license với vendor trước production rollout. |
| Upgrade thành công nhưng rollback không khả thi. | Backup thiếu hoặc không nhất quán giữa DB và home. | No-Go; hoàn thiện backup/restore rehearsal trước production. |

### 17.1. Trình tự điều tra lỗi plugin

1. Ghi nhận app key, version, target Bitbucket version và thời điểm lỗi.
2. Xem app state trong Manage apps và UPM logs.
3. Đọc application log của tất cả node liên quan.
4. Kiểm tra app license, configuration, trust store và dependencies.
5. Tái hiện lỗi trên staging với cùng app version/config.
6. Disable app có kiểm soát để xác định quan hệ nhân quả nếu an toàn.
7. Gửi vendor evidence gồm app key/version, Bitbucket version, stack trace đã loại bỏ secrets và bước tái hiện.

Không xóa app data hoặc thay đổi database trực tiếp khi chưa có hướng dẫn vendor/Atlassian.

## 18. Bài thực hành tổng hợp

### 18.1. Bối cảnh sandbox

Một tổ chức giả định đang dùng Bitbucket Data Center 9.x với:

- 2 node Bitbucket, external database và shared home.
- 1 external OpenSearch.
- 4 Marketplace apps và 1 custom app.
- Jenkins build status, webhook và Git LFS.

Nhóm muốn đánh giá nâng cấp lên một phiên bản major mới. Đây là tình huống giả lập; người học phải lấy target version và supported platforms thực tế từ tài liệu được cung cấp trong sandbox.

### 18.2. Tạo inventory

Lập bảng:

| App | Version hiện tại | Owner | Criticality | Target compatibility | Quyết định |
| --- | --- | --- | --- | --- | --- |
| PR Policy | 2.4 | Platform team | Critical | Compatible | Test workflow |
| Security Scanner | 5.1 | Security team | High | Compatible, if updated | Update in staging |
| Release Dashboard | 1.8 | DevOps team | Medium | Compatible once both are updated | Product then app |
| Legacy Reporter | 1.2 | Chưa rõ | Low | Incompatible | Xác minh/retire |
| Internal Guard | 3.0 | Engineering | Critical | Chưa có dữ liệu | Build và test custom app |

Các giá trị là dữ liệu giả để luyện cách phân loại, không phản ánh trạng thái app thực.

### 18.3. Thực hiện compatibility check

1. Mở Manage apps → Bitbucket update check.
2. Chọn phiên bản mục tiêu.
3. Chạy Check và ghi lại trạng thái từng app.
4. Với instance offline, lấy thông tin tương thích từ Marketplace/vendor.
5. Đối chiếu app key/version với inventory.
6. Ghi lại app nào cần cập nhật trước, sau hoặc phải giữ disabled.

### 18.4. Dựng staging và upgrade

1. Tạo bản sao staging có database/home riêng.
2. Cô lập webhook, email, CI trigger và secrets.
3. Xác nhận baseline clone, PR, merge checks và app behavior.
4. Backup staging và ghi version hiện tại.
5. Nâng product theo upgrade guide của target.
6. Kiểm tra startup, node status, search và logs.
7. Cài app updates theo thứ tự đã chọn.
8. Bật từng app tương thích và chạy test cases.

### 18.5. Chạy test matrix

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| U01 | UPM check với target version. | Có report trạng thái từng app. |
| U02 | App Critical chưa có compatibility evidence. | Không Go cho production. |
| U03 | App Compatible, if updated. | Bản app mới cài và test thành công trên staging. |
| U04 | App Compatible once both are updated. | Product upgrade rồi app upgrade theo thứ tự được xác nhận. |
| U05 | App Incompatible. | Giữ disabled hoặc có phương án thay thế được phê duyệt. |
| U06 | Cài app khi trust store thiếu certificate. | Signature check từ chối cài; sau khi cấu hình đúng, app hợp lệ cài được. |
| U07 | Tạo PR với điều kiện merge pass. | Merge check cho kết quả đúng. |
| U08 | Tạo PR vi phạm merge check. | Merge bị chặn. |
| U09 | Webhook/CI event trong staging. | Chỉ gửi đến endpoint sandbox. |
| U10 | Clone qua HTTPS/SSH và Git LFS. | Repository và LFS object truy cập được. |
| U11 | Restart từng node. | Cluster health và app state ổn định. |
| U12 | Restore backup staging. | Instance khôi phục được từ backup nhất quán. |

### 18.6. Đưa ra quyết định

Viết một change recommendation ngắn:

- Upgrade target và lý do chọn.
- Danh sách app tương thích, cần cập nhật và chưa tương thích.
- Các rủi ro còn lại và owner.
- Kết quả test critical workflows.
- Backup/restore và rollback evidence.
- Go/No-Go cùng người phê duyệt.

**Tiêu chí đạt:** Người học có thể giải thích vì sao một app được bật, cập nhật, giữ disabled hoặc khiến upgrade phải hoãn; đồng thời đưa ra quyết định dựa trên test evidence thay vì chỉ dựa trên UPM status.

## 19. Checklist trước khi trình duyệt nâng cấp

**Kế hoạch phiên bản**

- [ ] Xác định rõ phiên bản hiện tại và phiên bản đích.
- [ ] Đọc release notes, upgrade notes và end-of-support announcements.
- [ ] Kiểm tra supported platforms cho OS, Java, database, Git, OpenSearch và storage.
- [ ] Kiểm tra thay đổi kiến trúc/configuration riêng của major release.
- [ ] Kiểm tra mirror/mesh version compatibility.

**Apps và plugins**

- [ ] Có inventory Marketplace apps và custom apps.
- [ ] Mỗi app có owner, version, criticality và dependencies.
- [ ] Đã chạy UPM Bitbucket update check hoặc ghi rõ lý do không thể chạy.
- [ ] App offline đã được xác nhận thủ công với Marketplace/vendor.
- [ ] Có target app version và thứ tự upgrade cho từng app.
- [ ] App Critical không còn trạng thái Incompatible chưa được xử lý.
- [ ] Custom apps đã build/test với target API/runtime.
- [ ] UPM signature verification và trust store đã được kiểm tra.
- [ ] Có kế hoạch bật lại app sau major upgrade.

**Staging rehearsal**

- [ ] Staging tách database, home, hostname, secrets và external endpoints.
- [ ] Dữ liệu đã được bảo vệ/masking theo chính sách.
- [ ] Webhook, email và CI trigger không tác động production.
- [ ] Baseline staging ổn định trước upgrade.
- [ ] Product upgrade hoàn tất và tất cả node healthy.
- [ ] Plugin test matrix có kết quả và log bằng chứng.
- [ ] Git, PR, merge checks, CI, webhooks, search và LFS đã test.

**Backup và release**

- [ ] Backup database, home, shared home, node configs và dữ liệu app cần thiết.
- [ ] Restore đã được diễn tập và đo thời gian.
- [ ] Rollback runbook có owner/approver.
- [ ] Có downtime window và thông báo người dùng.
- [ ] Có người trực platform, database, app vendors và CI integrations.
- [ ] Go/No-Go được phê duyệt và có bằng chứng.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cần staging trước khi nâng cấp Bitbucket Data Center?  
**Đáp án:** Để kiểm tra phiên bản, nền tảng, app, cấu hình và workflow trên bản sao cô lập trước khi thay đổi production.

**Câu 2.** Staging cần giống production ở những yếu tố nào?  
**Đáp án:** Topology, phiên bản, database/home, app, proxy, search và các luồng tích hợp quan trọng.

**Câu 3.** Bitbucket update check nằm ở đâu?  
**Đáp án:** Administration → Manage apps → Bitbucket update check.

**Câu 4.** UPM update check có hoạt động khi instance offline không?  
**Đáp án:** Không nếu host application không thể kết nối Atlassian Marketplace; khi đó phải kiểm tra thủ công và xác nhận vendor.

**Câu 5.** Trạng thái Compatible có đảm bảo mọi workflow của app hoạt động không?  
**Đáp án:** Không. Vẫn phải kiểm thử chức năng, cấu hình, license, dữ liệu và tích hợp trên staging.

**Câu 6.** Compatible, if updated có nghĩa gì?  
**Đáp án:** Phiên bản app hiện tại chưa tương thích, nhưng có bản cập nhật sẽ tương thích với phiên bản Bitbucket mục tiêu.

**Câu 7.** Compatible once both are updated có nghĩa gì?  
**Đáp án:** Cần nâng Bitbucket và app theo thứ tự phù hợp; bản app mới có thể không chạy trên Bitbucket hiện tại.

**Câu 8.** Incompatible có nên tự động bỏ qua không?  
**Đáp án:** Không. Nếu app thiết yếu, hoãn nâng cấp hoặc có phương án thay thế được phê duyệt.

**Câu 9.** Vì sao cần kiểm kê custom apps riêng?  
**Đáp án:** Custom app có thể không có thông tin Marketplace/UPM đầy đủ; owner phải xác nhận source, API, build và runtime.

**Câu 10.** UPM 8.0 thay đổi điều gì về app signature check?  
**Đáp án:** App signature check được bật mặc định cho cài đặt app mới; cần trust store có certificate tin cậy.

**Câu 11.** Vì sao cài app có thể báo signature check failed?  
**Đáp án:** Trust store thiếu certificate, certificate không tin cậy, đường dẫn hoặc permission không đúng.

**Câu 12.** Điều gì xảy ra với user-installed apps khi nâng cấp major version theo hướng dẫn Bitbucket 10?  
**Đáp án:** Apps bị disable khi startup; cần xác minh và bật lại app tương thích sau khi nâng cấp.

**Câu 13.** Tại sao staging cần tắt webhook/CI trigger production?  
**Đáp án:** Bản sao có thể phát sinh event giống production và vô tình kích hoạt deployment, email hoặc xử lý dữ liệu thật.

**Câu 14.** Có thể chỉ backup database mà bỏ shared home không?  
**Đáp án:** Không. Cần backup nhất quán các thành phần theo hướng dẫn, gồm database và home/shared home.

**Câu 15.** Sau khi nâng cấp cluster, có nên khởi động mọi node cùng lúc không?  
**Đáp án:** Không. Hướng dẫn yêu cầu khởi động từng node một sau khi tất cả node đã được nâng cấp.

**Câu 16.** Bitbucket 10.0 có thay đổi nào liên quan OpenSearch?  
**Đáp án:** OpenSearch không còn được bundle; single-node dùng bundled search phải kết nối remote OpenSearch riêng.

**Câu 17.** Vì sao cần kiểm tra tương tác giữa các app?  
**Đáp án:** Hai app có thể cùng sửa PR workflow, merge checks, event listeners hoặc phụ thuộc dữ liệu của nhau.

**Câu 18.** Nếu app Critical chưa có bản tương thích, quyết định mặc định nên là gì?  
**Đáp án:** No-Go hoặc hoãn nâng cấp cho đến khi có bản tương thích hay phương án thay thế được chấp thuận.

**Câu 19.** Vì sao phải restore thử backup?  
**Đáp án:** Để chứng minh dữ liệu nhất quán và đo thời gian khôi phục thực tế; file backup tồn tại chưa chứng minh có thể restore.

**Câu 20.** Điều kiện Go quan trọng nhất là gì?  
**Đáp án:** Nền tảng được hỗ trợ, app quan trọng tương thích, workflow cốt lõi đã test, backup/rollback được xác minh và rủi ro còn lại có owner phê duyệt.

## 21. Ghi nhớ

Nâng cấp Bitbucket Data Center an toàn cần một bản staging đại diện production, một inventory app đầy đủ và bằng chứng tương thích cho phiên bản đích. UPM update check giúp phân loại app nhưng chỉ hoạt động khi instance online và kết nối được Marketplace; trạng thái Compatible vẫn phải được kiểm chứng bằng test thực tế. App Marketplace, custom app, license, migration, signature verification và tương tác giữa các plugin đều cần được đánh giá. Diễn tập phải bao gồm database/home, cluster, mirrors, search, proxy, Git, PR, merge checks, CI, webhook và Git LFS. Chỉ đưa production upgrade vào trạng thái Go khi các app Critical và workflow cốt lõi đạt yêu cầu, backup đã restore thử và rollback có người chịu trách nhiệm.

### Tài liệu tham khảo chính thức

- [Atlassian — Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html): upgrade path, major upgrade, app compatibility, staging, backup, cluster nodes và mirrors.
- [Atlassian — Supported platforms, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): OS, Java, database, Git, OpenSearch, Git LFS và tích hợp được hỗ trợ theo version.
- [Atlassian — Checking app compatibility with application updates](https://confluence.atlassian.com/upm/checking-app-compatibility-with-application-updates-273875705.html): UPM update check, điều kiện online mode và các trạng thái tương thích.
- [Atlassian — Configuring UPM app signature check](https://confluence.atlassian.com/upm/configuring-upm-app-signature-check-1489470544.html): UPM 7.1/8.0, trusted certificates, trust store và safety checks.
- [Atlassian — Data recovery and backups](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html): tính nhất quán giữa home, Mesh node homes, database, encryption keys và các chiến lược backup/restore.
- [Atlassian Marketplace](https://marketplace.atlassian.com/): tra app key, vendor, phiên bản và thông tin tương thích được công bố.
