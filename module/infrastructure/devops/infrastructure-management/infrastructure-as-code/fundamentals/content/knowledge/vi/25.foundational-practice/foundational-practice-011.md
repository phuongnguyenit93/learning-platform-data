# Thiết kế các điểm kiểm tra và phê duyệt trong luồng CI/CD

Infrastructure as Code (IaC) cho phép nhóm thay đổi hạ tầng bằng mã nguồn và tự động hóa qua CI/CD. Tuy nhiên, một pipeline có thể thực hiện những thao tác tạo, cập nhật, thay thế hoặc xóa tài nguyên thật. Nếu pipeline chỉ chạy lệnh apply ngay sau khi mã được đẩy lên repository, một lỗi cấu hình, thay đổi nguy hiểm hoặc credential bị sử dụng sai có thể tác động trực tiếp tới môi trường đang vận hành.

Các điểm kiểm tra (checkpoints) và cổng phê duyệt (approval gates) tạo ra những bước xác minh trước khi thay đổi được đi tiếp. Checkpoint kiểm tra một điều kiện cụ thể như cú pháp, bảo mật, policy, chi phí hoặc plan. Approval gate yêu cầu người có trách nhiệm xem bằng chứng và chấp thuận một thay đổi trong một phạm vi xác định. Khi kết hợp đúng, pipeline vừa tự động hóa các kiểm tra lặp lại vừa giữ quyền quyết định đối với thay đổi có rủi ro.

Trong module DEVOPS_IAC_FUNDAMENTALS, thiết kế luồng kiểm tra và phê duyệt giúp bảo đảm mỗi lần triển khai có thể truy vết từ commit, plan, người phê duyệt đến kết quả thực tế. Các bước này hỗ trợ mục tiêu quản lý trạng thái mong muốn, kiểm soát state, phát hiện drift và triển khai hạ tầng an toàn qua CI/CD.

## 1. Phân biệt checkpoint và approval gate

Checkpoint là một bước xác minh có tiêu chí đạt hoặc không đạt. Phần lớn checkpoint có thể tự động hóa và cho kết quả nhất quán.

Ví dụ:

- Terraform format và validate thành công.
- Module và provider dùng phiên bản được cho phép.
- Không phát hiện secret bị commit.
- Cấu hình đáp ứng policy về mã hóa, mạng và IAM.
- Plan không có thao tác destroy ngoài dự kiến.
- Mức chi phí dự kiến nằm trong giới hạn.
- Artifact plan được liên kết với đúng commit và môi trường.

Approval gate là điểm dừng có chủ đích, nơi người hoặc vai trò được ủy quyền xem bằng chứng rồi quyết định cho phép triển khai tiếp. Approval có thể được yêu cầu khi thay đổi tác động tới production, quyền truy cập, dữ liệu, mạng dùng chung hoặc chi phí lớn.

| Thành phần | Checkpoint | Approval gate |
| --- | --- | --- |
| Mục tiêu | Xác minh điều kiện kỹ thuật hoặc chính sách | Chấp thuận rủi ro và thời điểm thay đổi |
| Cách đánh giá | Quy tắc tự động, kết quả pass/fail | Người có trách nhiệm xem xét bằng chứng |
| Ví dụ | Validate, security scan, policy check | Phê duyệt plan production |
| Kết quả | Đạt, không đạt hoặc cần xử lý | Approved, rejected hoặc expired |
| Bằng chứng | Log, báo cáo scan, plan, policy result | Người duyệt, thời điểm, commit, plan và môi trường |

Approval không thay thế checkpoint. Người duyệt không nên phải tự phát hiện lỗi cú pháp, secret hoặc vi phạm policy mà máy có thể kiểm tra nhất quán. Ngược lại, một số rủi ro về thời điểm triển khai, ảnh hưởng nghiệp vụ và mức chấp nhận gián đoạn cần người chịu trách nhiệm quyết định.

## 2. Thiết kế luồng CI/CD theo từng giai đoạn

Một luồng IaC thường có các giai đoạn: kiểm tra pull request, tạo plan, đánh giá policy và chi phí, phê duyệt, apply, rồi xác minh sau triển khai.

~~~mermaid
flowchart TD
    A["Pull request hoặc thay đổi mã"] --> B["Review nguồn và quyền workflow"]
    B --> C["Format, validate, lint và test"]
    C --> D["Security scan và kiểm tra dependency"]
    D --> E["Tạo plan cho môi trường mục tiêu"]
    E --> F["Policy và cost checks"]
    F --> G{"Các checkpoint đạt?"}
    G -->|Không| H["Dừng và trả kết quả cho người sửa"]
    G -->|Có| I["Tổng hợp plan và bằng chứng"]
    I --> J{"Có cần phê duyệt?"}
    J -->|Có| K["Approval gate"]
    J -->|Không| L["Cho phép theo chính sách tự động"]
    K --> M{"Được chấp thuận?"}
    M -->|Không| H
    M -->|Có| N["Apply đúng saved plan"]
    L --> N
    N --> O["Kiểm tra tài nguyên và dịch vụ"]
    O --> P["Plan kiểm tra sau triển khai và ghi audit"]
