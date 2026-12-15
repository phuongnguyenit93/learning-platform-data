# So sánh Bitbucket Cloud và Bitbucket Data Center

Bitbucket là nền tảng cộng tác trên kho mã Git, hỗ trợ tổ chức repository, quản lý nhánh, phân quyền, pull request (PR), code review và tích hợp quy trình phát hành. Hai lựa chọn triển khai chính là **Bitbucket Cloud** (dịch vụ do Atlassian vận hành) và **Bitbucket Data Center** (phần mềm do doanh nghiệp tự triển khai, vận hành). Cả hai cùng phục vụ quản lý mã nguồn theo nhóm nhưng khác đáng kể về trách nhiệm hạ tầng, quản trị, tích hợp CI/CD và chi phí vận hành.

Sau bài học, người học có thể:

- Phân biệt mô hình SaaS của Cloud với mô hình tự quản trị của Data Center.
- So sánh tổ chức repository, quyền truy cập, code review, merge checks, CI/CD, runner, webhook và bảo mật.
- Chọn phương án phù hợp với một nhóm phát triển dựa trên yêu cầu kỹ thuật, dữ liệu và nguồn lực.
- Nhận diện các điểm cần kiểm tra khi chuyển từ Data Center sang Cloud và diễn giải đúng lộ trình giấy phép Data Center của Atlassian.

## 1. Hai mô hình triển khai

**Bitbucket Cloud** là dịch vụ SaaS truy cập qua Bitbucket trên hạ tầng Atlassian. Doanh nghiệp tạo **workspace**, tổ chức **project** và **repository**, cấp quyền cho thành viên; Atlassian vận hành máy chủ ứng dụng, bảo trì, nâng cấp và hạ tầng lưu trữ dịch vụ. Doanh nghiệp vẫn chịu trách nhiệm về chính sách truy cập, chất lượng mã, tài khoản, cấu hình repository, secret và các hệ thống mà CI/CD triển khai đến.

**Bitbucket Data Center** là sản phẩm tự quản trị, có thể đặt trong trung tâm dữ liệu riêng hoặc trên hạ tầng cloud mà doanh nghiệp kiểm soát. Doanh nghiệp triển khai ứng dụng, kết nối cơ sở dữ liệu và lưu trữ, thực hiện nâng cấp, giám sát, sao lưu, khôi phục, vá bảo mật, quản lý chứng chỉ và vận hành tính sẵn sàng cao. Data Center hỗ trợ kiến trúc nhiều nút và **Smart Mirroring** nhằm phục vụ nhóm phân tán địa lý; lợi ích thực tế phụ thuộc thiết kế hạ tầng.

Lưu ý: **Bitbucket Server** (phiên bản tự quản trị đời trước) và **Bitbucket Data Center** không phải hai tên có thể thay thế cho nhau. Khi so sánh tính năng hoặc lên kế hoạch di chuyển, phải xác định đúng sản phẩm và phiên bản đang sử dụng.

### Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    Dev["Lập trình viên và người review"] --> Choice{"Nền tảng Bitbucket"}
    Choice --> Cloud["Cloud: Atlassian vận hành dịch vụ Git"]
    Choice --> DC["Data Center: doanh nghiệp vận hành dịch vụ Git"]
    Cloud --> CP["Bitbucket Pipelines"]
    CP --> CR["Runner Atlassian hoặc runner tự lưu trữ"]
    DC --> Ext["Bamboo / Jenkins / công cụ CI bên ngoài"]
    CR --> CD["Kiểm thử, build, phát hành"]
    Ext --> CD
~~~

Sơ đồ mô tả nơi vận hành **dịch vụ lưu trữ mã** và **tác vụ build**. Runner của Cloud có thể đặt trên máy của doanh nghiệp, nhưng điều đó **không chuyển repository Bitbucket Cloud thành repository tự lưu trữ**.

## 2. Bảng so sánh nhanh

