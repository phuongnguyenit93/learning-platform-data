# Khôi phục bản state đã xác minh và kiểm tra lineage cùng serial

Trong chương **Sao lưu và khôi phục** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này hướng dẫn cách chọn và khôi phục một bản Terraform state đáng tin cậy. Trước khi thay thế state đang dùng, người vận hành cần xác nhận đúng backend và workspace, kiểm tra nguồn gốc bản sao, đối chiếu `lineage` và `serial`, rồi so sánh nội dung state với hạ tầng thực tế. Những bước này giúp tránh gắn nhầm state vào một môi trường khác hoặc làm Terraform hiểu sai quyền sở hữu tài nguyên.

Terraform state lưu ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng thực tế mà Terraform quản lý, cùng các thuộc tính cần thiết để lập kế hoạch thay đổi. State không phải bản sao lưu của máy ảo, cơ sở dữ liệu hay dữ liệu ứng dụng. Khôi phục state chỉ khôi phục thông tin quản lý của Terraform; thao tác đó không tự đưa hạ tầng về trạng thái cũ. Vì vậy, một bản state cũ chỉ an toàn khi người vận hành đã xác minh nó mô tả đúng những đối tượng đang tồn tại và hiểu các thay đổi đã xảy ra kể từ thời điểm bản sao được tạo.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của Terraform state trong việc theo dõi tài nguyên và phân biệt state với bản sao lưu dữ liệu hạ tầng.
- Xác định đúng backend, workspace và phạm vi môi trường trước khi khôi phục.
- Đọc và diễn giải `lineage` cùng `serial` trong state, hiểu ý nghĩa của các kiểm tra an toàn khi đẩy state.
- Đánh giá nguồn gốc, tính toàn vẹn và mức độ phù hợp của một bản sao state.
- Thực hiện quy trình khôi phục có kiểm soát, giữ lại bản state hiện tại và xác minh kết quả bằng plan.

## 1. State chứa gì và vì sao khôi phục cần thận trọng?

Trong mỗi lần làm việc, Terraform dùng state để biết một địa chỉ như `aws_instance.app` hoặc `kubernetes_namespace_v1.orders` đang đại diện cho đối tượng nào. State có thể chứa:

- Địa chỉ tài nguyên và module trong cấu hình Terraform.
- ID của đối tượng trên nền tảng đích, chẳng hạn ID instance, ARN, tên namespace hoặc định danh tài nguyên khác.
- Các thuộc tính đã đọc từ provider, thông tin phụ thuộc và dữ liệu đầu ra.
- Thông tin nội bộ về phiên bản định dạng state, lịch sử state và phiên bản Terraform đã ghi state.

State thường chứa dữ liệu nhạy cảm, kể cả những giá trị được đánh dấu `sensitive` trong cấu hình. Đánh dấu `sensitive` chủ yếu kiểm soát cách Terraform hiển thị giá trị trong đầu ra; nó không tự loại bỏ dữ liệu khỏi state. Vì vậy, file state và bản sao lưu phải được bảo vệ như một kho bí mật: mã hóa khi lưu và truyền, giới hạn quyền đọc, kiểm soát bản sao và tránh đưa vào Git, artifact công khai hoặc log CI.

| Thành phần | Vai trò | Khi khôi phục cần kiểm tra |
|---|---|---|
| Backend | Nơi Terraform đọc và ghi state, có thể kèm khóa và lịch sử phiên bản | Backend, bucket/container, key hoặc đường dẫn state có đúng môi trường không |
| Workspace | Phân tách các state theo workspace trong một cấu hình | Workspace hiện tại có đúng với bản sao được chọn không |
| Resource address | Định danh tài nguyên trong cấu hình Terraform | Địa chỉ có còn phù hợp với mã nguồn hiện tại không |
| Resource ID | Liên kết địa chỉ Terraform với đối tượng thật | Đối tượng có tồn tại và đúng tài nguyên dự kiến không |
| `lineage` | Nhận diện một dòng lịch sử state | Bản sao có thuộc cùng state lineage không |
| `serial` | Số thứ tự snapshot state trong cùng lineage | Bản sao có cũ hơn state hiện tại không và vì sao |

