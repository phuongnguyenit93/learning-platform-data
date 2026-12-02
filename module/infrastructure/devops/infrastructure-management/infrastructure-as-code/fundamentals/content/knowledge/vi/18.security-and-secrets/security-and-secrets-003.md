# Tách quyền đề xuất, phê duyệt và thực thi ở môi trường quan trọng

Thay đổi hạ tầng bằng Infrastructure as Code (IaC) có thể tạo, sửa, thay thế hoặc xóa tài nguyên đang phục vụ người dùng. Ở môi trường quan trọng như production, nếu một người hoặc một pipeline có thể tự viết mã, tự phê duyệt và tự thực thi thay đổi mà không có kiểm soát độc lập, một lỗi cấu hình hoặc tài khoản bị chiếm quyền có thể gây tác động lớn.

Tách quyền đề xuất, phê duyệt và thực thi (separation of duties) giúp giảm khả năng một tác nhân tự đưa thay đổi rủi ro vào môi trường quan trọng. Người đề xuất mô tả thay đổi; người review đánh giá mã và plan; người hoặc cơ chế có thẩm quyền phê duyệt; pipeline dùng danh tính thực thi riêng để apply. Mỗi vai trò chỉ có quyền cần thiết và để lại bằng chứng có thể kiểm toán.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, kiểm soát này kết nối quản lý bí mật, identity, state, plan và quy trình CI/CD. Mục tiêu là bảo đảm thay đổi được thực hiện đúng mã, đúng môi trường, đúng phạm vi đã duyệt và có thể truy vết sau này.

## 1. Vì sao cần tách trách nhiệm?

IaC làm cho thay đổi hạ tầng có thể được review như thay đổi mã nguồn, nhưng quyền chạy lệnh IaC thường có sức ảnh hưởng lớn. Một pipeline apply production có thể có quyền tạo mạng, sửa firewall, thay đổi IAM, xóa database hoặc đọc state chứa thông tin nhạy cảm.

Nếu cùng một danh tính có quyền sửa mã, phê duyệt và apply, các kiểm soát còn lại dễ bị vô hiệu hóa bởi lỗi hoặc hành vi cố ý. Tách trách nhiệm tạo ra nhiều điểm kiểm tra độc lập:

- Người đề xuất không thể tự cấp quyền triển khai production chỉ bằng cách sửa pipeline.
- Người review có thể phát hiện thay đổi ngoài mục tiêu, quyền quá rộng hoặc thao tác destroy/replace.
- Người phê duyệt xác nhận tác động và thời điểm triển khai theo thẩm quyền.
- Danh tính thực thi chỉ được cấp quyền khi pipeline đạt điều kiện và có phê duyệt hợp lệ.
- Nhật ký ghi nhận ai đề xuất, ai review, ai duyệt và danh tính nào thực hiện.

Tách trách nhiệm không có nghĩa mọi thao tác đều cần nhiều người bấm nút. Một số kiểm tra có thể tự động bằng policy; một số thay đổi rủi ro thấp có thể dùng quy trình gọn hơn. Mức kiểm soát cần tương ứng với tác động, dữ liệu và mức độ quan trọng của môi trường.

## 2. Bốn vai trò trong quy trình thay đổi

Một mô hình phổ biến phân biệt người đề xuất, người review, người phê duyệt và danh tính thực thi. Tùy quy mô tổ chức, một người có thể đảm nhiệm nhiều vai trò ở môi trường ít rủi ro, nhưng production nên có kiểm soát độc lập đối với các quyền quan trọng.

| Vai trò | Trách nhiệm chính | Quyền nên có | Quyền cần hạn chế |
|---|---|---|---|
| Người đề xuất (proposer) | Tạo branch/pull request, mô tả lý do và phạm vi thay đổi | Đọc repository, tạo nhánh, gửi pull request, chạy kiểm tra không đặc quyền | Tự phê duyệt thay đổi production hoặc dùng credential apply production |
| Người review (reviewer) | Đọc diff, đánh giá thiết kế, bảo mật, phụ thuộc và plan | Đọc mã, plan và kết quả kiểm tra; yêu cầu sửa đổi | Sửa trực tiếp bằng quyền triển khai nếu không thuộc nhiệm vụ |
| Người phê duyệt (approver) | Chấp thuận thay đổi theo chính sách, rủi ro và lịch triển khai | Approve protected environment hoặc change request | Tự ý thay đổi nội dung plan sau khi duyệt |
| Danh tính thực thi (executor) | Chạy apply bằng pipeline hoặc dịch vụ được ủy quyền | Quyền API tối thiểu cần cho phạm vi triển khai | Đăng nhập tương tác tùy ý, sửa mã hoặc tự phê duyệt |

