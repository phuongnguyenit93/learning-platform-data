# Phục hồi trạng thái từ bản sao và đối chiếu tài nguyên thực

State là dữ liệu quan trọng để công cụ Infrastructure as Code (IaC) liên kết địa chỉ tài nguyên trong mã với đối tượng thật trên nền tảng. Nếu state bị xóa, ghi đè, hỏng hoặc quay về một phiên bản cũ, công cụ có thể mất một phần thông tin về những tài nguyên đang được quản lý. Tuy nhiên, khôi phục state không đồng nghĩa khôi phục hạ tầng: máy chủ, database, mạng và dữ liệu trên cloud vẫn giữ trạng thái thực tế của chúng.

Vì vậy, phục hồi state cần hai việc song song: khôi phục bản ghi quản lý từ một bản sao đáng tin cậy và đối chiếu từng tài nguyên trong state với hạ tầng thực. Nếu chỉ khôi phục file state rồi chạy apply ngay, Terraform có thể tạo trùng tài nguyên, thay thế đối tượng đang hoạt động hoặc xóa nhầm tài nguyên do bản sao không phản ánh các thay đổi gần đây.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, quy trình này kết nối quản lý state, drift, dependency và thay đổi có kiểm soát. Bài viết dùng Terraform làm ví dụ; thao tác phục hồi backend và cách kiểm tra lineage/serial cần được đối chiếu với phiên bản Terraform cùng backend thực tế.

## 1. Phân biệt phục hồi state và phục hồi hạ tầng

State mô tả mối liên hệ giữa cấu hình IaC và tài nguyên mà công cụ quản lý. Một bản sao state thường chứa địa chỉ resource, ID do provider cấp, thuộc tính đã quan sát và metadata nội bộ. Nó không chứa toàn bộ nội dung cần thiết để dựng lại mọi dịch vụ hoặc dữ liệu trên nền tảng.

| Thành phần | State backup có thể giúp gì? | Cần nguồn phục hồi nào khác? |
|---|---|---|
| Địa chỉ resource và ID cloud | Khôi phục liên kết quản lý | Inventory và API provider để xác minh ID còn tồn tại |
| Thuộc tính đã quan sát | Cung cấp dữ liệu cho đối chiếu | Refresh từ provider để đọc trạng thái hiện tại |
| Cấu hình mong muốn | Không thay thế repository IaC | Git commit/module version đã được phê duyệt |
| Database và object data | Không khôi phục nội dung dữ liệu | Database backup, snapshot, replication hoặc archive |
| VM, network và storage thực tế | Không tạo lại tài nguyên | Cloud backup/image/snapshot hoặc quy trình IaC có kiểm soát |
| Secret và encryption key | Có thể chứa một số giá trị nhạy cảm, nhưng không phải kho secret chuyên dụng | Secret manager, key management service và quy trình xoay vòng |

Khôi phục state nhằm phục hồi khả năng quản lý. Khôi phục dữ liệu hoặc dịch vụ là một quy trình riêng, có thể cần phối hợp với backup database, snapshot volume, DNS, IAM, network và các phụ thuộc vận hành.

## 2. Dấu hiệu cần điều tra sự cố state

Một số dấu hiệu thường gặp:

- Terraform không đọc được state hoặc báo lỗi định dạng/giải mã.
- Backend báo không tìm thấy object/key state hoặc state bị ghi đè.
- Danh sách resource trong state đột ngột thiếu hoặc khác thường.
- Plan đề xuất tạo lại nhiều tài nguyên đang tồn tại.
- Plan đề xuất hủy hoặc thay thế các tài nguyên quan trọng ngoài dự kiến.
- State có serial hoặc timestamp không phù hợp với lịch sử thay đổi đã biết.
- Một lượt apply bị gián đoạn và không rõ thao tác nào đã hoàn tất.
- Nhiều pipeline cùng ghi state hoặc một người thao tác trực tiếp trên backend.

Không phải mọi plan lớn đều có nghĩa state bị hỏng. Thay đổi module, địa chỉ resource, provider hoặc biến đầu vào cũng có thể làm plan khác nhiều. Cần so sánh với commit, lịch sử pipeline, backend version và trạng thái thực tế trước khi kết luận.

