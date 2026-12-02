# Tái kiểm tra khi cấu hình, tham số hoặc trạng thái đã thay đổi

Một kế hoạch thay đổi (plan) của IaC phản ánh những gì công cụ dự kiến thực hiện dựa trên cấu hình, tham số đầu vào và trạng thái mà công cụ quan sát tại thời điểm lập kế hoạch. Sau khi plan được review, một trong các đầu vào đó có thể thay đổi: mã nguồn được sửa, file biến được cập nhật, provider được nâng phiên bản, state được một pipeline khác cập nhật hoặc tài nguyên thực tế bị thay đổi ngoài quy trình IaC.

Khi điều kiện đã thay đổi, plan cũ có thể không còn mô tả đúng thay đổi mà nhóm muốn thực hiện. Nhóm cần xác định phần nào đã thay đổi và tạo plan mới trước khi apply. Đặc biệt, không nên coi một plan đã được phê duyệt là giấy phép triển khai vô thời hạn.

Bài học dùng Terraform để minh họa cách nhận biết plan đã lỗi thời, phân biệt các loại thay đổi, tổ chức quy trình plan-review-apply và xử lý tình huống state hoặc hạ tầng thay đổi trong lúc chờ phê duyệt.

## 1. Plan chỉ phản ánh một thời điểm

Khi chạy `terraform plan`, Terraform đọc cấu hình, các biến, provider, state và thông tin có thể truy vấn từ nền tảng để tính toán hành động dự kiến. Kết quả có thể được xem trực tiếp hoặc lưu thành một plan file.

Ví dụ:

```bash
terraform plan \
  -var-file="staging.tfvars" \
  -out="staging.tfplan"
```

Tệp `staging.tfplan` chứa kế hoạch đã được tính toán cùng những thông tin cần thiết để Terraform thực hiện kế hoạch đó. Khi apply một saved plan:

```bash
terraform apply "staging.tfplan"
```

Terraform áp dụng các hành động đã được lưu trong plan. Lệnh này không tạo một plan mới từ những thay đổi vừa được sửa trong thư mục làm việc. Vì vậy, nếu mã hoặc tham số đã thay đổi sau khi plan được tạo, saved plan vẫn thể hiện quyết định cũ.

Plan cần được xem là một artifact gắn với một tập đầu vào và một trạng thái cụ thể, gồm:

- Phiên bản mã và module tại thời điểm lập kế hoạch.
- Giá trị biến và các file biến được truyền vào.
- Phiên bản Terraform/OpenTofu và provider đã được khởi tạo.
- Backend, workspace hoặc phạm vi state.
- Trạng thái state được dùng khi tính toán.
- Thông tin tài nguyên thực tế mà provider đọc được trong quá trình refresh.
- Danh tính và môi trường mà pipeline sử dụng để lập kế hoạch.

Không phải mọi thay đổi đều được công cụ tự động phát hiện và từ chối khi apply. Nhóm phải quản lý vòng đời plan và chủ động tạo lại plan khi đầu vào có ý nghĩa thay đổi.

## 2. Những thay đổi nào yêu cầu lập plan mới?

Một nguyên tắc an toàn là tạo plan mới khi có bất kỳ thay đổi nào có thể ảnh hưởng đến hành động dự kiến hoặc phạm vi triển khai.

| Thay đổi | Vì sao cần kiểm tra lại | Hành động |
|---|---|---|
| Mã Terraform hoặc module thay đổi | Plan cũ phản ánh cấu hình trước khi sửa | Tạo plan mới từ commit/cấu hình mới |
| Giá trị biến hoặc file `.tfvars` thay đổi | Plan cũ đã dùng giá trị đầu vào trước đó | Tạo plan với đúng bộ biến mới |
| Environment variable hoặc biến CI thay đổi | Có thể ảnh hưởng provider, region, tên tài nguyên hoặc tham số | Xác minh giá trị và lập plan mới |
| Provider hoặc lock file thay đổi | Schema, hành vi hoặc dữ liệu provider có thể khác | Khởi tạo và kiểm tra lại dependency, sau đó lập plan |
| Module source hoặc module version thay đổi | Tài nguyên hoặc đầu ra module có thể thay đổi | Lấy module đúng phiên bản và lập plan mới |
| Backend, workspace hoặc state key thay đổi | Phạm vi tài nguyên được quản lý có thể khác | Xác minh state đích và lập plan mới trong phạm vi đúng |
| State được pipeline khác cập nhật | Saved plan có thể dựa trên state serial cũ | Tạo plan mới từ state hiện hành |
| Hạ tầng bị thay đổi ngoài IaC | Cấu hình thực tế có thể khác dữ liệu plan đã quan sát | Refresh/plan lại và đánh giá drift |
| Remote state hoặc dữ liệu phụ thuộc thay đổi | Giá trị đầu vào lấy từ nguồn khác có thể không còn đúng | Đọc lại nguồn và lập plan mới |
| Chính sách hoặc yêu cầu phê duyệt thay đổi | Hành động cũ có thể không còn được phép | Kiểm tra policy và review lại plan |

