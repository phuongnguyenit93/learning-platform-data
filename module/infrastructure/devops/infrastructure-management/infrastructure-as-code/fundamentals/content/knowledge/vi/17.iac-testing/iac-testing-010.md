# Dọn tài nguyên kiểm thử và kiểm soát chi phí phát sinh

Kiểm thử Infrastructure as Code (IaC) thường cần tạo tài nguyên thật trên cloud hoặc nền tảng đích để xác minh cấu hình, dependency, quyền truy cập và hành vi khi triển khai. Một lần chạy có thể tạo máy ảo, database, load balancer, volume, địa chỉ IP, log, snapshot hoặc môi trường ứng dụng tạm thời. Khi kiểm thử kết thúc, các tài nguyên này cần được thu hồi đúng cách để tránh tiếp tục phát sinh chi phí, giữ lại dữ liệu không cần thiết hoặc làm môi trường bị rối loạn.

Dọn dẹp là một phần của vòng đời kiểm thử, không phải thao tác phụ sau cùng. Một quy trình tốt phải xác định tài nguyên nào thuộc lần kiểm thử, ai sở hữu, khi nào hết hạn, cách xóa, cách xử lý lỗi một phần và những thành phần nào cần giữ lại làm bằng chứng. Đồng thời, quy trình phải bảo vệ tài nguyên dùng chung và production khỏi thao tác xóa nhầm.

## 1. Vì sao cần dọn tài nguyên sau kiểm thử?

Một bài kiểm thử IaC có thể tạo nhiều loại tài nguyên có chi phí khác nhau:

- Compute instance, node pool, container cluster hoặc serverless service.
- Database instance, cache, message broker và storage volume.
- Load balancer, NAT gateway, public IP, firewall và network endpoint.
- Snapshot, backup, object version và log lưu trữ.
- DNS record, certificate, secret và các dịch vụ hỗ trợ.
- Tài nguyên phụ trợ do module hoặc provider tự tạo.

Không phải mọi tài nguyên đều ngừng tính phí khi ứng dụng kiểm thử kết thúc. Ví dụ, dừng một máy ảo có thể ngừng chi phí compute nhưng volume lưu trữ, địa chỉ IP hoặc snapshot vẫn tiếp tục phát sinh chi phí. Một load balancer hoặc NAT gateway có thể tiếp tục tính phí dù không còn traffic. Database bị bỏ quên có thể tiếp tục chạy và lưu trữ dữ liệu.

Tài nguyên tồn tại sau khi kiểm thử kết thúc có thể gây ra:

1. **Chi phí không cần thiết:** tài nguyên tính phí theo giờ, dung lượng, request hoặc lưu lượng tiếp tục hoạt động.
2. **Rủi ro bảo mật:** endpoint, credential, firewall rule hoặc dữ liệu thử nghiệm vẫn tồn tại.
3. **Nhiễu môi trường:** resource cũ ảnh hưởng kết quả kiểm thử sau hoặc gây xung đột tên, quota và địa chỉ.
4. **Sai lệch cấu hình:** tài nguyên không còn nằm trong state hoặc không được mô tả trong mã.
5. **Khó truy vết:** nhóm không biết resource được tạo bởi pipeline, người dùng hay lần kiểm thử nào.
6. **Cạn quota:** tài nguyên cũ chiếm số lượng instance, IP, volume hoặc giới hạn dịch vụ cần cho lần chạy tiếp theo.

Dọn dẹp đúng cách giúp môi trường kiểm thử có vòng đời rõ ràng, chi phí có thể quy trách nhiệm và kết quả kiểm thử có thể lặp lại.

## 2. Xác định vòng đời của môi trường kiểm thử

Trước khi tạo resource, cần xác định môi trường kiểm thử được tạo ra cho mục đích gì và khi nào phải thu hồi.

Một vòng đời điển hình:

