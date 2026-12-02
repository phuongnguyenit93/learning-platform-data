# Tách giai đoạn xem trước khỏi giai đoạn được phép thay đổi hạ tầng

Trong CI/CD cho Infrastructure as Code (IaC), một pipeline có thể vừa kiểm tra cấu hình, vừa lập kế hoạch thay đổi, vừa thực thi thay đổi lên cloud. Nếu mọi bước dùng chung một danh tính có quyền quản trị và tự động chạy sau mỗi lần push, một lỗi cấu hình hoặc thay đổi chưa được review có thể tác động trực tiếp tới production.

Một quy trình an toàn tách **giai đoạn xem trước (plan/preview)** khỏi **giai đoạn được phép thay đổi (apply/deploy)**. Giai đoạn xem trước kiểm tra mã, đọc trạng thái cần thiết, tạo bản kế hoạch và cung cấp bằng chứng để review. Giai đoạn apply chỉ chạy với mã và kế hoạch đã được chấp thuận, dùng danh tính có quyền ghi trong phạm vi được giao.

Sự tách biệt này giúp người review hiểu thay đổi trước khi thực hiện, giới hạn quyền của pull request, bảo vệ state và secrets, đồng thời bảo đảm pipeline áp dụng đúng kế hoạch đã được duyệt.

## 1. Hai giai đoạn có mục đích khác nhau

**Plan/preview** trả lời câu hỏi: nếu áp dụng cấu hình hiện tại, công cụ dự kiến làm gì?

**Apply/deploy** trả lời câu hỏi: ai được phép thực hiện những thay đổi đó, trong môi trường nào và với sự phê duyệt nào?

| Giai đoạn | Mục tiêu | Quyền thường cần | Kết quả |
|---|---|---|---|
| Kiểm tra mã | Xác minh cú pháp, định dạng và quy tắc cơ bản | Đọc repository | Kết quả format, validate, static scan |
| Plan/preview | Tính toán hành động dự kiến và phát hiện drift | Đọc state, truy vấn API cần thiết, quyền backend phù hợp | Plan, policy result, báo cáo review |
| Review/approval | Đánh giá tác động và chấp thuận thay đổi | Quyền review hoặc phê duyệt | Quyết định được ghi nhận |
| Apply/deploy | Thực hiện đúng thay đổi đã duyệt | Quyền ghi hạ tầng và cập nhật state | Kết quả apply, state mới |
| Post-deploy verification | Xác minh tài nguyên và dịch vụ sau triển khai | Quyền đọc/kiểm tra phù hợp | Health check, test và bằng chứng triển khai |

Không phải mọi plan đều hoàn toàn không có tác động phụ. Terraform có thể đọc API, truy vấn data source, chạy provider plugin và external data source. Một external program do cấu hình gọi có thể thực hiện hành động bên ngoài. Vì vậy, plan nên dùng mã đã được tin cậy, runner được cô lập và quyền cloud tối thiểu; cần kiểm tra provider và data source được sử dụng.

## 2. Vì sao không nên tự động apply mọi thay đổi?

Nếu mỗi lần push đều dùng credential có quyền ghi production, rủi ro có thể đến từ:

- Một pull request chưa được review có thể tạo, sửa hoặc xóa tài nguyên.
- Một nhánh thử nghiệm có thể trỏ nhầm workspace, account hoặc region.
- Một thay đổi có thể thay thế database, volume hoặc network mà reviewer chưa nhận ra.
- Credential của pipeline bị lộ sẽ cho phép bên khác thay đổi hạ tầng.
- Hai pipeline cùng apply một state có thể xung đột hoặc tạo thay đổi không mong muốn.
- Một job chạy từ fork hoặc nguồn không tin cậy có thể cố lấy secrets hoặc token.
- Một bản plan cũ có thể không còn phản ánh state tại thời điểm apply.

Tách quyền và giai đoạn giúp giảm xác suất một thay đổi chưa được chấp thuận có thể chạm vào tài nguyên thật. Nó cũng tạo điểm kiểm soát rõ ràng cho production, nơi các thao tác phá hủy hoặc ảnh hưởng dữ liệu cần review kỹ hơn.

## 3. Luồng phổ biến: plan trên pull request, apply sau khi merge

Một quy trình thường dùng có hai loại plan.