Executor thường là service account, workload identity hoặc role được pipeline nhận tạm thời. Nó không phải tài khoản cá nhân của người đề xuất. Việc tách danh tính này giúp giới hạn credential và liên kết hành động thực thi với job cụ thể.

### Review kỹ thuật và phê duyệt nghiệp vụ

Hai hoạt động này có mục tiêu khác nhau:

- **Review kỹ thuật** xem mã, plan, phụ thuộc, bảo mật, khả năng phục hồi và tính phù hợp với kiến trúc.
- **Phê duyệt thay đổi** xác nhận rủi ro, tác động, thời điểm, owner và điều kiện vận hành đã được chấp nhận.

Một người có thể vừa là reviewer vừa là approver nếu chính sách cho phép, nhưng cần xác định rõ tiêu chí và thẩm quyền. Với thay đổi có ảnh hưởng lớn như IAM, network boundary, encryption key hoặc database production, tổ chức có thể yêu cầu owner dịch vụ và nhóm bảo mật/vận hành cùng xác nhận.

## 3. Luồng đề xuất, review, phê duyệt và thực thi

Luồng thay đổi nên đi qua các bước có ranh giới rõ. Người đề xuất tạo nội dung; các kiểm tra tự động và review đánh giá nội dung; approval gate xác nhận plan; pipeline chỉ sau đó mới nhận danh tính có quyền apply.

```mermaid
flowchart TD
    A[Người đề xuất tạo Pull Request] --> B[Format, validate, lint và policy checks]
    B --> C[Tạo plan cho đúng môi trường]
    C --> D[Reviewer đánh giá diff và plan]
    D --> E{Đạt review kỹ thuật?}
    E -- Không --> F[Yêu cầu chỉnh sửa]
    F --> A
    E -- Có --> G[Approver xác nhận thay đổi]
    G --> H{Được phê duyệt?}
    H -- Không --> I[Dừng hoặc hoãn triển khai]
    H -- Có --> J[Protected deployment job]
    J --> K[Nhận danh tính thực thi ngắn hạn]
    K --> L[Apply đúng plan đã duyệt]
    L --> M[Xác minh, ghi audit và thông báo]
```

Pipeline cần bảo đảm các nhánh kiểm tra thất bại không thể đi đến job apply. Approval không được đặt ở một bước chỉ mang tính thông báo; nó phải là điều kiện kỹ thuật mà hệ thống CI/CD hoặc dịch vụ thực thi kiểm tra trước khi cấp quyền triển khai.

## 4. Quyền khác nhau giữa plan và apply

Plan và apply có yêu cầu quyền khác nhau. Plan thường cần đọc state, truy vấn provider và data source; apply cần thêm quyền tạo, cập nhật hoặc xóa tài nguyên. Không phải provider nào cũng có thể thực hiện plan hoàn toàn chỉ bằng quyền đọc, vì một số API kiểm tra hoặc data source có thể yêu cầu quyền cụ thể hơn. Tuy vậy, vẫn nên tách danh tính và cấp quyền theo mức tối thiểu có thể.

### Danh tính cho kiểm tra mã

Các job như format, validate, lint và static analysis thường không cần credential truy cập cloud hoặc state production. Chạy chúng trong môi trường không có secret giúp giảm tác động nếu mã hoặc dependency độc hại được đưa vào pull request.

### Danh tính cho plan

Plan có thể cần:

- đọc state từ backend đúng workspace;
- đọc thông tin tài nguyên qua provider;
- truy vấn data source cần thiết;
- đọc biến và secret tối thiểu để tính toán cấu hình;
- ghi plan artifact vào nơi lưu trữ có kiểm soát.

