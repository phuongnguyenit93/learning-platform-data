# GitLab CI/CD là gì và vai trò trong quy trình bàn giao phần mềm

Khi một nhóm phát triển phần mềm, công việc không kết thúc ở thời điểm lập trình viên viết xong mã nguồn. Thay đổi cần được tích hợp với phần còn lại của hệ thống, kiểm tra, đóng gói thành phiên bản có thể triển khai, rồi chuyển đến môi trường phù hợp. Nếu mỗi bước được thực hiện thủ công theo cách riêng, nhóm dễ bỏ sót thao tác, dùng sai cấu hình hoặc phát hiện lỗi quá muộn.

GitLab CI/CD giúp tự động hóa chuỗi công việc đó ngay trong quy trình quản lý mã nguồn của GitLab. Nhóm mô tả các bước cần thực hiện trong tệp cấu hình .gitlab-ci.yml; GitLab tạo pipeline từ cấu hình này và phân công các job cho GitLab Runner thực thi. Nhờ vậy, mỗi thay đổi có thể được kiểm tra theo cùng một quy trình, kết quả được ghi lại và sản phẩm đầu ra có thể được chuyển tiếp đến bước phát hành.

Trong module thực hành thiết kế pipeline GitLab CI/CD, người học sẽ đi từ cấu trúc pipeline và cách khai báo job, stage, rule, runner đến build, kiểm thử, đóng gói và triển khai. Các nội dung về artifact, cache, secrets, merge request và môi trường phát hành giúp hoàn thiện quy trình bàn giao phần mềm an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích CI, Continuous Delivery và Continuous Deployment, đồng thời phân biệt mục tiêu của từng khái niệm.
- Mô tả vai trò của .gitlab-ci.yml, pipeline, job, stage và GitLab Runner.
- Trình bày cách GitLab CI/CD kết nối các hoạt động từ lúc thay đổi mã nguồn đến khi phần mềm sẵn sàng phát hành.
- Nhận biết vai trò của artifact, cache, biến CI/CD, merge request và environment trong quy trình bàn giao.
- Đánh giá được lợi ích và giới hạn của tự động hóa CI/CD đối với chất lượng, tốc độ và độ tin cậy của bản phát hành.

## Từ thay đổi mã nguồn đến bản phát hành

Hãy hình dung một nhóm đang phát triển dịch vụ web. Một lập trình viên sửa chức năng đăng nhập và đẩy commit lên repository. Nhóm cần trả lời một số câu hỏi trước khi đưa thay đổi vào nhánh chính:

- Mã nguồn có tuân thủ quy ước và có thể biên dịch hoặc build được không?
- Các kiểm thử tự động có thành công không? Thay đổi mới có làm hỏng chức năng cũ không?
- Có thể tạo ra gói phần mềm nhất quán để những người khác kiểm tra hoặc triển khai không?
- Bản build sẽ được đưa đến môi trường thử nghiệm hay môi trường sản xuất? Ai có quyền thực hiện bước đó?

Nếu từng người tự chạy lệnh trên máy của mình, kết quả có thể khác nhau do phiên bản công cụ, biến môi trường hoặc thao tác không giống nhau. Pipeline đưa các bước này vào một quy trình được khai báo và thực thi tự động. Khi có commit hoặc merge request, pipeline có thể chạy kiểm tra, hiển thị trạng thái thành công hay thất bại và lưu lại log để nhóm điều tra khi có lỗi.

Quy trình tổng quát có thể được mô tả như sau:

~~~mermaid
flowchart LR
    A["Commit / Push"] --> B["Pipeline được tạo"]
    B --> C["Build và kiểm tra"]
    C --> D["Đóng gói artifact"]
    D --> E["Triển khai môi trường thử nghiệm"]
    E --> F["Phê duyệt / điều kiện phát hành"]
    F --> G["Triển khai sản xuất"]
~~~

Đây là luồng minh họa. Một dự án có thể có ít hoặc nhiều bước hơn, chạy kiểm thử bảo mật, kiểm thử hiệu năng, tạo image container hoặc triển khai lên nhiều môi trường. Pipeline thực tế phụ thuộc vào kiến trúc ứng dụng, mức độ rủi ro và chính sách phát hành của nhóm.

## CI và CD có nghĩa là gì?

