# Phối hợp chính sách cập nhật image với đóng băng phát hành và quay lui

Đóng băng phát hành chỉ có ý nghĩa khi những thành phần tự động có cùng một cách hiểu về điều được phép thay đổi. Nếu Argo CD đang chặn sync nhưng Image Updater vẫn ghi image mới vào Git, hệ thống chưa dừng thay đổi desired state. Khi cửa sổ mở lại, các cập nhật đang chờ có thể được triển khai ngay.

Quay lui cũng có vấn đề tương tự. Một lần đưa workload về image tốt không đủ nếu policy vẫn cho phép bot chọn lại image lỗi ở vòng tiếp theo.

Bài học xây dựng cách phối hợp ba lớp: lựa chọn image, write-back và sync. Ví dụ Image Updater dùng mô hình CRD đối chiếu với v1.4.1; hành vi Argo CD cần được kiểm tra ở đúng phiên bản đang vận hành.

## 1. Xác định chính xác điều cần đóng băng

“Đóng băng” có thể mang những ý nghĩa khác nhau:

| Phạm vi | Điều muốn giữ ổn định | Điều cần kiểm soát |
|---|---|---|
| Đóng băng lựa chọn image | Không tạo lựa chọn image mới | Policy và phạm vi Image Updater |
| Đóng băng desired state | Nhánh triển khai/tham số Application không đổi | Write-back, merge và các tác nhân ghi |
| Đóng băng triển khai | Không bắt đầu thay đổi workload ngoài ngoại lệ | Sync policy, sync window và quyền thao tác |
| Đóng băng một release | Chỉ giữ artifact đã được chấp nhận | Image reference và revision cấu hình |
| Đóng băng production | Chỉ production bị hạn chế | Selector và quyền theo môi trường |

Một nhóm có thể cho phép bot tiếp tục tạo PR trong thời gian freeze nhưng không cho merge vào nhánh triển khai. Nhóm khác muốn tạm ngừng cả đề xuất để giữ một mốc desired state ổn định.

Cả hai đều có thể hợp lý nếu được định nghĩa rõ. Không gọi một hệ thống “đã freeze” mà không nói freeze ở lớp nào, cho những ứng dụng nào và ngoại lệ được xử lý ra sao.

Đóng băng phát hành cũng cần phân biệt với yêu cầu giữ nguyên mọi biến động runtime. Kubernetes có thể khởi động lại Pod, thay ReplicaSet theo operation đã được khởi tạo, hoặc điều chỉnh theo các controller được phép. Hãy xác định phạm vi thay đổi mà quy trình đang kiểm soát.

## 2. Ba lớp cần phối hợp

~~~mermaid
flowchart LR
    A[Registry có image mới] --> B[Policy chọn ứng viên]
    B --> C[Image Updater write-back]
    C --> D[Git hoặc tham số Application]
    D --> E[Argo CD compare]
    E --> F[Gate sync]
    F --> G[Workload và runtime]
    H[Freeze lựa chọn] -.-> B
    I[Freeze nguồn và merge] -.-> C
    I -.-> D
    J[Freeze triển khai] -.-> F
~~~

Một trigger nhanh như webhook không thay thế các gate này. Nó có thể làm hệ thống nhìn thấy thay đổi sớm hơn, nhưng không quyết định thay đổi có được chấp nhận vào release hay không.

Các tín hiệu cũng cần được tách:

~~~text
Không có sync mới
  ≠ không có commit image mới

Bot không ghi Git
  ≠ không có người hoặc CI khác ghi Git

Desired state đã quay lui
  ≠ mọi Pod đã dùng artifact tốt
~~~

Thiết kế phối hợp phải kiểm tra đúng lớp, thay vì chỉ nhìn một trạng thái tổng thể.

## 3. Vì sao chỉ chặn sync chưa đủ?

Giả sử production đang chạy image `1.4.1`.

~~~text
Thứ Sáu 18:00: bắt đầu freeze.
Thứ Bảy: registry có 1.4.2.
Image Updater ghi 1.4.2 vào nhánh triển khai.
Chủ Nhật: registry có 1.4.3.
Image Updater ghi tiếp 1.4.3.
Thứ Hai: cửa sổ sync mở.
~~~

Nếu Application bật automated sync và không còn gate khác, nó có thể tiếp tục xử lý desired state mới nhất phù hợp. Việc freeze trước đó không tự tạo một vòng review cho các commit đang chờ.

Một luồng theo nhánh thường hướng tới trạng thái hiện tại của nhánh, không bảo đảm mỗi commit trung gian sẽ được triển khai thành một release riêng. Vì vậy không nên nghĩ rằng mở lại sẽ “đi lần lượt qua mọi phiên bản để kiểm tra”.

Bài toán cần giải quyết là backlog trước khi mở lại:

- Desired revision hiện tại là gì?
- Image reference hiệu lực là gì?
- Có PR hoặc commit tự động nào chưa được review?
- Có operation đã được tạo trước khi gate thay đổi không?
- Artifact mới nhất có thực sự được phép triển khai sau freeze không?

Nếu không trả lời các câu hỏi đó, lịch mở cửa sổ có thể trở thành một lần phát hành ngoài dự kiến.

## 4. Vai trò của policy cập nhật image

Policy quy định ứng viên nào Image Updater được cân nhắc. Nó có thể gồm version constraint, tag filter, danh sách bỏ qua và strategy.

Ví dụ hoạt động bình thường:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-prod-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: git
    gitConfig:
      branch: main
  applicationRefs:
    - namePattern: catalog-prod
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            allowTags: 'regexp:^1\.4\.[0-9]+$'
            ignoreTags:
              - latest
              - dev
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

Ví dụ giả định Application dùng Helm với hai tham số tương ứng và registry/repository của lab đã được chuẩn bị. URL `example.com` là placeholder, không phải hạ tầng có sẵn.

Các field chọn tag giúp giới hạn phạm vi release, nhưng không hiểu lịch freeze của tổ chức nếu lịch đó chưa được nối vào một cơ chế điều khiển.

### 4.1. Tạm ngừng cân nhắc mọi tag của một image