**Speculative plan** được tạo trên pull request để người review xem tác động dự kiến. Plan này hỗ trợ phản hồi sớm, nhưng thường không phải artifact dùng để apply production.

Sau khi pull request được merge vào nhánh được bảo vệ, pipeline tạo **deployment plan** từ commit đã được chấp thuận. Plan đó được kiểm tra policy, lưu thành artifact bảo mật và đưa qua bước approval. Sau khi được duyệt, apply job sử dụng đúng artifact này.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format, validate, static scan"]
    B --> C["Speculative plan"]
    C --> D["Review thay đổi trên PR"]
    D --> E{"Được merge?"}
    E -->|Không| F["Sửa mã hoặc đóng PR"]
    E -->|Có| G["Deployment plan trên commit đã merge"]
    G --> H["Policy checks và lưu plan artifact"]
    H --> I["Review plan triển khai"]
    I --> J{"Được phê duyệt?"}
    J -->|Không| K["Dừng hoặc tạo thay đổi mới"]
    J -->|Có| L["Apply đúng saved plan"]
    L --> M["Post-deploy verification"]
~~~

Điểm quan trọng: plan trên pull request và deployment plan sau merge có thể khác nhau. Nhánh chính có thể nhận commit khác, state có thể thay đổi hoặc đầu vào triển khai có thể khác. Nếu cần phê duyệt chính xác hành động sẽ thực hiện, reviewer phải xem deployment plan tương ứng với commit và môi trường triển khai.

## 4. Plan cần quyền đọc; apply cần quyền ghi

Nên dùng danh tính khác nhau cho các giai đoạn.

### Danh tính của plan job

Plan job thường cần:

- Đọc repository và module.
- Đọc state từ backend.
- Dùng cơ chế locking phù hợp với backend.
- Truy vấn cloud API để refresh resource hoặc đọc data source.
- Đọc những cấu hình và secrets thực sự cần cho việc lập plan.

Plan job không nên có quyền tạo, sửa hoặc xóa hạ tầng. Tuy nhiên, quyền đọc state/backend và quyền quản lý lock có thể cần một số quyền ghi hạn chế vào đối tượng lock tùy backend. Điều này khác với quyền ghi resource trên cloud.

Một số provider/API có cách phân quyền không tách hoàn toàn read và write. Cần xác minh quyền tối thiểu cho từng provider, data source và backend thay vì cấp một role quản trị rộng.

### Danh tính của apply job

Apply job chỉ nhận quyền ghi sau khi pipeline đạt các điều kiện:

- Mã đến từ nhánh hoặc commit tin cậy.
- Kiểm tra và policy đều pass.
- Plan được tạo thành công và đã được lưu an toàn.
- Review hoặc approval bắt buộc đã hoàn tất.
- Môi trường đích được xác định rõ.
- State không bị một tiến trình khác thay đổi theo cách làm plan mất hiệu lực.

Apply role nên giới hạn theo account, region, resource scope và state backend. Không dùng cùng một credential quản trị cho mọi module hoặc môi trường nếu có thể tách quyền.

## 5. Không cấp credential production cho mã chưa tin cậy

Pull request có thể đến từ fork hoặc người đóng góp chưa có quyền truy cập production. Pipeline không nên cấp cloud write credentials, state secrets hoặc token nhạy cảm cho mã chưa được tin cậy.

Cần lưu ý rằng chạy Terraform init, provider plugin, external data source hoặc script trong repository cũng có thể thực thi mã. Vì vậy, plan job trên pull request cần:

- Chạy trên runner được cô lập.
- Không cấp apply role hoặc credential production.
- Hạn chế secrets và quyền truy cập backend.
- Pin và kiểm soát provider/module dependency.
- Không chạy script tùy ý với quyền của runner.
- Dùng dữ liệu mô phỏng hoặc plan không credential nếu phù hợp.
- Chỉ dùng credential đọc có phạm vi hạn chế khi nguồn mã đã được tin cậy theo chính sách.

Nếu cần plan có truy vấn cloud cho pull request nội bộ, cần xác định rõ loại nhánh và người đóng góp nào được phép nhận credential đọc. Không giả định mọi pull request đều an toàn chỉ vì pipeline chạy trong repository của tổ chức.

## 6. Tạo saved plan để apply đúng kế hoạch đã duyệt

Với Terraform, có thể tạo một plan file:

~~~bash
terraform init -input=false -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan -input=false -out=deployment.tfplan
terraform show -no-color deployment.tfplan
~~~

Sau khi review và approval, apply job tải đúng file plan đã lưu rồi thực hiện:

~~~bash
terraform init -input=false -lockfile=readonly
terraform apply -input=false deployment.tfplan
~~~

Khi truyền một saved plan cho terraform apply, Terraform áp dụng kế hoạch đã lưu thay vì tự tạo một plan tương tác mới. Nếu state thay đổi làm plan không còn hợp lệ, Terraform có thể từ chối apply; khi đó phải tạo plan mới và review lại.

Không nên tạo plan lần thứ hai trong apply job rồi áp dụng ngay mà bỏ qua review. Làm vậy khiến reviewer đã duyệt một kế hoạch nhưng pipeline thực hiện kế hoạch khác.

### Artifact phải gắn với đúng nguồn

Saved plan cần được liên kết với:

- Commit SHA đã tạo plan.
- Repository và nhánh tin cậy.
- Workspace hoặc state backend/key.
- Account, region và environment đích.
- Phiên bản Terraform/OpenTofu.
- Provider lock file và phiên bản module.
- Các biến đầu vào và cách nạp biến.
- Phiên bản policy bundle đã kiểm tra.
- Thời điểm tạo và thời hạn sử dụng.

Apply job cần xác minh metadata này trước khi dùng artifact. Không tái sử dụng plan của dev cho production hoặc plan của một commit cho commit khác.

## 7. Bảo vệ plan artifact và dữ liệu nhạy cảm

File plan có thể chứa cấu hình, thuộc tính resource và dữ liệu nhạy cảm. Một số giá trị được đánh dấu sensitive có thể không hiển thị trong terminal nhưng vẫn nằm trong file plan hoặc dữ liệu JSON được xuất ra.

Các nguyên tắc bảo vệ:

- Lưu artifact trong kho CI có kiểm soát quyền truy cập.
- Chỉ cho phép pipeline và reviewer được ủy quyền tải file.
- Không đính kèm plan vào pull request công khai.
- Đặt thời hạn lưu giữ ngắn theo yêu cầu audit.
- Xóa artifact theo chính sách khi không còn cần.
- Không in toàn bộ plan JSON vào log công khai.
- Không đưa state, plan hoặc secrets vào Git.
- Dùng mã hóa và audit log cho nơi lưu artifact.
- Tránh để plan artifact có thể bị thay thế sau khi phê duyệt.

Checksum giúp phát hiện file bị thay đổi ngoài dự kiến khi được đối chiếu với giá trị được lưu độc lập. Với yêu cầu bảo đảm nguồn gốc cao hơn, có thể dùng artifact signing hoặc attestation từ hệ thống CI tin cậy. Lưu checksum cùng file trong cùng một vị trí có quyền ghi giống nhau không đủ chống lại người có thể thay cả hai.

## 8. Quy trình review phải xem đúng nội dung

Người review cần đọc các thay đổi thực tế, không chỉ xem pipeline màu xanh.

Các điểm cần xem:

- Số lượng resource create, update, replace và destroy.
- Resource có dữ liệu bền vững như database, bucket, volume và backup.
- Thay đổi IAM, role, policy, key và secret configuration.
- Ingress/egress, public IP, route và security group.
- Region, account, workspace và environment.
- Thay đổi encryption, backup, retention và deletion protection.
- Unknown values ở thuộc tính có ý nghĩa bảo mật hoặc vận hành.
- Các thay đổi do provider đánh dấu replacement.
- Những policy exception được sử dụng.
- Plan được tạo từ commit và biến đầu vào nào.

Một plan không có destroy vẫn có thể thay đổi quyền truy cập hoặc mở rộng mạng. Một plan có replace có thể gây downtime hoặc mất dữ liệu. Review phải đánh giá ý nghĩa của từng thay đổi theo tài nguyên, không chỉ dựa vào số lượng.

## 9. Gắn approval với môi trường đích

Môi trường production nên có cổng phê duyệt riêng trong CI/CD. Người phê duyệt cần thấy:

- Environment đích và account/region.
- Commit hoặc release đang được triển khai.
- Plan artifact và policy result.
- Người tạo thay đổi và người chịu trách nhiệm.
- Các hành động replace/destroy hoặc thay đổi bảo mật.
- Thời điểm plan được tạo và trạng thái hiệu lực.

