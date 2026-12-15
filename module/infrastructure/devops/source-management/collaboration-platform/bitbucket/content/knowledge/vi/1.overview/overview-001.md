# Bitbucket là gì và vai trò trong quản lý mã nguồn DevOps

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Bitbucket là gì, mối quan hệ giữa **Git** và **Bitbucket**, và lý do các nhóm DevOps cần một nền tảng cộng tác mã nguồn.
- Nhận diện vai trò của **workspace, project, repository, branch, pull request (PR)** và **code review** trong quá trình phát triển theo nhóm.
- Mô tả cách **merge checks, Bitbucket Pipelines, webhook và runner** nối hoạt động quản lý mã với kiểm thử, tích hợp và phát hành phần mềm.
- Xây dựng một quy trình cộng tác cơ bản có kiểm soát quyền truy cập, bảo vệ nhánh quan trọng và xử lý thay đổi an toàn.

## 1. Bitbucket là gì?

**Bitbucket** là nền tảng quản lý kho mã nguồn Git và cộng tác phát triển phần mềm do Atlassian cung cấp. Bitbucket giúp một nhóm lưu trữ repository trên máy chủ, trao đổi thay đổi mã qua pull request, kiểm tra chất lượng trước khi hợp nhất và kết nối mã nguồn với quy trình CI/CD.

Hãy phân biệt hai thành phần thường bị nhầm lẫn:

| Thành phần | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Git** | Hệ thống quản lý phiên bản phân tán; ghi lại commit, branch, lịch sử thay đổi và hỗ trợ merge. | Lệnh `git commit`, `git branch`, `git merge` trên máy lập trình viên. |
| **Bitbucket** | Dịch vụ tổ chức repository Git trên máy chủ và cung cấp chức năng cộng tác, phân quyền, pull request, tự động hóa. | Mời người vào repository, yêu cầu review PR, chạy pipeline sau mỗi lần push. |

Một lập trình viên vẫn có thể dùng Git khi không kết nối mạng. Tuy nhiên, khi có nhiều người cùng phát triển sản phẩm, họ cần một điểm chung để chia sẻ commit, thảo luận thay đổi, kiểm soát ai được đưa mã vào nhánh chính và biết phiên bản nào đã được kiểm thử. Bitbucket cung cấp môi trường cho các hoạt động này.

**Phạm vi sản phẩm:** Các ví dụ giao diện và cấu hình trong bài ưu tiên **Bitbucket Cloud**, nền tảng lưu trữ do Atlassian vận hành. Bitbucket Data Center được triển khai trong hạ tầng do tổ chức quản lý; cách cấu hình, tên quyền, tính năng CI/CD và khả năng áp dụng merge checks có thể khác. Khi triển khai thực tế, cần đối chiếu tài liệu của đúng phiên bản và gói dịch vụ.

## 2. Vai trò của Bitbucket trong DevOps

DevOps đặt trọng tâm vào cộng tác giữa phát triển (Development) và vận hành (Operations), tự động hóa các bước kiểm tra và đưa thay đổi đến môi trường chạy một cách lặp lại, có thể truy vết. **Repository Git là nguồn đầu vào của nhiều quy trình DevOps**: một commit có thể khởi động kiểm thử, tạo bản dựng, triển khai thử nghiệm và cung cấp dấu vết để điều tra sự cố.

Trong chuỗi công việc đó, Bitbucket đảm nhiệm các vai trò:

1. **Một nguồn lịch sử thay đổi chung:** Các commit, nhánh và tag giúp nhóm xác định phiên bản mã, tác giả, thời điểm và nội dung thay đổi.
2. **Điểm phối hợp công việc:** Pull request tập trung mô tả mục tiêu thay đổi, trao đổi giữa tác giả và reviewer, cũng như bằng chứng kiểm thử.
3. **Cổng kiểm soát chất lượng:** Quyền truy cập, branch restrictions và merge checks giảm nguy cơ mã chưa được xem xét đi thẳng vào nhánh quan trọng.
4. **Điểm kích hoạt tự động hóa:** Bitbucket Pipelines hoặc hệ thống CI/CD bên ngoài có thể phản ứng với push, PR, tag hoặc sự kiện khác.
5. **Liên kết phát triển với phát hành:** Commit và pipeline run giúp truy ngược một bản phát hành về đúng thay đổi và kết quả kiểm tra liên quan.