[Tài liệu images của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#ignoring-certain-tags) mô tả cách tạm dừng cập nhật bằng việc bỏ qua mọi tag:

~~~yaml
images:
  - alias: catalog
    imageName: registry.example.com/team/catalog:~1.4.0
    commonUpdateSettings:
      updateStrategy: semver
      ignoreTags:
        - "*"
~~~

Đây là fragment tại cấp image. Khi tích hợp, giữ nguyên selector, mapping, credential và các thiết lập khác cần thiết; không thay cả CR bằng một fragment thiếu field.

Dấu `*` cần được đặt trong dấu nháy để biểu diễn chuỗi YAML. `ignoreTags` dùng kiểu pattern của cơ chế này, không phải nơi viết một regular expression bất kỳ.

### 4.2. Ý nghĩa và giới hạn của cách này

Nó làm tập ứng viên của image đó rỗng theo policy đang có hiệu lực. Nó không:

- Revert commit đã được ghi.
- Xóa một PR đang mở.
- Thu hồi operation Argo CD đã được khởi tạo.
- Dừng mọi writer khác.
- Tự hủy tác vụ updater đã lấy snapshot cấu hình cũ.
- Tự ghi lý do freeze hoặc thời hạn khôi phục.

Trong [luồng lọc tag tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/registry.go), ignore list là một điều kiện loại ứng viên trước khi xử lý tiếp. Cần kiểm chứng policy mới đã được controller đọc và không còn thay đổi đang xử lý theo snapshot cũ.

Đây là một biện pháp vận hành ở lớp lựa chọn, không phải một khóa giao dịch nguyên tử cho toàn bộ luồng phân phối.

### 4.3. Ghi nhớ cấu hình cần khôi phục

Trước khi thay ignore list, lưu baseline tại nguồn quản lý:

~~~text
Application/image:
baseline strategy:
baseline constraint:
baseline allowTags:
baseline ignoreTags:
freeze change:
người chịu trách nhiệm:
điều kiện kết thúc:
~~~

Khi mở lại, không xóa toàn bộ ignore list một cách mù quáng. Danh sách cũ có thể đang loại các phiên bản lỗi hoặc tag không được phép dùng.

## 5. Dùng selector để kiểm soát phạm vi môi trường

Một lựa chọn thiết kế khác là chỉ cho updater xử lý các Application có một label điều khiển do tổ chức quản lý.

Fragment CR:

~~~yaml
spec:
  applicationRefs:
    - namePattern: catalog-prod
      labelSelectors:
        matchLabels:
          delivery.example.com/image-updates: enabled
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
~~~

Application khi cho phép cập nhật:

~~~yaml
metadata:
  labels:
    delivery.example.com/image-updates: enabled
~~~

Trong freeze, nguồn quản lý có thể đổi giá trị label sang `frozen` để Application không còn match điều kiện trên.

Label này là quy ước do ví dụ thiết kế, không phải annotation pause tích hợp sẵn của Image Updater. Nó chỉ có tác dụng vì CR dùng selector tương ứng.

Theo [Application configuration tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/applications.md), name pattern và label selector tham gia chọn Application. Dù dùng selector, vẫn phải kiểm tra toàn bộ CR khác có thể chọn cùng ứng dụng.

### 5.1. Thay đổi tại nguồn sở hữu Application

Nếu Application do ApplicationSet sinh ra, sửa label ở child có thể bị controller tạo lại từ template. Cần đưa thay đổi freeze vào nơi đang sở hữu field đó.

Nếu Application được một App of Apps quản lý, cập nhật đúng nguồn Git của Application. Một sửa live ngắn hạn chưa được hợp thức hóa có thể bị hoàn nguyên.

Selector cũng không thay thế RBAC. Một tác nhân có quyền sửa CR hoặc label có thể mở lại phạm vi xử lý; quyền điều khiển freeze cần được xác định như một phần của release process.

### 5.2. Chọn một cách điều khiển rõ ràng

Không cần đồng thời dùng mọi cơ chế cho mọi ứng dụng. Có thể chọn:

- Freeze một image: thay policy ở cấp image.
- Freeze một tập Application: dùng selector đã được thiết kế.
- Freeze toàn bộ updater chuyên dụng cho production: điều khiển instance theo cơ chế vận hành đã chọn.

Nếu instance dùng chung cho dev và production, dừng toàn bộ có thể ảnh hưởng ngoài phạm vi mong muốn. Phân chia ownership từ trước giúp thao tác freeze hẹp và dễ xác minh hơn.

Không tự thêm các field như `spec.paused` hay `spec.suspend` chỉ vì công cụ khác có field tương tự. Kiểm tra API của release Image Updater đang dùng.

## 6. Chặn write-back và merge theo mô hình đang dùng

### 6.1. Git write-back trực tiếp

Nếu bot ghi vào nhánh mà Application đang theo dõi, commit là một thay đổi desired state có thể được Argo CD đọc.

Freeze desired state cần bao phủ cả bot và những writer khác:

~~~text
Image Updater
CI cập nhật manifest
người vận hành
bot dependency
quy trình promotion
~~~

Bảo vệ nhánh, quyền bot và quy trình merge phải phản ánh phạm vi này. Giảm quyền ghi của một bot không ngăn các bot khác tiếp tục cập nhật cùng file.

### 6.2. Write-back qua PR

Nếu phiên bản hỗ trợ và được cấu hình Git PR mode, có thể cho phép tiếp tục tạo đề xuất nhưng giữ merge gate trong thời gian freeze.

[Tài liệu update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/) phân biệt ghi Git và các tùy chọn PR. Không gọi mọi Git write-back là một luồng có review; push trực tiếp vào nhánh triển khai và tạo PR là hai mô hình khác nhau.

Trong mô hình cho phép PR lúc freeze, phải quy định:

- PR có được tự cập nhật theo tag mới không?
- Approval có mất hiệu lực khi candidate đổi không?
- PR cũ được đóng, thay thế hay review lại thế nào?
- Mở freeze có tự bật auto-merge không?
- Artifact được chọn ở thời điểm nào?

Một PR đã được duyệt cho image A không tự chứng minh image B được bot cập nhật sau đó cũng đã được duyệt.

### 6.3. Phương thức argocd write-back

Phương thức này cập nhật tham số nguồn của Application đang tồn tại. Freeze merge Git không đủ nếu updater vẫn có thể sửa Application qua đường này.

Cần kiểm soát policy/phạm vi updater và quyền API phù hợp, đồng thời xác định nguồn canonical của Application. Nếu Git hoặc ApplicationSet áp lại field cũ, nó có thể cạnh tranh với thay đổi trực tiếp.

Đừng dùng việc tắt automated sync làm bằng chứng bot không còn ghi tham số. Sync policy và write-back là hai đường riêng.

### 6.4. Cẩn thận với chế độ useAnnotations

Nếu CR dùng `useAnnotations: true` ở bản hỗ trợ, các thiết lập image/write-back có thể được lấy từ annotations thay cho các field CR bạn vừa sửa.

Đổi `ignoreTags` trong một phần CR không có hiệu lực ở chế độ đang dùng sẽ không tạo freeze thật. Ghi rõ nguồn policy có hiệu lực và đọc lại cả Application cùng CR trước khi xác nhận.

## 7. Dùng sync window cho lớp triển khai

Argo CD có sync windows trong AppProject để cho phép hoặc chặn sync theo lịch và phạm vi ứng dụng.

Fragment minh họa cho một lịch freeze cuối tuần:

~~~yaml
spec:
  syncWindows:
    - kind: deny
      schedule: "0 18 * * 5"
      duration: 63h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - catalog-prod
      manualSync: false
~~~

Ý định: cửa sổ deny bắt đầu 18:00 thứ Sáu, kéo dài 63 giờ tới 09:00 thứ Hai theo timezone được khai báo. Đây là lịch lặp hằng tuần, không phải một mốc freeze một lần có năm bắt đầu/kết thúc.

Fragment cần được tích hợp vào AppProject đúng, giữ các cấu hình khác. Kiểm tra field và timezone trên phiên bản Argo CD đang dùng.

[Tài liệu sync windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/) mô tả các quy tắc allow/deny, selector và khả năng cho manual sync. Khi nhiều window cùng áp dụng, cần kiểm tra trạng thái hiệu lực; không chỉ xem một entry vừa thêm.

### 7.1. Tránh phạm vi quá rộng

Một window có thể chọn theo application, namespace đích hoặc cluster. Việc kết hợp selector có quy tắc riêng, mặc định có thể là OR.

Vì vậy không nên thêm cả application và namespace với suy nghĩ “phải khớp cả hai” khi chưa xác minh cấu hình. Với bài thực hành, một tên Application cụ thể dễ kiểm soát hơn một tập wildcard rộng.

Đừng để freeze workload vô tình chặn luôn Application đang phân phối cấu hình điều khiển freeze nếu kiến trúc cần nó để mở/đóng gate.

### 7.2. Window không phải khóa toàn bộ hệ thống

Sync window không khóa Git, registry hoặc mọi Kubernetes API writer. Cần kiểm thử các đường thao tác thực sự được phép trong hệ thống, bao gồm ngoại lệ vận hành và rollback.

Quyền sửa AppProject hoặc quyền thao tác trực tiếp cluster cũng nằm ngoài ý nghĩa của một lịch cron. Vì vậy cửa sổ sync cần đi cùng mô hình quyền và audit của tổ chức.

### 7.3. Operation đã bắt đầu cần được xử lý riêng

Không giả định bắt đầu deny window làm mọi side effect trước đó biến mất. Một apply đã gửi, Pod đã tạo hoặc migration đã chạy không được “chưa từng xảy ra” chỉ vì gate đổi.

Một số phiên bản có thiết lập `syncOverrun` cho việc xử lý sync đi qua ranh giới window. Hãy kiểm tra hành vi của bản đang vận hành và operation hiện tại, thay vì dựa vào một quy tắc chung cho mọi release.

Nếu cần dừng một operation, xác định trạng thái và cơ chế điều khiển phù hợp. Terminate operation không tương đương rollback các thao tác đã hoàn thành.

## 8. Tắt automated sync là một lựa chọn khác, với giới hạn riêng

Một cấu hình phiên bản hỗ trợ có thể biểu diễn:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
~~~

Điều này ngăn cơ chế automated sync theo cấu hình đó, nhưng không tự ngăn manual sync, bot write-back hoặc các công cụ khác sửa cluster.

[Tài liệu automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) mô tả trạng thái enabled và giới hạn rollback. Với Application được sinh bởi ApplicationSet, phải thay đổi ở nguồn sở hữu policy hoặc dùng cơ chế điều khiển phù hợp; sửa child có thể không bền.

Không đặt `selfHeal: false` rồi coi là đã tắt mọi automated deployment. Self-heal và việc triển khai khi nguồn đổi là những ý nghĩa khác nhau.

Trong nhiều hệ thống, lựa chọn giữa sync window và thay enabled phụ thuộc phạm vi và thời hạn freeze. Dù chọn gì, cần kiểm chứng trạng thái live sau khi controller nguồn đã áp cấu hình.

## 9. Một quy trình bắt đầu freeze có thể kiểm chứng

Nên có hai mốc:

~~~text
requested_at: yêu cầu bắt đầu freeze
effective_at: đã xác nhận các gate và công việc liên quan đạt điều kiện
~~~

Khoảng giữa hai mốc là giai đoạn chuyển trạng thái, không nên mặc định bằng 0.

### 9.1. Ghi mốc release hiện tại

Ghi nhận theo từng Application:

- Git revision hoặc tập revision đang được chấp nhận.
- Full image reference và digest tương ứng nếu có.
- Desired manifest hiệu lực.
- Trạng thái sync operation.
- Deployment/ReplicaSet/Pod đang phục vụ.
- Policy updater và write-back target.
- Các PR/commit đã có nhưng chưa triển khai.

Không chỉ ghi tag `stable` nếu tag có thể đổi. Một record phục hồi cần nhận diện artifact đủ chính xác để lấy lại.

### 9.2. Áp dụng các gate theo kế hoạch

Một trình tự thiết kế:

~~~text
Chặn đường triển khai ngoài ngoại lệ
  → ngăn lựa chọn/write-back ngoài phạm vi freeze
  → kiểm tra các writer khác
  → rà operation và commit/PR đang xử lý
  → xác nhận baseline hiệu lực
  → ghi effective_at
~~~

Trình tự cụ thể phải phù hợp hệ thống; ví dụ có thể cần khóa merge trước khi cập nhật selector. Điều cần bảo đảm là không để một khoảng chuyển đổi chưa được quan sát bị gọi là freeze hoàn chỉnh.

### 9.3. Không dùng im lặng ngắn làm bằng chứng duy nhất

Không có commit trong 30 giây chưa chứng minh bot đã đọc policy mới. Kiểm tra:

- Đối tượng live có giá trị mới không?
- Controller có quan sát/reconcile cấu hình đó chưa?
- Có thao tác write-back đang chạy không?
- Revision nhánh triển khai có đứng ở mốc đã chấp nhận không?
- Có operation mới được tạo sau thời điểm yêu cầu freeze không?

Nếu không có đủ telemetry để chứng minh một tác vụ đã kết thúc, cần một cơ chế ngăn ghi/triển khai phù hợp với yêu cầu của freeze, thay vì dựa vào phỏng đoán theo thời gian.

## 10. Vì sao rollback dễ bị bot đảo ngược?

Một tình huống phổ biến:

~~~text
R1: Git dùng image 1.4.1, runtime tốt.
R2: Bot cập nhật lên 1.4.3, runtime lỗi.
Người vận hành quay về 1.4.1.
Policy vẫn cho phép mọi stable 1.4.x.
Bot lại thấy 1.4.3 là ứng viên hợp lệ.
~~~

Image Updater không nên được coi là tự hiểu “phiên bản này vừa bị rollback nên phải tránh”. [Tài liệu cập nhật image](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/#rollback-and-image-updates) nêu giới hạn của việc phối hợp với rollback.

Do đó, xử lý cần có cả hai phần:

~~~text
khôi phục artifact tốt
+ sửa hoặc giữ policy để artifact lỗi không quay lại ngoài ý muốn
~~~

Không dựa vào việc automated sync đã tắt để kết luận policy image đã an toàn. Bot vẫn có thể tạo desired state hoặc PR mới trong lúc cluster chưa tự triển khai.

### 10.1. Loại một tag lỗi không phải freeze toàn bộ release

Ví dụ:

~~~yaml
commonUpdateSettings:
  updateStrategy: semver
  ignoreTags:
    - "1.4.3"
~~~

Điều này có thể loại tag `1.4.3`, nhưng các tag khác trong phạm vi vẫn có thể là ứng viên. Nếu mục tiêu là giữ `1.4.1` trong thời gian điều tra, chỉ blacklist `1.4.3` chưa đủ để diễn đạt yêu cầu đó.

Với tag mutable, chặn tên tag còn không biểu diễn đầy đủ danh tính nội dung. Nếu artifact lỗi có nhiều tag hoặc tag bị ghi đè, cần xem cả digest và chính sách phát hành.

### 10.2. Không dùng bộ chọn “mới hơn” làm công cụ downgrade mặc định

Giới hạn candidate về một version thấp hơn không tự chứng minh updater sẽ đưa live state về version đó theo mọi strategy. Đây là công cụ chọn/cập nhật theo policy, không phải runbook rollback tổng quát.

Để quay lui có chủ đích, sửa desired state hiệu lực hoặc sử dụng một thao tác rollback được hiểu rõ, sau đó kiểm tra runtime. Tách quyết định phục hồi khỏi vòng chọn image tự động.

## 11. Chọn cách rollback: sửa Git hoặc dùng lịch sử Argo CD

### 11.1. Khôi phục desired state bằng một thay đổi Git

Với Git write-back, đây thường là cách rõ ràng để đưa nguồn canonical về trạng thái mong muốn:

~~~text
R1: image tốt
R2: image lỗi
R3: commit phục hồi image tốt và các cấu hình cần thiết
~~~

R3 là một commit mới. Nó không cần làm mất lịch sử R2.

Trước khi revert hoặc sửa:

- Xem R2 có chỉ đổi image hay có thay đổi khác.
- Xác định file thực sự có hiệu lực.
- Kiểm tra override như `.argocd-source-<appName>.yaml`.
- Kiểm tra Helm values, parameters, Kustomize images hoặc plugin input.
- Review tác động lên ứng dụng khác trong cùng commit.

Một lệnh revert toàn commit có thể khôi phục nhiều thứ ngoài image. Nếu cần, tạo một thay đổi có mục tiêu thay vì quay lui mọi file mà chưa đọc diff.

Không mở lại updater cho tới khi policy và quyền ghi đã phù hợp với ý định phục hồi.

### 11.2. Rollback theo History ID của Argo CD

Argo CD có lệnh rollback về một deployment trong lịch sử:

~~~bash
argocd app history catalog-prod --app-namespace argocd
~~~

Sau khi chọn một History ID đã được kiểm tra:

~~~bash
argocd app rollback catalog-prod 17 \
  --app-namespace argocd \
  --timeout 300
~~~

`17` là ID minh họa, phải thay bằng entry thật có source/revision và artifact tốt đã xác minh. Không dùng “entry trước đó” một cách mù quáng khi nhiều rollout hoặc thay đổi xảy ra gần nhau.

[Tham chiếu lệnh rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/) mô tả thao tác theo History ID. Không thêm một flag `--dry-run` chưa có trong CLI đang dùng hoặc mặc định bật `--prune` mà chưa review tài nguyên có thể bị xóa.

### 11.3. Điều kiện và giới hạn của rollback lịch sử

Ở [mã server Argo CD v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/server/application/application.go), rollback bị từ chối khi automated sync còn bật và tạo operation dùng source/revision từ lịch sử. Nó không tạo commit sửa repository canonical.

Vì vậy cần:

- Tắt automated sync đúng nơi sở hữu trước khi gọi rollback theo yêu cầu của bản đó.
- Kiểm tra quyền thực hiện và các gate liên quan.
- Đọc source, image và toàn bộ tác động của entry lịch sử.
- Sau phục hồi nhanh, đưa nguồn canonical về trạng thái tốt.
- Chỉ khôi phục automated sync khi canonical state đã đúng.

Không mặc định lệnh rollback tự sửa policy updater hoặc tự thực hiện mọi bước tắt automation thay người vận hành.

### 11.4. Rollback không chỉ là một image tag

Entry cũ có thể chứa chart, tham số và manifest khác. Artifact cũ có thể đã bị registry xóa. Database hoặc hệ thống ngoài cluster có thể đã nhận một thay đổi không đảo ngược.

Không dựa vào từ “rollback” để kỳ vọng tự chạy migration ngược, job bù trừ hoặc khôi phục dữ liệu. Những bước đó cần một runbook đã được kiểm tra riêng.

## 12. Xác minh phục hồi khi Git và runtime tạm thời chưa khớp

Sau rollback lịch sử, cluster có thể đang chạy cấu hình tốt cũ trong khi Application vẫn theo dõi Git có cấu hình lỗi. OutOfSync lúc này có thể là trạng thái phản ánh đúng sự khác nhau đó.

Không chờ `Synced` một cách máy móc rồi kết luận rollback thất bại. Trước tiên xác nhận operation và runtime.

Ví dụ:

~~~bash
argocd app wait catalog-prod \
  --app-namespace argocd \
  --operation \
  --health \
  --timeout 300
~~~

Các option của [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/) cần phù hợp phiên bản CLI. Lệnh trên kiểm tra các điều kiện được chỉ định, không thay thế việc xác nhận artifact hoặc kiểm tra nghiệp vụ.

Đọc image trong Deployment:

~~~bash
kubectl --context prod-cluster \
  -n catalog-prod get deployment catalog \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'
~~~

Đọc image và image ID của Pod:

~~~bash
kubectl --context prod-cluster \
  -n catalog-prod get pods \
  -l app.kubernetes.io/name=catalog \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .status.containerStatuses[*]}{"  "}{.name}{" image="}{.image}{" imageID="}{.imageID}{"\n"}{end}{end}'
~~~

Thay context, namespace, resource và label theo môi trường. Một Deployment template tốt nhưng vẫn còn Pod của rollout lỗi chưa chắc đã phục hồi hoàn chỉnh.

[Kubernetes Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) mô tả rollout và trạng thái replica. Dùng cả dữ liệu controller cùng kiểm tra request thực tế của ứng dụng.

### 12.1. Tag cũ chưa chắc là artifact cũ

Nếu tag `1.4.1` đã bị ghi đè, quay lại chuỗi đó có thể không lấy được nội dung từng chạy tốt.

[Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) phân biệt tag và digest. Với kế hoạch phục hồi cần tái tạo chính xác, ghi lại artifact bằng định danh phù hợp và giữ artifact theo chính sách retention.

Với image nhiều kiến trúc, digest index và digest theo platform có thể khác nhau. Đối chiếu đúng đối tượng khi dùng `imageID` làm bằng chứng.

### 12.2. Hợp thức hóa canonical state

Sau khi đã phục hồi runtime:

1. Tạo hoặc merge thay đổi canonical về artifact tốt.
2. Kiểm tra desired output từ revision mới đó.
3. Thực hiện sync phù hợp để nguồn và live hội tụ.
4. Xác nhận Synced/Healthy cùng runtime theo tiêu chí.
5. Giữ updater trong phạm vi đã kiểm soát cho tới khi policy tiếp tục được chấp nhận.

Không bật lại automated sync khi Git vẫn biểu diễn artifact lỗi rồi mong nó tự hiểu rằng rollback vừa xảy ra.

## 13. Ví dụ runbook cho một image lỗi

Giả định:

~~~text
Application: catalog-prod
Image tốt: 1.4.1, artifact D1
Image lỗi: 1.4.3, artifact D3
Write-back: Git
Branch triển khai: main
Nguồn image hiệu lực: đã xác định qua render
~~~

`D1` và `D3` là ký hiệu trong diễn giải, không phải digest hợp lệ để chép vào manifest.

### 13.1. Khoanh vùng thay đổi

- Ghi nhận revision, image và operation hiện tại.
- Chặn triển khai tiếp ngoài ngoại lệ đã được quy định.
- Đưa updater của image/application vào trạng thái không chọn hoặc không ghi thay đổi ngoài ý muốn.
- Kiểm tra các commit/PR đã được bot tạo.
- Xác nhận không có writer khác đang thay cùng image.

Không bắt đầu bằng xóa Pod để cố “lấy lại image cũ”. Một Pod mới có thể được tạo từ desired template đang lỗi.

### 13.2. Khôi phục artifact tốt

Chọn đường đã được kiểm tra:

~~~text
Sửa canonical Git về D1
  → review
  → sync theo quyền và gate phù hợp
  → xác minh runtime
~~~

hoặc:

~~~text
Rollback lịch sử để phục hồi nhanh
  → xác minh operation và runtime
  → sửa canonical Git về D1
  → đưa desired/live hội tụ
~~~

Không trộn hai đường bằng nhiều lệnh thay đổi đồng thời mà chưa biết lệnh nào đang sở hữu operation hoặc desired image.

### 13.3. Cập nhật policy sau sự cố

Nếu cần giữ D1 trong thời gian điều tra, tiếp tục giữ freeze phù hợp. Nếu chuẩn bị mở một bản sửa `1.4.4`, có thể tạo một policy hẹp cho đúng ứng viên đã được kiểm tra.

Ví dụ định hướng cho strategy semver:

~~~yaml
commonUpdateSettings:
  updateStrategy: semver
  allowTags: 'regexp:^1\.4\.4$'
  ignoreTags:
    - "1.4.3"
~~~

Policy này biểu diễn việc chỉ chấp nhận tag cụ thể trong ví dụ, không phải mở toàn bộ nhánh 1.4. Kiểm tra lại constraint ở `imageName`, platform và các điều kiện khác trước khi dùng.

Nó cũng không tự xác minh nội dung `1.4.4` đã qua test. Release record phải gắn với artifact thực, không chỉ một tên tag đúng regex.

## 14. Ngoại lệ khẩn cấp trong thời gian freeze

Một freeze hữu ích cần cho phép ứng phó sự cố theo quy trình có phạm vi, thay vì buộc người vận hành mở toàn bộ production.

Record ngoại lệ tối thiểu:

~~~text
incident/change:
Application và cluster:
artifact/revision được phép:
lý do:
người thực hiện và người chấp nhận theo quy trình:
gate nào được thay đổi:
thời hạn:
tiêu chí hoàn thành:
cách khôi phục gate:
bằng chứng runtime:
~~~

Nếu bật `manualSync: true` cho một window rộng, khả năng manual sync có thể áp dụng cho nhiều Application trong phạm vi window, không chỉ một lệnh bạn đang chuẩn bị.

Vì vậy phải kiểm tra phạm vi của ngoại lệ và quyền của người thực hiện. Đừng mở một wildcard toàn project để xử lý một Application nếu không có lý do phù hợp.

Sau thao tác, đọc lại gate. Việc lệnh triển khai thành công không chứng minh freeze đã được khôi phục.

Không chỉnh sửa lịch bằng những mốc khó hiểu hoặc timezone giả định để tạo một lỗ mở tạm thời mà không có record. Ngoại lệ rõ ràng dễ kiểm tra hơn một lịch cron bị sửa rồi bị quên.

## 15. Mở lại phát hành theo cách có kiểm soát

Unfreeze không nên là thao tác đơn lẻ xóa `ignoreTags: ["*"]` rồi để mọi cơ chế tự hoạt động cùng lúc.

Một trình tự thiết kế:

1. Kiểm tra canonical Git và image hiệu lực.
2. Rà backlog PR/commit và đóng hoặc thay thế các đề xuất không còn phù hợp.
3. Xác nhận artifact lỗi đã bị loại khỏi policy theo đúng phạm vi.
4. Chọn artifact hoặc tập ứng viên được chấp nhận đầu tiên.
5. Kiểm tra compatibility, schema và render của candidate.
6. Mở lựa chọn/write-back cho phạm vi nhỏ.
7. Review thay đổi desired state vừa tạo.
8. Mở đường triển khai theo cửa sổ hoặc ngoại lệ phù hợp.
9. Xác minh sync, health và runtime.
10. Khôi phục nhịp tự động rộng hơn khi các điều kiện đã đạt.

Các bước có thể được tổ chức khác theo kiến trúc, nhưng phải giữ được nguyên tắc: artifact được chấp nhận trước khi workload chuyển sang nó.

### 15.1. Không tự khôi phục nguyên baseline đã lỗi thời

Trong freeze có thể đã có:

- Image bị thu hồi.
- Credential hoặc policy thay đổi.
- Một tag mới vượt qua hoặc không vượt qua kiểm thử.
- Dependency hoặc database schema khác trước.
- Một AppProject hoặc ApplicationSet mới.

Baseline cũ là dữ liệu tham chiếu, chưa chắc là cấu hình nên bật lại nguyên vẹn.

### 15.2. Đừng để lịch mở cửa thay cho quyết định release

Một deny window hết hạn chỉ làm thay đổi điều kiện gate theo lịch. Nó không chứng minh backlog đã được review.

Nếu quy trình yêu cầu một người chấp nhận candidate trước khi mở, cần có gate biểu diễn điều đó. Không dùng đồng hồ như bằng chứng chấp nhận chất lượng.

## 16. Bài thực hành: freeze, quay lui và khôi phục tự động hóa

Dùng một Application lab và repository riêng. Không thử tạo phiên bản lỗi trên production.

Chuẩn bị các artifact có thể nhận diện rõ:

~~~text
A: trả về thông tin phiên bản tốt.
B: biểu diễn một lỗi thử nghiệm có kiểm soát.
C: bản sửa đã kiểm tra.
~~~

Có thể dùng một ứng dụng demo hiển thị version hoặc cấu hình kiểm tra riêng. Cần giữ artifact cũ sẵn có để phục hồi.

### 16.1. Thử freeze ở lớp lựa chọn

1. Chạy A và ghi revision/digest.
2. Áp dụng policy bỏ qua mọi tag hoặc selector freeze đã thiết kế.
3. Chờ xác nhận controller đã nhận cấu hình và rà công việc đang chạy.
4. Publish ứng viên mới trong lab.
5. Xác nhận không có write-back ngoài ý định.
6. Xác nhận không có đường writer khác tự đổi desired image.

### 16.2. Thử chỉ chặn sync để thấy backlog

Trong một lượt thử riêng:

1. Cho updater tiếp tục tạo desired state.
2. Chặn sync bằng cơ chế của lab.
3. Tạo thêm một ứng viên mới.
4. Quan sát Git hoặc Application parameters thay đổi.
5. Xác nhận workload chưa đổi.
6. Rà candidate trước khi chủ động mở gate.

Lượt thử này giúp chứng minh “chưa deploy” khác với “desired state không đổi”.

### 16.3. Thử rollback mà không bị chọn lại

1. Đưa lab sang B theo quy trình thử nghiệm.
2. Ghi nhận tín hiệu lỗi.
3. Kiểm soát updater và sync theo runbook.
4. Khôi phục A bằng một đường đã chọn.
5. Xác minh runtime tốt.
6. Đưa canonical state về A nếu chưa làm.
7. Giữ B ngoài policy và kiểm tra một vòng xử lý tiếp theo.
8. Chỉ mở C khi bằng chứng chấp nhận đã có.

Không cần làm nhiều lệnh rollback liên tục để chứng minh hệ thống bền. Mục tiêu là chứng minh sau phục hồi, các controller cùng hội tụ về trạng thái được chấp nhận.

### 16.4. Bảng bằng chứng

| Tình huống | Image được phép | Desired image | Runtime image | Write-back mới | Operation |
|---|---|---|---|---|---|
| Bình thường | Theo policy | A | A | Theo thiết kế | Không lỗi |
| Freeze lựa chọn | Không có ứng viên mới | A | A | Không ngoài ý định | Theo baseline |
| Chỉ freeze sync | Có thể có B | B có thể đang chờ | A | Có thể có | Bị gate |
| Phục hồi | A hoặc đang freeze | A sau hợp thức hóa | A | Được kiểm soát | Đã xác minh |
| Mở lại | C đã chấp nhận | C | C sau sync | Có record | Thành công |

Ghi cả trường hợp không chạy hoặc chưa đủ bằng chứng. Không điền runtime bằng desired image chỉ vì manifest render đã đúng.

## 17. Những dấu hiệu phối hợp chưa hoàn chỉnh

| Dấu hiệu | Khoảng trống cần xem xét |
|---|---|
| Freeze nhưng bot vẫn commit vào nhánh triển khai | Mới chặn sync, chưa chặn desired state |
| Rollback xong lại lên image lỗi | Policy hoặc writer chưa được kiểm soát |
| Sửa values nhưng image render vẫn cũ/lỗi | Override hiệu lực nằm ở nơi khác |
| Child Application tự mất cấu hình freeze | Nguồn ApplicationSet/App of Apps chưa được sửa |
| Mở freeze là rollout hàng loạt | Backlog chưa được rà và phạm vi mở quá rộng |
| Healthy nhưng lỗi người dùng còn tồn tại | Tiêu chí runtime thiếu hoặc health check chưa đủ |
| Không có update nên tưởng đã freeze | Chưa chứng minh controller nhận gate |
| Xóa tag lỗi để rollback nhưng mất artifact tốt | Registry retention và định danh artifact chưa được quản lý |
| Tắt updater nhưng workload vẫn đổi | Có operation đang chạy hoặc writer khác |
| Chỉ dùng lịch cron cho mọi ngoại lệ | Quyết định release và quyền vận hành chưa được biểu diễn rõ |

Một quy trình đạt mục tiêu khi nó giữ được tính nhất quán giữa policy image, desired state và quyền triển khai qua cả ba trạng thái: bình thường, freeze và phục hồi. Người vận hành phải xác định được ai đang chọn image, ai đang ghi cấu hình và ai đang đưa cấu hình đó vào cluster, rồi xác minh các thành phần cùng đi theo artifact đã được chấp nhận.