CI/CD là cách gọi phổ biến cho hai nhóm thực hành liên quan: tích hợp liên tục và phân phối hoặc triển khai liên tục.

**Continuous Integration (CI — tích hợp liên tục)** là thực hành đưa các thay đổi mã nguồn vào nhánh dùng chung thường xuyên, sau đó tự động build và kiểm tra chúng. Mục tiêu là phát hiện xung đột và lỗi tích hợp sớm, khi phạm vi thay đổi còn nhỏ và nguyên nhân dễ truy tìm. CI hiệu quả cần có kiểm thử tự động phù hợp; chỉ chạy một lệnh build chưa đủ để chứng minh phần mềm hoạt động đúng.

**Continuous Delivery (phân phối liên tục)** mở rộng CI bằng cách duy trì phần mềm ở trạng thái có thể phát hành. Sau khi vượt qua các bước kiểm tra, phiên bản có thể được đóng gói và triển khai khi tổ chức quyết định. Việc đưa lên production thường vẫn có một điểm kiểm soát như thao tác thủ công, phê duyệt hoặc cửa sổ phát hành.

**Continuous Deployment (triển khai liên tục)** tự động đưa mọi thay đổi đã vượt qua toàn bộ điều kiện chất lượng lên production. Cách làm này đòi hỏi kiểm thử đáng tin cậy, khả năng giám sát tốt và cơ chế khôi phục hoặc giảm thiểu tác động khi có sự cố.

| Thực hành | Trọng tâm | Kết quả mong đợi |
|---|---|---|
| Continuous Integration | Tích hợp và kiểm tra thay đổi thường xuyên | Lỗi được phát hiện sớm; nhánh dùng chung luôn có trạng thái tích hợp được kiểm soát |
| Continuous Delivery | Chuẩn bị phần mềm để có thể phát hành bất cứ khi nào được quyết định | Có phiên bản đã kiểm tra và đóng gói, sẵn sàng triển khai |
| Continuous Deployment | Tự động triển khai thay đổi đạt điều kiện lên production | Bản phát hành được đưa đến người dùng mà không cần thao tác phát hành thủ công cho từng thay đổi |

Continuous Delivery và Continuous Deployment thường được gọi chung bằng chữ CD. Điểm khác biệt dễ nhận biết là có hay không có bước quyết định phát hành production của con người sau khi pipeline hoàn tất. Một tổ chức có thể áp dụng CI và Continuous Delivery trước, rồi chỉ chuyển sang Continuous Deployment khi mức độ tự động hóa và kiểm soát rủi ro đã đáp ứng yêu cầu.

## GitLab CI/CD tổ chức công việc như thế nào?

GitLab CI/CD kết nối cấu hình pipeline trong repository với hạ tầng thực thi job. Các thành phần chính có quan hệ với nhau như sau.

### Tệp cấu hình .gitlab-ci.yml

.gitlab-ci.yml là nơi khai báo pipeline dưới dạng YAML. Tệp thường nằm ở thư mục gốc của repository. Cấu hình cho GitLab biết pipeline có những job nào, mỗi job chạy lệnh gì, thuộc stage nào, dùng môi trường thực thi nào, cần artifact nào và trong điều kiện nào thì job được đưa vào pipeline.

Một cấu hình có thể bắt đầu đơn giản rồi phát triển khi dự án cần thêm kiểm thử, quy tắc chạy, bảo mật hoặc triển khai. GitLab cũng hỗ trợ chia cấu hình thành các tệp được include để những pipeline lớn dễ quản lý hơn.

### Pipeline

Pipeline là một lần thực thi quy trình CI/CD được tạo từ cấu hình. Pipeline gắn với một ngữ cảnh cụ thể, chẳng hạn commit trên branch, merge request, tag hoặc lịch chạy. Pipeline thể hiện trạng thái tổng thể và kết quả của các job thuộc lần chạy đó.

Một repository có thể tạo ra nhiều pipeline theo các sự kiện và quy tắc khác nhau. Ví dụ, pipeline cho merge request có thể tập trung vào kiểm tra trước khi hợp nhất, trong khi pipeline gắn với tag phát hành có thể tạo gói phiên bản và triển khai.

### Job và stage

**Job** là đơn vị công việc mà Runner thực thi. Job thường có một hoặc nhiều lệnh trong phần script; ví dụ chạy linter, thực hiện kiểm thử, build ứng dụng hoặc triển khai.