```mermaid
flowchart LR
    A["Lập trình viên<br/>viết mã và commit"] --> B["Push lên<br/>Bitbucket repository"]
    B --> C["Pull request<br/>và code review"]
    C --> D["Merge checks<br/>và kết quả CI"]
    D --> E["Merge vào<br/>nhánh chính"]
    E --> F["Build, test,<br/>deploy"]
    F --> G["Giám sát<br/>và phản hồi"]
    G -. "Cải tiến tiếp theo" .-> A
```

Bitbucket không tự thay thế toàn bộ công cụ DevOps. Hệ thống vẫn có thể cần kho lưu artifact, quản lý hạ tầng, giám sát, quản lý sự cố hoặc các công cụ CI/CD khác. Giá trị của Bitbucket nằm ở việc tạo ra một điểm phối hợp đáng tin cậy giữa **mã nguồn, con người và quy tắc đưa thay đổi vào sản phẩm**.

## 3. Những khái niệm nền tảng

### 3.1. Workspace, project và repository

Với Bitbucket Cloud, có thể hình dung cấu trúc tổ chức như sau:

```text
Workspace: nhom-san-pham
├── Project: Ecommerce
│   ├── Repository: checkout-service
│   └── Repository: catalog-service
└── Project: Platform
    ├── Repository: deployment-config
    └── Repository: shared-libraries
```

- **Workspace:** Không gian cộng tác cấp tổ chức/nhóm, nơi quản lý thành viên và tập hợp các repository.
- **Project:** Nhóm các repository cùng sản phẩm, bộ phận hoặc mục tiêu; giúp tìm kiếm và tổ chức tài nguyên.
- **Repository (repo):** Kho Git chứa mã, cấu hình, commit, branch và tag của một đơn vị phần mềm.

Trong ví dụ, `checkout-service` và `catalog-service` có thể thuộc cùng sản phẩm thương mại điện tử nhưng được phát triển, kiểm thử và phát hành độc lập.

Không nên mặc định mọi thành viên workspace đều cần quyền sửa mọi repository. Quyền truy cập có thể được cấp theo vai trò, nhóm và phạm vi được nền tảng hỗ trợ. Người quản trị cần kiểm tra quyền thực tế ở từng cấp trước khi áp dụng cho môi trường sản xuất.

### 3.2. Commit, branch, tag và remote

| Khái niệm | Ý nghĩa | Cách dùng thường gặp |
| --- | --- | --- |
| **Commit** | Ảnh chụp có định danh của một tập thay đổi trong lịch sử Git. | Truy vết một bản sửa lỗi hoặc một thay đổi cấu hình. |
| **Branch** | Con trỏ tới một dòng phát triển; cho phép làm việc riêng rồi hợp nhất. | `main`, `feature/order-validation`, `fix/payment-timeout`. |
| **Remote** | Tên tham chiếu đến một repository từ xa; thường là `origin`. | `git push origin main`, `git fetch origin`. |
| **Tag** | Nhãn gắn vào một commit; thường dùng để đánh dấu bản phát hành. | `v1.4.0`. |
| **Pull request** | Đề nghị đưa thay đổi từ nhánh nguồn vào nhánh đích, kèm trao đổi và kiểm tra. | PR từ `feature/order-validation` vào `main`. |

**Branch không đồng nghĩa môi trường triển khai.** Một nhánh như `main` lưu dòng mã; một môi trường như `staging` hoặc `production` là nơi ứng dụng chạy. Quy trình CI/CD quy định commit nào được triển khai đến môi trường nào.

### 3.3. Các vai trò trong một thay đổi

Người **author** phát triển mã và tạo PR. **Reviewer** đọc, trao đổi và xác nhận thay đổi đáp ứng yêu cầu. **Maintainer** chịu trách nhiệm giữ nhánh chính ổn định, cấu hình quyền và quy tắc merge. **CI/CD** tự động kiểm tra những điều có thể xác minh bằng máy. Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng nên giữ tính độc lập của bước review đối với thay đổi có rủi ro.

## 4. Quy trình cộng tác Git trên Bitbucket

Giả sử nhóm đang phát triển `checkout-service` và cần bổ sung kiểm tra đơn hàng trước khi thanh toán. Quy trình phổ biến có các bước sau.