~~~mermaid
flowchart TD
    A["Tạo yêu cầu kiểm thử"] --> B["Cấp mã lần chạy và owner"]
    B --> C["Provision bằng IaC"]
    C --> D["Chạy test và thu thập bằng chứng"]
    D --> E{"Có cần giữ môi trường?"}
    E -- "Không" --> F["Tạo cleanup plan"]
    E -- "Có" --> G["Gia hạn có thời hạn và người duyệt"]
    G --> D
    F --> H["Review phạm vi xóa"]
    H --> I["Destroy tài nguyên tạm"]
    I --> J["Kiểm tra resource còn sót"]
    J --> K["Ghi chi phí và kết quả cleanup"]
~~~

Có thể chia môi trường kiểm thử thành các loại:

- **Ephemeral environment:** được tạo riêng cho một pull request, commit hoặc pipeline run rồi thu hồi sau khi hoàn tất.
- **Scheduled test environment:** được dựng theo lịch, chạy kiểm thử định kỳ và được dọn sau mỗi phiên.
- **Shared test environment:** được nhiều người hoặc nhiều pipeline dùng chung; cần lịch sử dụng, giới hạn quyền và quy trình reset.
- **Long-lived staging environment:** tồn tại lâu để kiểm thử tích hợp hoặc nghiệm thu; vẫn cần ngân sách, owner và chính sách dọn tài nguyên không còn sử dụng.

Không phải môi trường nào cũng nên bị destroy sau từng lần chạy. Môi trường dùng chung hoặc staging có thể cần giữ lại, nhưng tài nguyên tạm được tạo trong đó vẫn cần được quản lý theo vòng đời riêng.

## 3. Gắn định danh và metadata cho tài nguyên kiểm thử

Để dọn đúng tài nguyên, cần nhận diện được resource thuộc lần chạy nào. Tên resource và tag/label giúp liên kết tài nguyên với pipeline, pull request, nhóm sở hữu và thời hạn.

Một bộ metadata hữu ích có thể gồm:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| project | Dự án hoặc module | devops-iac-fundamentals |
| environment | Loại môi trường | test |
| owner | Nhóm hoặc người chịu trách nhiệm | platform-team |
| managed_by | Công cụ tạo và quản lý | terraform |
| test_run_id | Định danh lần kiểm thử | pr-482-run-03 |
| created_at | Thời điểm tạo | 2026-12-02T09:00:00Z |
| expires_at | Thời điểm hết hạn | 2026-12-02T11:00:00Z |
| cost_center | Đơn vị chịu chi phí | engineering |
| repository | Nguồn mã | infrastructure-repo |

Tên và tag cần tuân theo quy ước chung, giới hạn độ dài và ký tự của nền tảng. Không đưa secret, token, dữ liệu cá nhân hoặc thông tin nhạy cảm vào tag.

Ví dụ Terraform:

~~~hcl
locals {
  test_tags = {
    Project     = "devops-iac-fundamentals"
    Environment = "test"
    Owner       = "platform-team"
    ManagedBy   = "terraform"
    TestRunId   = var.test_run_id
    ExpiresAt   = var.expires_at
    CostCenter  = "engineering"
  }
}

resource "aws_instance" "test_runner" {
  ami           = var.test_ami_id
  instance_type = var.test_instance_type

  tags = merge(local.test_tags, {
    Name = "iac-test-runner"
  })
}
~~~

Ví dụ minh họa cách truyền metadata tới resource hỗ trợ tags. Các resource khác nhau có thể dùng cơ chế tag riêng; cần kiểm tra module có truyền tags xuống toàn bộ resource con hay không.

Tag không tự động xóa tài nguyên. Nó chỉ cung cấp dữ liệu để con người, báo cáo chi phí hoặc cleanup job nhận diện và xử lý resource. Muốn tự động thu hồi, cần có scheduler hoặc công cụ thực thi chính sách hết hạn.

