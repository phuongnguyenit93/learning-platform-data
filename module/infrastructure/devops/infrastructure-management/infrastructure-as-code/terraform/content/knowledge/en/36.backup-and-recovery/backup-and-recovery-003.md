# Đánh giá state hỏng, state mất và state không khớp hạ tầng

Terraform dùng state để liên kết các địa chỉ tài nguyên trong cấu hình với những đối tượng thật trên nền tảng đám mây hoặc hệ thống đích. Khi state bị hỏng, bị mất hoặc không còn phản ánh đúng hạ tầng, Terraform có thể đề xuất tạo lại tài nguyên đang tồn tại, bỏ sót thay đổi hoặc tác động nhầm đối tượng. Vì vậy, cần đánh giá tình trạng state trước khi chạy `apply`.

Bài học này trình bày cách nhận biết ba nhóm sự cố, bảo toàn bằng chứng, khôi phục từ bản sao lưu và đồng bộ lại ánh xạ giữa cấu hình, state và hạ tầng. Các thao tác phục hồi cần được thực hiện có kiểm soát vì state có thể chứa thông tin nhạy cảm và quyết định Terraform sẽ quản lý tài nguyên nào.

Sau bài học, người học có thể:

- Phân biệt state bị hỏng, state bị mất và state lệch với hạ tầng thực tế.
- Đánh giá rủi ro của một Terraform plan khi state có dấu hiệu bất thường.
- Lựa chọn bản sao lưu phù hợp và phục hồi state có kiểm soát.
- Dùng refresh-only, import và các lệnh quản lý state để khôi phục ánh xạ tài nguyên.
- Xác minh kết quả bằng plan, kiểm tra tài nguyên thực tế và quy trình vận hành an toàn.

## 1. State nằm ở đâu trong mô hình Terraform?

Terraform làm việc với ba nguồn thông tin có vai trò khác nhau:

| Thành phần | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Cấu hình | Các resource, module, biến và thuộc tính mong muốn trong HCL | Ta muốn hệ thống có trạng thái nào? |
| State | Ánh xạ địa chỉ Terraform với ID và thuộc tính của đối tượng đã quản lý | Terraform đang theo dõi những đối tượng nào? |
| Hạ tầng thực tế | Máy ảo, mạng, đĩa, quyền, dịch vụ và thuộc tính hiện có trên nền tảng | Hệ thống hiện đang tồn tại ra sao? |

Ví dụ, cấu hình có `aws_instance.app`, state ánh xạ địa chỉ này tới instance ID `i-0123456789abcdef0`, còn AWS là nơi xác nhận instance đó thực sự tồn tại và đang có trạng thái gì. Ba nguồn có thể không còn khớp nhau sau khi có người xóa tài nguyên ngoài Terraform, thay đổi cấu hình thủ công, khôi phục nhầm state hoặc thao tác đồng thời.

State không phải bản sao đầy đủ của hạ tầng và cũng không phải cấu hình mong muốn. Nó lưu thông tin Terraform cần để lập kế hoạch và quản lý vòng đời tài nguyên, bao gồm địa chỉ, định danh, thuộc tính, quan hệ phụ thuộc và metadata. State thường có `lineage` để nhận diện dòng state và `serial` để thể hiện phiên bản tuần tự của state. Hai giá trị này giúp Terraform phát hiện một số thao tác ghi state không an toàn.

## 2. Phân biệt ba nhóm sự cố

### 2.1. State bị hỏng

State bị hỏng (*corrupted state*) khi nội dung hoặc cấu trúc state không thể được Terraform đọc an toàn, hoặc dữ liệu đã bị ghi dở, cắt cụt hay thay đổi sai cách. Dấu hiệu thường gặp:

- Terraform báo lỗi phân tích JSON, lỗi định dạng state hoặc không đọc được state từ backend.
- State có kích thước bất thường, nội dung thiếu phần cuối hoặc không giống phiên bản state hợp lệ trước đó.
- Một thao tác ghi state bị gián đoạn, backend gặp lỗi lưu trữ hoặc người vận hành chỉnh sửa JSON thủ công.
- Terraform báo lỗi lineage/serial hoặc phát hiện state đang được dùng không phải bản state dự kiến.

Không phải mọi lỗi backend đều có nghĩa state đã hỏng. Lỗi xác thực, mạng, quyền truy cập, cấu hình workspace hoặc khóa state có thể khiến Terraform không đọc được một state vẫn còn nguyên vẹn. Trước tiên hãy xác định lỗi nằm ở kết nối/backend hay nội dung state.