| Tiêu chí | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Mô hình | SaaS trên hạ tầng Atlassian | Tự triển khai trên hạ tầng doanh nghiệp quản lý |
| Cấu trúc quản lý | Workspace → project → repository | Instance → project → repository |
| Vận hành và nâng cấp | Atlassian thực hiện nâng cấp, bảo trì nền tảng | Đội vận hành tự nâng cấp, vá lỗi, theo dõi tài nguyên và khôi phục |
| Sẵn sàng cao | Theo kiến trúc dịch vụ và cam kết của gói Cloud | Tự thiết kế cụm, cân bằng tải, lưu trữ, cơ sở dữ liệu và quy trình khôi phục |
| Phân quyền | Vai trò workspace, quyền project/repository và branch restrictions | Quyền hệ thống/global, project, repository và branch permissions |
| Pull request và code review | PR, bình luận, yêu cầu review, merge checks | PR, bình luận, yêu cầu review, merge checks |
| Thực thi merge checks | Có kiểm tra ở nhiều gói; **enforce** các kiểm tra theo khả năng của gói, tiêu biểu là Premium | Cấu hình merge checks và chính sách ở cấp phù hợp; khả năng mở rộng qua ứng dụng/hook |
| CI/CD | **Bitbucket Pipelines** tích hợp sẵn; khai báo bằng YAML | Thông thường kết nối **Bamboo, Jenkins** hoặc CI khác; không có Bitbucket Pipelines tích hợp như Cloud |
| Nơi chạy job | Runner Atlassian hoặc **self-hosted runner** của Pipelines | CI agent/runner do hệ thống CI bên ngoài quản lý |
| API, webhook và tích hợp | REST API, webhook, Marketplace/Forge và dịch vụ Atlassian Cloud | REST API, webhook, plugin/hook và tích hợp phù hợp phiên bản Data Center |
| Quản lý danh tính | Tài khoản Atlassian; SSO/IdP và yêu cầu bảo mật nâng cao phụ thuộc gói hoặc Atlassian Guard | Có thể tích hợp hệ thống danh tính và cơ chế xác thực do doanh nghiệp quản lý |
| Vị trí dữ liệu | Theo các lựa chọn và cam kết khả dụng **riêng cho Bitbucket Cloud**; phải kiểm tra yêu cầu residency hiện hành | Doanh nghiệp kiểm soát nơi triển khai mã, log, backup, mạng và lưu trữ |
| Sao lưu/khôi phục | Atlassian có sao lưu phục vụ khắc phục thảm họa của dịch vụ; không mặc định cung cấp khôi phục repository bị người dùng xóa | Doanh nghiệp tự thiết kế, thử nghiệm và chịu trách nhiệm sao lưu/khôi phục |
| Quy mô và giới hạn | Áp dụng quota/giới hạn theo gói, dịch vụ và API | Phụ thuộc giấy phép, cấu hình, tài nguyên và giới hạn của phiên bản triển khai |
| Chi phí | Thuê bao người dùng/gói, tài nguyên CI/CD, lưu trữ bổ sung và tích hợp | Giấy phép đủ điều kiện, máy chủ, vận hành, backup, nâng cấp, HA và công cụ CI |

**Không nên đọc bảng như cam kết tính năng tuyệt đối.** Gói Cloud (Free, Standard, Premium, Enterprise), phiên bản Data Center, ứng dụng cài thêm và chính sách giấy phép có thể làm thay đổi khả năng cụ thể. Chẳng hạn, có merge checks trong Cloud không đồng nghĩa mọi gói đều có quyền **bắt buộc** tất cả kiểm tra phải đạt trước khi merge.

## 3. Tổ chức repository, quyền truy cập và luồng làm việc

### 3.1. Workspace và project không tương đương hoàn toàn

Trong Cloud, **workspace** là đơn vị cộng tác và quản trị quan trọng: chứa các project và repository; quản trị viên workspace điều phối thành viên, một số chính sách và thanh toán. Project giúp nhóm các repository theo ứng dụng hoặc miền nghiệp vụ.