## 4. Dọn dẹp bằng Terraform destroy

Với resource được Terraform quản lý trong state, có thể dùng quy trình destroy để thu hồi toàn bộ tài nguyên thuộc root module và state hiện tại.

Lệnh **terraform destroy** là cách thuận tiện để lập kế hoạch và thực hiện hủy resource do Terraform quản lý. Trong pipeline cần review rõ ràng, có thể tách bước lập kế hoạch và thực hiện:

~~~bash
terraform plan -destroy -out=cleanup.tfplan
terraform apply cleanup.tfplan
~~~

Quy trình này giúp lưu kế hoạch destroy để review trước khi thực hiện. File plan có thể chứa giá trị nhạy cảm, vì vậy phải bảo vệ artifact, giới hạn quyền truy cập và thời gian lưu.

Cần hiểu phạm vi của destroy:

- Terraform chỉ quản lý các resource có trong state của root module hiện tại.
- Resource được tạo thủ công hoặc bởi công cụ khác có thể không bị destroy.
- Resource thuộc state khác không bị xóa chỉ vì cùng nằm trong một dự án.
- Data source không phải resource được Terraform tạo và quản lý để destroy.
- Resource có lifecycle guard hoặc deletion protection có thể khiến kế hoạch destroy bị từ chối.
- Một số resource có thể bị giữ lại theo cấu hình retention hoặc cơ chế của nền tảng.

Vì vậy, chạy destroy thành công chưa chắc đã dọn sạch mọi thứ liên quan đến lần kiểm thử. Cần kiểm tra các resource ngoài state và những thành phần được giữ lại có chủ đích.

### Kiểm tra đúng workspace và backend

Trước khi destroy, phải xác nhận:

- Đang ở đúng thư mục root module.
- Backend trỏ tới đúng state của lần kiểm thử.
- Workspace hoặc môi trường được chọn đúng.
- Biến đầu vào và credential thuộc tài khoản test.
- State không chứa resource production hoặc resource dùng chung.
- Không có pipeline khác đang apply hoặc destroy cùng state.

Terraform workspace tạo các state riêng trong cùng cấu hình/backend theo cơ chế của Terraform. Workspace không tự tạo ranh giới bảo mật mạnh giữa production và test. Với môi trường có mức rủi ro khác nhau, nên cân nhắc backend, account/project, credential và quyền hạn tách biệt.

Không dùng **terraform state rm** như một lệnh dọn tài nguyên. Lệnh này bỏ liên kết resource khỏi state nhưng không xóa resource trên nền tảng; kết quả có thể là tài nguyên mồ côi.

## 5. Dọn tài nguyên khi kiểm thử thất bại một phần

Một lần apply có thể tạo được một số resource rồi thất bại ở bước tiếp theo. Ví dụ, VPC, subnet và security group đã được tạo nhưng database không thể khởi tạo do quota. Nếu pipeline chỉ chạy cleanup khi test thành công, những resource đã tạo có thể bị bỏ lại.

Quy trình cleanup cần chạy sau mọi kết quả:

- Kiểm thử thành công.
- Kiểm thử thất bại.
- Validate hoặc apply thất bại giữa chừng.
- Pipeline bị hủy hoặc hết thời gian.
- Người dùng dừng công việc.
- Runner mất kết nối hoặc bị thu hồi.

Một bước cleanup trong pipeline có thể được đặt trong khối tương đương finally hoặc cấu hình chạy dù bước test trước đó thất bại. Tuy nhiên, runner có thể bị tắt đột ngột hoặc mất quyền trước khi cleanup chạy. Vì vậy, cần thêm cơ chế dọn định kỳ ở bên ngoài pipeline.

Ví dụ pseudocode:

~~~yaml
steps:
  - name: Provision test environment
    run: terraform apply -auto-approve

  - name: Run tests
    run: ./run-iac-tests.sh

  - name: Cleanup test environment
    if: always()
    run: terraform destroy -auto-approve