### 2.2. State bị mất

State bị mất (*lost state*) khi Terraform không còn tìm thấy state đang quản lý, trong khi một phần hoặc toàn bộ tài nguyên thật vẫn tồn tại. Nguyên nhân có thể là xóa nhầm file `terraform.tfstate`, xóa object trong remote backend, chọn sai workspace, đổi key/backend hoặc khôi tạo workspace mới mà không phục hồi state cũ.

Dấu hiệu quan trọng là Terraform coi tài nguyên hiện có như tài nguyên chưa được quản lý. Một `plan` có thể đề xuất tạo mới máy ảo, mạng hoặc cơ sở dữ liệu dù các đối tượng tương ứng vẫn đang chạy. Nếu áp dụng kế hoạch đó, có thể phát sinh tài nguyên trùng, xung đột tên, chi phí ngoài dự kiến hoặc gián đoạn dịch vụ.

State bị mất không đồng nghĩa hạ tầng đã mất. Hãy tìm đúng state và bản sao lưu trước; chỉ tái tạo ánh xạ bằng import khi không thể khôi phục state phù hợp.

### 2.3. State không khớp hạ tầng

State không khớp hạ tầng (*state drift hoặc state mismatch*) là trường hợp Terraform vẫn đọc được state, nhưng ánh xạ hoặc thuộc tính được ghi nhận không phản ánh đúng tài nguyên hiện tại. Cần phân biệt một số tình huống:

| Tình huống | Ví dụ | Hướng xử lý ban đầu |
|---|---|---|
| Drift thuộc tính | Người vận hành thay kích thước máy hoặc rule mạng ngoài Terraform | Refresh để quan sát, sau đó quyết định đưa hạ tầng về HCL hay cập nhật cấu hình |
| Tài nguyên bị xóa ngoài Terraform | Instance trong state không còn tồn tại trên cloud | Xác nhận ID và trạng thái thực tế; plan có thể đề xuất tạo lại nếu cấu hình vẫn yêu cầu |
| Tài nguyên chưa có trong state | Máy được tạo thủ công hoặc bởi một hệ thống khác | Import đối tượng vào địa chỉ Terraform phù hợp nếu muốn Terraform quản lý |
| Ánh xạ sai địa chỉ | Resource được chuyển module nhưng state chưa được chuyển theo | Dùng `moved` block hoặc `terraform state mv` sau khi kiểm tra địa chỉ nguồn và đích |
| State thuộc môi trường khác | Workspace hoặc backend key bị chọn nhầm | Dừng thao tác và xác định đúng backend, key, workspace, tài khoản và region |

Drift có thể là thay đổi hợp lệ đã được phê duyệt hoặc thay đổi ngoài quy trình. Không nên tự động ghi đè mọi drift. Trước tiên cần xác định thay đổi nào là chủ đích và nguồn nào sẽ trở thành chuẩn quản lý.

## 3. Quy tắc an toàn trước khi phục hồi

Khi phát hiện state bất thường, hãy tạm dừng các pipeline có thể chạy `apply` và thông báo cho những người đang thao tác cùng workspace. Sau đó:

1. Ghi nhận lỗi, thời điểm, lệnh vừa chạy, workspace, backend, key, tài khoản cloud và region liên quan.
2. Xác nhận không còn một lần `apply` hoặc thao tác ghi state nào đang chạy. Không xóa lock chỉ vì chờ lâu; cần kiểm tra tiến trình và người sở hữu lock.
3. Lưu một bản state hiện tại để điều tra nếu vẫn đọc được, kể cả khi nghi ngờ nó không đúng. Giữ nguyên các bản sao lưu sẵn có.
4. Thu thập bản sao lưu state, lịch sử phiên bản backend và log thay đổi hạ tầng trong cùng khoảng thời gian.
5. Xác định đúng cấu hình, provider credentials, backend và workspace trước khi đọc hoặc ghi state.
6. Chỉ định một người thực hiện thao tác phục hồi và một người rà soát plan trước khi cho phép áp dụng.

Không dùng `-lock=false` để vượt qua lỗi khóa trong quy trình phục hồi thông thường. Không chạy `apply` chỉ để xem điều gì xảy ra. Một plan có nhiều thao tác `create`, `destroy` hoặc `replace` bất thường là tín hiệu phải dừng và tìm nguyên nhân.