Trong Data Center, một **instance** chứa nhiều project, mỗi project chứa nhiều repository; tổ chức có thể cấp quyền ở tầng hệ thống, project hoặc repository. Data Center không sử dụng workspace theo cùng mô hình của Cloud. Vì vậy, khi di chuyển không thể chỉ đổi một URL rồi giả định quyền, nhóm và cấp quản trị được bảo toàn.

Ví dụ một tổ chức phát triển hệ thống bán hàng:

~~~text
Cloud
  Workspace: commerce-team
    Project: CHECKOUT
      Repository: checkout-api
      Repository: checkout-ui

Data Center
  Instance: bitbucket.corp.example
    Project: CHECKOUT
      Repository: checkout-api
      Repository: checkout-ui
~~~

Đây là tên minh họa. Người học cần phân biệt **cách nhóm kho mã** với **cấp áp dụng chính sách**. Một khác biệt cần rà soát khi migration: Bitbucket Cloud yêu cầu tên repository duy nhất trong phạm vi workspace theo quy tắc đặt tên của Cloud, trong khi Data Center có thể có repository cùng tên ở các project khác nhau.

### 3.2. Phân quyền và bảo vệ nhánh

Cả hai nền tảng đều có thể thực hiện quy trình:

1. Cấp cho lập trình viên quyền đọc và đóng góp tại repository liên quan.
2. Hạn chế thay đổi trực tiếp nhánh chính (ví dụ **main**) và tránh force push/xóa nhánh tùy chính sách hỗ trợ.
3. Yêu cầu tạo PR để thảo luận, kiểm thử và phê duyệt thay đổi.
4. Chỉ merge khi các điều kiện được cấu hình được đáp ứng.

Sự khác biệt nằm ở **mô hình cấp quyền và mức độ cưỡng chế**:

- **Cloud:** kết hợp workspace/project/repository permissions, branch restrictions và merge checks. Với kiểm tra được cấu hình ở dạng gợi ý, người có quyền vẫn có thể merge khi chưa đạt; muốn bắt buộc thực thi cần xác nhận tính năng **enforced merge checks** của gói phù hợp.
- **Data Center:** kết hợp quyền hệ thống/project/repository, branch permissions và merge checks. Quản trị viên có thể chặn push trực tiếp vào nhánh được bảo vệ và mở rộng kiểm tra theo cơ chế ứng dụng/plugin được phiên bản hỗ trợ.

Một cấu hình review hữu ích cho đội phát triển là: không push trực tiếp vào **main**, PR cần hai người phê duyệt độc lập, build thành công, không còn công việc review chưa xử lý, và người tạo PR không tự thay thế quy trình phê duyệt. Các kiểm tra chính xác phải được đánh giá và cấu hình trên từng nền tảng, không giả định chúng luôn có sẵn với cùng tên hoặc cùng khả năng.

### 3.3. Code review có giống nhau không?

Mục tiêu tương tự: reviewer đọc diff, bình luận theo dòng, yêu cầu sửa đổi và đánh giá PR. Tuy nhiên, giao diện, cách hiển thị tác vụ review, quyền phê duyệt, sự kiện webhook, endpoint API và ứng dụng tích hợp **không nhất thiết tương thích một-một**. Nếu tổ chức viết bot tự động nhận xét PR, phải kiểm tra API và payload của môi trường đích trước khi chuyển.

## 4. CI/CD: khác biệt ảnh hưởng trực tiếp quy trình phát hành

### 4.1. Cloud có Bitbucket Pipelines

Trong Cloud, nhóm có thể đặt tệp **bitbucket-pipelines.yml** ở gốc repository để khai báo job kiểm thử, build và triển khai. Pipeline có thể được kích hoạt theo push, nhánh, PR hoặc bằng tay theo cấu hình. Các bước có thể chạy trên hạ tầng Atlassian hoặc trên runner do nhóm tự triển khai.