Có thể yêu cầu người phê duyệt khác với người tạo pull request hoặc người kích hoạt pipeline đối với thay đổi rủi ro cao. Cơ chế cụ thể phụ thuộc CI platform, nhưng approval phải được ghi nhận và gắn với đúng deployment job.

Không nên dùng một approval chung để mở khóa mọi môi trường. Dev có thể tự động deploy sau merge; staging có thể yêu cầu review nhẹ; production cần protected environment và người phê duyệt có thẩm quyền.

## 10. Ví dụ pipeline hai giai đoạn

Ví dụ dưới đây mô tả logic tổng quát, không gắn với cú pháp riêng của một CI platform:

~~~yaml
stages:
  - validate
  - plan
  - review
  - apply
  - verify

validate:
  stage: validate
  script:
    - terraform fmt -check -recursive
    - terraform init -input=false -lockfile=readonly
    - terraform validate

plan:
  stage: plan
  needs:
    - validate
  script:
    - terraform plan -input=false -out=deployment.tfplan
    - terraform show -no-color deployment.tfplan
  artifacts:
    paths:
      - deployment.tfplan
    expire_in: 1 day

apply:
  stage: apply
  needs:
    - plan
  when: manual
  environment:
    name: production
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform apply -input=false deployment.tfplan

verify:
  stage: verify
  needs:
    - apply
  script:
    - ./scripts/verify-infrastructure.sh
~~~

Ví dụ minh họa việc lưu plan giữa các job và yêu cầu kích hoạt apply thủ công. Trong triển khai thật, cần bổ sung protected environment, quyền cloud riêng cho từng job, artifact access control, policy checks, xác minh commit/environment và concurrency. Cú pháp artifact, approval và environment khác nhau giữa GitLab CI, GitHub Actions, Azure Pipelines và các hệ thống khác.

Không nên đặt cloud write credentials ở cấp pipeline toàn cục nếu chỉ apply job cần chúng. Credential nên được cấp ngay trước bước apply và hết hiệu lực sau job.

## 11. Quản lý state locking và nhiều pipeline

Tách plan và apply không loại bỏ xung đột state. Nhiều pull request có thể cùng tạo plan dựa trên một state; nhiều apply job có thể được kích hoạt gần nhau.

Cần phân biệt:

- **State locking:** backend ngăn các tiến trình ghi cùng state đồng thời khi backend hỗ trợ locking.
- **CI concurrency:** pipeline giới hạn số job apply chạy cùng state hoặc môi trường.
- **Plan freshness:** saved plan có thể trở nên stale khi state thay đổi sau lúc plan.
- **Deployment ordering:** các môi trường hoặc state phụ thuộc nhau cần được triển khai theo thứ tự.

Có thể dùng concurrency group theo state key hoặc environment để serialize apply. Với job apply production, tránh tự động hủy một apply đang chạy chỉ vì có pipeline mới; hủy giữa chừng có thể để lại thao tác cloud chưa hoàn tất hoặc state cần kiểm tra.

Nếu saved plan bị stale:

1. Dừng apply.
2. Kiểm tra state và lần triển khai đã làm thay đổi state.
3. Tạo plan mới từ commit/đầu vào hiện tại.
4. Chạy lại policy.
5. Review và phê duyệt lại.
6. Apply artifact mới.

Không ép dùng plan cũ hoặc xóa lock chỉ để vượt qua lỗi stale state.

## 12. Tránh plan/apply lệch phiên bản và đầu vào

Plan và apply phải dùng môi trường thực thi tương thích. Nếu provider, module, biến, backend hoặc phiên bản Terraform thay đổi giữa hai job, kết quả có thể không còn tương ứng với kế hoạch đã duyệt.

Nên kiểm soát:

- Phiên bản Terraform/OpenTofu.
- Provider versions qua lock file.
- Module source và version/commit.
- Backend config và workspace.
- Input variables và variable files.
- Environment variables ảnh hưởng provider.
- Policy bundle.
- Runner image hoặc toolchain cần thiết.

Dùng lock file và cài đặt dependency nhất quán. Apply job nên tải đúng artifact từ plan job và xác minh commit, không tự checkout một nhánh có thể đã tiến lên commit mới rồi áp dụng artifact cũ trong môi trường khác.

## 13. Phân biệt speculative plan với deployment plan