~~~

Đây chỉ là ví dụ minh họa cho ý tưởng cleanup trong mọi kết quả. Pipeline thực tế cần xác nhận workspace/backend, lưu log, review hoặc kiểm soát destroy phù hợp. Với môi trường có resource quan trọng, không nên dùng **-auto-approve** mà không có các guard và phạm vi cô lập đáng tin cậy.

Trong CI, một phương án an toàn hơn là tạo destroy plan, kiểm tra plan theo policy rồi apply bằng danh tính chỉ có quyền xóa resource của lần chạy đó. Các bước cleanup cần dùng đúng state và đúng định danh lần chạy.

## 6. Xây dựng cleanup job dự phòng

Do cleanup trong pipeline có thể không chạy, nhóm nên có một job định kỳ tìm và xử lý resource hết hạn.

Một cleanup job (janitor) thường thực hiện:

1. Tìm resource có tag hoặc label thuộc môi trường kiểm thử.
2. Đọc owner, test_run_id, created_at và expires_at.
3. Loại trừ resource production, shared hoặc được đánh dấu giữ lại.
4. Kiểm tra resource có còn được pipeline hoặc người dùng sử dụng không.
5. Gửi cảnh báo hoặc áp dụng grace period nếu chính sách yêu cầu.
6. Tạo báo cáo hoặc dry-run danh sách resource sẽ xóa.
7. Xóa resource đã đủ điều kiện bằng quyền tối thiểu.
8. Ghi log kết quả, lỗi và resource còn sót.
9. Tạo ticket hoặc cảnh báo cho resource không thể xử lý.

Ví dụ logic:

~~~text
for each resource tagged Environment=test:
    if resource.expires_at is missing:
        report resource for owner review
    else if now > resource.expires_at:
        if resource is not protected or shared:
            if no active test_run owns resource:
                add resource to cleanup candidates
            else:
                defer cleanup
review candidate list
delete approved candidates
record result and notify owner
~~~

Janitor không nên xóa chỉ dựa trên một tag chung như **Environment=test**. Một resource test có thể là môi trường dùng chung hoặc đang phục vụ một kiểm thử dài. Cần đối chiếu định danh lần chạy, thời hạn, trạng thái hoạt động và ngoại lệ được phê duyệt.

### TTL và grace period

Time to Live (TTL) xác định thời gian resource được phép tồn tại. Ví dụ, một môi trường pull request có thể hết hạn sau vài giờ nếu không được gia hạn.

Grace period là khoảng chờ sau khi hết hạn trước khi xóa. Nó cho owner thời gian xử lý khi job cleanup phát hiện môi trường vẫn đang được sử dụng hoặc có lỗi cần điều tra.

Có thể áp dụng:

- Cảnh báo trước khi hết hạn.
- Thời gian gia hạn ngắn có người duyệt.
- Dry-run trước khi xóa.
- Grace period cho resource không rõ owner.
- Danh sách allowlist cho môi trường được giữ lâu hơn.
- Log và audit record cho mỗi thao tác xóa.

## 7. Kiểm tra resource mồ côi ngoài state

Terraform destroy không thu hồi những resource không thuộc state đang dùng. Vì vậy, sau cleanup cần tìm tài nguyên liên quan nhưng không còn được quản lý.

Một số nguyên nhân tạo resource mồ côi:

- Resource được tạo thủ công trong lúc xử lý lỗi.
- Pipeline tạo resource nhưng mất state hoặc dùng nhầm workspace.
- Module bị xóa khỏi mã trước khi resource được thu hồi.
- Resource bị tách khỏi state bằng thao tác state management.
- Một công cụ khác tạo resource phụ trợ.
- Cleanup job thất bại sau khi chỉ xóa được một phần.

Có thể phát hiện qua tag, tên theo quy ước, audit log, inventory cloud, cost allocation report và truy vấn tài nguyên theo thời gian tạo.