**Stage** là nhóm logic để sắp xếp các job theo giai đoạn. Các stage được khai báo theo thứ tự. Theo hành vi mặc định, các job trong cùng một stage có thể chạy song song nếu có đủ Runner; stage tiếp theo bắt đầu khi stage trước hoàn tất thành công. Một job thất bại thường làm pipeline dừng trước các stage sau, trừ khi cấu hình cho phép cách xử lý khác.

Vì vậy, nhóm có thể đặt các kiểm tra độc lập trong cùng stage để tiết kiệm thời gian, sau đó chỉ đóng gói khi các kiểm tra cần thiết đã qua. Với pipeline phức tạp, quan hệ phụ thuộc giữa job còn có thể được khai báo chi tiết hơn bằng needs.

### GitLab Runner

GitLab Runner là chương trình nhận job từ GitLab và thực thi chúng trên máy hoặc hạ tầng đã đăng ký. Runner cung cấp môi trường để chạy script, thu thập log và gửi trạng thái về GitLab. Một pipeline có cấu hình đúng vẫn có thể ở trạng thái pending nếu không có Runner phù hợp đang sẵn sàng nhận job.

Runner có thể dùng các executor khác nhau, chẳng hạn Shell, Docker hoặc Kubernetes. Executor quyết định cách job được chạy và mức độ cô lập môi trường. Ví dụ YAML ở phần sau dùng image, vì vậy cần một Runner có executor hỗ trợ container image như Docker hoặc Kubernetes.

### Artifact, cache và biến CI/CD

Các job có thể tạo dữ liệu cần cho những bước sau:

- **Artifact** là đầu ra của job được GitLab lưu giữ theo cấu hình, ví dụ gói build, báo cáo kiểm thử hoặc tệp kết quả. Job ở bước sau có thể tải artifact để tiếp tục xử lý; thành viên nhóm cũng có thể truy cập artifact theo quyền và thời hạn lưu giữ.
- **Cache** giúp tái sử dụng dữ liệu giữa các lần chạy, thường là thư viện phụ thuộc hoặc dữ liệu tải về, nhằm giảm thời gian pipeline. Cache phục vụ tăng tốc và có thể bị làm mới hoặc không còn sẵn có; không nên dùng cache làm nơi lưu trữ đầu ra bắt buộc của một lần build.
- **CI/CD variables** truyền cấu hình vào job, chẳng hạn tên môi trường hoặc thông tin kết nối. Giá trị nhạy cảm nên được quản lý trong phần cài đặt CI/CD của dự án hoặc nhóm với phạm vi, quyền truy cập và tùy chọn bảo vệ phù hợp. Không đưa mật khẩu, token hay khóa riêng trực tiếp vào repository hoặc in chúng ra log.

### Rule, merge request và environment

Rules giúp xác định job nào được thêm vào pipeline và trong điều kiện nào job được chạy. Nhờ đó, nhóm có thể phân biệt công việc khi push lên branch, khi mở merge request hoặc khi tạo tag. Cấu hình cần được thiết kế nhất quán để tránh tạo nhiều pipeline không cần thiết hoặc bỏ sót kiểm tra quan trọng.

Merge request là điểm phối hợp để xem xét thay đổi trước khi hợp nhất. Trạng thái pipeline cung cấp bằng chứng về các kiểm tra tự động; người review có thể dùng kết quả đó cùng với nội dung diff và đánh giá kỹ thuật để quyết định có chấp nhận thay đổi hay không.

Environment biểu diễn nơi ứng dụng được triển khai, chẳng hạn development, staging hoặc production. Gắn job triển khai với environment giúp theo dõi phiên bản được đưa đến từng môi trường. Những môi trường quan trọng có thể được bảo vệ bằng quyền triển khai, điều kiện phê duyệt và quy tắc vận hành của tổ chức.

## Ví dụ pipeline tối giản

Đoạn cấu hình dưới đây minh họa hai stage: kiểm tra và đóng gói. Hai job lint và unit_test cùng thuộc stage verify, vì vậy chúng có thể chạy song song nếu Runner đáp ứng. Job package thuộc stage tiếp theo và tạo một artifact mẫu.

~~~yaml
stages:
  - verify
  - package