Hai loại plan phục vụ hai mục tiêu:

| Đặc điểm | Speculative plan trên PR | Deployment plan |
|---|---|---|
| Thời điểm | Khi PR đang được review | Sau merge hoặc trên commit release được duyệt |
| Mục đích | Cho biết thay đổi dự kiến và hỗ trợ review mã | Là kế hoạch cụ thể được phê duyệt để apply |
| Môi trường | Có thể dùng môi trường preview hoặc state phù hợp | Môi trường đích như staging/production |
| Quyền | Đọc hạn chế; không có quyền ghi hạ tầng | Apply job có quyền ghi sau approval |
| Artifact | Báo cáo preview, thường không dùng để apply | Saved plan được bảo vệ và chuyển sang apply job |
| Hiệu lực | Có thể thay đổi khi branch/state thay đổi | Có thể bị từ chối nếu state không còn phù hợp |

Nếu tổ chức muốn duyệt plan trước khi merge, có thể tạo một deployment candidate theo đúng commit dự kiến và quy trình merge được khóa phù hợp. Tuy nhiên, bất kỳ thay đổi nào sau khi plan được duyệt đều cần được đánh giá lại. Không dùng một speculative plan cũ như sự cho phép vô thời hạn để sửa production.

## 14. Phê duyệt theo mức độ rủi ro

Không phải mọi thay đổi đều cần cùng một quy trình.

| Loại thay đổi | Kiểm soát gợi ý |
|---|---|
| Tag hoặc mô tả không ảnh hưởng hành vi | Review thông thường, policy tự động |
| Thêm compute stateless trong dev | Có thể tự động apply sau merge nếu policy pass |
| Thay đổi network hoặc IAM | Review chuyên môn và policy bắt buộc |
| Thay database, volume hoặc encryption key | Approval riêng, backup/rollback plan |
| Destroy tài nguyên production | Phê duyệt độc lập và xác nhận owner |
| Thay đổi backend/state hoặc quyền pipeline | Review platform/security và kiểm thử migration |
| Thay đổi policy/guardrail | Test policy, review độc lập và ghi version |

Cổng phê duyệt nên dựa trên hành động trong plan và mức ảnh hưởng của tài nguyên. Không nên chỉ dựa vào tên branch hoặc nhãn do người tạo PR tự đặt.

## 15. Xử lý lỗi apply và thay đổi từng phần

Apply có thể thất bại sau khi một số thao tác đã thành công. Ví dụ, mạng được tạo nhưng database bị lỗi do quota; instance được thay thế nhưng health check thất bại; API timeout sau khi đã tiếp nhận request.

Khi apply thất bại:

1. Lưu log và thông tin job, commit, plan artifact.
2. Xác định thao tác nào thành công, thất bại hoặc chưa rõ kết quả.
3. Kiểm tra state và trạng thái thực tế trên cloud.
4. Không chạy lại job mù quáng nếu có thể gây trùng tài nguyên hoặc xung đột.
5. Tạo plan mới để đánh giá trạng thái sau sự cố.
6. Chọn sửa lỗi và tiếp tục, rollback ứng dụng hoặc phục hồi dữ liệu theo runbook.
7. Nếu cần thay đổi mới, tạo plan mới và review theo quy trình.

Rollback IaC không đơn giản luôn là revert commit. Một số thay đổi không thể đảo ngược dễ dàng, như xóa dữ liệu, migration schema, thay key hoặc thay địa chỉ endpoint. Cần thiết kế backup và chiến lược phục hồi trước khi triển khai thay đổi đó.

## 16. Xác minh sau apply

Apply thành công chỉ cho biết Terraform hoàn thành các thao tác quản lý theo kết quả provider. Nó không chứng minh toàn bộ dịch vụ hoạt động đúng.

Bước verify nên kiểm tra những điều phù hợp với hệ thống:

- Resource tồn tại trong account/region đúng.
- Network route và security group đáp ứng yêu cầu.
- Database có thể kết nối và backup policy đang hoạt động.
- Storage encryption và access policy đúng.
- Instance hoặc node đã sẵn sàng.
- Endpoint health check đạt.
- Ứng dụng xử lý được request kiểm thử.
- Monitoring và alert đã nhận dữ liệu.
- Drift hoặc lỗi policy không xuất hiện ngay sau deploy.