### Bước 1 — Lấy mã nguồn và tạo nhánh làm việc

```bash
# URL giả định, thay bằng đường dẫn repository của nhóm
git clone git@bitbucket.org:demo-team/checkout-service.git
cd checkout-service

git switch main
git pull --ff-only origin main
git switch -c feature/order-validation
```

`git pull --ff-only` giúp tránh tự tạo merge commit khi cập nhật nhánh local. Cú pháp `git switch` yêu cầu phiên bản Git tương đối mới; với Git cũ có thể dùng `git checkout -b`. Dùng HTTPS hoặc SSH để kết nối tùy chính sách xác thực của nhóm.

### Bước 2 — Chỉnh sửa, kiểm thử và commit

```bash
# Sau khi cập nhật mã và bài test tương ứng
git status
npm test
git add src tests
git diff --cached
git commit -m "Validate order data before checkout"
```

Các thư mục `src` và `tests` chỉ là ví dụ; thay bằng cấu trúc của dự án. Xem `git diff --cached` trước khi commit để tránh thêm nhầm file chứa bí mật, dữ liệu cá nhân hoặc file sinh ra từ công cụ. Một commit nên có mục đích rõ ràng và thông điệp đủ để người khác hiểu.

### Bước 3 — Đẩy nhánh và mở pull request

```bash
git push -u origin feature/order-validation
```

Trên Bitbucket, tạo PR với **source branch** `feature/order-validation` và **destination branch** `main`. Mô tả PR nên có:

- **Vì sao thay đổi:** Hệ thống hiện cho phép đơn hàng thiếu dữ liệu bắt buộc.
- **Thay đổi gì:** Thêm kiểm tra đầu vào và thông báo lỗi; bổ sung unit test.
- **Đã kiểm tra thế nào:** Kết quả test local, liên kết pipeline run nếu có.
- **Rủi ro và cách hoàn tác:** Có thể ảnh hưởng client cũ; hoàn tác bằng revert commit/PR nếu cần.

Đính kèm mã vấn đề (issue), ảnh hoặc tài liệu khi giúp reviewer hiểu hành vi mới. Chọn reviewer có hiểu biết về vùng mã bị ảnh hưởng.

### Bước 4 — Review, sửa phản hồi và hợp nhất

Reviewer đọc phần diff, cân nhắc logic, lỗi tiềm ẩn, bảo mật, mức độ đầy đủ của test và ảnh hưởng vận hành. Reviewer có thể bình luận theo dòng hoặc theo toàn PR. Author cập nhật ngay trên nhánh PR:

```bash
# Sau khi xử lý ý kiến review
git add src tests
git commit -m "Handle invalid order quantities"
git push
```

Khi các điều kiện hợp nhất đã được đáp ứng, người có quyền thực hiện **merge** qua giao diện Bitbucket. Cách tạo commit khi merge (merge commit, squash hoặc fast-forward) phụ thuộc chính sách repository. Xóa nhánh tính năng sau khi hoàn tất nếu nhóm không còn cần dùng.

**Nguyên tắc:** Không đẩy trực tiếp lên `main` để né review; không coi trạng thái CI xanh là bằng chứng rằng logic nghiệp vụ chắc chắn đúng. CI bổ trợ cho review của con người.

## 5. Kiểm soát chất lượng bằng pull request và merge checks

Một pull request là một **đơn vị thay đổi có thể xem xét**, không chỉ là thao tác Git. Nó ghi lại ai đề xuất, ai đã xem, tại sao cần thay đổi, kết quả kiểm thử và quyết định hợp nhất.

### Branch restrictions và merge checks khác nhau thế nào?

| Cơ chế | Kiểm soát điều gì? | Ví dụ |
| --- | --- | --- |
| **Branch restrictions** | Ai được push, sửa hoặc thực hiện thao tác nhất định trên một nhánh/nhóm nhánh. | Chỉ nhóm maintainer được ghi trực tiếp vào `main`. |
| **Merge checks** | Những điều kiện cần đáp ứng trước khi cho phép hoặc xác nhận merge PR. | Yêu cầu reviewer phê duyệt, không có task review chưa xử lý, build thành công. |
| **Pipeline checks** | Phần kiểm thử tự động tạo kết quả để nhóm và merge checks sử dụng. | Unit test, lint, kiểm tra dependency, build. |