Thay đổi nội dung tài liệu không liên quan đến cấu hình có thể không cần lập plan mới. Tuy nhiên, nếu không chắc thay đổi có ảnh hưởng đến cấu hình hoặc đầu vào không, hãy xác minh và tạo plan mới để tránh áp dụng quyết định cũ.

## 3. Phân biệt thay đổi cấu hình và thay đổi state

Hai loại thay đổi này có tác động khác nhau.

### 3.1. Cấu hình hoặc tham số thay đổi

Giả sử plan được tạo khi số lượng instance là hai:

```hcl
variable "instance_count" {
  type = number
}

resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Pipeline lập kế hoạch với:

```hcl
instance_count = 2
```

Sau khi review, nhóm đổi file biến thành:

```hcl
instance_count = 3
```

Saved plan cũ vẫn thể hiện quyết định đã tính với `instance_count = 2`. Việc sửa file biến không tự cập nhật nội dung của plan đã lưu. Nhóm phải tạo plan mới để xem xét việc bổ sung instance thứ ba.

Điều tương tự áp dụng khi thay đổi region, CIDR, instance type, tên bucket, số bản sao, policy hoặc bất kỳ biến nào ảnh hưởng đến tài nguyên.

### 3.2. State thay đổi sau khi plan

Terraform state có thông tin về lineage và serial. Khi một lần apply khác cập nhật state, serial có thể tăng. Saved plan được tạo từ state cũ có thể bị từ chối khi apply vì state hiện tại không còn khớp với state mà plan dựa vào.

Thông báo lỗi thường cho biết saved plan đã lỗi thời (stale) và yêu cầu chạy plan mới. Đây là cơ chế bảo vệ để tránh áp dụng một tập hành động dựa trên phiên bản state đã được thay thế.

Ví dụ:

1. Pipeline A tạo plan từ state serial 12.
2. Pipeline B apply một thay đổi khác và cập nhật state lên serial 13.
3. Pipeline A cố apply plan đã tạo từ serial 12.
4. Terraform phát hiện state đã thay đổi và từ chối saved plan.
5. Pipeline A phải đọc state hiện tại, tạo plan mới và review lại.

Không nên tìm cách bỏ qua lỗi stale plan bằng cách sửa thủ công state hoặc tiếp tục dùng plan cũ.

### 3.3. Hạ tầng thực tế thay đổi ngoài Terraform

Có trường hợp người vận hành sửa tài nguyên trực tiếp trên cloud console hoặc một công cụ khác. Đây là drift: trạng thái thực tế khác với cấu hình hoặc trạng thái mà Terraform đang quản lý.

Drift không nhất thiết làm state serial thay đổi ngay lập tức. Vì thế, Terraform không phải lúc nào cũng tự nhận ra saved plan cũ không còn phản ánh thực tế chỉ bằng kiểm tra serial. Nhóm cần chạy plan mới để refresh dữ liệu từ provider và xem lại chênh lệch.

Nếu thay đổi ngoài IaC là có chủ đích, hãy cập nhật cấu hình để phản ánh trạng thái mong muốn. Nếu thay đổi không được chấp nhận, xem xét kế hoạch đưa tài nguyên về cấu hình đã khai báo. Không apply trước khi hiểu rõ tác động, đặc biệt với database, storage, IAM và tài nguyên production.

## 4. Saved plan không tự cập nhật theo working tree

Một nhầm lẫn phổ biến là nghĩ rằng nếu file `.tf` hoặc `.tfvars` được sửa trước lúc apply thì Terraform sẽ đọc lại nội dung mới và điều chỉnh saved plan.

Khi apply một plan file, Terraform dùng các hành động đã được ghi trong plan. Nó không coi plan file như một yêu cầu “hãy tính lại theo mọi thứ hiện có”. Vì vậy:

- Nếu mã thay đổi sau plan, plan file vẫn phản ánh mã cũ.
- Nếu biến thay đổi sau plan, plan file vẫn phản ánh giá trị đã dùng khi tạo plan.
- Nếu provider/module được cập nhật sau plan, plan cũ không tự biến thành plan của dependency mới.
- Nếu state thay đổi, Terraform có thể từ chối plan vì state đã lỗi thời.
- Nếu hạ tầng drift nhưng state serial không đổi, plan cũ có thể không bị đánh dấu stale chỉ dựa vào serial; cần refresh/plan mới.

Khi nhóm muốn triển khai cấu hình mới, cần chạy lại `terraform plan` với đúng mã, tham số, provider, backend và workspace mới, sau đó review kết quả mới.

## 5. Quy trình xử lý khi đầu vào thay đổi

Một quy trình rõ ràng giúp tránh việc một plan cũ tiếp tục được dùng sau khi thay đổi đã xảy ra.

1. **Dừng áp dụng plan cũ:** không apply artifact đã tạo trước khi đầu vào thay đổi.
2. **Xác định thay đổi:** kiểm tra commit, file biến, biến CI, provider lock file, module, backend, workspace và state.
3. **Xác minh môi trường:** kiểm tra account/project, region, role và backend đích.
4. **Đồng bộ cấu hình:** lấy đúng commit và dependency đã được phê duyệt.
5. **Tạo plan mới:** chạy refresh và tính toán thay đổi với đầu vào hiện hành.
6. **Đánh giá lại tác động:** xem tài nguyên được tạo, cập nhật, thay thế hoặc xóa.
7. **Review và phê duyệt lại:** plan mới cần được người có thẩm quyền xem xét.
8. **Apply đúng artifact:** chỉ áp dụng plan mới đã được gắn với lần review tương ứng.

Nếu thay đổi chỉ là tài liệu hoặc metadata không ảnh hưởng cấu hình, nhóm có thể ghi nhận lý do giữ plan cũ theo quy trình của tổ chức. Với mọi thay đổi liên quan đến mã, tham số, state hoặc môi trường đích, lựa chọn an toàn là lập plan mới.

## 6. Ví dụ: tham số thay đổi trong lúc chờ phê duyệt

Giả sử nhóm chuẩn bị triển khai dịch vụ orders lên staging. Pull request ban đầu dùng `instance_type = "t3.small"` và pipeline tạo saved plan.

Plan hiển thị hai EC2 instance loại `t3.small`. Reviewer bắt đầu kiểm tra. Trong lúc chờ, nhóm phát hiện tải thử nghiệm cao hơn dự kiến và cập nhật biến thành `t3.medium`.

Quy trình đúng:

- Không tiếp tục dùng plan cũ chỉ vì nó đã được tạo trước đó.
- Cập nhật commit và file biến.
- Chạy lại pipeline để tạo plan mới.
- Kiểm tra plan mới có thay đổi loại instance cho cả hai máy chủ và có tác động phụ nào không.
- Thu hồi phê duyệt của plan cũ hoặc đánh dấu artifact cũ không còn hiệu lực.
- Yêu cầu review và phê duyệt plan mới.
- Apply đúng plan mới sau khi được duyệt.

Sơ đồ:

```mermaid
flowchart TD
    A["Tạo plan: t3.small"] --> B["Review đang chờ"]
    B --> C["Tham số đổi thành t3.medium"]
    C --> D["Đánh dấu plan cũ không còn dùng"]
    D --> E["Tạo plan mới"]
    E --> F["Review tác động mới"]
    F --> G["Phê duyệt plan mới"]
    G --> H["Apply đúng plan đã duyệt"]