Quy trình xử lý:

1. Xác định resource có thuộc lần kiểm thử nào không.
2. Tìm owner và nguồn tạo qua tag, audit log hoặc pipeline metadata.
3. Kiểm tra resource có được sử dụng bởi hệ thống khác không.
4. Xác định có cần import vào state để quản lý hay có thể xóa.
5. Tạo danh sách candidate và review trước khi thu hồi.
6. Xóa bằng công cụ phù hợp.
7. Kiểm tra lại dependency và tài nguyên liên quan.

Không xóa một resource chỉ vì tên của nó chứa **test**. Tên có thể trùng hoặc đã cũ. Cần xác minh account, region, ID, owner, dependency và trạng thái sử dụng.

## 8. Kiểm soát chi phí trước khi chạy kiểm thử

Dọn sau khi chạy là cần thiết, nhưng thiết kế kiểm thử ngay từ đầu để hạn chế chi phí còn quan trọng hơn.

Các biện pháp:

- Chọn loại instance, database và storage nhỏ nhất đáp ứng mục tiêu test.
- Dùng image hoặc fixture nhẹ thay cho môi trường production đầy đủ khi phù hợp.
- Giới hạn số bản sao và thời gian chạy.
- Tự động tắt hoặc thu hồi môi trường sau thời hạn.
- Tránh tạo NAT gateway, load balancer hoặc database riêng nếu test không cần chúng.
- Dùng dịch vụ giả lập hoặc local test cho phần không cần API cloud thật.
- Dùng môi trường dùng chung cho test có thể chạy tuần tự, nhưng cô lập dữ liệu và quyền.
- Giới hạn concurrency để tránh nhiều môi trường đắt tiền được tạo cùng lúc.
- Đặt quota hoặc service limit cho tài khoản test.
- Ước tính chi phí trước khi chạy test dài hoặc test tải.

Không nên thay thế mọi integration test bằng mock. Kiểm thử thật vẫn cần để xác minh provider, API, quyền, networking và hành vi triển khai. Hãy chọn đúng lớp test cho từng mục tiêu để tránh tạo hạ tầng đắt tiền khi không cần.

## 9. Theo dõi và quy trách nhiệm chi phí

Chi phí cloud thường được tổng hợp theo account, project, service, region, resource tag hoặc cost center. Nếu resource test không có metadata, nhóm khó xác định lần chạy nào gây chi phí.

Một quy trình cost attribution nên:

- Bắt buộc tag owner, environment, project và test_run_id trên resource hỗ trợ tag.
- Đưa tag vào báo cáo phân bổ chi phí.
- Theo dõi chi phí theo ngày, tuần hoặc chu kỳ ngân sách.
- So sánh chi phí theo pipeline, nhóm và loại kiểm thử.
- Phát hiện tài nguyên có chi phí nhưng không có owner.
- Gửi cảnh báo khi chi phí test vượt ngưỡng dự kiến.
- Lưu lại thời lượng tồn tại và thời điểm cleanup của từng lần chạy.

Budget alert là cảnh báo khi chi phí hoặc mức sử dụng tiến gần/vượt ngưỡng. Nó không nhất thiết là hard spending cap và không bảo đảm mọi tài nguyên tự động bị dừng khi đạt ngưỡng. Cần kết hợp với quota, policy, giới hạn thời gian và cleanup automation.

Một dashboard có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Test environment count | Số môi trường test đang tồn tại |
| Expired resource count | Số resource đã quá hạn |
| Orphan resource count | Resource không tìm được owner hoặc state |
| Average environment lifetime | Thời gian tồn tại trung bình |
| Cleanup success rate | Tỷ lệ cleanup hoàn tất |
| Cleanup duration | Thời gian từ lúc bắt đầu đến khi xác minh xong |
| Cost per test run | Chi phí trung bình của một lần kiểm thử |
| Unallocated test cost | Chi phí không phân bổ được owner |