## 3. Dừng ghi và bảo toàn bằng chứng trước khi phục hồi

Khi nghi ngờ state bị mất hoặc sai, bước đầu tiên là ngăn sự cố lan rộng. Không tiếp tục apply chỉ để “thử xem có sửa được không”.

Thực hiện các việc sau:

1. Tạm dừng pipeline apply, lịch chạy định kỳ và các thao tác thủ công trên cùng state.
2. Xác định chính xác backend, bucket/container, key, workspace và môi trường bị ảnh hưởng.
3. Kiểm tra có job Terraform nào còn chạy hoặc đang giữ state lock không.
4. Lưu log, pipeline run ID, commit SHA, plan artifact và thời điểm phát hiện sự cố.
5. Bảo toàn phiên bản state hiện tại, kể cả khi nghi ngờ nó bị hỏng, để phục vụ điều tra.
6. Ghi nhận phiên bản Terraform, provider lock file và cấu hình backend đang dùng.
7. Thông báo owner và người phụ trách state/backend theo quy trình incident.

Nếu có khả năng lộ state, cần đồng thời giới hạn truy cập, bảo vệ bản sao và đánh giá việc xoay vòng secret liên quan. Không đưa nội dung state hoặc plan lên chat, ticket công khai hay log không kiểm soát.

### Vì sao phải dừng mọi writer?

Nếu pipeline khác tiếp tục apply trong khi đang khôi phục, nó có thể ghi đè bản state vừa phục hồi hoặc làm thay đổi tài nguyên mà nhóm đang đối chiếu. Backend locking bảo vệ thao tác trên state khi được hỗ trợ, nhưng không tự dừng tất cả workflow hay thao tác ngoài Terraform. Cần tạm dừng ở tầng CI/CD và xác nhận không còn tiến trình đang ghi.

Không gỡ state lock chỉ vì thấy lock tồn tại. Trước tiên phải xác minh job sở hữu lock đã kết thúc và không còn tiến trình nào có thể tiếp tục ghi state.

## 4. Chọn bản sao state phù hợp

Không phải bản backup mới nhất luôn là bản đúng. Nếu state bị ghi sai lúc 14:00, bản backup lúc 14:05 có thể đã chứa trạng thái hỏng; một bản lúc 13:50 có thể an toàn hơn nhưng lại thiếu các thay đổi hợp lệ từ 13:55.

Khi chọn recovery point, cần kiểm tra:

- **Đúng backend key và workspace:** không lấy state của development để phục hồi production hoặc nhầm key giữa hai root module.
- **Thời điểm tạo:** xác định snapshot trước hay sau sự kiện gây lỗi.
- **Lineage:** xác nhận snapshot thuộc đúng lịch sử state, không phải state của hệ thống khác.
- **Serial:** xem số thứ tự state để hiểu phiên bản tương đối và phát hiện bản cũ bất thường.
- **Nội dung resource:** so sánh danh sách địa chỉ và ID với inventory, log và thay đổi gần đây.
- **Nguồn gốc backup:** ưu tiên versioning/snapshot của backend hoặc backup đã được bảo vệ và kiểm soát tính toàn vẹn.
- **Tương thích:** xác nhận phiên bản Terraform/provider và định dạng state có thể đọc được.

### Lineage và serial trong Terraform

Terraform state có metadata như lineage và serial:

- **Lineage** giúp nhận diện lịch sử của một state cụ thể. State từ một lineage khác có thể thuộc một cấu hình độc lập.
- **Serial** tăng khi state được cập nhật. Nó giúp phát hiện một số trường hợp ghi state cũ đè lên state mới.

Hai trường này là kiểm soát an toàn quan trọng, không phải thứ tự thời gian tuyệt đối giữa mọi hệ thống. Không tự sửa JSON state để thay lineage hoặc serial nhằm vượt qua kiểm tra. Nếu có xung đột, cần xác minh nguồn gốc snapshot và làm theo quy trình phục hồi của backend/công cụ.

## 5. Phục hồi từ versioning của remote backend