Khôi phục state khác với khôi phục dữ liệu ứng dụng. Ví dụ, nếu một cơ sở dữ liệu bị xóa, việc đưa state cũ trở lại có thể khiến Terraform nghĩ cơ sở dữ liệu vẫn được quản lý theo ánh xạ cũ, nhưng nó không tái tạo dữ liệu đã mất. Nếu một instance đã được thay thế sau thời điểm sao lưu, state cũ có thể vẫn trỏ tới ID của instance trước đó. Trong cả hai trường hợp, cần khôi phục tài nguyên hoặc dữ liệu theo quy trình riêng trước khi đồng bộ lại state.

## 2. Hiểu `lineage` và `serial`

Mỗi state có trường `lineage`, thường là một UUID được tạo khi một dòng state mới được khởi tạo. Các bản cập nhật tiếp nối cùng một lịch sử state giữ nguyên lineage. Trường này giúp Terraform phân biệt hai state có nội dung trông tương tự nhưng thực chất thuộc các lịch sử quản lý khác nhau.

Trường `serial` là số thứ tự của snapshot trong cùng lineage. Khi Terraform ghi một state mới, serial được tăng lên. Serial giúp phát hiện trường hợp một bản sao cũ sắp ghi đè state mới hơn. Nó không phải thời gian tạo bản sao, không phải số lần chạy `terraform apply`, và cũng không đại diện cho phiên bản của mã nguồn.

Ví dụ minh họa:

```json
{
  "version": 4,
  "terraform_version": "1.x",
  "serial": 42,
  "lineage": "8f4d2c10-7b63-4a8a-ae1b-0d1a2b3c4d5e"
}
```

Các giá trị trong ví dụ chỉ nhằm minh họa cấu trúc metadata. Không chỉnh sửa thủ công `lineage` hoặc `serial` để làm cho một bản sao có vẻ hợp lệ. Trường `version` trong ví dụ là phiên bản định dạng state; nó có ý nghĩa khác với `serial`.

### Diễn giải khi so sánh hai state

| Kết quả so sánh | Ý nghĩa có thể có | Hành động phù hợp |
|---|---|---|
| Cùng lineage, bản sao có serial thấp hơn | Bản sao thuộc cùng lịch sử nhưng cũ hơn snapshot hiện tại | Xác minh các thay đổi sau snapshot; chỉ khôi phục khi có lý do và kế hoạch rõ ràng |
| Cùng lineage, bản sao có serial cao hơn | Bản sao có thể chứa một snapshot mới hơn state đang được đọc | Kiểm tra nguồn và lịch sử; xác nhận đúng workspace và backend trước khi dùng |
| Khác lineage | Hai state thuộc các lịch sử khác nhau hoặc đã chọn nhầm môi trường/bản sao | Dừng khôi phục và điều tra nguồn gốc; không ép ghi đè chỉ để vượt kiểm tra |
| Cùng lineage, cùng serial | Hai bản sao có cùng số thứ tự trong một lịch sử | Vẫn phải so sánh nội dung, nguồn lưu và đối tượng thực tế; serial bằng nhau không chứng minh file giống hệt |

Khi dùng `terraform state push`, Terraform kiểm tra lineage và serial của state đích để ngăn ghi đè nhầm một state khác hoặc state mới hơn. Theo mặc định, lệnh từ chối state có lineage khác và từ chối bản sao có serial thấp hơn state đang lưu. Tùy chọn `-force` bỏ qua những kiểm tra an toàn này. Vì vậy, `-force` không phải cách xử lý thông thường cho lỗi push; nó chỉ có thể được cân nhắc trong một quy trình khôi phục có phê duyệt, sau khi đã lưu bản hiện tại và chứng minh được bản sao cần phục hồi.

## 3. Xác minh đúng bản sao trước khi khôi phục

Một bản state có JSON hợp lệ vẫn có thể là bản sao sai môi trường hoặc không còn mô tả đúng hạ tầng. Cần xác minh cả nguồn gốc lẫn nội dung.

### Xác nhận đích khôi phục

Trước tiên, kiểm tra cấu hình root module, backend, workspace và thông tin tài khoản hoặc project của provider. Trong một tổ chức có nhiều tài khoản, vùng và cluster, cần đối chiếu cả provider alias và các biến môi trường được pipeline truyền vào. Không dựa riêng vào tên workspace vì tên đó không chứng minh backend key, tài khoản cloud hoặc cluster đang được chọn là đúng.

Các lệnh chỉ đọc có thể hỗ trợ kiểm tra:

```bash
terraform workspace show
terraform state pull
```

`terraform workspace show` hiển thị workspace đang chọn. `terraform state pull` đọc state hiện tại từ backend đang cấu hình và in nội dung state ra đầu ra chuẩn. Nếu lưu kết quả ra file để giữ bản trước khôi phục, hãy đặt file trong vùng lưu trữ hạn chế quyền truy cập vì nội dung có thể chứa bí mật. Không gửi nội dung state vào ticket, chat hoặc log thông thường.

Nếu workspace hoặc backend không đúng, dừng lại và sửa lựa chọn môi trường theo quy trình vận hành trước khi tiếp tục. Không dùng bản sao state để thử đoán backend key hay workspace.

### Xác minh nguồn và thời điểm của bản sao

Ưu tiên bản sao đến từ lịch sử phiên bản của backend, hệ thống backup được kiểm soát hoặc một quy trình export đã ghi nhận rõ nguồn. Đối chiếu:

- Backend, key hoặc đường dẫn state và workspace mà bản sao đại diện.
- Thời điểm tạo, người hoặc pipeline tạo bản sao, lý do tạo và mã lần triển khai liên quan.
- `lineage`, `serial`, phiên bản định dạng state và phiên bản Terraform đã ghi snapshot.
- Kích thước file, checksum nếu hệ thống backup cung cấp, và kết quả kiểm tra tính toàn vẹn.
- Nhật ký thay đổi, plan đã lưu, lịch sử pipeline và các thay đổi hạ tầng sau thời điểm snapshot.

Thời gian lưu file chỉ là một dấu hiệu, không đủ để kết luận đó là bản mới nhất hoặc bản đúng. Một bản sao được tạo sau có thể đã chứa trạng thái sai do thao tác nhầm. Ngược lại, bản sao cũ hơn có thể là bản cuối cùng được xác minh tốt trước khi state bị hỏng. Cần kết hợp metadata với lịch sử thay đổi và trạng thái tài nguyên thực tế.

### Kiểm tra nội dung và ánh xạ tài nguyên

Đọc metadata của bản sao trong môi trường bảo mật và kiểm tra danh sách địa chỉ, module, ID đối tượng cùng các thuộc tính quan trọng. Đối chiếu những đối tượng có rủi ro cao như database, volume, network, IAM role, Kubernetes cluster và tài nguyên có tên hoặc ID dễ nhầm giữa môi trường. Xác minh một số ID bằng API đọc của nền tảng đích hoặc công cụ vận hành phù hợp.

Nếu state có địa chỉ không còn trong mã nguồn, hãy xác định đó là tài nguyên đã bị bỏ quản lý có chủ đích, thay đổi module, hay dấu hiệu chọn nhầm bản sao. Nếu mã nguồn có tài nguyên mới hơn snapshot, xác định tài nguyên đó đã được tạo thật chưa và có được một state khác quản lý không. Không tự xóa hoặc sửa các mục trong file JSON để làm cho danh sách trông khớp.

Nếu lineage khác với state hiện tại, hãy dừng. Có thể đã chọn state của workspace khác, backend khác, một lần khởi tạo mới hoặc một bản sao thuộc dự án khác. Chỉ tiếp tục sau khi nguồn gốc được làm rõ và quy trình chuyển state phù hợp đã được chọn.

## 4. Quy trình khôi phục có kiểm soát

Khôi phục là thay đổi có ảnh hưởng lớn vì mọi lần plan/apply sau đó sẽ dựa trên state vừa phục hồi. Thực hiện theo trình tự sau:

1. **Dừng các writer.** Tạm dừng pipeline và thao tác Terraform của người vận hành đang có thể ghi vào cùng state. Xác nhận không có apply, refresh hoặc thao tác state đang chạy. Dùng cơ chế khóa của backend; không vô hiệu hóa khóa chỉ để lệnh chạy tiếp.
2. **Xác nhận môi trường.** Kiểm tra root module, backend, key, workspace, tài khoản/project, vùng và provider alias. Ghi nhận đích dự kiến trong biên bản thay đổi.
3. **Giữ bản hiện tại.** Nếu state hiện tại còn đọc được, xuất một bản sao riêng trước khi thay thế. Nếu state không đọc được, giữ nguyên phiên bản backend hiện tại và metadata phục vụ điều tra. Bảo vệ bản sao này như dữ liệu bí mật.
4. **Chọn bản sao đã xác minh.** Kiểm tra nguồn, checksum nếu có, lineage, serial, danh sách tài nguyên và đối chiếu các thay đổi sau thời điểm snapshot. Xác định rõ tài nguyên nào có thể đã được tạo, thay thế hoặc xóa kể từ đó.
5. **Chọn cách phục hồi phù hợp với backend.** Nếu backend có lịch sử phiên bản, dùng quy trình phục hồi phiên bản được hỗ trợ và bảo đảm mọi writer vẫn bị tạm dừng. Với remote backend, có thể dùng `terraform state push` để đẩy một file state đã xác minh; lệnh này dùng kiểm tra lineage/serial và cơ chế khóa của backend theo mặc định. Không thay trực tiếp object state khi các tiến trình khác còn hoạt động.
6. **Chỉ xử lý kiểm tra bị từ chối sau khi điều tra.** Nếu Terraform báo lineage khác hoặc serial đích cao hơn, dừng và xác minh lại. Không thêm `-force` theo phản xạ. Chỉ dùng cơ chế vượt kiểm tra nếu đã chứng minh bản sao là state cần phục hồi, lưu được bản hiện tại, có người chịu trách nhiệm phê duyệt và có phương án quay lại.
7. **Đọc lại state sau phục hồi.** Lấy state từ đúng backend/workspace, xác nhận lineage và serial đúng với bản sao đã chọn, đồng thời kiểm tra địa chỉ và ID của các tài nguyên quan trọng.
8. **Kiểm tra plan trước khi mở lại triển khai.** Chạy plan ở chế độ refresh-only để xem khác biệt giữa state và hạ tầng thực tế, sau đó chạy plan thông thường để so sánh với cấu hình hiện tại. Điều tra mọi đề xuất tạo, xóa hoặc thay thế ngoài dự kiến. Chưa apply cho tới khi các khác biệt được giải thích và kế hoạch được xem xét.
9. **Mở lại pipeline có kiểm soát.** Ghi nhận snapshot đã phục hồi, kết quả xác minh và người phê duyệt. Chỉ cho phép một luồng triển khai ghi state trong thời điểm chuyển tiếp; sau đó khôi phục lịch chạy bình thường.

Ví dụ lệnh đẩy bản sao đã xác minh tới remote backend:

```bash
terraform state push ./verified-state.tfstate
```

Chỉ chạy lệnh sau khi xác nhận đúng backend và workspace, tạm dừng các writer, bảo vệ bản state hiện tại và hoàn tất việc xác minh file đầu vào. `terraform state push` không phải lệnh để khôi phục dữ liệu ứng dụng hoặc đưa tài nguyên cloud về phiên bản cũ.

Với backend hỗ trợ versioning, phục hồi phiên bản ở tầng backend có thể là lựa chọn phù hợp hơn. Tuy nhiên, thao tác trực tiếp trên object lưu state có thể bỏ qua khóa mà Terraform thường sử dụng. Vì thế cần tạm dừng mọi writer và làm theo hướng dẫn phục hồi của backend, sau đó đọc lại state bằng Terraform để xác minh. Không để việc phục hồi phiên bản làm mất lịch sử các phiên bản state trước đó.

## 5. Xác minh sau khi khôi phục

Việc lệnh phục hồi kết thúc thành công chỉ chứng minh thao tác ghi đã hoàn tất. Chưa thể kết luận state đã an toàn để tiếp tục apply. Cần xác minh độc lập theo ba lớp.

### Xác minh metadata và nội dung state

Đọc lại state từ đúng backend và workspace. So sánh lineage với bản sao đã chọn; kiểm tra serial phản ánh snapshot dự kiến và không bị chỉnh sửa thủ công. Xác nhận các địa chỉ quan trọng vẫn ánh xạ tới đúng ID đối tượng. Có thể dùng các lệnh đọc state như:

```bash
terraform state list
terraform state show 'aws_instance.app'
```

`terraform state list` liệt kê các địa chỉ đang có trong state hiện hành; `terraform state show` hiển thị chi tiết một địa chỉ. Các đầu ra có thể chứa thuộc tính nhạy cảm, vì vậy chỉ thực hiện trong terminal được kiểm soát và không lưu log công khai. Thay địa chỉ ví dụ bằng địa chỉ thực tế của cấu hình.

### So sánh state với hạ tầng thực tế