Các chỉ số này giúp nhóm nhìn thấy chi phí do môi trường kiểm thử tạo ra và phát hiện quy trình cleanup có vấn đề.

## 10. Kiểm soát concurrency và tránh xóa nhầm môi trường đang chạy

Nhiều pull request hoặc pipeline có thể tạo môi trường kiểm thử cùng lúc. Nếu tên resource, state hoặc tag không phân biệt từng lần chạy, một cleanup job có thể xóa nhầm tài nguyên của lần test khác.

Cần:

- Dùng test_run_id hoặc deployment ID duy nhất cho mỗi môi trường.
- Tạo state riêng cho từng môi trường ephemeral.
- Không dùng chung workspace hoặc state giữa các lần chạy độc lập.
- Đặt quyền cleanup chỉ giới hạn trong namespace, project, account hoặc resource set của lần chạy.
- Kiểm tra lease hoặc heartbeat để xác định môi trường còn hoạt động.
- Dùng state locking khi nhiều tiến trình có thể thao tác cùng state.
- Không để cleanup job xóa resource chỉ vì hết TTL nếu có lease hợp lệ.
- Đảm bảo job destroy nhận đúng state và biến của lần chạy đã tạo resource.

Ví dụ, hai pull request cùng tạo một môi trường tên **test**. Nếu không có định danh riêng, pipeline của pull request thứ nhất có thể destroy tài nguyên của pull request thứ hai. Tên môi trường nên có thành phần duy nhất và state phải được cô lập tương ứng.

## 11. Bảo vệ resource dùng chung và production

Cleanup có quyền xóa tài nguyên nên cần được thiết kế với phạm vi quyền hạn chặt chẽ.

Các biện pháp:

- Dùng account/project riêng cho test khi có thể.
- Tách credential cleanup khỏi credential production.
- Áp dụng IAM/RBAC chỉ cho phép xóa resource có tag hoặc thuộc phạm vi lần chạy.
- Cấm cleanup job thao tác vào account hoặc project production.
- Có allowlist/denylist cho resource dùng chung.
- Dùng policy chặn xóa database, backup, network hoặc artifact dùng chung.
- Yêu cầu approval với resource có dữ liệu hoặc chi phí lớn.
- Ghi audit log cho mọi thao tác destroy.
- Kiểm tra plan destroy trước khi thực hiện.

Không dựa hoàn toàn vào tên workspace hoặc biến môi trường để bảo vệ production. Một biến sai có thể chọn nhầm backend hoặc account. Cần kiểm tra danh tính cloud, account ID, project, region và state trước khi cho phép destroy.

Với resource có deletion protection hoặc **prevent_destroy**, cần có quy trình riêng để tắt bảo vệ khi thực sự cần. Không nên tự động vô hiệu hóa guard chỉ để cleanup pipeline không bị lỗi.

## 12. Xử lý backup, snapshot và artifact sau kiểm thử

Dọn môi trường kiểm thử không nhất thiết đồng nghĩa xóa mọi bằng chứng ngay lập tức. Một số kết quả cần được giữ để điều tra lỗi hoặc tái hiện test.

Có thể phân loại:

- **Tài nguyên runtime:** máy ảo, cluster, database test, load balancer cần thu hồi.
- **Dữ liệu test:** database seed, volume hoặc object cần xóa theo chính sách dữ liệu.
- **Snapshot/backup:** chỉ giữ nếu cần cho điều tra hoặc so sánh; phải có retention và owner.
- **Artifact kiểm thử:** log, plan, report, image và test result có thể giữ trong thời hạn xác định.
- **Secret/credential:** thu hồi hoặc rotation sau khi môi trường bị hủy.
- **DNS/certificate/network rule:** kiểm tra và thu hồi nếu chỉ phục vụ môi trường tạm.