Các loại merge checks, khả năng **chặn** merge và cách quản trị phụ thuộc Bitbucket Cloud/Data Center và gói/tính năng đang sử dụng. Cần kiểm tra chính sách thực tế và quyền bypass; việc chỉ hiện cảnh báo khác với việc thực sự ngăn hợp nhất.

Một chính sách tối thiểu cho nhánh chính có thể gồm:

1. Người phát triển tạo PR thay vì push trực tiếp vào `main`.
2. Có ít nhất một reviewer phù hợp phê duyệt, ưu tiên người không viết thay đổi đó.
3. Các pipeline test bắt buộc hoàn thành thành công trên đúng phiên bản commit cần merge.
4. Các bình luận hoặc task review quan trọng đã được xử lý.
5. Chỉ thành viên được cấp quyền mới có thể hợp nhất; thay đổi khẩn cấp cần có quy trình ghi nhận ngoại lệ.

Không nên tăng số lượt phê duyệt một cách máy móc. Mục tiêu là xác nhận chất lượng và trách nhiệm, đồng thời giữ thời gian review đủ ngắn để nhóm phát hành thường xuyên.

## 6. Bitbucket Pipelines: từ commit đến CI/CD

**Bitbucket Pipelines** là khả năng CI/CD tích hợp với Bitbucket Cloud. Nhóm định nghĩa các bước tự động trong file `bitbucket-pipelines.yml` ở gốc repository. Pipeline có thể chạy khi mã được push, khi có pull request, trên nhánh cụ thể hoặc được kích hoạt thủ công theo cấu hình.

Các bước phổ biến:

- **Continuous Integration (CI):** Cài dependency, lint, unit test, kiểm tra bảo mật và build để sớm phát hiện lỗi khi tích hợp thay đổi.
- **Continuous Delivery:** Chuẩn bị artifact đủ điều kiện phát hành, cho phép triển khai khi có quyết định.
- **Continuous Deployment:** Tự động triển khai khi đạt điều kiện; cần cơ chế kiểm soát và khả năng khôi phục phù hợp.

Ví dụ minh họa với dự án Node.js đã có script `lint`, `test` và `scripts/deploy-staging.sh`:

```yaml
# bitbucket-pipelines.yml (ví dụ; chỉ hoạt động khi dự án có các script tương ứng)
image: node:22

pipelines:
  default:
    - step:
        name: Lint and unit test
        caches:
          - node
        script:
          - npm ci
          - npm run lint
          - npm test

  branches:
    main:
      - step:
          name: Verify main
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
      - step:
          name: Deploy staging
          deployment: staging
          script:
            - ./scripts/deploy-staging.sh
```

Trong ví dụ, pipeline mặc định kiểm tra các nhánh không khớp cấu hình riêng; riêng `main` có hai bước kiểm tra và triển khai staging. Script triển khai là thành phần dự án phải cung cấp; cấu hình trên không tự có quyền vào môi trường staging. Một hệ thống thực tế còn cần chiến lược lưu artifact, môi trường, quyền truy cập, thời điểm phê duyệt và rollback.

**Lưu ý về bí mật:** Không viết token, mật khẩu, khóa riêng hay thông tin kết nối production trực tiếp vào YAML hoặc repository. Dùng cơ chế quản lý biến bí mật được hỗ trợ, cấp quyền tối thiểu và giới hạn quyền đọc bí mật trên runner. Đối với build quan trọng, cân nhắc cố định phiên bản image/dependency để tăng khả năng tái tạo và giảm rủi ro chuỗi cung ứng.

### Runner là gì?

**Runner** là môi trường/thành phần thực thi job. Với Pipelines, nhóm có thể dùng hạ tầng thực thi do Atlassian cung cấp hoặc **self-hosted runner** khi cần mạng nội bộ, khả năng kiểm soát môi trường hoặc tài nguyên riêng, tùy nền tảng và cấu hình.

Ví dụ, pipeline cần kết nối hệ thống kiểm thử chỉ có trong VPN công ty có thể được chạy trên self-hosted runner ở mạng được cấp quyền. Runner phải được cập nhật, giám sát, cô lập job và bảo vệ thông tin xác thực. **Đưa runner vào mạng nội bộ không đồng nghĩa cho phép tất cả pipeline truy cập mọi hệ thống nội bộ.**