~~~

Mỗi giai đoạn cần có đầu vào, đầu ra, người hoặc hệ thống chịu trách nhiệm và điều kiện chuyển tiếp rõ ràng. Ví dụ, job tạo plan xuất ra saved plan cùng metadata; job policy đọc plan; approval gate gắn với đúng plan; job apply chỉ nhận artifact đã được kiểm tra và phê duyệt.

Không nên để một bước apply tự chạy lại plan khác sau khi approval đã được cấp. Nếu plan thay đổi, bằng chứng được duyệt không còn tương ứng với hành động sắp thực hiện.

## 3. Kiểm soát nguồn thay đổi và pull request

Điểm kiểm tra đầu tiên là xác định ai hoặc workflow nào có thể đưa mã vào pipeline.

### 3.1. Bảo vệ nhánh và quy tắc review

Repository nên áp dụng các quy tắc phù hợp:

- Pull request phải qua review trước khi merge vào nhánh triển khai.
- Tệp workflow, script triển khai, backend và policy cần reviewer có chuyên môn phù hợp.
- Không cho phép bỏ qua kiểm tra bắt buộc đối với nhánh được bảo vệ.
- Yêu cầu cập nhật branch theo chính sách để review dựa trên phiên bản mã mới nhất.
- Lưu trạng thái kiểm tra và người phê duyệt cùng lịch sử commit.

Có thể dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu chủ sở hữu xem các thay đổi nhạy cảm như quyền IAM, provider, backend, module dùng chung và workflow production.

### 3.2. Xử lý pull request từ fork hoặc nguồn ngoài

Mã trong pull request có thể sửa cả IaC lẫn workflow được dùng để kiểm tra nó. Vì vậy, job xử lý mã chưa được tin cậy không nên nhận credential production, quyền ghi state production hoặc token có phạm vi rộng.

Luồng pull request nên chạy trên runner cô lập, dùng quyền repository tối thiểu và chỉ thực hiện các kiểm tra phù hợp. Nếu cần plan, hãy dùng sandbox hoặc quyền đọc có giới hạn sau khi đánh giá nguy cơ lộ state. Không để job từ fork tạo artifact có thể được job apply production tin cậy trực tiếp.

### 3.3. Tách workflow kiểm tra và workflow triển khai

Workflow kiểm tra pull request tập trung phát hiện lỗi sớm. Workflow triển khai chỉ được kích hoạt từ commit đã qua review và nhánh hoặc tag được bảo vệ. Credential ghi hạ tầng chỉ được cấp ở job triển khai, sau khi các điều kiện bắt buộc đã đạt.

Việc tách này giúp giảm nguy cơ một thay đổi workflow trong pull request có thể lấy credential hoặc gọi apply ngoài dự kiến.

## 4. Checkpoint kiểm tra mã và cấu trúc IaC

Các kiểm tra tĩnh nên chạy sớm vì chúng nhanh và ít tốn tài nguyên hơn triển khai thật.

### 4.1. Format, init và validate

Với Terraform, các lệnh thường dùng:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
~~~

Format kiểm tra quy tắc định dạng. Init tải dependency theo cấu hình và lock file. Validate kiểm tra cấu trúc và tính hợp lệ của cấu hình trong ngữ cảnh provider/module đã khởi tạo.

Validate thành công không bảo đảm API sẽ chấp nhận mọi yêu cầu. Quyền, quota, trạng thái thực tế và giới hạn dịch vụ vẫn cần được kiểm tra ở các giai đoạn sau.

### 4.2. Lint và kiểm thử module

Lint có thể phát hiện mẫu cấu hình khó bảo trì, giá trị không an toàn hoặc cách dùng provider không được khuyến nghị. Unit/module test có thể kiểm tra validation, input/output, điều kiện và logic biểu thức.

Các kiểm tra nên tập trung vào lỗi có thể phát hiện trước khi truy cập hạ tầng. Test tạo tài nguyên thật cần chạy trong môi trường cô lập, có quota và cleanup rõ ràng.

### 4.3. Kiểm tra dependency

Pipeline cần xác minh:

- Provider source và version constraint hợp lệ.
- Lock file có trong repository và không bị thay đổi ngoài ý muốn.
- Module source được pin theo version hoặc ref bất biến.
- Image và công cụ CI có nguồn gốc rõ ràng.
- Dependency mới được review trước khi sử dụng trong môi trường quan trọng.