## 4. Sao lưu và tìm bản state có thể phục hồi

### 4.1. Chọn nguồn bản sao lưu

Với local backend, kiểm tra file state hiện tại và các bản sao lưu do Terraform tạo ra trong các lần ghi state trước. Với remote backend, ưu tiên tính năng lưu phiên bản hoặc snapshot của hệ thống lưu trữ. Ví dụ, object versioning hoặc snapshot của bucket, blob hay dịch vụ quản lý Terraform có thể giúp lấy lại nội dung state tại một thời điểm cụ thể.

Một bản sao lưu hữu ích cần gắn với đúng:

- Module và thư mục cấu hình đã tạo ra state.
- Backend, bucket/container, key và workspace.
- Tài khoản, subscription hoặc project và region tương ứng.
- Thời điểm, serial, lineage và lần triển khai gần nhất được xác nhận thành công.

Không chọn bản sao lưu chỉ vì nó mới nhất. Bản mới nhất có thể đã ghi nhận sự cố. Hãy so sánh thời gian với lịch sử pipeline và hoạt động trên hạ tầng để chọn bản state cuối cùng còn nhất quán.

### 4.2. Lấy bản sao state hiện tại

Nếu backend vẫn đọc được state, có thể xuất state để lưu một bản phục vụ điều tra:

```bash
terraform init
terraform workspace show
terraform state pull
```

`terraform state pull` in nội dung state hiện tại ra đầu ra chuẩn. Khi lưu kết quả vào file, hãy dùng vị trí lưu an toàn, giới hạn quyền đọc và tránh đưa nội dung vào log CI/CD. State có thể chứa mật khẩu, token, private endpoint hoặc dữ liệu nhạy cảm khác ngay cả khi một số output được đánh dấu `sensitive`.

Nếu state không đọc được, không cố ghi đè nó bằng một file phỏng đoán. Hãy dùng chức năng version restore của backend để lấy một bản sao ra vùng khôi phục riêng, hoặc dùng bản backup đã được bảo vệ. Giữ nguyên object gốc cho đến khi đã xác minh bản phục hồi.

### 4.3. Kiểm tra state trước khi dùng

Trước khi phục hồi, so sánh các thông tin sau:

- `lineage`: bản sao phải thuộc đúng dòng state của workspace cần khôi phục.
- `serial`: đối chiếu với các lần ghi state đã biết; serial cao hơn không tự động chứng minh bản đó đúng.
- Danh sách địa chỉ và ID: kiểm tra các resource quan trọng có ánh xạ tới đúng tài nguyên thật.
- Outputs và metadata: dùng để đối chiếu ngữ cảnh, không xem đây là bằng chứng duy nhất.
- Thời điểm tạo backup: đối chiếu với lịch sử apply và thay đổi ngoài Terraform.

Nếu lineage khác hoặc serial thấp hơn state hiện tại, Terraform có thể từ chối ghi bản state đó. Đây là hàng rào an toàn, không nên bỏ qua nếu chưa hiểu rõ nguồn gốc và hậu quả.

## 5. Phục hồi state bị hỏng hoặc bị mất

### 5.1. Khôi phục từ remote backend versioning

Khi backend hỗ trợ versioning, quy trình ưu tiên là:

1. Dừng các pipeline ghi state và xác nhận workspace đang được bảo vệ khỏi thao tác đồng thời.
2. Xác định object/key và phiên bản state cuối cùng được xác nhận tốt.
3. Khôi phục phiên bản đó theo cơ chế của backend hoặc tải nó ra một vùng phục hồi riêng.
4. Kiểm tra lineage, serial, resource addresses và ID của các tài nguyên quan trọng.
5. Đảm bảo Terraform đang dùng đúng backend và workspace; chỉ đưa state đã kiểm tra trở lại vị trí hoạt động.
6. Chạy plan để xem Terraform nhận diện hạ tầng ra sao. Chưa áp dụng nếu còn thao tác tạo, xóa hoặc thay thế ngoài dự kiến.

Ưu điểm của versioning là có thể lấy lại đúng nội dung đã lưu trước sự cố mà không phải tái tạo toàn bộ ánh xạ. Cần tuân thủ cơ chế lock và quy trình ghi của backend để tránh một client khác ghi đè ngay sau khi phục hồi.

### 5.2. Đẩy một bản state đã xác minh