Plan ở chế độ refresh-only giúp Terraform đọc trạng thái hiện tại từ provider và cho biết những cập nhật state nào cần thiết để phản ánh hạ tầng đang tồn tại. Xem kỹ các tài nguyên bị đánh dấu không còn tồn tại, các ID thay đổi và thuộc tính có khác biệt. Không tự động áp dụng refresh-only plan nếu chưa xác minh nguyên nhân; một lần refresh có thể cập nhật state theo hạ tầng hiện tại và làm mất dấu ánh xạ mà nhóm đang cần điều tra.

Tiếp theo, chạy một plan thông thường để so sánh state đã phục hồi với cấu hình mong muốn. Đọc kỹ các thao tác `create`, `update`, `delete` và `replace`. Một loạt thao tác tạo mới có thể cho thấy state đang thiếu tài nguyên thật; một loạt thao tác xóa hoặc thay thế có thể cho thấy ID hoặc thuộc tính trong state không khớp. Dừng triển khai nếu plan có tác động chưa giải thích được.

### Xác minh quyền sở hữu và quan hệ phụ thuộc

Kiểm tra tài nguyên quan trọng bằng API đọc của nền tảng đích, dashboard vận hành hoặc công cụ quan sát phù hợp. Xác nhận Terraform đang quản lý đúng tài nguyên và không có state khác cùng nhận quyền quản lý một đối tượng. Kiểm tra các quan hệ phụ thuộc như instance và volume, cluster và node pool, database và subnet, hoặc namespace và tài nguyên Kubernetes liên quan.

Nếu một đối tượng thực tế đã tồn tại nhưng không có trong state phục hồi, cần đánh giá quy trình import có kiểm soát thay vì tạo mới. Nếu state trỏ tới một đối tượng không còn tồn tại, xác minh lịch sử xóa và tác động trước khi để Terraform tạo lại hoặc bỏ mục đó. Mỗi tài nguyên nên có một nguồn quản lý rõ ràng để tránh hai state hoặc hai công cụ cùng thao tác lên một đối tượng.

## 6. Ví dụ tình huống: bản sao có serial thấp hơn

Giả sử state đang lưu ở backend có `lineage` là `L` và `serial` là `58`. Nhóm tìm thấy một snapshot được tạo trước một sự cố, cũng có lineage `L` nhưng serial là `54`. Snapshot này có vẻ là bản cuối cùng trước khi một lần ghi state lỗi xảy ra.

Không thể kết luận snapshot 54 an toàn chỉ vì lineage khớp. Nhóm cần tìm hiểu bốn lần ghi state tiếp theo đã phản ánh những gì: tài nguyên nào được tạo, cập nhật, thay thế hoặc xóa; pipeline nào đã chạy; và hạ tầng thực tế hiện đang chứa những ID nào. Nếu các thay đổi sau serial 54 chỉ là cập nhật state có thể tái đồng bộ an toàn, việc phục hồi có thể phù hợp. Nếu sau đó nhóm đã tạo một database hoặc thay thế một volume, snapshot 54 có thể không còn mô tả đúng tài nguyên đang chạy.

Khi đẩy snapshot 54 bằng `terraform state push`, Terraform có thể từ chối vì state đích có serial cao hơn. Đây là tín hiệu bảo vệ cần được điều tra. Nhóm lưu bản state serial 58, tạm dừng các writer, xác minh nội dung snapshot 54 và lập kế hoạch xử lý những thay đổi phát sinh sau snapshot. Chỉ sau khi quy trình phục hồi được phê duyệt mới chọn cách ghi lại state. Nếu lineage của snapshot là `M` thay vì `L`, nhóm phải dừng để xác định vì sao hai lịch sử state khác nhau; không dùng `-force` để che khuất sự không nhất quán đó.

Sau phục hồi, nhóm đọc lại state, kiểm tra các ID quan trọng, chạy refresh-only plan và plan thông thường. Chỉ khi các đề xuất thay đổi khớp với tình trạng hạ tầng và cấu hình đã được giải thích, nhóm mới mở lại pipeline apply.