Có thể yêu cầu thay đổi provider lock file phải qua review riêng. Không tự động nâng cấp dependency trong job triển khai production.

## 5. Checkpoint bảo mật và policy

IaC có thể tạo tài nguyên công khai, mở rộng quyền hoặc làm lộ dữ liệu. Vì vậy, cần kiểm tra cả mã nguồn lẫn kế hoạch thay đổi.

### 5.1. Secret scanning

Quét repository để phát hiện token, private key, mật khẩu hoặc credential bị commit. Khi phát hiện secret, pipeline cần dừng và hướng dẫn thu hồi/luân chuyển credential nếu giá trị đã bị lộ.

Không chỉ dựa vào việc che secret trong log. Plan, state, biến môi trường và artifact cũng có thể chứa dữ liệu nhạy cảm.

### 5.2. IaC security scanning

Công cụ kiểm tra bảo mật có thể tìm:

- Storage hoặc database có quyền truy cập công khai ngoài chính sách.
- Security group mở cổng quản trị tới toàn Internet.
- Tài nguyên không bật encryption theo yêu cầu.
- IAM policy cấp quyền rộng hơn nhu cầu.
- Logging, backup hoặc retention chưa được bật.
- Image hoặc cấu hình compute không đáp ứng chuẩn.

Kết quả cần phân biệt lỗi chặn triển khai với cảnh báo cần review. Ngoại lệ phải có owner, lý do, phạm vi và thời hạn; không nên tạo allowlist vô thời hạn.

### 5.3. Policy as Code trên plan

Kiểm tra plan giúp đánh giá hành động mà Terraform dự định thực hiện, không chỉ nội dung tệp mã. Policy engine có thể kiểm tra loại tài nguyên, thuộc tính, phạm vi mạng, quyền và thao tác destroy/replace.

Ví dụ các quy tắc:

- Production không được tạo storage public.
- Database phải bật encryption.
- Không được cấp IAM administrator cho workload thông thường.
- Tài nguyên production phải có owner và environment tag.
- Thao tác destroy trên resource được bảo vệ cần approval chuyên biệt.
- Thay đổi network dùng chung phải được platform team review.

Policy dùng để kiểm tra phải được bảo vệ độc lập. Nếu pull request có thể sửa hoặc tắt chính policy đang đánh giá nó, checkpoint không còn đáng tin cậy.

### 5.4. Quản lý ngoại lệ

Một số thay đổi có thể cần ngoại lệ tạm thời. Ngoại lệ nên ghi rõ:

- Quy tắc bị bỏ qua.
- Tài nguyên và môi trường áp dụng.
- Lý do nghiệp vụ.
- Người phê duyệt.
- Biện pháp bù trừ.
- Ngày hết hạn hoặc điều kiện thu hồi.

Không dùng nhãn skip hoặc ignore chung chung để bỏ qua mọi kiểm tra cho một thư mục hoặc team.

## 6. Tạo và kiểm tra Terraform plan

Plan là bằng chứng trung tâm để hiểu Terraform sẽ thay đổi gì trước khi apply. Pipeline nên tạo plan cho đúng môi trường và lưu kết quả đủ để policy engine cùng reviewer đánh giá.

### 6.1. Xác minh môi trường trước khi plan

Trước khi gọi provider hoặc backend, xác minh:

- Account, subscription hoặc project.
- Region.
- Backend và state key.
- Workspace.
- Commit và module source.
- Phiên bản Terraform và provider.
- Danh tính thực thi và phạm vi quyền.

Không lấy môi trường đích từ một giá trị tùy ý do pull request không đáng tin cậy cung cấp. Các lựa chọn production cần được xác định từ workflow hoặc cấu hình được bảo vệ.

### 6.2. Tạo saved plan

Ví dụ:

~~~bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode -out=deploy.tfplan
~~~

Với detailed-exitcode, Terraform dùng các mã:

| Mã thoát | Ý nghĩa | Cách pipeline xử lý |
| --- | --- | --- |
| 0 | Plan thành công, không có thay đổi | Có thể bỏ qua apply; lưu kết quả no-op |
| 1 | Có lỗi khi tạo plan | Dừng và trả lỗi |
| 2 | Plan thành công, có thay đổi | Chuyển sang policy, review và approval theo quy tắc |

Pipeline phải diễn giải mã 2 là có thay đổi cần đánh giá, không nhầm với lỗi tạo plan. Nếu plan có lỗi, không được tiếp tục sang approval hoặc apply.

### 6.3. Phân tích plan bằng công cụ

Có thể chuyển plan sang JSON để policy engine hoặc công cụ cost estimation đọc:

~~~bash
terraform show -json deploy.tfplan
~~~