Nếu có thể, dùng danh tính plan chỉ đọc đối với tài nguyên đích. Phân quyền backend và provider riêng biệt để một lỗi ở job plan không tự động có quyền xóa hạ tầng.

### Danh tính cho apply

Apply cần quyền thay đổi đúng nhóm tài nguyên và đúng môi trường. Nên giới hạn quyền theo account/project, region, resource scope và API action. Không dùng một role quản trị toàn tổ chức cho mọi pipeline nếu có thể tạo role hẹp hơn.

Danh tính apply chỉ nên được cấp sau approval gate, trong thời gian ngắn và cho đúng job. Khi job hoàn tất hoặc thất bại, credential tạm thời hết hạn; không lưu khóa dài hạn trên runner hoặc trong repository.

## 5. Tách danh tính người dùng và danh tính pipeline

Người dùng xác thực với Git hosting, CI/CD hoặc nền tảng quản lý IaC bằng danh tính cá nhân. Pipeline xác thực với cloud bằng danh tính workload riêng. Hai lớp danh tính cần được liên kết trong audit nhưng không nên dùng chung một secret dài hạn.

### Ưu tiên workload identity và credential ngắn hạn

Nếu nền tảng hỗ trợ, có thể dùng OIDC federation hoặc cơ chế workload identity để pipeline nhận token ngắn hạn và đổi lấy role phù hợp. Trust policy cần giới hạn nguồn phát hành token, repository, branch/tag, workflow, environment hoặc audience theo khả năng nền tảng.

Ví dụ về nguyên tắc phân quyền:

- job từ pull request chưa được tin cậy chỉ chạy kiểm tra không có secret;
- job plan production chỉ được khởi chạy từ nhánh hoặc workflow được bảo vệ;
- job apply chỉ nhận role production khi có approval hợp lệ;
- token chỉ có thời hạn đủ cho lượt chạy và không được tái sử dụng tùy ý.

Nếu buộc phải dùng access key dài hạn, lưu trong secret manager, giới hạn quyền và phạm vi sử dụng, xoay vòng định kỳ và thu hồi khi không còn cần. Không đặt access key trong file `.tf`, `.tfvars`, shell script hoặc image runner.

### Không để pull request không tin cậy truy cập secret production

Pull request từ fork hoặc nhánh chưa được tin cậy có thể chứa mã pipeline, script hoặc dependency đã bị chỉnh sửa. Nếu job đó được cấp secret production, mã độc có thể đọc hoặc gửi secret ra ngoài.

Hãy tách job kiểm tra không đặc quyền khỏi job cần secret. Chỉ job chạy trên nguồn mã được tin cậy, trong môi trường được bảo vệ và đáp ứng điều kiện review mới được truy cập thông tin xác thực triển khai.

## 6. Bảo vệ plan artifact và gắn approval với đúng nội dung

Người phê duyệt cần xem chính xác nội dung sẽ được apply. Với Terraform, pipeline có thể tạo saved plan, lưu artifact và áp dụng đúng file đó sau khi được duyệt.

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Sau approval, job triển khai dùng:

```shell
terraform apply tfplan
```

Saved plan giúp tránh việc job apply tự tạo một plan mới có nội dung khác với nội dung đã được review. Tuy nhiên, file plan có thể chứa thông tin nhạy cảm và cần được bảo vệ như state.

### Gắn plan với ngữ cảnh triển khai

Artifact cần được liên kết với:

- commit SHA hoặc phiên bản mã nguồn;
- pull request/change request đã được review;
- môi trường, workspace và backend;
- phiên bản Terraform, provider và dependency lock file;
- bộ biến và cấu hình được dùng để lập plan;
- pipeline run ID, thời điểm tạo và người phê duyệt;
- hash hoặc định danh artifact để xác minh tính toàn vẹn nếu nền tảng hỗ trợ.

Job apply phải tải đúng artifact đã được phê duyệt, kiểm tra metadata và không cho phép thay thế bằng file do người dùng tự tải lên. Nếu mã, biến, workspace hoặc plan thay đổi, cần chạy plan mới và review/approval lại.