Ví dụ ứng dụng Node.js: chạy cài dependency và test cho mỗi PR, đồng thời kiểm tra lại trên nhánh main.

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          caches:
            - node
          script:
            - npm ci
            - npm test
  branches:
    main:
      - step:
          name: Validate main
          script:
            - npm ci
            - npm test
~~~

Đây là ví dụ dành cho **Bitbucket Cloud**, giả định repository là dự án Node.js có **package.json**, lockfile và lệnh test phù hợp. Bật Pipelines trong repository và kiểm tra quota/thiết lập của workspace trước khi sử dụng. File này **không** tự tạo job CI trong Bitbucket Data Center.

Khi job cần truy cập tài nguyên nội bộ, Cloud Pipelines có thể dùng **self-hosted runner** đã đăng ký với workspace hoặc repository:

~~~yaml
pipelines:
  default:
    - step:
        name: Run on company runner
        runs-on:
          - self.hosted
          - linux
        script:
          - echo "Build step on registered Linux Docker runner"
~~~

Ví dụ trên minh họa bước chạy trên runner Linux Docker có nhãn phù hợp và đã cấu hình sẵn. Cần bảo vệ runner, giới hạn quyền truy cập mạng, quản lý secret và xác thực nhãn runner. **Vị trí job build không quyết định vị trí lưu mã Git**: repository vẫn thuộc dịch vụ Bitbucket Cloud.

### 4.2. Data Center tích hợp với công cụ CI bên ngoài

Trong Data Center, một luồng điển hình là:

1. Lập trình viên push nhánh và mở PR trong Bitbucket Data Center.
2. Webhook hoặc tích hợp kích hoạt **Bamboo/Jenkins** lấy mã và chạy kiểm thử.
3. Hệ thống CI gửi **build status** về commit/PR qua tích hợp hoặc API.
4. Reviewer xem kết quả; merge checks cho phép hoặc chặn merge theo thiết lập.
5. Sau merge, hệ thống CI/CD triển khai theo quy trình của doanh nghiệp.

Với cách này, tổ chức chủ động vị trí máy build, mạng nội bộ và công cụ CI nhưng cũng phải vận hành chúng, xử lý webhook lỗi, quyền tài khoản dịch vụ, hàng đợi build và cập nhật plugin.

### 4.3. Những điều phải so sánh trước khi chọn CI

| Câu hỏi | Khi dùng Cloud Pipelines | Khi dùng Data Center + CI ngoài |
| --- | --- | --- |
| Ai bảo trì dịch vụ điều phối CI? | Atlassian vận hành Pipelines; nhóm quản lý cấu hình và runner tự lưu trữ nếu có | Đội vận hành quản lý Jenkins/Bamboo và agent liên quan |
| Job có thể chạy trong mạng nội bộ? | Có thể qua self-hosted runner, tùy cấu hình mạng và chính sách | Có, nếu CI/agent triển khai trong mạng đó |
| Kết quả build hiển thị trong PR? | Tích hợp trực tiếp với Pipelines | Qua tích hợp hoặc commit/build status API |
| Chi phí nào dễ phát sinh? | Build minutes, kích thước bước chạy, lưu trữ/runner, gói dịch vụ | Hạ tầng và vận hành CI, giấy phép nếu có, năng lực agent |
| Có thể tái sử dụng file cấu hình nguyên trạng khi chuyển nền tảng? | Không nên giả định | Cần chuyển đổi job và xác nhận trigger/status |

## 5. Bảo mật, tuân thủ và trách nhiệm dữ liệu

### Bitbucket Cloud