JSON plan có thể chứa giá trị nhạy cảm. Giới hạn quyền truy cập, tránh in toàn bộ vào log và chỉ lưu trong artifact store được bảo vệ. Công cụ đọc plan cần được pin version và chạy trong môi trường tin cậy.

### 6.4. Các điểm cần kiểm tra trong plan

- Resource nào được tạo, cập nhật, thay thế hoặc xóa?
- Có thao tác destroy/create nào không mong muốn?
- Thay đổi có nằm đúng account, region và workspace?
- Có thuộc tính nào chưa biết giá trị tại thời điểm plan?
- Có thay đổi IAM, network, encryption hoặc dữ liệu không?
- Có drift do người hoặc hệ thống khác gây ra không?
- Có thay đổi vượt phạm vi pull request không?
- Có dependency hoặc module nào kéo theo tác động rộng?

Một plan có nhiều dòng update không nhất thiết nguy hiểm hơn một plan có một thao tác destroy database. Cần đánh giá bản chất và blast radius thay vì chỉ đếm số resource.

## 7. Checkpoint chi phí và phạm vi ảnh hưởng

Thay đổi IaC có thể làm tăng chi phí, tạo tài nguyên tạm thời hoặc mở rộng phạm vi hạ tầng.

### 7.1. Ước tính chi phí

Cost estimation có thể so sánh chi phí dự kiến trước và sau thay đổi. Có thể đặt ngưỡng:

- Tăng chi phí dưới ngưỡng: tiếp tục theo quy trình thông thường.
- Tăng chi phí vượt ngưỡng: yêu cầu owner hoặc FinOps review.
- Tạo tài nguyên có chi phí lớn hoặc liên tục: yêu cầu approval bổ sung.
- Không ước tính được chi phí: đánh dấu chưa đủ bằng chứng thay vì mặc định bằng 0.

Ước tính không phải hóa đơn chính xác. Nó có thể bỏ sót lưu lượng, snapshot, data transfer, license hoặc chi phí phụ thuộc thời gian sử dụng. Reviewer cần biết giới hạn của công cụ.

### 7.2. Đánh giá blast radius

Blast radius là phạm vi tài nguyên, ứng dụng hoặc người dùng có thể bị ảnh hưởng nếu thay đổi lỗi.

Một số dấu hiệu rủi ro cao:

- Thay đổi VPC, route, DNS hoặc firewall dùng chung.
- Thay đổi IAM role hoặc trust policy.
- Thay đổi database, storage hoặc encryption key.
- Thao tác replace/destroy trên resource đang phục vụ.
- Thay đổi nhiều account hoặc region.
- Thay đổi provider/module có thể ảnh hưởng nhiều stack.

Các thay đổi này có thể cần reviewer từ nhóm sở hữu nền tảng hoặc dịch vụ liên quan.

### 7.3. Phân loại rủi ro

| Mức rủi ro | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- |
| Thấp | Tag, mô tả, output không nhạy cảm | Automated checks và review thông thường |
| Trung bình | Thêm resource không công khai trong môi trường dev | Policy, plan review và owner approval |
| Cao | IAM, network dùng chung, database production | Reviewer chuyên trách, approval môi trường và kế hoạch phục hồi |
| Rất cao | Destroy dữ liệu, thay đổi khóa mã hóa hoặc thay thế hạ tầng lõi | Phê duyệt nhiều vai trò, cửa sổ thay đổi và phương án khôi phục đã xác minh |

Mức rủi ro cần dựa vào chính sách và kiến trúc thực tế. Không nên gắn nhãn chỉ dựa vào tên môi trường; một thay đổi dev có thể ảnh hưởng dịch vụ dùng chung.

## 8. Thiết kế approval gate có trách nhiệm

Approval gate cần xác định ai được duyệt, duyệt điều gì và bằng chứng nào được xem.

### 8.1. Phân tách trách nhiệm

Người viết thay đổi không nên là người duy nhất phê duyệt thay đổi production có rủi ro cao. Có thể phân vai:

- Author: đề xuất thay đổi và giải thích mục tiêu.
- Reviewer kỹ thuật: kiểm tra mã, dependency và plan.
- Owner dịch vụ: đánh giá tác động ứng dụng và thời điểm.
- Security reviewer: xem thay đổi IAM, mạng, encryption và policy.
- Approver môi trường: chấp thuận triển khai vào staging hoặc production.

Không phải mọi thay đổi đều cần tất cả vai trò. Chỉ yêu cầu reviewer có liên quan tới rủi ro của thay đổi.

### 8.2. Không chỉ duyệt một pull request chung chung

Approval cần gắn với một thay đổi cụ thể. Người duyệt cần biết:

- Commit hoặc pull request nào.
- Môi trường và backend nào.
- Saved plan nào, có digest hoặc định danh artifact.
- Tóm tắt create/update/replace/destroy.
- Policy và security scan có đạt không.
- Cost estimate và blast radius.
- Cửa sổ triển khai và kế hoạch xác minh.
- Owner và liên hệ khi xảy ra sự cố.

Nếu commit, plan hoặc môi trường thay đổi sau approval, cần yêu cầu review lại theo chính sách. Approval cho một bản plan không phải giấy phép chung cho mọi lần apply sau đó.

### 8.3. Điều kiện hết hạn và từ chối

Approval có thể hết hạn khi:

- Saved plan không còn hợp lệ do state thay đổi.
- Commit hoặc dependency thay đổi.
- Quá thời gian chờ đã định.
- Cửa sổ thay đổi đã kết thúc.
- Có incident hoặc freeze được công bố.

Người duyệt cần có khả năng từ chối và ghi lý do. Pipeline phải dừng khi bị từ chối hoặc approval hết hạn, không tự động quay lại trạng thái apply.

### 8.4. Approval theo môi trường

CI/CD có thể dùng protected environments hoặc cơ chế tương đương để yêu cầu reviewer trước khi job nhận credential production. Quyền phê duyệt nên gắn với nhóm sở hữu môi trường, có audit log và không cho phép tác giả tự duyệt nếu chính sách yêu cầu phân tách.

Approval gate nên nằm trước khi cấp quyền ghi hạ tầng. Như vậy job chưa được phê duyệt không thể dùng credential production chỉ bằng cách gọi một lệnh khác.

## 9. Bảo vệ saved plan và artifact

Plan là một artifact có thể dẫn tới thay đổi hạ tầng. Cần bảo đảm job apply sử dụng đúng artifact đã được kiểm tra và phê duyệt.

### 9.1. Gắn plan với metadata

Artifact nên được liên kết với:

- Commit SHA.
- Pull request hoặc release.
- Terraform CLI và provider lock file.
- Module source/version.
- Account, region, backend, workspace.
- Biến đầu vào hoặc định danh bộ input.
- Policy result và cost result.
- Thời điểm tạo plan.
- Digest hoặc checksum của artifact.

Metadata giúp xác định plan được tạo từ mã và môi trường nào. Không đưa secret hoặc toàn bộ giá trị nhạy cảm vào metadata công khai.

### 9.2. Lưu artifact an toàn

Saved plan có thể chứa giá trị nhạy cảm. Artifact store cần có quyền truy cập giới hạn, mã hóa, thời hạn lưu và audit log. Không tải plan lên kho công khai hoặc đính kèm vào pull request có quyền truy cập rộng.

Job apply chỉ nên đọc artifact từ run và workflow được cho phép. Không nhận plan tùy ý từ người dùng hoặc từ job không đáng tin cậy.

### 9.3. Apply đúng saved plan đã duyệt

Ví dụ:

~~~bash
terraform apply deploy.tfplan
~~~

Lệnh này áp dụng các hành động đã lưu trong plan. Pipeline không nên tạo một plan khác sau approval rồi áp dụng plan mới mà không review lại.

Nếu Terraform từ chối plan vì state đã thay đổi hoặc plan stale, dừng apply. Tạo plan mới, chạy lại policy và cost checks, rồi xin approval mới theo yêu cầu.

### 9.4. Không dùng lại plan giữa các môi trường

Plan phụ thuộc vào state và môi trường cụ thể. Plan tạo cho dev không được áp dụng cho staging hoặc production. Khi promote cùng một commit, tạo plan riêng cho từng môi trường, review và approval theo rủi ro của môi trường đó.

Có thể giữ cùng mã nguồn và module version qua các môi trường, nhưng plan phải gắn với backend, workspace, input và trạng thái riêng của từng môi trường.

## 10. Kiểm soát apply và thao tác đồng thời

Apply là giai đoạn có quyền thay đổi hạ tầng. Chỉ job đã qua checkpoint và approval mới được nhận credential ghi.

### 10.1. Cấp quyền ngay trước apply

Ưu tiên danh tính ngắn hạn như workload identity. Credential chỉ được cấp cho job và môi trường cần thiết, có quyền đúng resource scope. Job validate hoặc plan pull request không cần giữ quyền ghi production.

Không lưu access key lâu dài trong repository hoặc runner dùng chung. Không cho phép input từ pull request chọn role tùy ý.

### 10.2. Tuần tự hóa theo state/workspace

Hai pipeline cùng apply một state có thể tạo xung đột hoặc làm plan cũ không còn phù hợp. Cần có concurrency control theo backend/workspace hoặc một cơ chế điều phối tương đương.

State locking của Terraform là lớp bảo vệ quan trọng, nhưng pipeline vẫn nên tránh khởi chạy nhiều lần triển khai cạnh tranh. Lock không thay thế việc điều phối release, phê duyệt và cửa sổ thay đổi.