### State thay đổi giữa plan và apply

Terraform có thể từ chối saved plan nếu state đã thay đổi kể từ khi plan được tạo. Đây là một bảo vệ quan trọng để ngăn apply dựa trên state cũ. Khi gặp lỗi stale plan, pipeline phải dừng, tạo plan mới và yêu cầu đánh giá lại nếu nội dung thay đổi.

Approval không nên được xem là giấy phép chung cho mọi plan của cùng pull request. Approval gắn với một nội dung và ngữ cảnh cụ thể.

## 7. Approval gate và protected environment

CI/CD thường cung cấp protected environment, deployment approval hoặc quy tắc yêu cầu reviewer. Các cơ chế này có thể chặn job triển khai cho đến khi người có thẩm quyền phê duyệt.

Khi cấu hình approval gate, cần xác định:

- môi trường nào cần phê duyệt, ví dụ staging hay production;
- nhóm hoặc người nào có thẩm quyền;
- người đề xuất có được tự phê duyệt thay đổi của mình không;
- cần bao nhiêu approval và có yêu cầu reviewer độc lập không;
- approval có hết hiệu lực khi commit hoặc artifact thay đổi không;
- có change window hoặc thời hạn triển khai không;
- điều kiện nào khiến approval bị thu hồi hoặc job bị hủy.

Với production, nên ngăn người tạo pull request tự thỏa mãn toàn bộ yêu cầu approval. Có thể dùng CODEOWNERS, branch protection, required reviewers hoặc môi trường được bảo vệ tùy nền tảng. Cần kiểm tra cả quyền quản trị repository vì người có quyền bypass policy có thể làm suy yếu quy trình.

### Approval không thay thế policy tự động

Con người có thể bỏ sót chi tiết hoặc không nhận ra một cấu hình nguy hiểm. Policy as code có thể chặn các điều kiện không được phép, ví dụ:

- mở cổng quản trị ra Internet;
- tạo tài nguyên không mã hóa theo chuẩn;
- cấp quyền wildcard hoặc quyền quản trị quá rộng;
- xóa database hoặc key được đánh dấu protected;
- triển khai vào account/region không được phép;
- thiếu tag owner, environment hoặc data classification.

Policy gate và approval là hai lớp khác nhau. Policy kiểm tra quy tắc có thể tự động hóa; approval xác nhận rủi ro và thẩm quyền đối với thay đổi cụ thể. Một policy pass không có nghĩa thay đổi đã được phê duyệt, và approval không nên cho phép vượt qua policy bắt buộc nếu không có quy trình ngoại lệ.

## 8. Phân quyền theo môi trường và mức độ rủi ro

Development, test và production không nên dùng chung một danh tính apply với quyền giống nhau. Môi trường quan trọng cần ranh giới quyền và dữ liệu rõ ràng.

| Môi trường | Quyền người phát triển | Quyền pipeline | Kiểm soát phê duyệt |
|---|---|---|---|
| Development | Có thể plan/apply sandbox trong phạm vi được cấp | Danh tính riêng, quyền giới hạn vào tài nguyên dev | Có thể dùng review nhóm hoặc approval nhẹ tùy rủi ro |
| Test | Có thể đề xuất thay đổi và xem kết quả | Job test có quyền trên tài nguyên test | Kiểm tra tự động và owner nhóm khi cần |
| Staging | Chủ yếu đề xuất và review | Danh tính staging riêng | Approval theo quy trình release |
| Production | Không có quyền apply trực tiếp mặc định | Danh tính production riêng, chỉ cấp cho job được bảo vệ | Review độc lập, policy gate và approval có thẩm quyền |

Tách biệt có thể được triển khai bằng cloud account/project riêng, role riêng, backend/state riêng, workspace được kiểm soát và secret scope riêng. Workspace đơn thuần không thay thế ranh giới IAM hoặc network.

### Quyền backend state cũng cần tách

State có thể chứa thuộc tính nhạy cảm. Người có quyền đọc state production có thể tiếp cận dữ liệu mà họ không cần cho công việc hàng ngày. Vì vậy:

- tách quyền đọc state khỏi quyền ghi state khi backend hỗ trợ;
- chỉ job phù hợp mới truy cập state production;
- không dùng chung credential backend cho mọi môi trường;
- bảo vệ plan artifact và backup state tương tự state chính;
- ghi log truy cập và thay đổi theo khả năng backend.

## 9. Ví dụ ma trận quyền

Một ma trận đơn giản giúp nhóm xác định quyền cần cấp cho từng vai trò:

| Hành động | Proposer | Reviewer | Approver | Plan job | Apply job |
|---|---:|---:|---:|---:|---:|
| Đọc mã nguồn | Có | Có | Có | Có | Có |
| Tạo/sửa pull request | Có | Có thể | Không cần | Không | Không |
| Chạy format/validate | Có | Có | Không cần | Có | Có thể kiểm tra lại |
| Đọc plan artifact | Có thể | Có | Có | Tạo | Đọc artifact được duyệt |
| Phê duyệt production | Không tự duyệt | Theo chính sách | Có | Không | Không |
| Đọc state production | Không mặc định | Theo nhu cầu | Không mặc định | Có nếu cần plan | Có nếu cần apply |
| Thay đổi tài nguyên production | Không trực tiếp | Không trực tiếp | Không trực tiếp | Không | Có, trong phạm vi role |
| Thay đổi policy/branch protection | Không mặc định | Không mặc định | Không mặc định | Không | Không |

Ma trận là mẫu tham khảo, không phải phân quyền cố định cho mọi tổ chức. Cần xác định rõ quyền quản trị CI/CD, repository, cloud IAM và secret manager vì các quyền quản trị này có thể cho phép bypass những kiểm soát khác.

## 10. Audit trail và khả năng truy vết

Khi có sự cố hoặc cần kiểm toán, tổ chức cần tái dựng được chuỗi sự kiện: ai đề xuất, ai review, ai phê duyệt, pipeline nào tạo plan và danh tính nào apply.

Một hồ sơ thay đổi nên liên kết:

- pull request hoặc change request ID;
- commit SHA và nội dung review;
- kết quả fmt, validate, lint, policy và test;
- plan artifact, hash/ID, workspace và thời điểm tạo;
- danh tính và thời điểm phê duyệt;
- pipeline run ID và danh tính cloud được sử dụng;
- log apply, kết quả xác minh và trạng thái sau triển khai.

Audit log nên được lưu ở nơi có quyền ghi hạn chế, retention phù hợp và khả năng tìm kiếm. Người thực thi không nên có quyền sửa hoặc xóa bằng chứng kiểm toán của chính lượt chạy nếu có thể tránh.

Không ghi secret, token hoặc private key vào log. Nếu cần chứng minh một secret version đã được dùng, ghi metadata hoặc version ID thay vì giá trị bí mật.

## 11. Quy trình khẩn cấp và break-glass

Một số sự cố cần thay đổi production nhanh hơn quy trình release thông thường. Break-glass là cơ chế truy cập đặc biệt để xử lý tình huống khẩn cấp, không phải đường tắt sử dụng hàng ngày.

Một quy trình break-glass nên quy định:

- điều kiện kích hoạt rõ ràng, ví dụ sự cố ảnh hưởng nghiêm trọng đến dịch vụ;
- người có thẩm quyền cấp hoặc xác nhận quyền khẩn cấp;
- danh tính đặc biệt có quyền giới hạn và thời hạn ngắn;
- xác thực mạnh và ghi nhận lý do, ticket, người thực hiện;
- giới hạn hành động vào phạm vi cần thiết để khôi phục dịch vụ;
- cảnh báo tức thời cho nhóm vận hành/bảo mật;
- rà soát độc lập sau sự cố và thu hồi quyền ngay khi kết thúc.

Nếu thay đổi khẩn cấp được thực hiện trực tiếp ngoài IaC, cần cập nhật mã để phản ánh trạng thái mong muốn hoặc lập kế hoạch đưa hạ tầng trở lại quản lý chuẩn. Sau đó chạy plan, review và ghi nhận drift. Không để ngoại lệ khẩn cấp trở thành cấu hình không được quản lý kéo dài.