Nếu giữ snapshot để debug, cần gắn owner, test_run_id, thời hạn và phân loại dữ liệu. Snapshot cũng có thể phát sinh chi phí và chứa dữ liệu nhạy cảm. Không để snapshot test tồn tại vô thời hạn chỉ vì nó không còn nằm trong luồng cleanup chính.

## 13. Kiểm chứng cleanup hoàn tất

Một lệnh destroy trả về thành công là tín hiệu quan trọng, nhưng chưa đủ chứng minh mọi resource liên quan đã được thu hồi.

Sau cleanup, kiểm tra:

1. Terraform state không còn các resource ephemeral cần xóa.
2. Cloud inventory không còn resource mang test_run_id đã kết thúc, ngoại trừ tài nguyên được giữ có chủ đích.
3. Không còn volume, IP, load balancer, NAT gateway, snapshot hoặc log ngoài chính sách.
4. Không còn DNS record, endpoint hoặc firewall rule tạm.
5. Credential và secret tạm đã bị thu hồi hoặc hết hạn.
6. Không còn job, runner hoặc controller tiếp tục tạo lại resource.
7. Cleanup log ghi rõ thành công, thất bại và resource bị bỏ qua.
8. Chi phí dự kiến dừng hoặc giảm ở chu kỳ báo cáo tiếp theo.

Một số dịch vụ có độ trễ khi xóa hoặc cập nhật inventory. Cần chờ theo cơ chế của nền tảng rồi kiểm tra lại, đồng thời phân biệt trạng thái đang xóa với resource đã bị bỏ quên.

Nếu resource vẫn tồn tại, phân loại nguyên nhân: ngoài state, bị bảo vệ, phụ thuộc chưa được gỡ, API lỗi, quyền không đủ, cleanup bị timeout hoặc nền tảng đang xử lý bất đồng bộ.

## 14. Ví dụ tổng hợp: môi trường test cho mỗi pull request

Giả sử mỗi pull request tạo một môi trường riêng gồm VPC, subnet, security group, máy ứng dụng và database test.

**Khi khởi tạo:**

1. Pipeline tạo test_run_id duy nhất.
2. Tạo state riêng cho pull request.
3. Gắn owner, environment, test_run_id và expires_at cho resource.
4. Provision bằng module IaC và chạy integration test.
5. Lưu plan, log và kết quả test dưới dạng artifact có thời hạn.

**Khi test hoàn tất:**

1. Pipeline tạo destroy plan cho đúng state của pull request.
2. Kiểm tra plan chỉ chứa resource của môi trường đó.
3. Thực hiện cleanup bằng credential giới hạn quyền.
4. Kiểm tra resource trong inventory theo test_run_id.
5. Thu hồi secret và endpoint tạm.
6. Ghi nhận cleanup status và thời gian tồn tại.

**Khi pipeline bị hủy:**

Pipeline có thể không chạy được bước cleanup. Janitor định kỳ tìm resource có expires_at đã qua, kiểm tra không còn lease hoặc pipeline đang hoạt động, gửi cảnh báo theo grace period rồi thu hồi resource đủ điều kiện.

~~~mermaid
flowchart TD
    A["Pull request mở"] --> B["Tạo test_run_id và state riêng"]
    B --> C["Provision resource có TTL/tag"]
    C --> D["Integration test"]
    D --> E{"Pipeline kết thúc bình thường?"}
    E -- "Có" --> F["Destroy plan và review"]
    E -- "Không / bị hủy" --> G["Resource chờ janitor"]
    F --> H["Cleanup và inventory check"]
    G --> I["TTL janitor kiểm tra lease/owner"]
    I --> H
    H --> J["Thu hồi secret và ghi cost/cleanup report"]
~~~

Thiết kế này kết hợp cleanup trực tiếp trong pipeline với cơ chế dự phòng. Nó giảm nguy cơ tài nguyên tồn tại lâu sau khi runner bị mất, đồng thời cho phép truy vết chi phí theo từng pull request.