Nếu backend lưu state trong object storage có versioning hoặc snapshot, có thể khôi phục một phiên bản trước theo cơ chế của dịch vụ lưu trữ. Đây thường là cách tốt để tìm lại object state trước sự cố, nhưng cần thực hiện cẩn trọng vì thao tác khôi phục ở tầng storage có thể bỏ qua quy trình khóa của Terraform.

Quy trình tổng quát:

1. Dừng mọi pipeline và client có quyền ghi vào state.
2. Xác nhận đúng bucket/container, object key và workspace.
3. Liệt kê các phiên bản state cùng thời điểm, version ID và metadata.
4. Chọn version trước sự cố và xác minh lineage/serial/nội dung nếu có thể.
5. Giữ nguyên phiên bản hiện tại để có thể quay lại hoặc điều tra.
6. Thực hiện restore/copy phiên bản đã chọn theo hướng dẫn của backend.
7. Kiểm tra quyền, mã hóa, metadata và locking sau khi khôi phục.
8. Dùng Terraform đọc state đã phục hồi, sau đó chuyển sang bước đối chiếu tài nguyên.

Tên thao tác và hành vi version restore khác nhau giữa S3, Azure Blob, GCS và các backend khác. Không áp dụng một lệnh chung cho mọi dịch vụ. Cần kiểm tra xem backend có giữ lịch sử phiên bản, lock metadata và cơ chế consistency như thế nào.

### Không ghi đè bản hiện tại trước khi bảo toàn

Trước khi restore, cần lưu snapshot hiện tại ở vị trí an toàn. Bản hiện tại có thể chứa các thay đổi hợp lệ mới hơn backup được chọn. Nếu không giữ lại, nhóm có thể mất bằng chứng để nhập lại các resource hoặc khôi phục những cập nhật đã xảy ra sau recovery point.

## 6. Phục hồi bằng Terraform CLI

Terraform có các lệnh đọc và ghi state. Đây là thao tác nâng cao; chỉ thực hiện sau khi đã dừng writer, xác định đúng backend/workspace và có bản sao hiện tại.

### Đọc state hiện tại

```shell
terraform state pull
```

Lệnh này xuất state hiện tại ra standard output. Nếu cần lưu thành file phục vụ recovery, phải chuyển output vào file an toàn theo cách giữ đúng encoding UTF-8 của môi trường shell, đặt quyền truy cập hạn chế và không đưa file vào repository. Không in nội dung state vào log CI công khai.

### Đẩy một file state vào backend

```shell
terraform state push ./recovery/known-good.tfstate
```

`terraform state push` có thể dùng để đẩy state cục bộ vào backend hiện tại. Terraform kiểm tra các điều kiện như lineage và serial để ngăn ghi state không phù hợp. Nếu backup cũ hơn state đang có, lệnh có thể từ chối vì serial thấp hơn.

Không tự động thêm `-force` để vượt qua lỗi. Tùy chọn này bỏ qua một số bảo vệ về lineage/serial và có thể ghi đè state đang có bằng snapshot không phù hợp. Chỉ xem xét trong quy trình khôi phục đặc biệt, sau khi đã bảo toàn state hiện tại, xác minh chính xác nguồn backup, đánh giá tài nguyên thực và có phê duyệt của owner có thẩm quyền.

### Ưu tiên phương thức phục hồi có kiểm soát

Tùy backend và tình huống, có thể ưu tiên:

- restore version bằng tính năng versioning của backend theo tài liệu chính thức;
- dùng `terraform state push` khi quy trình và kiểm tra lineage/serial cho phép;
- thực hiện import hoặc thao tác state có phạm vi hẹp để sửa phần liên kết thiếu/thừa thay vì thay toàn bộ state.

Không chỉnh sửa thủ công cấu trúc JSON state, không xóa lock file hoặc metadata để làm lệnh chạy qua. Các thao tác đó có thể khiến state không còn nhất quán hoặc mất khả năng phục hồi.

## 7. Đối chiếu state với tài nguyên thực tế

Sau khi có state có thể đọc được, chưa nên apply ngay. Cần lập bản đồ giữa địa chỉ trong state, cấu hình IaC và đối tượng đang tồn tại trên cloud.

Một bảng đối chiếu tối thiểu:

| Trạng thái trong state | Trạng thái thực tế | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|---|
| Có địa chỉ và ID | Tài nguyên tồn tại với đúng ID | Liên kết có thể còn đúng | Refresh, so sánh thuộc tính và review plan |
| Có địa chỉ và ID | Tài nguyên đã bị xóa | Backup có thể cũ hoặc tài nguyên bị xóa ngoài IaC | Xác định có cần tạo lại hay đã decommission; không apply ngay |
| Không có địa chỉ | Tài nguyên vẫn tồn tại | Resource được tạo sau backup, bị mất khỏi state hoặc do hệ thống khác quản lý | Xác định owner; import nếu cấu hình này cần tiếp tục quản lý |
| Có địa chỉ | ID thực tế khác hoặc tài nguyên đã được thay thế | State có thể trỏ đến ID cũ | Xác minh resource mới và thực hiện import/move có kiểm soát |
| Không có địa chỉ | Không có tài nguyên | Có thể đã xóa hoàn toàn | Xác nhận inventory và cập nhật cấu hình nếu cần |

Đối chiếu nên dùng nhiều nguồn: cloud inventory/API, state, plan, audit log, change record, backup catalog, tag owner và thông tin từ nhóm vận hành. Không chỉ dựa vào tên tài nguyên vì tên có thể được tái sử dụng hoặc không duy nhất toàn cục.

## 8. Refresh-only plan để quan sát drift

Terraform có chế độ refresh-only để xem những thay đổi bên ngoài đã xảy ra trên tài nguyên được quản lý mà không lập kế hoạch thay đổi hạ tầng theo cấu hình mong muốn.

```shell
terraform plan -refresh-only
```

Lệnh này tạo plan chỉ cập nhật state theo thông tin đọc được từ provider nếu được áp dụng. Nó không tự sửa hạ tầng thật và không ghi state cho đến khi refresh-only plan được apply.

Sau khi review kết quả, nếu mục tiêu là cập nhật state để phản ánh trạng thái hiện tại đã xác minh, có thể dùng:

```shell
terraform apply -refresh-only
```

Không apply refresh-only một cách máy móc. Nếu một thay đổi ngoài IaC là trái phép hoặc không phải trạng thái mong muốn, việc ghi nhận nó vào state có thể làm thay đổi baseline quản lý. Cần phân loại drift:

- thay đổi hợp lệ và được chấp nhận;
- thay đổi ngoài ý muốn cần khôi phục qua IaC;
- tài nguyên đã bị xóa có chủ đích;
- tài nguyên bị xóa do sự cố cần tạo lại;
- tài nguyên đã chuyển sang owner hoặc hệ thống quản lý khác.

Sau khi quyết định cách xử lý drift, mới cập nhật state hoặc cấu hình theo hướng đã được phê duyệt.

## 9. Xử lý tài nguyên tồn tại nhưng bị thiếu trong state

Một backup cũ có thể không chứa những tài nguyên được tạo sau thời điểm backup. Nếu các tài nguyên này vẫn tồn tại và cần được quản lý bởi cấu hình hiện tại, cần đưa chúng trở lại state thay vì để Terraform tạo bản sao mới.

### Import tài nguyên hiện có

Terraform hỗ trợ `import` block trong cấu hình (Terraform 1.5 trở lên) hoặc lệnh `terraform import`. Ví dụ với import block:

```hcl
import {
  to = aws_s3_bucket.reports
  id = "company-prod-reports"
}
```

Resource block tương ứng cũng cần được khai báo và phù hợp với cấu hình thực tế. Sau đó chạy plan để xem Terraform sẽ import và có đề xuất thay đổi thuộc tính nào.

Lệnh CLI có dạng:

```shell
terraform import aws_s3_bucket.reports company-prod-reports
```

Import liên kết một tài nguyên hiện có với địa chỉ resource trong state; nó không tự tạo đầy đủ cấu hình mong muốn. Cần review cấu hình và plan sau import để tránh Terraform cập nhật hoặc thay thế tài nguyên ngoài ý muốn.

### Xác định đúng owner trước khi import