Khi cần nạp một file state backup vào backend, `terraform state push` có thể thực hiện thao tác này:

```bash
terraform state push ./recovered.tfstate
```

Chỉ chạy lệnh sau khi đã xác nhận backend, workspace, lineage, serial và nội dung file. Terraform kiểm tra một số điều kiện để tránh ghi đè state mới hơn hoặc state thuộc lineage khác. Nếu lệnh bị từ chối, hãy dừng lại để hiểu nguyên nhân.

Tùy chọn `-force` bỏ qua các kiểm tra an toàn về lineage và serial. Đây là thao tác rủi ro cao, có thể làm mất các cập nhật state hợp lệ đã được ghi sau bản backup. Không dùng `terraform state push -force` như cách sửa lỗi mặc định. Nếu tình huống đặc biệt buộc phải cân nhắc, cần có bản backup hiện tại, bằng chứng về đúng workspace và phê duyệt của người chịu trách nhiệm trước khi thực hiện.

### 5.3. Khi không còn bản sao lưu phù hợp

Nếu state thực sự mất và không có bản backup đáng tin cậy, cần xây dựng lại ánh xạ giữa cấu hình và tài nguyên. Quy trình tổng quát:

1. Kiểm kê tài nguyên thực tế bằng API hoặc công cụ của nền tảng, bao gồm ID, vùng, thuộc tính và quan hệ phụ thuộc.
2. Đối chiếu từng tài nguyên với địa chỉ resource/module trong HCL.
3. Khai báo cấu hình cho các tài nguyên muốn Terraform quản lý.
4. Import từng đối tượng vào đúng địa chỉ.
5. Chạy plan và xử lý chênh lệch thuộc tính trước khi apply.

Không tạo một state rỗng rồi áp dụng cấu hình cũ khi tài nguyên thật vẫn đang tồn tại. Cách làm đó thường khiến Terraform đề xuất tạo trùng hoặc báo xung đột. Import cần được thực hiện có hệ thống; cùng một đối tượng từ xa không nên bị import vào nhiều địa chỉ Terraform khác nhau.

## 6. Đồng bộ state với hạ tầng thực tế

### 6.1. Dùng refresh-only để quan sát drift

Khi state đọc được nhưng thuộc tính có thể đã thay đổi ngoài Terraform, dùng chế độ refresh-only để xem những gì provider quan sát được:

```bash
terraform plan -refresh-only
```

Kế hoạch refresh-only cho biết state cần cập nhật ra sao để phản ánh các thuộc tính hiện tại mà provider đọc được. Hãy xem từng thay đổi và đối chiếu với lịch sử vận hành. Nếu thay đổi thực tế hợp lệ và cần được ghi nhận, có thể áp dụng kế hoạch refresh-only:

```bash
terraform apply -refresh-only
```

Thao tác này cập nhật state theo dữ liệu đọc từ hạ tầng; nó không thay thế hạ tầng để khớp với cấu hình HCL. Sau đó, chạy một `terraform plan` thông thường để xem còn khác biệt nào giữa cấu hình mong muốn và hạ tầng hiện tại.

Nếu một thay đổi ngoài Terraform không được chấp nhận, không nên refresh-only rồi coi drift đã được xử lý. Hãy giữ cấu hình chuẩn và lập kế hoạch đưa hạ tầng trở lại trạng thái mong muốn sau khi đánh giá ảnh hưởng.

### 6.2. Import tài nguyên chưa được quản lý

Giả sử bucket đã tồn tại trên AWS nhưng chưa có trong state. Khai báo resource trong HCL:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
```

Với Terraform hỗ trợ import block (từ phiên bản 1.5), có thể khai báo việc import trong cấu hình:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-app-logs"
}
```

Sau đó xem kế hoạch:

```bash
terraform plan
```

Nếu kế hoạch cho thấy Terraform sẽ import đúng bucket và các thay đổi sau import đều được hiểu rõ, mới thực hiện `terraform apply` để ghi nhận ánh xạ. Có thể dùng lệnh `terraform import` theo cú pháp CLI trong những quy trình phù hợp, nhưng resource đích phải được khai báo và ID phải đúng theo yêu cầu của provider.

Import chỉ thiết lập liên kết giữa một đối tượng hiện có và một địa chỉ Terraform. Nó không tự động đảm bảo HCL đã mô tả chính xác mọi thuộc tính. Sau import, plan có thể đề xuất thay đổi cấu hình bucket; cần xem kỹ chính sách mã hóa, versioning, lifecycle, public access và các thiết lập bảo mật trước khi áp dụng.