## 15. Những sai lầm thường gặp

**Chỉ cleanup khi test thành công.** Pipeline thất bại hoặc bị hủy cũng có thể đã tạo resource. Cleanup phải xử lý cả trạng thái lỗi và có janitor dự phòng.

**Nghĩ rằng Terraform destroy xóa mọi resource trong dự án.** Destroy chỉ xử lý resource thuộc state hiện tại. Resource ngoài state cần được tìm và quản lý riêng.

**Dùng state rm để tiết kiệm chi phí.** State rm chỉ bỏ liên kết quản lý, không xóa tài nguyên trên cloud và có thể tạo orphan resource.

**Chỉ dựa vào tag Environment=test.** Tag chung không phân biệt lần chạy, owner hoặc trạng thái đang sử dụng. Cần ID duy nhất, TTL và kiểm tra lease.

**Tự động xóa ngay khi hết TTL.** Môi trường có thể đang phục vụ điều tra hoặc test dài. Cần grace period, owner và quy tắc gia hạn.

**Dùng credential có quyền xóa rộng.** Cleanup job bị cấu hình sai có thể ảnh hưởng shared hoặc production. Cần tách account và giới hạn IAM/RBAC.

**Cho rằng dừng máy là hết chi phí.** Storage, IP, load balancer, snapshot và dịch vụ phụ trợ có thể vẫn tính phí.

**Giữ snapshot và log vô thời hạn.** Artifact cũng có chi phí và có thể chứa dữ liệu nhạy cảm. Cần retention rõ ràng.

**Không kiểm tra resource ngoài state.** Resource tạo thủ công hoặc do công cụ khác quản lý có thể bị bỏ lại sau destroy.

**Coi budget alert là giới hạn chi tiêu cứng.** Budget thường cảnh báo; cần thêm quota, giới hạn thời gian và automation để kiểm soát chi phí.

## 16. Checklist dọn dẹp và kiểm soát chi phí

Trước khi chạy kiểm thử:

- Môi trường có mục đích và owner rõ ràng không?
- Mỗi lần chạy có test_run_id và state riêng không?
- Resource có tag/label, created_at và expires_at không?
- Có giới hạn instance size, số lượng resource và thời gian chạy không?
- Account/project và credential có được tách khỏi production không?
- Shared resource nào cần allowlist hoặc bảo vệ khỏi destroy?
- Có ước tính chi phí và giới hạn concurrency không?

Sau khi kiểm thử:

- Cleanup có chạy cả khi test thất bại hoặc bị hủy không?
- Destroy plan có được kiểm tra đúng state và phạm vi không?
- Resource ngoài state có được tìm kiếm không?
- Snapshot, volume, IP, load balancer và log có được xử lý theo retention không?
- Secret và credential tạm đã được thu hồi chưa?
- Có xác minh inventory sau destroy không?
- Cleanup lỗi có được báo owner và đưa vào janitor queue không?
- Chi phí được phân bổ theo test_run_id hoặc cost center không?

Định kỳ:

- Có báo cáo resource hết hạn và orphan resource không?
- Có cảnh báo chi phí vượt ngưỡng không?
- Có kiểm tra quyền cleanup và audit log không?
- Có đo cleanup success rate và thời gian tồn tại trung bình không?
- Có rà soát các ngoại lệ được gia hạn nhiều lần không?

Dọn tài nguyên kiểm thử là bước hoàn tất vòng đời IaC. Kết hợp state riêng, định danh theo lần chạy, TTL, cleanup trong pipeline, janitor dự phòng, kiểm tra inventory và phân bổ chi phí giúp nhóm thu hồi đúng tài nguyên, tránh xóa nhầm môi trường đang hoạt động và giảm chi phí phát sinh sau kiểm thử.