### 10.3. Không tự động retry apply một cách mù quáng

Nếu apply thất bại hoặc timeout, một phần resource có thể đã được tạo hoặc cập nhật. Trước khi retry:

- Kiểm tra state và trạng thái thực tế.
- Xem log và request ID của API.
- Xác định có thao tác nào đã hoàn tất.
- Tạo plan mới nếu state hoặc hạ tầng đã thay đổi.
- Yêu cầu review lại nếu plan mới khác plan được duyệt.

Không force-unlock hoặc chạy apply song song chỉ để pipeline tiếp tục.

## 11. Checkpoint xác minh sau triển khai

Apply thành công chỉ cho biết Terraform đã hoàn tất thao tác theo plan. Cần xác minh tài nguyên và dịch vụ đạt điều kiện vận hành.

### 11.1. Kiểm tra hạ tầng

- Tài nguyên cần tạo đã tồn tại.
- Thuộc tính quan trọng khớp cấu hình.
- IAM, network và encryption đáp ứng policy.
- Không có resource phụ trợ hoặc tài nguyên tạm bị bỏ sót.
- Outputs và endpoint cần thiết có giá trị hợp lệ.

### 11.2. Kiểm tra dịch vụ

- Health check hoặc readiness probe thành công.
- Ứng dụng kết nối được database, network và dependency.
- Monitoring, logging và alerting hoạt động.
- Không có lỗi bất thường hoặc tăng latency vượt ngưỡng.

Các kiểm tra dịch vụ nên có timeout và tiêu chí pass/fail rõ. Không chỉ kiểm tra resource tồn tại rồi kết luận triển khai thành công.

### 11.3. Kiểm tra plan sau apply

Sau khi hệ thống đạt readiness, có thể chạy plan thông thường với cùng mã và input để xác nhận không còn thay đổi ngoài dự kiến. Nếu plan vẫn có diff, điều tra drift, giá trị động, provider normalization hoặc tác nhân bên ngoài.

Không tự động apply plan sau triển khai chỉ để làm mất diff. Cần hiểu nguyên nhân và review tác động.

### 11.4. Ghi nhận kết quả

Lưu:

- Commit và plan đã áp dụng.
- Người phê duyệt và thời điểm.
- Môi trường, workspace và danh tính thực thi.
- Kết quả policy, cost và security checks.
- Kết quả apply và health checks.
- Thay đổi ngoại lệ hoặc hành động thủ công nếu có.
- Link tới incident hoặc change record nếu triển khai thất bại.

Những thông tin này giúp audit và điều tra sau sự cố. Không lưu secret trong báo cáo.

## 12. Thiết kế luồng promotion qua nhiều môi trường

Một quy trình phổ biến là triển khai từ dev sang staging rồi production. Mục tiêu là giữ mã nguồn và module version nhất quán, trong khi từng môi trường có plan, state và approval riêng.

~~~mermaid
flowchart LR
    A["Commit đã review"] --> B["Plan và apply Dev"]
    B --> C["Verify Dev"]
    C --> D["Plan Staging"]
    D --> E["Approval Staging"]
    E --> F["Apply Staging"]
    F --> G["Verify Staging"]
    G --> H["Plan Production"]
    H --> I["Policy, cost và blast-radius review"]
    I --> J["Approval Production"]
    J --> K["Apply Production"]
    K --> L["Verify Production"]
~~~

### 12.1. Promote commit, tạo plan riêng

Giữ cùng commit hoặc release source qua các môi trường giúp giảm khác biệt mã. Tuy nhiên, không tái sử dụng saved plan giữa các môi trường vì mỗi môi trường có state và input riêng.

Mỗi môi trường cần:

- Backend và state key riêng.
- Input được quản lý và review.
- Danh tính có scope phù hợp.
- Plan mới gắn với commit và môi trường.
- Policy và approval theo mức rủi ro.

### 12.2. Điều kiện trước khi promote

Chỉ promote khi môi trường trước đã qua xác minh cần thiết. Ví dụ, staging cần hoàn tất smoke test, policy check và quan sát ổn định trước khi tạo yêu cầu triển khai production.

Nếu commit thay đổi trong lúc chờ approval, cần tạo lại plan cho commit mới và chạy lại các checkpoint liên quan.

## 13. Điều chỉnh số lượng gate theo rủi ro

Quá nhiều approval làm chậm quy trình và khiến người duyệt dễ bấm chấp thuận theo thói quen. Quá ít gate lại để thay đổi nguy hiểm đi qua mà không có người chịu trách nhiệm.

Một cách thiết kế là phân tầng:

| Loại thay đổi | Checkpoint tự động | Approval |
| --- | --- | --- |
| Chỉnh tag hoặc description | Format, validate, plan | Review thông thường theo repository |
| Thêm tài nguyên dev không nhạy cảm | Validate, security scan, policy, cost | Có thể tự động theo chính sách |
| Thay đổi staging có ảnh hưởng dịch vụ | Toàn bộ static/security/policy/plan checks | Service owner hoặc release owner |
| Thay đổi IAM hoặc network dùng chung | Security, policy, blast radius, plan | Security và platform owner |
| Thay đổi production có replace/destroy | Toàn bộ checks, cost và backup/restore evidence | Environment approver và owner liên quan |
| Thao tác dữ liệu hoặc khóa mã hóa | Policy, data protection, recovery plan | Phê duyệt chuyên trách theo quy định |

Mức tự động hóa phải được ghi trong policy và có thể kiểm tra. Không dùng một ngưỡng đơn giản như số dòng diff để quyết định approval vì một dòng IAM có thể nguy hiểm hơn nhiều dòng tag.

## 14. Xử lý khi checkpoint hoặc approval thất bại

Pipeline cần dừng tại gate bị lỗi và trả thông tin đủ để người sửa hiểu nguyên nhân.

| Kết quả | Hành động |
| --- | --- |
| Format/validate thất bại | Trả lỗi và yêu cầu sửa mã |
| Secret scan phát hiện credential | Dừng, thu hồi/luân chuyển secret và loại bỏ khỏi mã |
| Security/policy vi phạm | Dừng; sửa cấu hình hoặc xin ngoại lệ có thời hạn |
| Cost vượt ngưỡng | Yêu cầu đánh giá lại quy mô và ngân sách |
| Plan có destroy/replace ngoài dự kiến | Dừng và review tác động, backup, migration |
| Approval bị từ chối | Dừng, ghi lý do và cập nhật thay đổi |
| Approval hết hạn | Tạo lại bằng chứng và xin duyệt lại |
| Plan stale | Tạo plan mới, chạy lại policy và approval |
| Apply timeout hoặc lỗi giữa chừng | Đọc state và remote reality trước retry |
| Post-deploy health check thất bại | Kích hoạt runbook sự cố và phương án phục hồi |

Không nên bỏ qua checkpoint bằng cách chạy lại job với điều kiện lỏng hơn. Nếu cần ngoại lệ khẩn cấp, phải có cơ chế break-glass riêng, ghi log và review sau sự kiện.

## 15. Phục hồi và rollback sau triển khai

Không phải mọi thay đổi hạ tầng đều có thể rollback bằng cách chạy một lệnh ngược. Database schema, dữ liệu, địa chỉ mạng, DNS, khóa mã hóa hoặc thao tác xóa có thể không đảo ngược hoàn toàn.

Trước khi triển khai thay đổi rủi ro cao, cần xác định:

- Có backup hoặc snapshot không?
- Có thể khôi phục dữ liệu và kiểm tra tính toàn vẹn không?
- Có thể chuyển traffic về phiên bản trước không?
- Thay đổi có tương thích ngược không?
- Có thể dùng rollout theo giai đoạn hoặc canary không?
- Ai có quyền quyết định dừng hoặc phục hồi?

Với thay đổi không thể rollback trực tiếp, phương án có thể là forward fix hoặc hành động bù trừ. Cần mô tả trước cách xử lý, điều kiện kích hoạt và người chịu trách nhiệm.

Không tự động chạy destroy để rollback khi health check thất bại. Hành động đó có thể xóa dữ liệu hoặc làm sự cố lan rộng. Kích hoạt runbook, xác minh state và chọn biện pháp phục hồi phù hợp.

## 16. Ví dụ luồng pipeline Terraform

Ví dụ dưới đây là cấu trúc minh họa, không gắn với cú pháp của một nhà cung cấp CI cụ thể:

~~~yaml
stages:
  - pull_request_checks:
      - terraform_fmt
      - terraform_init_readonly
      - terraform_validate
      - lint_and_module_tests
      - secret_and_iac_security_scan

  - plan:
      - verify_target_environment
      - terraform_plan_saved
      - policy_check
      - cost_estimate
      - summarize_changes
      - publish_protected_plan_artifact

  - approval:
      - verify_artifact_commit_and_environment
      - request_required_approvals

  - apply:
      - acquire_short_lived_identity
      - serialize_workspace_execution
      - terraform_apply_saved_plan

  - post_deploy:
      - verify_resources
      - run_service_health_checks
      - run_post_apply_plan
      - record_audit_evidence
      - revoke_temporary_credentials
~~~

Một triển khai thực tế cần ánh xạ từng bước vào tính năng của nền tảng CI. Đặc biệt, protected environment hoặc approval gate cần được cấu hình ở phía nền tảng để job không thể tự bỏ qua chỉ bằng cách sửa tệp pipeline trong pull request.