### 6.3. Sửa ánh xạ địa chỉ sau khi refactor

Khi chuyển resource vào module hoặc đổi địa chỉ, state có thể còn lưu địa chỉ cũ. Với thay đổi có thể mô tả trong cấu hình, dùng `moved` block để Terraform hiểu đây là chuyển địa chỉ:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.app
}
```

Với thao tác một lần hoặc tình huống cần quản lý trực tiếp, `terraform state mv` có thể chuyển binding giữa hai địa chỉ. Luôn kiểm tra địa chỉ nguồn và đích, sau đó chạy plan để chắc chắn Terraform không định tạo mới hoặc xóa nhầm tài nguyên.

`terraform state rm` chỉ xóa binding khỏi state; nó không xóa đối tượng thật trên nền tảng. Nếu dùng lệnh này, Terraform sẽ không còn quản lý đối tượng đó cho đến khi được import lại. Không nhầm thao tác bỏ quản lý với thao tác destroy tài nguyên.

## 7. Quy trình ra quyết định theo loại sự cố

```mermaid
flowchart TD
    A[Phát hiện Terraform state bất thường] --> B[Dừng apply và bảo toàn bằng chứng]
    B --> C{Terraform đọc được state?}
    C -->|Không| D{Backend có version hoặc backup tốt?}
    D -->|Có| E[Khôi phục bản state đã xác minh]
    D -->|Không| F[Kiểm kê hạ tầng và chuẩn bị import]
    C -->|Có| G{Ánh xạ và thuộc tính có khớp?}
    G -->|Có| H[Kiểm tra plan và tiếp tục theo quy trình]
    G -->|Không| I[Phân loại drift, thiếu binding hay sai địa chỉ]
    I --> J[Refresh-only, import hoặc chuyển địa chỉ]
    E --> K[Plan và đối chiếu với hạ tầng]
    F --> L[Import từng tài nguyên vào đúng địa chỉ]
    J --> K
    L --> K
    K --> M{Plan có thay đổi ngoài dự kiến?}
    M -->|Có| N[Dừng và điều tra tiếp]
    M -->|Không| O[Rà soát độc lập và mới cho phép apply]