Không import tài nguyên chỉ vì tìm thấy một đối tượng có tên giống cấu hình. Xác nhận ID, account, region, owner và liệu một state khác đã quản lý nó chưa. Một tài nguyên không nên bị quản lý đồng thời bởi nhiều state độc lập.

## 10. Xử lý địa chỉ cũ, tài nguyên đã xóa và resource bị chuyển

Sau khi phục hồi backup, có thể gặp các địa chỉ resource không còn phản ánh thiết kế hiện tại.

### Tài nguyên đã bị xóa có chủ đích sau thời điểm backup

Backup cũ có thể chứa resource đã được decommission sau đó. Khi refresh, provider có thể báo không tìm thấy đối tượng; một plan thông thường có thể đề xuất tạo lại vì cấu hình vẫn khai báo resource. Nếu quyết định decommission vẫn còn hiệu lực, cần cập nhật cấu hình hoặc state theo quy trình phù hợp trước khi apply.

Không dùng `terraform state rm` để che lỗi khi chưa xác định mục tiêu. Lệnh này bỏ liên kết khỏi state nhưng không xóa tài nguyên thật. Chỉ dùng khi resource không còn thuộc phạm vi quản lý của state này và owner mới đã được xác định.

### Resource đã được chuyển địa chỉ trong mã

Nếu resource được refactor từ địa chỉ cũ sang địa chỉ mới, cần giữ liên kết state bằng `moved` block hoặc thao tác `terraform state mv` theo quy trình phù hợp. Nếu chỉ phục hồi state cũ rồi apply mã mới mà không thể hiện việc di chuyển, Terraform có thể hiểu nhầm là xóa resource cũ và tạo resource mới.

Ví dụ `moved` block:

```hcl
moved {
  from = aws_instance.api
  to   = module.application.aws_instance.api
}
```

Ví dụ này chỉ hợp lệ nếu địa chỉ cũ và mới đúng với cấu trúc module thực tế. Sau khi thêm, chạy plan để xác nhận Terraform nhận diện đây là di chuyển địa chỉ chứ không phải thay thế tài nguyên.

## 11. Phân biệt các tình huống sau khi restore

Một state backup cũ có thể dẫn đến nhiều dạng chênh lệch. Cần xử lý từng loại riêng:

| Tình huống | Rủi ro nếu apply ngay | Bước tiếp theo |
|---|---|---|
| Resource trong backup vẫn tồn tại | Có thể có drift thuộc tính | Refresh và review thay đổi |
| Resource trong backup đã bị xóa sau đó | Terraform có thể đề xuất tạo lại | Xác minh decommission hay sự cố; cập nhật cấu hình/state đúng mục tiêu |
| Resource mới tồn tại nhưng không có trong backup | Terraform có thể đề xuất tạo trùng | Xác minh owner rồi import nếu state này cần quản lý |
| Resource đã thay ID hoặc được recreate | State có thể trỏ ID cũ | Xác minh ID mới và import/move có kiểm soát |
| Resource thuộc state khác | Có nguy cơ quản lý trùng | Xác định một owner duy nhất và không import tùy tiện |
| Provider/schema đã thay đổi | Kết quả refresh/plan có thể khác | Dùng toolchain tương thích và review nâng cấp riêng |

Mục tiêu là tạo lại một state phản ánh đúng tập tài nguyên mà cấu hình này chịu trách nhiệm quản lý, không phải ép mọi tài nguyên trên cloud vào một state.

## 12. Quy trình phục hồi end-to-end

Một quy trình tham khảo cho sự cố state:

```mermaid
flowchart TD
    A[Phát hiện state mất, hỏng hoặc sai] --> B[Dừng mọi writer và apply]
    B --> C[Bảo toàn state hiện tại, log và artifact]
    C --> D[Xác định backend, key, workspace và recovery point]
    D --> E[Kiểm tra lineage, serial, timestamp và inventory]
    E --> F[Restore bản sao có kiểm soát]
    F --> G[Đối chiếu state với tài nguyên thật]
    G --> H[Refresh-only plan và review drift]
    H --> I[Import, move hoặc reconcile các địa chỉ cần thiết]
    I --> J[Chạy plan thông thường và review toàn bộ tác động]
    J --> K{Owner phê duyệt?}
    K -- Không --> L[Dừng và điều tra thêm]
    K -- Có --> M[Apply có kiểm soát nếu cần]
    M --> N[Xác minh tài nguyên, state và dịch vụ]
    N --> O[Mở lại pipeline và ghi post-incident review]
```