Break-glass không nên bỏ qua hoàn toàn audit, xác thực hoặc giới hạn phạm vi. Nếu phải rút gọn approval trước hành động, cần có review hậu kiểm và báo cáo bắt buộc.

## 12. Rủi ro thường gặp khi phân tách quyền

| Rủi ro | Hệ quả | Biện pháp kiểm soát |
|---|---|---|
| Một người tự đề xuất, tự duyệt và tự apply | Mất kiểm soát độc lập | Required reviewer/approver và protected deployment |
| Pull request không tin cậy được cấp secret | Mã độc có thể lấy credential | Tách job không đặc quyền khỏi job triển khai |
| Dùng credential cá nhân để apply production | Khó thu hồi, khó truy vết và quyền có thể quá rộng | Dùng workload identity riêng cho pipeline |
| Plan được duyệt nhưng apply file khác | Thực thi thay đổi chưa được review | Gắn approval với artifact, commit, workspace và hash |
| Approval không mất hiệu lực khi commit thay đổi | Nội dung sau review có thể khác nội dung được duyệt | Yêu cầu approval mới khi commit hoặc plan thay đổi |
| Job apply có quyền quản trị toàn cloud | Một lỗi pipeline có thể gây tác động rộng | Role theo môi trường và resource scope, quyền tối thiểu |
| Approver có thể bypass mọi policy | Quy tắc bảo mật bắt buộc bị vô hiệu hóa | Tách policy enforcement khỏi approval và kiểm soát ngoại lệ |
| Không có audit trail | Không xác định được ai đã thực hiện thay đổi | Liên kết PR, approval, run ID, identity và log |
| Break-glass không thu hồi | Quyền khẩn cấp tồn tại lâu dài | Credential ngắn hạn, expiry và hậu kiểm bắt buộc |

## 13. Quy trình thực hành đề xuất

Khi thiết kế quy trình thay đổi IaC cho production, hãy thực hiện:

1. Phân loại môi trường và xác định tài nguyên có mức độ quan trọng cao.
2. Xác định vai trò proposer, reviewer, approver và executor; quy định trường hợp cần người độc lập.
3. Bảo vệ branch, workflow và environment bằng quyền quản trị phù hợp.
4. Chạy format, validate, lint và policy trên job không có quyền apply production.
5. Tạo plan từ commit, backend, workspace và biến production đã xác định.
6. Lưu plan artifact an toàn, gắn metadata và hiển thị đúng nội dung cho reviewer.
7. Yêu cầu approval gắn với đúng plan; vô hiệu hóa approval khi commit hoặc artifact thay đổi.
8. Sau approval, pipeline nhận workload identity ngắn hạn với quyền apply tối thiểu.
9. Apply đúng artifact, xác minh kết quả và lưu audit trail.
10. Với sự cố khẩn cấp, dùng break-glass có giới hạn, cảnh báo và hậu kiểm.

## 14. Tự kiểm tra

Với một thay đổi production mở cổng mạng và cập nhật quyền IAM, hãy trả lời:

- Ai là người đề xuất và ai có trách nhiệm review kỹ thuật?
- Ai có thẩm quyền phê duyệt thay đổi ảnh hưởng đến network và IAM?
- Job format/validate có cần credential cloud không?
- Danh tính plan cần quyền nào và danh tính apply cần quyền nào?
- Làm thế nào bảo đảm pull request không tin cậy không đọc được secret production?
- Approval được liên kết với commit và plan artifact ra sao?
- Nếu state thay đổi sau khi duyệt, quy trình có buộc tạo plan mới không?
- Log nào chứng minh ai duyệt và pipeline identity nào thực hiện apply?
- Trong sự cố khẩn cấp, break-glass được cấp, giới hạn và thu hồi như thế nào?

Tách quyền đề xuất, phê duyệt và thực thi giúp biến quy trình IaC thành một chuỗi kiểm soát có thể kiểm chứng. Khi kết hợp danh tính riêng, quyền tối thiểu, plan artifact được bảo vệ, policy gate và audit trail, tổ chức giảm nguy cơ thay đổi production trái phép mà vẫn giữ được tốc độ triển khai có kiểm soát.