Kết quả verify cần được gắn với commit và deployment ID để truy nguyên. Nếu verify thất bại, pipeline cần chuyển sang trạng thái cần xử lý, không tự động đánh dấu release thành công chỉ vì apply exit code bằng 0.

## 17. Checklist thiết kế pipeline

Trước khi đưa workflow plan/apply vào sử dụng, hãy kiểm tra:

**Nguồn và môi trường**

- Plan được tạo từ commit nào?
- Workspace, backend, account, region và variable files có chính xác không?
- Provider, module và toolchain có được khóa phiên bản không?

**Quyền và danh tính**

- Plan job có quyền ghi resource không?
- Apply role có bị giới hạn theo environment/state không?
- Credential có thời hạn ngắn và được cấp qua identity federation khi hỗ trợ không?
- Pull request từ fork có thể đọc secrets hoặc lấy token không?

**Artifact và review**

- Apply có dùng đúng saved plan đã review không?
- Artifact có gắn với commit và environment không?
- Plan và plan JSON có được bảo vệ khỏi truy cập công khai không?
- Policy result và approval có được lưu lại không?
- Plan stale có buộc tạo lại và review lại không?

**Concurrency và phục hồi**

- Apply job có được serialize theo state không?
- Có tránh hủy job apply giữa chừng không?
- Khi apply lỗi từng phần, nhóm biết kiểm tra state và actual resource ở đâu không?
- Có backup, runbook và post-deploy verification không?

## 18. Những lỗi thường gặp

**Dùng cùng một credential cho plan và apply.** Một lỗi trong mã hoặc pull request có thể có quyền thay đổi production. Tách danh tính và chỉ cấp quyền ghi cho apply job sau approval.

**Apply trực tiếp speculative plan từ pull request.** Plan có thể được tạo từ nhánh chưa tin cậy hoặc state không còn mới. Tạo deployment plan từ commit được chấp thuận và apply đúng artifact đó.

**Tạo plan ở một job nhưng apply bằng cách plan lại.** Reviewer đã duyệt một tập hành động, pipeline lại thực hiện một tập khác. Truyền saved plan giữa các job và kiểm tra tính hợp lệ.

**Cấp secrets cho pull request từ fork.** Mã chưa tin cậy có thể chạy script hoặc provider plugin để lấy dữ liệu. Giới hạn quyền và không cấp credential nhạy cảm cho nguồn chưa được tin cậy.

**Lưu plan artifact công khai.** Plan có thể chứa dữ liệu nhạy cảm và thông tin hạ tầng. Dùng kho artifact riêng, quyền tối thiểu và thời hạn lưu giữ.

**Bỏ qua stale plan.** State có thể đã thay đổi sau khi plan. Tạo lại plan và review thay vì ép apply kế hoạch cũ.

**Không giới hạn concurrency.** Hai apply có thể cạnh tranh cùng state hoặc môi trường. Dùng backend locking và CI concurrency theo state key.

**Cho phép pipeline tự chọn environment tùy ý.** Người tạo thay đổi có thể trỏ nhầm production hoặc account khác. Gắn environment với cấu hình được bảo vệ và approval riêng.

**Chỉ xem kết quả apply.** Hạ tầng có thể được tạo nhưng ứng dụng vẫn lỗi. Thêm health check và kiểm tra hậu triển khai.

**Coi revert commit là rollback đầy đủ.** Thay đổi dữ liệu và tài nguyên có thể không đảo ngược. Chuẩn bị backup, migration strategy và runbook theo từng loại thay đổi.

## 19. Ghi nhớ

Tách plan khỏi apply tạo ra một ranh giới rõ giữa việc đánh giá thay đổi và việc được phép thay đổi hạ tầng. Plan job kiểm tra mã, đọc trạng thái cần thiết, tạo bằng chứng review và chạy policy với quyền tối thiểu. Apply job chỉ chạy trên commit tin cậy, sau approval, bằng danh tính có quyền ghi giới hạn và sử dụng đúng saved plan đã được duyệt.

Hãy bảo vệ plan artifact, gắn nó với commit và môi trường, khóa phiên bản toolchain, quản lý concurrency theo state, tạo lại plan khi stale và xác minh dịch vụ sau triển khai. Quy trình này giúp thay đổi production có thể truy nguyên, có phê duyệt và có khả năng phục hồi khi thao tác thất bại.