```

| Dấu hiệu | Hành động ưu tiên | Tránh làm |
|---|---|---|
| State không đọc được | Kiểm tra backend/quyền/kết nối, sau đó tìm phiên bản backup | Ghi đè state ngay bằng file bất kỳ |
| State rỗng hoặc không tìm thấy | Xác nhận key/workspace và tìm backup | Apply để Terraform tự tạo lại toàn bộ |
| Plan đề xuất tạo nhiều tài nguyên đã tồn tại | Dừng, xác minh state và ID thực tế | Chấp nhận plan chỉ vì lệnh plan thành công |
| Thuộc tính khác do thay đổi ngoài quy trình | Refresh-only để quan sát, quyết định chuẩn mong muốn | Refresh state rồi bỏ qua nguyên nhân drift |
| Resource có thật nhưng chưa được theo dõi | Khai báo HCL và import đúng địa chỉ | Tạo binding trùng cho cùng một đối tượng |
| Địa chỉ thay đổi do refactor | Moved block hoặc state mv | Xóa binding cũ rồi apply khi chưa xác minh |

## 8. Xác minh sau khi phục hồi

Không kết thúc phục hồi chỉ vì Terraform đọc được state. Cần chứng minh state đang đại diện cho đúng hạ tầng và plan không còn chứa thay đổi bất ngờ.

Thực hiện các kiểm tra sau:

1. Xác nhận workspace, backend, key, tài khoản và region đang dùng.
2. Dùng `terraform state list` để kiểm tra danh sách địa chỉ tài nguyên được quản lý.
3. Dùng `terraform state show` với các tài nguyên quan trọng để đối chiếu ID và thuộc tính nhận diện.
4. Kiểm tra trực tiếp trên nền tảng rằng các ID đó tồn tại và thuộc đúng môi trường.
5. Chạy `terraform plan` thông thường, đọc kỹ các thao tác create, update, replace và destroy.
6. Đảm bảo mọi thay đổi còn lại đều có lý do, được đánh giá tác động và có người rà soát.
7. Lưu bản state sau phục hồi, log, kế hoạch đã duyệt và biên bản nguyên nhân sự cố ở nơi được kiểm soát truy cập.

Một plan không có thay đổi (*no changes*) là tín hiệu tốt khi cấu hình đã phản ánh đúng hạ tầng, nhưng không thay thế việc kiểm tra các tài nguyên quan trọng ngoài Terraform. Provider có thể không đọc được mọi thuộc tính hoặc một số hệ thống có độ trễ nhất định.

## 9. Bảo vệ state để giảm nguy cơ tái diễn

State có thể chứa dữ liệu nhạy cảm, vì vậy cần áp dụng kiểm soát tương đương dữ liệu vận hành quan trọng:

- Dùng remote backend phù hợp cho nhóm, có mã hóa khi lưu trữ và truyền tải, phân quyền tối thiểu và cơ chế khóa state.
- Bật versioning hoặc snapshot, đặt thời hạn lưu trữ đủ để phục hồi sau khi phát hiện sự cố muộn.
- Giới hạn người và pipeline được phép ghi state; tránh nhiều quy trình cùng quản lý một workspace.
- Không commit file state hoặc backup state vào repository công khai. Không gửi state vào ticket, chat hoặc log không được bảo vệ.
- Dùng danh tính workload và secret manager; tránh lưu credential dài hạn trong HCL, biến đầu vào hoặc metadata máy.
- Kiểm tra backup định kỳ bằng quy trình khôi phục thử ở môi trường riêng, không thử trực tiếp trên workspace production.
- Ghi nhận backend, workspace, key, người thực hiện, thời gian và mã pipeline cho mỗi lần phục hồi.

Thuộc tính `sensitive = true` giúp hạn chế hiển thị một số giá trị trong output và giao diện dòng lệnh, nhưng không mã hóa dữ liệu trong state. Cần bảo vệ chính file state và bản sao lưu của nó.

## 10. Tình huống thực hành

Một nhóm vận hành có workspace `production` dùng remote backend. Sau một lần pipeline lỗi, lần chạy tiếp theo báo rằng state không tồn tại và plan đề xuất tạo mới một cụm máy ứng dụng, security group cùng database subnet. Trên cloud, các tài nguyên vẫn đang hoạt động. Nhóm cũng phát hiện một kỹ sư đã thay đổi thủ công một rule mạng trong cùng buổi.

Hãy xây dựng phương án xử lý theo các câu hỏi:

1. Những thao tác nào cần tạm dừng trước tiên? Làm sao xác nhận đúng workspace và backend key?
2. Cần kiểm tra những nguồn backup nào? Dùng thông tin nào để chọn bản state phù hợp?
3. Nếu tìm được state trước lần pipeline lỗi, cần đối chiếu lineage, serial, địa chỉ và ID ra sao?
4. Làm thế nào phân biệt việc state bị mất với việc chọn nhầm workspace hoặc backend key?
5. Sau khi phục hồi state, nên dùng plan hay refresh-only để đánh giá rule mạng đã thay đổi?
6. Những điều kiện nào phải đạt trước khi mở lại pipeline apply?

Một hướng xử lý hợp lý là khóa thay đổi qua pipeline, xác nhận đúng workspace/key và kiểm tra tiến trình đang giữ lock. Nhóm lấy bản state từ versioning, so sánh lineage/serial và đối chiếu ID các tài nguyên với cloud. Sau khi phục hồi state, nhóm chạy plan để xem ánh xạ và thay đổi dự kiến. Rule mạng thủ công được đánh giá riêng: nếu thay đổi được chấp nhận, dùng refresh-only để cập nhật state rồi cập nhật HCL cho nhất quán; nếu không, lập kế hoạch đưa rule về cấu hình mong muốn. Chỉ mở lại pipeline khi plan đã được rà soát và không còn đề xuất tạo mới hoặc thay thế cụm tài nguyên ngoài dự kiến.

## 11. Ghi nhớ

State hỏng, state mất và state không khớp hạ tầng là ba tình huống khác nhau, cần cách xử lý khác nhau. Hãy bảo toàn bằng chứng và bản sao lưu trước khi ghi state; xác định đúng backend và workspace; ưu tiên phục hồi bản backup đã xác minh; dùng refresh-only để quan sát và ghi nhận drift; dùng import khi cần khôi phục binding; và luôn rà soát plan trước khi cho phép Terraform thay đổi hạ tầng. `terraform state push -force`, `-lock=false` và việc chỉnh JSON thủ công không phải giải pháp phục hồi thông thường.