### Các giai đoạn chi tiết

1. **Containment:** tạm dừng writer, bảo vệ backend và thông báo owner.
2. **Evidence preservation:** lưu state hiện tại, backup, log, plan, commit và thời điểm thao tác.
3. **Recovery point selection:** chọn snapshot đúng backend/workspace, kiểm tra lineage, serial và nội dung.
4. **State restore:** dùng versioning backend hoặc quy trình Terraform CLI được phê duyệt.
5. **Reality reconciliation:** đối chiếu từng địa chỉ với ID và trạng thái thực tế trên cloud.
6. **Refresh and repair:** chạy refresh-only plan, import resource thiếu, xử lý resource đã xóa hoặc địa chỉ đã di chuyển.
7. **Normal plan review:** tạo plan mới từ mã và state đã đối chiếu; xem kỹ create/update/replace/destroy.
8. **Controlled apply:** chỉ apply khi owner và người có thẩm quyền chấp thuận tác động.
9. **Verification:** kiểm tra state, resource, dependency, service health và dữ liệu.
10. **Resume and learn:** mở lại pipeline, theo dõi và cập nhật biện pháp phòng ngừa.

## 13. Xác minh sau khi phục hồi

Không kết thúc incident chỉ vì Terraform đọc được state. Cần xác minh cả dữ liệu quản lý và tài nguyên thực.

### Kiểm tra state

- Backend key và workspace đúng môi trường.
- State lineage phù hợp với state cần phục hồi.
- Danh sách resource và ID đã được đối chiếu.
- Không còn lock bất thường hoặc writer ngoài dự kiến.
- Các resource đã import/move được gắn đúng địa chỉ.
- Backup trước và sau phục hồi được lưu theo chính sách.

### Kiểm tra hạ tầng và dịch vụ

- Tài nguyên cần tồn tại đều đang hiện diện và có thuộc tính phù hợp.
- Không có tài nguyên bị tạo trùng hoặc bị xóa ngoài dự kiến.
- Database, volume và object data đáp ứng yêu cầu toàn vẹn.
- DNS, network, IAM, key và endpoint phụ thuộc hoạt động đúng.
- Monitoring, alert và backup job đã hoạt động trở lại.
- Owner xác nhận dịch vụ đạt tiêu chí phục hồi.

### Kiểm tra plan cuối

Sau khi state và tài nguyên được đối chiếu, chạy plan mới. Plan cần được giải thích đầy đủ. Nếu vẫn còn thay đổi bất ngờ, tiếp tục điều tra; không apply chỉ để đưa plan về trạng thái rỗng.

## 14. Phòng ngừa sự cố state

Phục hồi tốt nhất là quy trình có thể kiểm chứng trước khi incident xảy ra. Nhóm nên:

- dùng remote backend có kiểm soát truy cập, mã hóa và locking phù hợp;
- bật versioning/snapshot hoặc backup state theo yêu cầu;
- kiểm tra restore định kỳ trong môi trường an toàn;
- giới hạn quyền đọc/ghi state và bảo vệ backup như dữ liệu nhạy cảm;
- dùng pipeline concurrency để tránh nhiều writer cùng phạm vi;
- ghi lại commit, Terraform/provider version và pipeline run cho mỗi thay đổi;
- hạn chế chỉnh sửa cloud ngoài IaC và phát hiện drift;
- quản lý resource ownership và tránh nhiều state cùng quản lý một đối tượng;
- có runbook xác định người quyết định recovery point và phê duyệt restore;
- kiểm tra khả năng khôi phục cả state lẫn dữ liệu/hạ tầng quan trọng.