## 7. Webhook: kết nối Bitbucket với hệ thống khác

**Webhook** cho phép Bitbucket gửi thông báo HTTP đến một endpoint khi sự kiện đã đăng ký xảy ra, chẳng hạn repository có push hoặc PR thay đổi trạng thái. Nó phù hợp khi nhóm dùng Jenkins, một dịch vụ kiểm tra chính sách, hệ thống chat hoặc nền tảng triển khai bên ngoài.

```mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket
    participant W as Webhook receiver
    participant C as CI/CD bên ngoài
    D->>B: Push commit
    B->>W: HTTP POST sự kiện push
    W->>W: Xác thực và kiểm tra sự kiện
    W->>C: Kích hoạt job cho commit
    C-->>B: Báo trạng thái kiểm tra (nếu tích hợp)
```

So sánh nhanh:

| Cơ chế | Dùng khi nào? |
| --- | --- |
| **Pipelines** | Muốn định nghĩa và chạy các bước CI/CD ngay trong hệ sinh thái Bitbucket Cloud. |
| **Webhook** | Muốn thông báo sự kiện cho một dịch vụ bên ngoài để dịch vụ đó tự quyết định hành động. |
| **Self-hosted runner** | Muốn thực thi job Pipelines bằng tài nguyên do tổ chức quản lý. |

Một webhook an toàn cần HTTPS, xác minh nguồn/yêu cầu theo cơ chế xác thực mà phiên bản Bitbucket hỗ trợ, kiểm tra loại sự kiện và xử lý việc nhận lại cùng sự kiện. Dịch vụ nhận nên trả lời nhanh, đưa công việc nặng vào hàng đợi và ghi log có chọn lọc để không rò rỉ payload nhạy cảm.

## 8. Phân quyền và bảo mật mã nguồn

Bitbucket thường lưu tài sản có giá trị cao: mã ứng dụng, cấu hình hạ tầng, pipeline và thông tin về quy trình phát hành. Vì vậy, bảo mật cần có mặt từ lúc tạo workspace đến khi triển khai.

| Rủi ro | Biện pháp nên áp dụng |
| --- | --- |
| Thành viên có quá nhiều quyền | Áp dụng **least privilege**; cấp quyền theo vai trò và rà soát định kỳ, thu hồi ngay khi không còn nhu cầu. |
| Tài khoản bị chiếm quyền | Bật xác thực đa yếu tố và quản lý danh tính tập trung nếu tổ chức/gói hỗ trợ; bảo vệ thiết bị và phiên đăng nhập. |
| Mã chưa qua review vào nhánh chính | Cấu hình branch restrictions, merge checks và giới hạn quyền bypass. |
| Lộ token hoặc khóa qua commit/pipeline | Sử dụng secret store/biến bảo mật, hạn chế scope và thời hạn token, quét bí mật; luân chuyển khóa khi có sự cố. |
| CI chạy mã không tin cậy với quyền cao | Tách quyền và môi trường runner; hạn chế secret cho PR từ nguồn không tin cậy; không cấp quyền deploy production cho mọi job. |
| Thư viện hoặc image có lỗ hổng | Kiểm tra dependency, cập nhật bản vá và sử dụng phiên bản được kiểm soát. |
| Không truy vết được triển khai | Ghi lại commit SHA, pipeline run, artifact và người phê duyệt cho mỗi đợt phát hành. |

Một số nguyên tắc thực hành:

- **Thông tin đăng nhập:** Dùng cơ chế SSH key hoặc access token hiện được Bitbucket hỗ trợ; chọn đúng phạm vi quyền và lưu trong kho bí mật. Không dùng chung tài khoản cá nhân giữa nhiều người.
- **Quyền triển khai:** Tách quyền sửa repository khỏi quyền đưa bản dựng lên production; xác nhận người hoặc hệ thống nào có khả năng kích hoạt job có đặc quyền.
- **Sự cố lộ bí mật:** Chỉ xóa chuỗi trong commit mới là chưa đủ vì bí mật có thể còn trong lịch sử Git. Cần vô hiệu hóa/đổi bí mật bị lộ và đánh giá phạm vi ảnh hưởng theo quy trình ứng phó sự cố.
- **Nhật ký:** Thu thập đủ thông tin để điều tra PR và pipeline thất bại, đồng thời loại bỏ token, mật khẩu và dữ liệu nhạy cảm khỏi log.