- Atlassian phụ trách hạ tầng và cập nhật nền tảng; doanh nghiệp quản lý thành viên, quyền repository, branch restrictions, chính sách phê duyệt và tài khoản tích hợp.
- Xác thực hai bước có thể được người dùng bật; khả năng **bắt buộc** hai bước, danh sách IP cho phép và một số chính sách nâng cao phụ thuộc gói dịch vụ.
- Tích hợp đăng nhập một lần (SSO) với nhà cung cấp danh tính cần kiểm tra gói Enterprise hoặc Atlassian Guard và cấu hình tổ chức.
- Chỉ sử dụng **secured variables**, kho secret hoặc cơ chế cấp danh tính ngắn hạn phù hợp cho thông tin nhạy cảm; không commit khóa API, mật khẩu, token lên Git.
- Về **data residency**, phải kiểm tra trực tiếp tình trạng hỗ trợ và điều kiện của **Bitbucket Cloud** tại thời điểm triển khai; không suy từ khả năng residency của Jira hoặc Confluence sang Bitbucket.
- Sao lưu vận hành của Atlassian nhằm bảo đảm khôi phục dịch vụ sau sự cố **không đồng nghĩa** có chức năng yêu cầu Atlassian khôi phục mọi repository do người dùng vô tình xóa. Tổ chức cần thêm chiến lược sao lưu/xuất bản sao mã nếu có yêu cầu phục hồi độc lập.

### Bitbucket Data Center

- Doanh nghiệp quyết định vị trí dữ liệu và đường mạng, nhưng phải tự bảo vệ máy chủ ứng dụng, cơ sở dữ liệu, storage, máy cân bằng tải, tài khoản quản trị, plugin và các dịch vụ phụ thuộc.
- Có thể triển khai trong vùng mạng hạn chế, tích hợp hệ thống danh tính nội bộ, tùy chỉnh lưu trữ/logging và dùng công cụ kiểm soát an ninh của tổ chức.
- Quyền tự quản trị đi cùng yêu cầu kiểm chứng backup/restore, vá lỗ hổng định kỳ, quản lý chứng chỉ TLS, giám sát công suất, duy trì tính sẵn sàng cao và quy trình ứng phó sự cố.
- Khi bật webhook, REST API, hook hoặc plugin, cần giới hạn quyền token/tài khoản dịch vụ và bảo vệ endpoint nhận sự kiện.

**Kết luận an ninh cần dựa trên ràng buộc thực tế:** Cloud không tự động phù hợp mọi yêu cầu lưu trữ dữ liệu; Data Center cũng không tự động bảo mật hơn chỉ vì đặt trong mạng nội bộ. Phải đánh giá trách nhiệm vận hành, vùng dữ liệu, audit, khả năng phục hồi và yêu cầu kiểm soát cụ thể.

## 6. Chi phí và khả năng mở rộng

Chi phí của Cloud thường dễ thấy ở số người dùng/gói dịch vụ, tài nguyên Pipelines, hạn mức lưu trữ và ứng dụng mở rộng. Đổi lại, đội ngũ không phải tự vận hành cụm máy chủ Bitbucket, cơ sở dữ liệu hoặc lịch nâng cấp ứng dụng.

Với Data Center, đánh giá **tổng chi phí sở hữu (TCO)** phải gồm giấy phép và tính đủ điều kiện sử dụng, hạ tầng nhiều nút nếu cần HA, lưu trữ, database, backup, mạng, giám sát, nhân sự trực vận hành và dịch vụ CI bên ngoài. Doanh nghiệp có thể chủ động tăng tài nguyên hoặc triển khai Smart Mirroring, nhưng vẫn phải kiểm thử thực tế với số repository, khối lượng Git và mức đồng thời mong đợi.

Ví dụ so sánh:

- Nhóm 12 người không có đội vận hành riêng, muốn mở PR và kiểm thử nhanh: chi phí/quản trị ban đầu của Cloud thường thuận lợi hơn.
- Doanh nghiệp nhiều nhóm, kết nối mạng riêng nghiêm ngặt, dữ liệu mã nguồn phải đặt tại vị trí do tổ chức quản lý: Data Center có ưu thế kiểm soát hạ tầng nếu đủ năng lực và giấy phép phù hợp.
- Nhóm có repository trên Cloud nhưng build cần gọi dịch vụ thử nghiệm nội bộ: thử nghiệm Cloud với self-hosted runner trước khi kết luận bắt buộc phải chuyển sang Data Center.