lint:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Kiểm tra quy ước mã nguồn"

unit_test:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Chạy kiểm thử đơn vị"

package:
  stage: package
  image: alpine:3.20
  script:
    - mkdir -p dist
    - printf 'Build output\n' > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Trong ví dụ:

1. stages khai báo thứ tự các giai đoạn của pipeline.
2. lint, unit_test và package là tên ba job. Mỗi job có stage để xác định vị trí trong quy trình.
3. image chọn container image làm môi trường chạy lệnh. Runner phải hỗ trợ executor tương ứng và có thể tải image này.
4. script chứa các lệnh được thực thi. Trong dự án thật, phần kiểm tra và kiểm thử sẽ gọi công cụ của ngôn ngữ hoặc framework đang sử dụng.
5. artifacts.paths chỉ định thư mục đầu ra cần lưu; expire_in đặt thời hạn lưu giữ artifact.

Đây là ví dụ minh họa cấu trúc. Hai lệnh echo chưa thực hiện lint hay kiểm thử thật, và tệp được tạo trong dist/ không phải gói ứng dụng có thể phát hành. Khi áp dụng cho dự án, cần thay chúng bằng lệnh build, kiểm thử và đóng gói thực tế, đồng thời xác định chính xác những tệp đầu ra cần lưu.

## GitLab CI/CD đóng vai trò gì trong quy trình bàn giao?

GitLab CI/CD giúp kết nối hoạt động phát triển với hoạt động kiểm thử và vận hành thông qua một quy trình có thể lặp lại. Vai trò của nó thể hiện ở một số khía cạnh.

**Chuẩn hóa cách kiểm tra thay đổi.** Mọi commit hoặc merge request thuộc cùng một luồng có thể được kiểm tra bằng cùng cấu hình. Nhóm giảm phụ thuộc vào trí nhớ và thao tác riêng của từng lập trình viên.

**Phản hồi sớm và có bằng chứng.** Pipeline trả về trạng thái, log và báo cáo từ các job. Khi một kiểm thử thất bại, nhóm có thể điều tra gần với thời điểm thay đổi được đưa vào, thay vì chờ đến giai đoạn tích hợp hoặc phát hành cuối cùng.

**Tạo đầu ra nhất quán.** Build và đóng gói trong môi trường được kiểm soát giúp các bước sau sử dụng cùng một artifact đã được tạo ra. Điều này hỗ trợ truy vết phiên bản và giảm sai khác giữa gói được kiểm tra với gói được triển khai.

**Điều phối phát hành.** Các job triển khai có thể đưa ứng dụng đến môi trường thử nghiệm hoặc production theo quy tắc của dự án. Nhóm có thể kết hợp tự động hóa với thao tác thủ công, phê duyệt hoặc giới hạn quyền cho môi trường nhạy cảm.

**Tăng khả năng quan sát quy trình.** Lịch sử pipeline, trạng thái job, log và artifact tạo ra dấu vết để nhóm hiểu một thay đổi đã đi qua những bước nào, bước nào thất bại và phiên bản nào đã được tạo.

**Hỗ trợ cộng tác.** Khi trạng thái pipeline gắn với merge request, lập trình viên và người review có chung tín hiệu về kết quả kiểm tra. Các điều kiện bắt buộc có thể được dùng để ngăn thay đổi chưa đạt yêu cầu đi tiếp trong quy trình hợp nhất.

## Ví dụ thực tế: xử lý một thay đổi trong merge request

Một lập trình viên cập nhật API thanh toán và mở merge request. Nhóm có thể tổ chức luồng như sau:

1. Pipeline merge request chạy các bước kiểm tra định dạng, phân tích tĩnh, kiểm thử đơn vị và kiểm thử tích hợp phù hợp.
2. Nếu một job thất bại, trạng thái được hiển thị trên merge request. Lập trình viên xem log, sửa lỗi và đẩy commit mới để pipeline chạy lại.
3. Khi các điều kiện bắt buộc đạt yêu cầu, người review xem xét thay đổi và quyết định hợp nhất theo quy trình của nhóm.
4. Pipeline trên nhánh chính tạo gói build hoặc image container, lưu đầu ra dưới dạng artifact và có thể triển khai lên staging.
5. Nhóm kiểm tra ứng dụng trên staging. Việc triển khai production diễn ra theo chính sách phát hành, có thể cần người có thẩm quyền phê duyệt.
6. Sau triển khai, nhóm theo dõi ứng dụng bằng hệ thống giám sát và xử lý sự cố nếu có.