Backup chưa được thử khôi phục chỉ là giả định về khả năng phục hồi. Một bài diễn tập cần đo thời gian tìm đúng snapshot, phục hồi backend, reconcile resource và đưa dịch vụ về trạng thái hoạt động.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Nghĩ restore state sẽ khôi phục VM/database/data | Tài nguyên và dữ liệu thật không được phục hồi | Tách kế hoạch state recovery với resource/data recovery |
| Restore backup mới nhất mà không kiểm tra | Có thể phục hồi chính phiên bản state bị hỏng | Chọn recovery point dựa trên incident timeline và inventory |
| Không dừng pipeline writer | State có thể bị ghi đè trong lúc phục hồi | Freeze apply và xác minh không còn tiến trình đang chạy |
| Không lưu state hiện tại trước restore | Mất bằng chứng hoặc cập nhật hợp lệ sau backup | Bảo toàn snapshot hiện tại và log |
| Chọn nhầm workspace/backend key | Có thể làm hỏng state của môi trường khác | Xác minh account, backend, key và workspace độc lập |
| Dùng `state push -force` để vượt serial/lineage | Ghi đè state sai hoặc làm mất bảo vệ | Điều tra nguồn gốc và chỉ dùng force trong quy trình khẩn cấp được duyệt |
| Apply ngay sau restore | Có thể tạo trùng, replace hoặc destroy tài nguyên | Reconcile, refresh-only plan và normal plan trước apply |
| Không import resource mới sau backup | Terraform có thể tạo bản sao của tài nguyên đang tồn tại | Xác minh ID và import đúng owner/address |
| `state rm` để xử lý mọi resource thừa | Tài nguyên thật có thể thành orphan | Xác định decommission, ownership và mục tiêu trước khi bỏ state |
| Không kiểm tra encryption key và backup data | State phục hồi nhưng dữ liệu không giải mã được | Bảo vệ key, snapshot và retention theo vòng đời riêng |

## 16. Quy trình thực hành đề xuất

Khi state bị mất, hỏng hoặc cần quay về bản sao, hãy thực hiện:

1. Dừng mọi pipeline và thao tác có thể ghi state.
2. Xác minh đúng backend, key, workspace và môi trường.
3. Bảo toàn state hiện tại, backup, log và plan artifact.
4. Chọn snapshot dựa trên thời điểm sự cố, lineage, serial và inventory.
5. Restore bằng cơ chế backend hoặc Terraform đã được kiểm chứng.
6. Đối chiếu state với resource ID và trạng thái cloud thực tế.
7. Dùng refresh-only plan để xem drift; không apply khi chưa phân loại.
8. Import resource bị thiếu, xử lý resource đã xóa và địa chỉ đã di chuyển theo đúng owner.
9. Tạo normal plan mới, review create/update/replace/destroy và yêu cầu phê duyệt.
10. Apply có kiểm soát nếu cần, rồi xác minh state, dữ liệu, dịch vụ và inventory.
11. Mở lại pipeline, theo dõi và cập nhật runbook sau incident.

## 17. Tự kiểm tra

Giả sử state production được phục hồi từ snapshot lúc 10:00, nhưng một pipeline khác đã tạo thêm máy chủ lúc 10:15 và một database cũ được decommission lúc 10:20. Hãy trả lời:

- Vì sao snapshot 10:00 không đại diện đầy đủ cho tài nguyên lúc hiện tại?
- Cần bảo toàn những bằng chứng nào trước khi restore?
- Làm sao xác minh lineage, serial, backend key và workspace?
- Máy chủ mới tồn tại nhưng thiếu trong state cần được xử lý thế nào?
- Database đã decommission nhưng vẫn có trong snapshot cũ cần được đối chiếu ra sao?
- Khi nào dùng refresh-only plan, khi nào cần import hoặc `state rm`?
- Vì sao không nên dùng `state push -force` ngay khi gặp lỗi serial?
- Điều kiện nào phải đạt trước khi mở lại pipeline apply production?

Phục hồi state chỉ hoàn tất khi state, cấu hình và tài nguyên thực tế đã được đối chiếu, các sai lệch đã có quyết định xử lý và dịch vụ liên quan được xác minh. Bản sao state giúp khôi phục mối liên hệ quản lý; inventory, provider refresh, backup dữ liệu và review plan giúp bảo đảm nhóm tiếp tục vận hành đúng hạ tầng thật.