Không sử dụng một con số giá cố định để kết luận: gói, hạn mức, chính sách bán hàng và chi phí vận hành thay đổi theo thời điểm.

## 7. Cách chọn trong các tình huống điển hình

| Tình huống | Ưu tiên xem xét | Lý do và câu hỏi xác minh |
| --- | --- | --- |
| Nhóm sản phẩm nhỏ, cần bắt đầu nhanh, cộng tác từ xa | **Cloud** | Giảm gánh nặng cài đặt và nâng cấp; kiểm tra quyền, gói Pipelines và chi phí người dùng |
| Nhiều repository Git, tích hợp Jira, cần luồng PR chuẩn | **Cả hai** | Hai nền tảng đều đáp ứng lõi Git/PR; so sánh quản trị, plugin và CI hiện có |
| Chính sách yêu cầu mã và backup nằm trong môi trường tự kiểm soát | **Data Center** nếu được cấp phép và đáp ứng vận hành | Xem yêu cầu pháp lý, network isolation, HA, DR, điều kiện giấy phép |
| Muốn chạy build trên máy riêng nhưng không cần tự lưu trữ repository | **Cloud + self-hosted runner** | Runner điều khiển nơi thực thi job; kho Git vẫn do Atlassian lưu trữ |
| Đã đầu tư Jenkins/Bamboo, custom hooks và plugin Data Center | **Đánh giá cả hai với chi phí chuyển đổi** | Lập danh sách các phụ thuộc cần thay thế/viết lại; xem lộ trình giấy phép |
| Đội phát triển phân tán, cần sao chép Git gần các địa điểm | **Đánh giá Smart Mirroring của Data Center** | Xem đặc tính network, nhu cầu đọc Git và chi phí vận hành mirror |

Một trình tự ra quyết định hợp lý:

1. **Xác định yêu cầu không thể thỏa hiệp:** vị trí mã, đường mạng, chính sách truy cập, yêu cầu kiểm toán, RTO/RPO và quyền vận hành.
2. **Kiểm kê quy trình:** số repository, branch rules, reviewer, merge checks, plugin, webhook, API, CI/CD và quyền nhóm.
3. **Chạy thử một repository:** tạo nhánh, push, PR, review, chạy test, khóa merge, triển khai staging và kiểm tra audit.
4. **Ước tính TCO và rủi ro:** tính cả công bảo trì, thất bại pipeline, phục hồi dữ liệu và chi phí migration.
5. **Xác nhận gói và giấy phép:** tính năng Cloud và quyền dùng/duy trì Data Center theo chính sách tại thời điểm quyết định.

## 8. Ví dụ thực tế: bảo vệ nhánh main của nhóm phát triển

Giả sử nhóm xây dựng **checkout-api**, có 8 lập trình viên, một môi trường staging và quy định: mọi thay đổi vào **main** cần PR, hai phê duyệt và kết quả kiểm thử thành công.

**Trên Bitbucket Cloud:**

1. Tạo workspace, project và repository; cấp quyền tối thiểu cho từng vai trò.
2. Cấu hình branch restriction để hạn chế push trực tiếp vào **main**.
3. Bật Pipelines, thêm cấu hình kiểm thử và bảo đảm kết quả build gắn với PR/commit.
4. Cấu hình merge checks với hai approval và build thành công; **xác minh gói hỗ trợ enforced merge checks** trước khi coi đây là chính sách bắt buộc.
5. Đặt secret phát hành trong cơ chế bảo mật thích hợp; dùng deployment permissions nếu gói hỗ trợ.

**Trên Bitbucket Data Center:**