## 7. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| Terraform báo lineage không khớp | Chọn nhầm state, workspace, backend hoặc một state mới được khởi tạo độc lập | Dừng thao tác; xác minh nguồn gốc và đích state |
| Terraform báo state đích có serial cao hơn | Bản sao đầu vào cũ hơn state hiện tại | So sánh lịch sử thay đổi và nội dung; chỉ phục hồi khi có quyết định rollback rõ ràng |
| State push bị từ chối do đang có khóa | Một tiến trình khác đang giữ lock hoặc lock chưa được giải phóng | Xác minh tiến trình sở hữu lock; không dùng `-lock=false` để vượt qua |
| State được khôi phục nhưng plan đề xuất tạo lại nhiều tài nguyên | State thiếu địa chỉ hoặc ID không khớp với hạ tầng | Dừng apply; đối chiếu tài nguyên thực tế, backend và bản sao đã chọn |
| Plan đề xuất xóa hoặc thay thế tài nguyên quan trọng | Snapshot cũ, khác cấu hình hoặc tài nguyên đã bị thay thế ngoài Terraform | Xác minh ID và lịch sử thay đổi; không chấp nhận plan cho tới khi hiểu tác động |
| Không đọc được file state | File bị hỏng, không đầy đủ, sai định dạng hoặc bị cắt khi sao chép | Lấy lại bản sao từ nguồn có kiểm chứng; xác minh checksum và định dạng |
| State đã khôi phục nhưng không biết ai đã thay đổi | Thiếu lịch sử backup, log pipeline hoặc audit | Giữ nguyên bằng chứng, đối chiếu version history và log; bổ sung quy trình ghi nhận lần sau |

Không chỉnh trực tiếp JSON state để sửa lineage, serial, resource ID hoặc thuộc tính. Khi chỉ một tài nguyên bị lệch, các thao tác state có phạm vi hẹp như import hoặc move có thể phù hợp hơn việc thay toàn bộ state, nhưng cần được lập kế hoạch và xem xét riêng. Nếu nguyên nhân là backend hoặc workspace sai, hãy sửa đích vận hành trước khi thử phục hồi lần nữa.

## 8. Hồ sơ khôi phục và phòng ngừa tái diễn

Mỗi lần khôi phục nên có một hồ sơ ngắn, đủ để người khác tái dựng quyết định:

- Môi trường, root module, backend, state key và workspace được phục hồi.
- Nguồn bản sao, thời điểm tạo, checksum nếu có, lineage và serial.
- Lineage và serial của state trước khôi phục, cùng vị trí lưu bản sao dự phòng của state đó.
- Sự cố dẫn đến khôi phục và các thay đổi hạ tầng phát sinh sau snapshot.
- Phương thức phục hồi, trạng thái khóa, người thực hiện và người phê duyệt.
- Kết quả đọc lại state, refresh-only plan, plan thông thường và các kiểm tra tài nguyên thực tế.
- Các hành động tiếp theo, bao gồm import hoặc đồng bộ có kiểm soát nếu còn tài nguyên chưa được ánh xạ.

Để giảm khả năng phải phục hồi khẩn cấp, hãy bật versioning hoặc cơ chế lưu nhiều phiên bản ở backend nếu được hỗ trợ, thiết lập retention phù hợp, mã hóa state và giới hạn quyền đọc. Tạo bản sao trước các thao tác state có rủi ro, kiểm tra khả năng phục hồi định kỳ và ghi nhận lineage/serial trong hồ sơ vận hành. Kiểm thử quy trình phục hồi trong môi trường cô lập để nhóm hiểu cách khóa, chọn phiên bản và xác minh plan trước khi gặp sự cố production.

## 9. Tự kiểm tra

1. `lineage` giúp phân biệt điều gì giữa hai file state?
2. Vì sao `serial` thấp hơn không tự động chứng minh một bản sao là sai, nhưng vẫn cần điều tra trước khi khôi phục?
3. Khi `terraform state push` từ chối vì lineage khác, cần xác minh những thông tin nào trước khi quyết định bước tiếp theo?
4. Vì sao phải lưu bản state hiện tại trước khi phục hồi một snapshot cũ?
5. Sau khi khôi phục, plan ở chế độ refresh-only và plan thông thường giúp phát hiện những loại sai lệch nào?

Khôi phục Terraform state là quyết định về quyền sở hữu và ánh xạ tài nguyên. Hãy xác minh backend, workspace, nguồn snapshot, lineage, serial và các ID thực tế trước khi ghi state. Sau khi khôi phục, đọc lại state và xem xét plan cho tới khi mọi thay đổi đều có lời giải thích rõ ràng.