## 9. Tình huống thực tế: phát hành thay đổi cho dịch vụ thanh toán

Giả sử nhóm gồm ba developer, một reviewer phụ trách ứng dụng và một kỹ sư vận hành. Họ cần thêm quy tắc từ chối đơn hàng có số lượng âm trong dịch vụ `checkout-service`.

| Giai đoạn | Hoạt động trên Bitbucket / Git | Kết quả cần kiểm chứng |
| --- | --- | --- |
| 1. Chuẩn bị | Tạo nhánh `fix/negative-quantity` từ `main` mới nhất. | Nhánh tách từ commit đúng, không chứa thay đổi unrelated. |
| 2. Phát triển | Thêm kiểm tra và test cho số lượng âm, bằng không và dương. | Commit rõ ràng; test chạy thành công trên máy local. |
| 3. Đề xuất | Push nhánh, tạo PR liên kết issue, mô tả tình huống lỗi. | Reviewer hiểu hành vi trước/sau và rủi ro thay đổi. |
| 4. Xác minh | Pipeline chạy lint, test và build; reviewer kiểm tra thông báo lỗi và các luồng thanh toán liên quan. | Test xanh, ý kiến review được xử lý. |
| 5. Hợp nhất | Merge sau khi vượt qua chính sách nhánh và merge checks. | `main` chứa đúng commit đã được duyệt. |
| 6. Phát hành | Pipeline triển khai staging, chạy smoke test; bước lên production theo quy trình phê duyệt của nhóm. | Ghi nhận commit SHA, bản dựng, thời điểm và người phê duyệt. |
| 7. Quan sát | Theo dõi tỷ lệ lỗi API, log và phản hồi khách hàng. | Phát hiện sớm bất thường, có phương án rollback/revert. |

Nếu sau triển khai phát hiện lỗi nghiêm trọng, nhóm cần xác định **đúng commit hoặc artifact gây lỗi** từ lịch sử phát hành. Tùy kiến trúc, có thể rollback về artifact đã kiểm chứng hoặc tạo commit `git revert` rồi đi qua quy trình kiểm tra và triển khai lại. **Revert mã nguồn không tự động hoàn tác các thay đổi cơ sở dữ liệu**; migration phải được thiết kế và xử lý riêng.

Qua ví dụ này, Bitbucket cung cấp dấu vết từ ý tưởng sửa lỗi đến bản mã được hợp nhất và các job kiểm tra. Phần triển khai an toàn còn phụ thuộc chất lượng pipeline, môi trường chạy và quy trình vận hành của tổ chức.

## 10. Các sai lầm thường gặp

**“Đã có Git thì không cần nền tảng repository.”** Git giải quyết lịch sử phiên bản; Bitbucket bổ sung quản lý thành viên, trao đổi thay đổi, quy tắc merge và tích hợp tự động hóa. Nhóm nhỏ có thể bắt đầu rất đơn giản, nhưng cần thống nhất cách cộng tác khi số người và hệ thống tăng lên.

**“Chỉ cần pipeline xanh là được merge.”** Một bộ test có thể chưa bao phủ logic nghiệp vụ, vấn đề bảo mật hoặc khả năng tương thích. Reviewer phải hiểu phạm vi kiểm thử và đánh giá phần mà máy chưa kiểm tra được.

**“Cấm push trực tiếp vào main là đủ.”** Quy tắc nhánh chỉ là một lớp bảo vệ. Cần thiết lập quyền phù hợp, chính sách PR, kiểm tra CI, quản lý bí mật và xác định ai được bỏ qua quy trình khi khẩn cấp.

**“Cứ có runner nội bộ thì pipeline được quyền triển khai.”** Runner là môi trường thực thi; quyền với dịch vụ đích vẫn phải cấp riêng và hạn chế theo nhiệm vụ, môi trường và nguồn mã được tin cậy.

**“Webhook đã gửi một lần thì bên nhận chỉ cần xử lý một lần.”** Bên nhận nên thiết kế xử lý lặp an toàn, kiểm tra xác thực và tránh kích hoạt phát hành trùng khi sự kiện được gửi lại.