1. Tạo project, repository và cấp quyền project/repository cho các nhóm.
2. Thiết lập branch permissions để ngăn push trực tiếp vào **main**.
3. Liên kết Jenkins/Bamboo; trigger job theo webhook/PR và phản hồi build status.
4. Cấu hình merge checks/ứng dụng phù hợp để cưỡng chế phê duyệt và build thành công.
5. Bổ sung quản trị máy build, backup, log và kế hoạch phục hồi dịch vụ Bitbucket.

**Kiểm chứng chứ không chỉ kiểm tra cấu hình:** thử push thẳng lên **main**, mở PR chỉ có một approval, cho một build thất bại rồi thử merge. Kết quả mong muốn là những thao tác trái chính sách đều bị từ chối trong môi trường thực tế được cấu hình.

## 9. Di chuyển từ Data Center sang Cloud: các khác biệt dễ bỏ sót

Việc di chuyển không đơn thuần là chạy lệnh Git push sang remote mới. Git history có thể sao chép, nhưng quyền người dùng, PR, cấu hình và tích hợp nằm ngoài dữ liệu Git thuần.

**Bitbucket Cloud Migration Assistant** là hướng di chuyển được Atlassian khuyến nghị cho repository và PR từ Data Center. Theo tài liệu di chuyển của Atlassian, cần chú ý:

- Giới hạn/kích thước repository áp dụng cho công cụ di chuyển (tài liệu hướng dẫn hiện công bố ngưỡng **4 GB**).
- Quyền người dùng và thành viên nhóm, quyền project, branch permissions **không tự động được di chuyển đầy đủ**.
- Ứng dụng Marketplace và tích hợp bên ngoài cần đánh giá và cấu hình lại.
- Một số tệp đính kèm PR và cài đặt project có thể nằm ngoài phạm vi migration.
- Repository trùng tên ở các project Data Center khác nhau có thể cần đổi tên để phù hợp quy tắc Cloud.
- URL remote, SSH key, credential, webhook, endpoint API, cấu hình CI/CD và script tự động phải được kiểm tra lại.

Quy trình đề xuất:

1. **Lập inventory**: repository, dung lượng, LFS, PR còn mở, người dùng, nhóm, quyền, plugin, automation và yêu cầu mạng.
2. **Đọc giới hạn công cụ/đích**: phiên bản Data Center hỗ trợ migration, quota Cloud, yêu cầu gói và những trường không chuyển được.
3. **Chạy thử với một project ít rủi ro**: chuyển dữ liệu, tái lập quyền và branch restrictions, so khớp nhánh/tag/PR, chạy lại CI.
4. **Chuẩn bị cutover**: chọn thời điểm đóng băng thay đổi, thông báo URL mới, cập nhật credentials, webhook và tích hợp deployment.
5. **Xác minh sau cutover**: clone/push có phân quyền, PR, merge checks, build status, audit, phương án rollback và bản sao dữ liệu.

**Điểm kiểm tra quan trọng:** Git clone thành công chưa đủ để tuyên bố migration thành công; phải chứng minh luồng PR, quyền truy cập và phát hành vẫn tuân thủ chính sách.

## 10. Lưu ý về lộ trình Data Center sau năm 2026

Atlassian công bố lộ trình kết thúc hỗ trợ **nhiều sản phẩm Data Center** vào **28/03/2029**, cùng các mốc thay đổi bán giấy phép từ **30/03/2026**. Tuy nhiên, **Bitbucket Data Center và Bamboo Data Center là ngoại lệ quan trọng**: Atlassian cho biết hai sản phẩm này **tiếp tục hoạt động và được hỗ trợ theo mô hình giấy phép phù hợp sau năm 2029**, đồng thời công bố **Bitbucket Hybrid License** cho khách hàng hiện hữu nhằm kết hợp khả năng sử dụng Bitbucket Data Center, Bamboo Data Center và Bitbucket Cloud.