```

Điểm quan trọng là phê duyệt gắn với nội dung plan cụ thể. Khi nội dung thay đổi, quyết định phê duyệt trước đó không tự động áp dụng cho plan mới.

## 7. Phát hiện và xử lý saved plan stale

Nếu Terraform báo saved plan đã lỗi thời, nhóm nên xử lý theo các bước:

1. Đọc lỗi và xác định state nào đã thay đổi.
2. Kiểm tra lịch sử pipeline hoặc người vận hành vừa apply vào cùng backend/workspace.
3. Xác minh state hiện tại và danh tính đang sử dụng.
4. Không chỉnh sửa trực tiếp file plan hoặc state để làm cho apply tiếp tục.
5. Chạy `terraform plan` mới.
6. Review lại các thay đổi mới, vì plan mới có thể khác đáng kể so với plan cũ.
7. Chỉ apply sau khi được phê duyệt lại.

Ví dụ:

```bash
terraform plan \
  -var-file="staging.tfvars" \
  -out="staging-replanned.tfplan"

terraform show "staging-replanned.tfplan"
```

Nếu plan mới không còn thay đổi, nhóm vẫn cần xác nhận lý do. Có thể thay đổi mong muốn đã được pipeline khác áp dụng, hoặc tài nguyên thực tế đã được chỉnh theo cách khác. Không nên kết luận rằng mọi thứ đúng chỉ vì plan hiển thị “No changes”; cần đối chiếu với yêu cầu và môi trường đích.

## 8. Xử lý drift trước khi tạo lại plan

Khi nghi ngờ tài nguyên đã bị thay đổi ngoài IaC, chạy plan mới để refresh và xem chênh lệch. Ví dụ:

```bash
terraform plan -refresh-only
```

Refresh-only plan giúp cập nhật state theo thông tin đọc được từ tài nguyên thực tế mà không đề xuất thay đổi cấu hình hạ tầng theo cách thông thường. Nếu nhóm chấp nhận trạng thái thực tế, có thể áp dụng kế hoạch refresh-only để cập nhật state; đồng thời cần cập nhật mã để mô tả trạng thái mong muốn nếu thay đổi đó được giữ lại.

Nếu drift không được chấp nhận, chạy plan thông thường và xem Terraform đề xuất đưa tài nguyên về cấu hình đã khai báo như thế nào. Đọc kỹ các thao tác thay thế hoặc xóa và cân nhắc ảnh hưởng đến dữ liệu trước khi apply.

Refresh-only không thay thế backup, kiểm tra dữ liệu hoặc điều tra nguyên nhân drift. Nó chỉ hỗ trợ đồng bộ thông tin state với những gì provider có thể đọc được.

## 9. Gắn plan với commit và đầu vào trong CI/CD

Trong CI/CD, một plan artifact nên được liên kết với thông tin đủ để xác định chính xác nó được tạo từ đâu và dành cho môi trường nào.

Thông tin nên được lưu kèm artifact:

- Commit SHA hoặc phiên bản source.
- Root module và thư mục làm việc.
- Môi trường, account/project và region.
- Backend và workspace/state key.
- Phiên bản Terraform/OpenTofu và provider lock file.
- Danh sách file biến hoặc mã định danh phiên bản cấu hình đầu vào.
- Thời điểm tạo plan.
- Kết quả kiểm tra và người review/phê duyệt.

Không ghi giá trị secret hoặc token vào metadata của artifact. Có thể lưu checksum của tệp đầu vào không nhạy cảm hoặc mã định danh phiên bản secret/configuration, nhưng không lưu nội dung bí mật.

Một pipeline tham khảo:

```mermaid
flowchart TD
    A["Commit được gửi lên"] --> B["Kiểm tra format và validate"]
    B --> C["Xác minh môi trường và danh tính"]
    C --> D["Tạo saved plan"]
    D --> E["Lưu artifact cùng commit và metadata"]
    E --> F["Review plan"]
    F --> G{"Đầu vào còn nguyên vẹn?"}
    G -->|Có| H["Approval"]
    G -->|Không| I["Hủy plan cũ và tạo plan mới"]
    I --> D
    H --> J["Apply đúng saved plan"]
    J --> K["Kiểm tra sau triển khai"]