## 11. Bài thực hành đề xuất

**Bối cảnh:** Một nhóm hai người quản lý repository demo cho ứng dụng Node.js trên Bitbucket Cloud. Mục tiêu là đưa một thay đổi nhỏ qua đúng quy trình cộng tác.

**Chuẩn bị:** Workspace/repository demo do nhóm được phép sử dụng, quyền tạo branch và PR, môi trường Node.js có npm, cùng một người có thể review. Không dùng repository production để thử.

1. Tạo repository demo và commit bộ mã tối thiểu có một lệnh test chạy được. Quan sát cấu trúc repository và lịch sử commit.
2. Tạo nhánh `feature/add-health-check`; thêm endpoint hoặc hàm kiểm tra trạng thái và test phù hợp.
3. Push nhánh, mở PR vào `main`, mô tả mục tiêu, cách chạy test và rủi ro; yêu cầu người khác review.
4. Thêm `bitbucket-pipelines.yml` với một bước chạy `npm ci` và `npm test`; bật Pipelines theo hướng dẫn của workspace và xác minh kết quả. Điều chỉnh ví dụ cho phù hợp với dự án.
5. Với quyền quản trị phù hợp, thử cấu hình bảo vệ nhánh chính và merge checks mà gói hiện tại hỗ trợ. Kiểm tra hành vi khi PR chưa có review hoặc kiểm thử thất bại.
6. Sửa phản hồi, đẩy commit mới, kiểm tra lại pipeline và merge PR theo chính sách.
7. Ghi lại commit SHA đã merge, đường dẫn PR, trạng thái pipeline và người phê duyệt. Nếu chưa đủ quyền để cấu hình merge checks, mô tả chính sách đề xuất thay vì tự thay đổi quyền trong repository dùng chung.

**Sản phẩm cần nộp:** Liên kết repository demo, một PR đã review, file pipeline, bằng chứng kết quả test và bản giải thích ngắn về lý do cấu hình bảo vệ nhánh.

**Tiêu chí hoàn thành:** Người học giải thích được vì sao thay đổi được chấp nhận, ai có trách nhiệm kiểm tra, kiểm thử nào đã chạy và commit nào cuối cùng nằm trên nhánh chính.

## 12. Câu hỏi tự kiểm tra

1. **Git và Bitbucket khác nhau ở đâu?** Git là công cụ quản lý phiên bản; Bitbucket là nền tảng lưu trữ Git và cộng tác, kiểm soát thay đổi, tích hợp CI/CD.
2. **Vì sao một pull request cần cả review và test?** Test xác minh các điều kiện tự động đã được thiết kế; review đánh giá logic, bối cảnh, rủi ro và chất lượng mà test có thể bỏ sót.
3. **Branch restrictions khác merge checks ra sao?** Một bên giới hạn hành động trên nhánh, bên kia xác định điều kiện để hợp nhất PR.
4. **Khi nào nên dùng webhook thay vì chỉ dùng Pipelines?** Khi cần báo sự kiện sang hệ thống ngoài Bitbucket, chẳng hạn CI/CD hoặc dịch vụ tự động hóa riêng.
5. **Self-hosted runner giải quyết bài toán nào, kèm rủi ro gì?** Nó đưa việc chạy job lên hạ tầng nhóm kiểm soát, có thể đáp ứng nhu cầu mạng/tài nguyên nội bộ; đổi lại nhóm phải quản trị môi trường chạy, quyền và bí mật.
6. **Làm thế nào truy vết một phiên bản đang chạy?** Gắn bản triển khai với commit SHA, artifact, pipeline run và lịch sử phê duyệt/phát hành.

## Tóm lược

Bitbucket giúp biến một tập hợp repository Git thành **quy trình cộng tác DevOps có thể kiểm soát và truy vết**. Workspace, project và repository tổ chức mã; branch và pull request tạo không gian phát triển, review; merge checks bảo vệ nhánh quan trọng; Pipelines, webhook và runner kết nối thay đổi mã với kiểm tra và phát hành. Hiệu quả đến từ việc thiết kế **quy trình, quyền và bằng chứng chất lượng** phù hợp với rủi ro của sản phẩm, không chỉ từ việc bật tính năng công cụ.