Vì vậy, không kết luận rằng **mọi Bitbucket Data Center sẽ ngừng hoạt động vào 28/03/2029**. Đồng thời, ngoại lệ về vòng đời sản phẩm **không tự động bảo đảm mọi khách hàng mới đều có thể mua giấy phép Data Center** sau các mốc thay đổi chính sách bán hàng. Khi đưa ra quyết định mua mới, gia hạn hoặc migration, cần xác minh điều khoản cụ thể với Atlassian/đối tác và đọc thông báo chính thức cập nhật.

## 11. Bài tập vận dụng

**Tình huống:** Công ty A có 25 lập trình viên tại ba quốc gia. Mã nguồn ứng dụng web có thể đặt trên dịch vụ SaaS; quy trình cần hai người review, build thành công và deploy staging. Công ty có một bộ kiểm thử chạy trong mạng nội bộ và không có đội ngũ quản trị Bitbucket chuyên trách.

Hãy đề xuất nền tảng và trả lời:

1. Mã Git và các bước build sẽ chạy ở đâu?
2. Cấu hình nào ngăn push thẳng vào **main** và chặn merge khi thiếu phê duyệt hoặc build lỗi?
3. Kiểm thử nội bộ sẽ nối vào CI/CD bằng cách nào?
4. Nếu một repository bị người dùng xóa, nhóm có kế hoạch khôi phục độc lập nào?
5. Khi nào yêu cầu mới sẽ khiến nhóm phải đánh giá lại lựa chọn nền tảng?

**Hướng giải tham khảo:** Cloud thường là ứng viên phù hợp vì mã được phép lưu trên SaaS, quy mô nhóm vừa và ít nguồn lực quản trị. Có thể sử dụng Cloud Pipelines với self-hosted runner cho test nội bộ; cần kiểm tra gói hỗ trợ enforced merge checks để bảo đảm chính sách PR. Đề xuất này chỉ đạt yêu cầu khi xác minh network/secret của runner, sao lưu phục vụ khôi phục riêng và chi phí gói thực tế. Nếu mã bắt buộc lưu trong môi trường do công ty vận hành, cần đánh giá Data Center và năng lực vận hành kèm điều kiện giấy phép.

## 12. Ghi nhớ và tài liệu đối chiếu

- **Cloud** giảm việc vận hành máy chủ Git, tích hợp **Bitbucket Pipelines**, nhưng vẫn yêu cầu quản trị danh tính, quyền, pipeline, secret và bảo vệ dữ liệu.
- **Data Center** cho phép tự kiểm soát hạ tầng, topology và tích hợp CI riêng, đổi lại phải duy trì đội ngũ vận hành, backup, HA và bảo mật ứng dụng.
- Hai môi trường có chức năng Git/PR tương đồng về mục tiêu; **quyền, API, merge checks và khả năng migration không hoàn toàn đồng nhất**.
- Self-hosted runner trong Cloud **không có nghĩa** repository được self-host.
- Lộ trình Data Center năm 2029 có **ngoại lệ đối với Bitbucket và Bamboo**; luôn kiểm tra giấy phép và tài liệu cập nhật.

Tài liệu chính thức của Atlassian để kiểm tra khi thực hành:

1. [Bitbucket Overview – Cloud và Data Center](https://www.atlassian.com/software/bitbucket/guides/getting-started/overview).
2. [Bitbucket Cloud vs. Data Center – bảng đối chiếu sản phẩm](https://www.atlassian.com/migration/assess/compare-cloud-data-center/bitbucket).
3. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/).
4. [Suggest or require checks before a merge – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).
5. [Runners – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) và [Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/).
6. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/).
7. [Data Center End of Life – ngoại lệ Bitbucket và Bamboo](https://www.atlassian.com/licensing/data-center-end-of-life).

*Ghi chú thời điểm:* Nội dung so sánh phản ánh tài liệu Atlassian được đối chiếu vào **tháng 12/2026**. Tính năng theo gói, giới hạn dịch vụ, chính sách giấy phép và trạng thái data residency cần kiểm tra lại trước khi áp dụng cho môi trường sản xuất.