```

Job apply cần xác minh commit, môi trường và artifact đúng với lần review. Nếu pipeline tạo plan ở một commit nhưng apply ở commit khác, không được mặc định artifact cũ vẫn phù hợp.

Saved plan có thể chứa dữ liệu nhạy cảm. Lưu artifact trong hệ thống CI có quyền truy cập hạn chế, thời gian tồn tại ngắn và log không in nội dung nhạy cảm. Xóa artifact khi hết thời hạn theo chính sách.

## 10. Khi nào cần review và phê duyệt lại?

Phê duyệt cần gắn với plan cụ thể, không chỉ gắn với pull request hoặc tên môi trường.

Cần review lại khi:

- Plan được tạo lại sau khi mã hoặc biến thay đổi.
- State đã được cập nhật bởi một lần apply khác.
- Provider, module hoặc phiên bản công cụ thay đổi.
- Plan cho thấy thêm thao tác replace hoặc destroy.
- Account, role, region, backend hoặc workspace thay đổi.
- Drift được phát hiện và làm thay đổi kế hoạch.
- Chính sách tổ chức hoặc điều kiện phê duyệt thay đổi.

Nếu plan mới giống hệt plan cũ, nhóm vẫn nên lưu kết quả mới và gắn approval với artifact mới theo quy trình. Không tái sử dụng approval chỉ dựa trên việc hai plan có vẻ tương tự.

Với production, nên yêu cầu người phê duyệt xem rõ các hành động phá hủy, thay thế, thay đổi quyền và thay đổi dữ liệu. Một thay đổi nhỏ về tham số có thể làm kế hoạch tác động đến tài nguyên lớn hơn dự kiến.

## 11. Trường hợp apply thất bại hoặc bị gián đoạn

Một lần apply có thể thất bại giữa chừng do API lỗi, timeout, quota, mất kết nối hoặc lỗi provider. Một số tài nguyên có thể đã được tạo hoặc cập nhật trước khi lỗi xảy ra.

Sau thất bại, không nên mặc định saved plan vẫn an toàn để chạy lại. Cần:

1. Xác định thao tác nào đã hoàn tất và tài nguyên nào đã thay đổi.
2. Kiểm tra state hiện tại và trạng thái thực tế qua provider.
3. Xác minh state lock đã được giải phóng hoặc tiến trình cũ đã kết thúc.
4. Chạy plan mới để thấy phần công việc còn lại.
5. Đánh giá lại thao tác replace/destroy và dependency.
6. Chỉ apply sau khi review kế hoạch mới.

Terraform thường cập nhật state theo tiến trình apply, nhưng lỗi có thể để lại một số thay đổi đã thực hiện trên nền tảng. Plan mới giúp tính toán từ state và dữ liệu thực tế hiện hành.

Không xóa lock hoặc chỉnh sửa state thủ công để “làm sạch” lỗi nếu chưa hiểu nguyên nhân. Các thao tác phục hồi state cần theo quy trình được phê duyệt và có bản sao an toàn.

## 12. Những lỗi thường gặp khi quản lý vòng đời plan

- **Apply plan cũ sau khi sửa `.tf`:** saved plan vẫn phản ánh cấu hình đã dùng lúc tạo.
- **Thay file biến nhưng không tạo plan mới:** các giá trị mới không tự được đưa vào saved plan.
- **Nghĩ rằng mọi drift đều làm state serial đổi:** thay đổi ngoài Terraform có thể không cập nhật state ngay.
- **Chỉ dựa vào thời gian tạo plan:** plan mới hơn chưa chắc đúng nếu dùng sai account, backend hoặc biến.
- **Phê duyệt pull request thay cho plan:** reviewer cần biết chính xác hành động hạ tầng sẽ thực hiện.
- **Tái sử dụng plan sau apply thất bại:** một phần tài nguyên có thể đã thay đổi.
- **Lưu plan công khai:** artifact có thể chứa thông tin nhạy cảm.
- **Bỏ qua state lock hoặc stale plan:** cố áp dụng plan dựa trên state cũ có thể gây sai lệch hoặc xung đột.
- **Không gắn artifact với commit:** job apply có thể dùng nhầm plan được tạo từ mã khác.
- **Không kiểm tra lại môi trường đích:** plan hợp lệ vẫn có thể áp dụng nhầm account hoặc project.

## 13. Checklist trước khi apply saved plan

Trước khi triển khai, người vận hành hoặc pipeline nên xác nhận:

- [ ] Saved plan được tạo từ commit đang được phê duyệt.
- [ ] Mã nguồn và module chưa thay đổi sau khi plan được tạo.
- [ ] File biến, environment variables và tham số vẫn đúng.
- [ ] Phiên bản Terraform/OpenTofu và provider đúng với lock file đã review.
- [ ] Account/project, region, role, backend và workspace đúng môi trường.
- [ ] State không bị một lần triển khai khác cập nhật sau khi plan được tạo.
- [ ] Không có drift hoặc thay đổi ngoài quy trình chưa được đánh giá.
- [ ] Plan artifact còn nguyên vẹn và thuộc đúng pipeline run.
- [ ] Review/approval gắn với chính plan artifact này.
- [ ] Các thao tác replace, destroy, quyền truy cập và thay đổi dữ liệu đã được đánh giá.
- [ ] Artifact được lưu và truyền qua kênh có kiểm soát truy cập.

Nếu bất kỳ điều kiện quan trọng nào không còn đúng, dừng apply và tạo plan mới.

## Kết luận

Plan là bản ghi các hành động Terraform dự kiến dựa trên cấu hình, tham số và trạng thái tại thời điểm lập kế hoạch. Khi mã, biến, provider, module, backend, state hoặc hạ tầng thực tế thay đổi, nhóm cần đánh giá lại và thường phải tạo plan mới. Saved plan không tự cập nhật theo working tree; thay đổi state có thể khiến plan bị từ chối là stale, trong khi drift ngoài Terraform có thể cần refresh để phát hiện. Gắn plan với commit, đầu vào và môi trường, review lại sau mỗi thay đổi liên quan, bảo vệ artifact và chỉ apply đúng plan đã được phê duyệt giúp quy trình IaC có thể truy vết và giảm rủi ro triển khai quyết định cũ.