Trong luồng này, CI giúp xác nhận thay đổi được tích hợp và kiểm tra; Continuous Delivery giúp chuẩn bị phiên bản có thể phát hành; còn việc tự động đưa mọi thay đổi lên production hay không là quyết định về mô hình vận hành của tổ chức.

## Giới hạn và nguyên tắc sử dụng

Pipeline xanh chỉ cho biết các job đã cấu hình hoàn tất theo điều kiện thành công. Nó không tự chứng minh phần mềm không có lỗi. Nếu bộ kiểm thử thiếu tình huống quan trọng, dữ liệu kiểm thử không đại diện hoặc job chỉ chạy lệnh placeholder, pipeline có thể thành công trong khi sản phẩm vẫn có vấn đề.

Một pipeline cũng phụ thuộc vào chất lượng hạ tầng Runner. Runner hết tài nguyên, mất kết nối hoặc không đáp ứng yêu cầu executor có thể làm job chờ hoặc thất bại dù mã nguồn không sai. Vì vậy, cần theo dõi cả cấu hình pipeline lẫn năng lực và độ tin cậy của môi trường thực thi.

Khi xây dựng quy trình, nhóm nên:

- Chạy những kiểm tra có giá trị ở thời điểm sớm nhất và giữ phản hồi đủ nhanh để lập trình viên xử lý.
- Chọn điều kiện chạy rõ ràng cho branch, merge request, tag và lịch chạy; kiểm tra để không bỏ qua các nhánh phát hành quan trọng.
- Lưu artifact cần thiết với thời hạn phù hợp; dùng cache cho dữ liệu có thể tái tạo và dùng artifact cho đầu ra cần chuyển giao.
- Quản lý secrets theo quyền tối thiểu, giới hạn phạm vi sử dụng và tránh để lộ trong mã nguồn hoặc log.
- Tách môi trường thử nghiệm và production; kiểm soát ai có thể triển khai đến môi trường quan trọng.
- Kết hợp kiểm thử tự động với review mã nguồn, giám sát sau triển khai và kế hoạch khôi phục khi phát hành có vấn đề.

GitLab CI/CD cung cấp cơ chế để tự động hóa và điều phối quy trình, nhưng nhóm phát triển vẫn phải quyết định kiểm tra điều gì, điều kiện phát hành nào là phù hợp và cách phản ứng khi hệ thống gặp sự cố.

## Ghi nhớ

- CI tự động hóa việc tích hợp và kiểm tra thay đổi thường xuyên.
- Continuous Delivery duy trì phiên bản ở trạng thái có thể phát hành; Continuous Deployment tự động đưa thay đổi đạt điều kiện lên production.
- .gitlab-ci.yml mô tả pipeline; pipeline gồm các job được tổ chức theo stage; GitLab Runner thực thi job.
- Artifact lưu đầu ra của job để sử dụng hoặc tải xuống; cache giúp tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại.
- Rules, merge request và environment giúp điều khiển khi nào công việc chạy, xem xét thay đổi và theo dõi nơi phần mềm được triển khai.
- Tự động hóa cải thiện tính nhất quán và khả năng truy vết, nhưng chất lượng cuối cùng vẫn phụ thuộc vào kiểm thử, cấu hình, bảo mật và vận hành.

## Câu hỏi tự kiểm tra

1. Vì sao một nhóm nên chạy kiểm thử tự động sau mỗi thay đổi mã nguồn thay vì đợi đến trước ngày phát hành?
2. Continuous Delivery khác Continuous Deployment ở điểm nào trong quyết định triển khai production?
3. Pipeline có ba stage verify, package và deploy. Nếu một job thông thường trong verify thất bại, điều gì thường xảy ra với các stage tiếp theo?
4. Vì sao artifact phù hợp để chuyển gói build giữa các job, còn cache phù hợp để tăng tốc tải thư viện phụ thuộc?
5. Một pipeline luôn thành công nhưng ứng dụng vẫn lỗi khi người dùng sử dụng. Những nguyên nhân nào liên quan đến phạm vi kiểm thử hoặc cấu hình pipeline cần được xem xét?