### 16.1. Nguyên tắc khi triển khai pipeline

- Job pull request không có credential ghi production.
- Job plan và apply xác minh cùng commit, provider và module source.
- Plan artifact được lưu trong kho bảo vệ.
- Approval gắn với đúng plan và môi trường.
- Apply dùng chính saved plan đã được duyệt.
- Một workspace chỉ có một tiến trình ghi state tại một thời điểm.
- Credential ngắn hạn chỉ được cấp sau khi gate đạt.
- Job thất bại không tự retry apply khi trạng thái chưa rõ.
- Post-deploy verification là điều kiện để đóng release.

## 17. Lưu audit trail và đo hiệu quả kiểm soát

Một quy trình có nhiều gate nhưng không lưu bằng chứng sẽ khó chứng minh ai đã quyết định và thay đổi nào thực sự được áp dụng.

### 17.1. Bằng chứng cần lưu

- Commit SHA và pull request.
- Kết quả format, validate, lint và test.
- Báo cáo secret/security scan.
- Phiên bản policy và kết quả đánh giá.
- Saved plan ID hoặc digest.
- Cost estimate và blast-radius summary.
- Người duyệt, thời điểm và quyết định.
- Môi trường, backend, workspace và danh tính apply.
- Kết quả apply và post-deploy verification.

Artifact cần có thời hạn lưu, quyền truy cập và chính sách xóa phù hợp. Không lưu state hoặc plan nhạy cảm trong nơi công khai.

### 17.2. Chỉ số theo dõi

- Tỷ lệ pipeline thất bại ở từng checkpoint.
- Thời gian từ tạo plan tới approval.
- Thời gian chờ approval theo môi trường.
- Tỷ lệ plan bị thay đổi sau approval.
- Số lần apply thất bại hoặc timeout.
- Số lần triển khai bị dừng do policy.
- Tỷ lệ triển khai thành công sau post-deploy verification.
- Số ngoại lệ policy còn hiệu lực và đã quá hạn.
- Số thay đổi production không có đầy đủ audit evidence.

Các chỉ số giúp phát hiện gate quá chậm, quy tắc không phù hợp hoặc nhóm thường xuyên phải xin ngoại lệ. Không nên tối ưu thời gian bằng cách bỏ qua kiểm soát cần thiết.

## 18. Checklist thiết kế checkpoint và approval gate

- Đã phân biệt checkpoint tự động và approval gate chưa?
- Mỗi checkpoint có tiêu chí pass/fail và owner rõ chưa?
- Workflow và nhánh triển khai có được bảo vệ không?
- Mã từ fork hoặc nguồn không đáng tin cậy có bị giới hạn quyền không?
- Format, validate, lint và module tests có chạy trước plan không?
- Secret scan, IaC security scan và policy check có được thực hiện không?
- Provider, module và công cụ có phiên bản được quản lý không?
- Plan có gắn với đúng commit, backend, workspace và môi trường không?
- Plan có được kiểm tra destroy, replace, IAM, network, data và cost không?
- Reviewer có nhận được bản tóm tắt tác động và bằng chứng cần thiết không?
- Approval có gắn với đúng saved plan và có thời hạn không?
- Người viết và người duyệt có được phân tách theo mức rủi ro không?
- Job apply có chỉ nhận credential sau khi gate đạt không?
- Artifact có được bảo vệ và xác minh nguồn gốc không?
- Apply có dùng đúng saved plan đã được duyệt không?
- Có concurrency control và state locking không?
- Khi plan stale, pipeline có yêu cầu plan và approval mới không?
- Sau apply có kiểm tra hạ tầng, dịch vụ và plan tiếp theo không?
- Có runbook phục hồi và cơ chế break-glass có audit không?
- Audit trail có đủ để truy vết toàn bộ quyết định không?

## Kết luận

Một luồng CI/CD cho IaC cần kết hợp checkpoint tự động với approval gate theo mức rủi ro. Format, validate, test, security scan, policy, cost và plan checks phát hiện lỗi trước khi triển khai. Approval gate giúp owner và reviewer xem đúng commit, môi trường, saved plan, blast radius và phương án phục hồi trước khi cho phép thay đổi.

Plan phải được bảo vệ và gắn với commit cùng môi trường cụ thể. Sau approval, job apply cần dùng đúng saved plan đã duyệt, có danh tính ngắn hạn và điều phối thao tác theo state. Nếu plan stale hoặc trạng thái thay đổi, cần tạo plan mới và review lại. Sau triển khai, xác minh tài nguyên, dịch vụ và trạng thái hội tụ rồi lưu audit evidence. Cách thiết kế này giúp pipeline tự động hóa các kiểm tra lặp lại mà vẫn giữ quyết định quan trọng trong phạm vi trách nhiệm rõ ràng.
