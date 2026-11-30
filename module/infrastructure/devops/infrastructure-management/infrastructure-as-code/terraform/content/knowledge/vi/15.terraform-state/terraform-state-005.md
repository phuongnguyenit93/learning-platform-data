# Hiểu lineage, serial và vai trò nhận diện phiên bản state

## 1. Vì sao Terraform cần nhận diện state?

Terraform state lưu ánh xạ giữa địa chỉ resource trong cấu hình và đối tượng thực tế mà provider quản lý. Ngoài thông tin tài nguyên, state còn chứa metadata giúp Terraform nhận biết snapshot state thuộc về dòng state nào và snapshot đó mới đến mức nào.

Hai trường quan trọng là `lineage` và `serial`:

- `lineage` nhận diện danh tính của một dòng state. Nó giúp Terraform phân biệt state thuộc cùng một lịch sử quản lý với một state hoàn toàn khác.
- `serial` biểu thị số thứ tự của snapshot trong cùng dòng state. Nó giúp Terraform nhận biết một bản state có thể đã cũ so với bản đang lưu ở backend.

Hai trường này hỗ trợ bảo vệ state khi Terraform đọc, ghi hoặc khi người vận hành thực hiện thao tác quản trị state. Chúng đặc biệt quan trọng khi khôi phục backup, di chuyển backend, làm việc với bản state tải xuống hoặc xử lý sự cố ghi state.

`lineage` và `serial` không phải tên workspace, không phải mã định danh của từng resource và cũng không thay thế cơ chế khóa state. Muốn thao tác an toàn, cần hiểu đúng vai trò của từng trường và kết hợp chúng với state locking, backup, quyền truy cập backend và quy trình review.

## 2. Cấu trúc metadata trong state snapshot

State được lưu dưới dạng JSON. Một snapshot có thể chứa các trường cấp cao như `version`, `terraform_version`, `serial`, `lineage`, `outputs` và `resources`.

Ví dụ rút gọn mang tính minh họa:

```json
{
  "version": 4,
  "terraform_version": "1.9.8",
  "serial": 12,
  "lineage": "a1b2c3d4-1111-4444-8888-123456789abc",
  "outputs": {},
  "resources": []
}
```

Trong ví dụ:

- `version` là phiên bản định dạng state mà Terraform sử dụng để đọc cấu trúc tệp.
- `terraform_version` ghi nhận phiên bản Terraform đã ghi snapshot.
- `serial` là số thứ tự của snapshot trong dòng state.
- `lineage` là mã nhận diện dòng state.
- `outputs` và `resources` lưu các giá trị output và thông tin resource instance.

Đây là ví dụ tối giản để giải thích metadata, không phải một state file hoàn chỉnh dùng cho triển khai. State thật có thể chứa nhiều trường, thông tin provider, resource instance, dependencies, outputs và dữ liệu nhạy cảm.

Không nhầm `version` với `serial`: `version` mô tả định dạng dữ liệu state, còn `serial` theo dõi thứ tự các snapshot trong cùng lineage. Tương tự, `terraform_version` cho biết phiên bản CLI ghi state, không phải số thứ tự snapshot.

## 3. Lineage: danh tính của một dòng state

`lineage` là một định danh duy nhất được tạo khi một state mới được khởi tạo. Khi state tiếp tục được cập nhật, lineage thường được giữ nguyên để Terraform nhận biết các snapshot mới vẫn thuộc cùng một lịch sử quản lý.

Có thể hình dung lineage như mã định danh của sổ theo dõi hạ tầng. Các snapshot nối tiếp nhau trong cùng một lịch sử giữ cùng lineage, dù nội dung tài nguyên và serial thay đổi.

Ví dụ minh họa:

| Snapshot | Lineage | Serial | Ý nghĩa |
| --- | --- | ---: | --- |
| State ban đầu | `a1b2...` | 1 | Dòng state được tạo |
| Sau lần apply tiếp theo | `a1b2...` | 2 | Cùng dòng state, snapshot mới hơn |
| Sau một lần cập nhật khác | `a1b2...` | 3 | Cùng dòng state, tiếp tục được cập nhật |
| Một state độc lập mới | `f9e8...` | 1 | Dòng state khác, không phải lịch sử của state trên |

Các giá trị rút gọn trong bảng chỉ để minh họa. Lineage không mang ý nghĩa môi trường như `dev` hay `prod`; tên workspace và cấu hình backend được quản lý ở các lớp khác.

### 3.1. Vì sao lineage quan trọng khi push state?

Giả sử một kỹ sư tải state của môi trường kiểm thử về máy, sau đó vô tình chuẩn bị đẩy nó lên backend của môi trường sản xuất. Hai state có thể có cấu trúc tương tự và cùng chứa resource type, nhưng nếu chúng được khởi tạo độc lập thì lineage sẽ khác nhau.

Khi dùng `terraform state push`, Terraform kiểm tra lineage để tránh ghi một state thuộc dòng lịch sử khác vào đích. Nếu lineage không khớp, Terraform thường từ chối thao tác để bảo vệ state đang có.

Kiểm tra lineage vì vậy giúp phát hiện nhầm lẫn giữa các state độc lập, chẳng hạn nhầm backend, workspace hoặc tệp state. Không nên bỏ qua cảnh báo lineage chỉ vì tên resource trong hai state có vẻ giống nhau.

### 3.2. Lineage được giữ khi nào?

Trong quá trình cập nhật thông thường, Terraform tiếp tục sử dụng lineage của state hiện tại. Khi di chuyển state sang backend khác theo quy trình migration, mục tiêu là chuyển tiếp cùng state và lịch sử quản lý của nó, không tạo một lịch sử tài nguyên độc lập mới.

Ngược lại, khi tạo một state mới độc lập, Terraform sinh lineage mới. Sao chép thủ công một tệp state không tự tạo lineage mới; bản sao vẫn mang metadata của state nguồn. Vì vậy, không nên coi việc copy file là cách tạo state độc lập an toàn.

## 4. Serial: số thứ tự của snapshot state

`serial` là số nguyên tăng dần trong một lineage khi Terraform ghi các snapshot state mới. Nó cho biết snapshot nào mới hơn trong cùng dòng state.

Ví dụ:

```text
lineage = a1b2c3d4-...
serial  = 21
```

Sau một thao tác làm state được cập nhật thành công, snapshot tiếp theo có thể có:

```text
lineage = a1b2c3d4-...
serial  = 22
```

Lineage không đổi vì đây vẫn là cùng dòng state; serial tăng vì đã có snapshot mới. Terraform dùng thông tin này để phát hiện một bản state cũ có nguy cơ ghi đè snapshot mới hơn.

### 4.1. Serial không phải số lần chạy plan

Chạy `terraform plan` không có nghĩa state luôn được ghi một snapshot mới. Plan chủ yếu tính toán thay đổi dự kiến; serial phản ánh phiên bản snapshot state được ghi, không phải bộ đếm số lần chạy lệnh CLI.

Do đó, không thể suy ra số lần plan, số lần apply hoặc số lần người dùng đăng nhập chỉ từ serial. Nó cũng không phải một bộ đếm toàn cục giữa các workspace hay giữa các lineage khác nhau.

### 4.2. Chỉ so sánh serial trong cùng lineage

Serial có ý nghĩa khi so sánh các snapshot thuộc cùng một lineage. Ví dụ, serial 25 của lineage A không tự động mới hơn serial 10 của lineage B. Hai state độc lập có lịch sử riêng nên số thứ tự không thể dùng để xếp hạng chéo.

Khi đánh giá một tệp state, hãy xem lineage trước rồi mới xem serial. Nếu lineage khác nhau, cần xác định đúng state đích trước khi cân nhắc số thứ tự.

## 5. Lineage và serial phối hợp bảo vệ state

Hai trường giải quyết hai loại rủi ro khác nhau:

| Trường | Câu hỏi | Rủi ro giúp phát hiện |
| --- | --- | --- |
| `lineage` | Bản state này thuộc dòng lịch sử nào? | Đẩy nhầm state của một môi trường hoặc state độc lập khác vào backend đích |
| `serial` | Snapshot này mới đến mức nào trong dòng state đó? | Ghi đè state hiện tại bằng một bản snapshot cũ hơn |

Khi Terraform nhận một state cần ghi, metadata giúp xác định state đó có cùng lineage với state đích hay không và snapshot có bị cũ so với state đang lưu hay không. Các kiểm tra này đặc biệt quan trọng trong thao tác thủ công như `terraform state push`.

Ví dụ minh họa:

| State đích | State chuẩn bị push | Đánh giá |
| --- | --- | --- |
| Lineage A, serial 15 | Lineage A, serial 14 | Cùng lineage nhưng bản chuẩn bị push cũ hơn; có nguy cơ ghi đè snapshot mới |
| Lineage A, serial 15 | Lineage B, serial 3 | Khác lineage; có khả năng chọn nhầm state đích |
| Lineage A, serial 15 | Lineage A, serial 16 | Cùng lineage, snapshot có serial cao hơn; vẫn cần xác minh nguồn gốc và trạng thái trước khi ghi |

Serial cao hơn không tự chứng minh nội dung đúng hoặc an toàn. Một bản state có thể bị tạo sai, chỉnh sửa thủ công hoặc xuất phát từ quy trình không hợp lệ. Lineage và serial là metadata bảo vệ tính liên tục và thứ tự, không phải chữ ký mật mã xác nhận tính toàn vẹn nội dung.

## 6. Quan sát lineage và serial qua state pull

`terraform state pull` đọc state hiện tại từ backend hoặc state đang được Terraform sử dụng và in nội dung ra stdout. Có thể chuyển đầu ra vào một tệp riêng để kiểm tra hoặc lưu bản sao theo quy trình bảo mật:

```bash
terraform state pull > state-backup.json
```

Sau đó có thể xem riêng metadata bằng `jq`:

```bash
jq '{lineage: .lineage, serial: .serial, format_version: .version, terraform_version: .terraform_version}' state-backup.json
```

Kết quả có dạng:

```json
{
  "lineage": "a1b2c3d4-1111-4444-8888-123456789abc",
  "serial": 22,
  "format_version": 4,
  "terraform_version": "1.9.8"
}
```

Lệnh `state pull` là thao tác đọc; nó không tự ghi state trở lại backend. Tuy nhiên, tệp được lưu có thể chứa giá trị nhạy cảm như mật khẩu, token, địa chỉ nội bộ hoặc dữ liệu output. Cần giới hạn quyền đọc, không commit vào repository và lưu trữ theo chính sách bảo vệ state.

Trước khi pull, xác nhận đúng thư mục root module, backend và workspace. Nếu chọn nhầm workspace, bạn có thể đang đọc một state hoàn toàn khác dù lệnh chạy thành công.

## 7. Vai trò của state push và kiểm tra an toàn

`terraform state push` là lệnh quản trị có thể ghi một state file cục bộ vào backend đích. Đây là thao tác nhạy cảm vì có thể thay đổi cách Terraform nhận diện tài nguyên đang quản lý.

Ví dụ cú pháp:

```bash
terraform state push state-backup.json
```

Trước khi sử dụng, cần hiểu các kiểm tra bảo vệ của Terraform:

- Terraform kiểm tra lineage để tránh ghi state từ một dòng lịch sử khác.
- Terraform kiểm tra serial để ngăn bản state cũ ghi đè snapshot mới hơn trong cùng lineage.
- Nếu phát hiện không an toàn, Terraform từ chối thao tác và yêu cầu người vận hành xử lý nguyên nhân.
- Tùy chọn `-force` có thể bỏ qua một số kiểm tra bảo vệ quan trọng; chỉ sử dụng trong quy trình khôi phục có kiểm soát khi đã xác minh chính xác state nguồn và đích.

Không dùng `-force` để làm biến mất lỗi lineage hoặc serial. Cảnh báo thường cho biết cần dừng lại và xác minh backend, workspace, backup, lineage, serial và lịch sử thao tác.

Nếu thực sự phải khôi phục một snapshot cũ, cần xác định các thay đổi đã xảy ra sau snapshot đó và đánh giá nguy cơ Terraform tạo lại, quên quản lý hoặc hủy nhầm tài nguyên. Việc đẩy một state cũ không tự đảo ngược thay đổi ngoài cloud; nó chỉ thay đổi dữ liệu Terraform dùng để quản lý tài nguyên.

## 8. Phân biệt lineage/serial với state locking

Lineage và serial không thay thế state locking. Hai cơ chế bảo vệ các vấn đề khác nhau:

| Cơ chế | Bảo vệ điều gì? | Khi nào phát huy tác dụng? |
| --- | --- | --- |
| Lineage | Nhận diện dòng state đúng | Khi so sánh state nguồn với state đích |
| Serial | Nhận diện snapshot cũ/mới trong cùng lineage | Khi ghi state và phát hiện bản cũ có thể ghi đè bản mới |
| State locking | Ngăn nhiều thao tác ghi đồng thời lên cùng state | Trong các thao tác Terraform cần khóa backend |
| Backend versioning/backup | Giữ lại các phiên bản hoặc bản sao để phục hồi | Khi cần khôi phục sau lỗi hoặc thao tác ngoài ý muốn |

State locking thường được backend hỗ trợ để bảo đảm chỉ một tiến trình ghi state tại một thời điểm. Khi một thao tác Terraform giữ khóa, tiến trình khác cần chờ hoặc bị từ chối tùy backend và cấu hình.

Serial và lineage hỗ trợ phát hiện state không phù hợp, nhưng không ngăn mọi cuộc đua nếu backend không có locking hoặc người vận hành thao tác trực tiếp ngoài cơ chế khóa. Cần dùng backend có hỗ trợ locking phù hợp, không tắt khóa chỉ để vượt qua lỗi chờ.

## 9. Phân biệt serial với versioning của backend

Một số backend lưu lịch sử phiên bản của đối tượng state ở tầng lưu trữ. Ví dụ, object storage có thể cấp version ID cho mỗi lần ghi object. Đây là cơ chế versioning của hệ thống lưu trữ, khác với trường `serial` bên trong state.

| Khái niệm | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `serial` trong state | Metadata Terraform | Số thứ tự snapshot trong cùng lineage |
| `lineage` trong state | Metadata Terraform | Danh tính dòng state |
| Object version ID | Hệ thống lưu trữ backend | Định danh phiên bản đối tượng được lưu bởi dịch vụ storage |
| Backup snapshot | Quy trình vận hành | Bản sao được lưu để khôi phục theo chính sách |

Một object version mới ở storage không nhất thiết tương ứng với serial tăng đúng một đơn vị trong mọi tình huống vận hành. Không dùng object version ID thay cho lineage/serial và không dùng serial để truy vấn trực tiếp lịch sử versioning của backend.

Versioning ở backend là một lớp bảo vệ hữu ích, nhưng vẫn cần quản lý quyền truy cập, retention và quy trình khôi phục. Bản backup cũng phải được bảo vệ vì state có thể chứa bí mật.

## 10. Xử lý khi lineage hoặc serial không khớp

Khi `terraform state push` từ chối thao tác vì lineage hoặc serial, hãy coi đó là tín hiệu cần điều tra. Quy trình an toàn có thể gồm:

1. Dừng thao tác ghi state và không thêm `-force` để thử lại ngay.
2. Xác nhận root module, backend, workspace và tài khoản đang được chọn.
3. Đọc metadata của state đích bằng quy trình được phép; ghi lại lineage và serial.
4. Kiểm tra metadata của tệp state nguồn hoặc backup.
5. Nếu lineage khác nhau, xác minh có đang nhầm state hoặc nhầm môi trường hay không.
6. Nếu serial nguồn thấp hơn serial đích, xác định những thao tác đã cập nhật state sau thời điểm backup.
7. Đối chiếu tài nguyên trong state với hạ tầng thực tế và lịch sử apply.
8. Tạo bản sao an toàn của state hiện tại trước mọi thao tác phục hồi.
9. Chọn phương án phục hồi hoặc migration có kiểm soát, sau đó chạy plan để xem tác động.

Không nên chỉnh sửa trực tiếp lineage hoặc serial trong JSON chỉ để vượt qua kiểm tra. Việc thay metadata không sửa được nội dung tài nguyên, quan hệ phụ thuộc hoặc sai lệch giữa state với hạ tầng.

## 11. Khôi phục state cũ: rủi ro và nguyên tắc

Khôi phục state cũ có thể cần thiết khi snapshot hiện tại bị hỏng hoặc một thao tác state đã gây sai lệch. Tuy nhiên, state cũ không chứa các thay đổi được ghi sau thời điểm backup.

Ví dụ:

- Snapshot serial 10 được lưu làm backup.
- Terraform apply thành công và state hiện tại tiến đến serial 11.
- Một thao tác khác tiếp tục cập nhật state lên serial 12.
- Người vận hành lấy backup serial 10 và cố push lên backend.

Terraform có thể từ chối vì serial của bản backup thấp hơn state đích. Cảnh báo này giúp tránh mất thông tin của các thay đổi đã được ghi ở serial 11 và 12.

Nếu buộc phải khôi phục, trước tiên cần xác định các resource đã được tạo, thay đổi hoặc xóa sau serial 10. State cũ có thể không còn biết đến các resource mới; ngược lại, nó có thể vẫn ghi nhận resource đã bị xóa. Kết quả plan sau khi phục hồi có thể đề xuất tạo lại hoặc xóa tài nguyên ngoài dự kiến.

Khôi phục state không phải rollback hạ tầng. Nó chỉ khôi phục dữ liệu quản lý của Terraform. Nếu cần rollback cấu hình hoặc tài nguyên cloud, phải lập kế hoạch riêng và đánh giá tác động của các thao tác thực tế.

## 12. Di chuyển backend và giữ tính liên tục của state

Khi chuyển state từ backend này sang backend khác, mục tiêu là giữ nguyên dòng state đang quản lý để Terraform tiếp tục nhận diện các resource instance. Quy trình migration cần xác nhận đúng nguồn, đúng đích và giữ lại bản backup trước khi chuyển.

Ví dụ khởi tạo lại backend với yêu cầu di chuyển state:

```bash
terraform init -migrate-state
```

Terraform sẽ thực hiện quy trình migration theo backend configuration hiện tại và có thể yêu cầu xác nhận. Không coi việc thay đổi cấu hình backend là thao tác thuần cấu hình; nó liên quan trực tiếp đến vị trí lưu state và quyền truy cập hạ tầng.

Sau migration, cần xác minh:

- Terraform đang dùng backend đích dự kiến.
- Workspace đúng với môi trường cần quản lý.
- State đích có lineage phù hợp với state nguồn đã di chuyển.
- Serial và nội dung resource phản ánh snapshot đã chuyển.
- `terraform plan` không đề xuất tạo lại hoặc xóa tài nguyên ngoài dự kiến.
- Backend mới có locking, encryption, versioning và quyền truy cập phù hợp.

Không tự tạo một state mới ở backend đích rồi chép đè state nguồn nếu chưa hiểu lineage và serial. Hãy dùng quy trình migration chính thức và giữ bản sao lưu để có thể phục hồi.

## 13. Lineage và serial không chứng minh state hoàn toàn chính xác

Một state có lineage đúng và serial cao vẫn có thể chứa dữ liệu không phù hợp với hạ tầng thực tế. Ví dụ, người vận hành có thể sửa tài nguyên trực tiếp trên cloud, provider có thể thay đổi cách đọc thuộc tính hoặc một quy trình ngoài Terraform có thể làm phát sinh drift.

Lineage trả lời câu hỏi state thuộc dòng lịch sử nào; serial cho biết snapshot ở vị trí nào trong dòng đó. Chúng không xác nhận:

- Tất cả resource trong state vẫn tồn tại trên cloud.
- Không có tài nguyên nào bị thay đổi ngoài Terraform.
- Mọi output hoặc thuộc tính đều mới nhất.
- Tệp state không bị chỉnh sửa trái phép.
- Người thao tác có thẩm quyền hợp lệ.

Để đánh giá tính phù hợp của state, cần kết hợp refresh/plan, kiểm tra quyền truy cập, backend locking, audit log và các biện pháp bảo vệ artifact. State integrity là kết quả của nhiều lớp kiểm soát.

## 14. Quy trình kiểm tra metadata state an toàn

Trong một workspace thử nghiệm hoặc môi trường được cấp quyền, có thể quan sát metadata theo các bước:

```bash
# Xác nhận workspace hiện tại
terraform workspace show

# Đọc state hiện tại ra stdout và lưu bản sao được bảo vệ
terraform state pull > state-backup.json

# Xem lineage, serial và phiên bản định dạng
jq '{lineage: .lineage, serial: .serial, format_version: .version, terraform_version: .terraform_version}' state-backup.json

# Xem các địa chỉ resource được ghi trong state
terraform state list

# Lập kế hoạch để kiểm tra state so với cấu hình và hạ tầng
terraform plan
```

Các lệnh trên minh họa thao tác đọc và kiểm tra. Không thực hiện `state push` trong bài thực hành chỉ để quan sát mã serial. Nếu cần thử nghiệm push, hãy dùng backend/state riêng biệt, có backup và được phép thao tác.

Sau khi kiểm tra, xóa bản sao cục bộ theo chính sách lưu trữ an toàn. Không tải state lên nơi chia sẻ công khai hoặc đưa vào repository. Nếu cần lưu backup dài hạn, dùng kho lưu trữ được mã hóa, giới hạn quyền và có lịch sử truy cập.

## 15. Những lỗi thường gặp

| Lỗi hoặc hiểu nhầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Xem serial là ID của state | Serial có thể trùng giữa các lineage | Kiểm tra lineage trước khi so sánh serial |
| Xem lineage là tên workspace | Lineage là định danh dòng state, không phải tên môi trường | Xác nhận backend và workspace riêng biệt |
| So sánh serial giữa hai lineage khác nhau | Hai số thuộc hai lịch sử độc lập | Không xếp hạng serial chéo lineage |
| Dùng state cũ để ghi đè state mới | Có thể làm mất thông tin resource được cập nhật sau backup | Điều tra thay đổi sau snapshot và lập kế hoạch phục hồi |
| Thêm `-force` khi push bị từ chối | Bỏ qua hàng rào bảo vệ lineage/serial | Dừng lại, xác minh nguồn/đích và backup trước |
| Cho rằng lineage/serial thay thế locking | Không ngăn mọi ghi đồng thời hoặc thao tác ngoài backend | Bật locking và dùng backend phù hợp |
| Cho rằng state có metadata mới nhất đồng nghĩa hạ tầng đúng | State vẫn có thể drift hoặc bị sửa ngoài Terraform | Đọc plan và đối chiếu hạ tầng thực tế |
| Chỉnh trực tiếp metadata JSON | Có thể làm sai lịch sử nhận diện state mà không sửa nội dung tài nguyên | Dùng lệnh và quy trình migration/recovery được hỗ trợ |

## 16. Nguyên tắc vận hành

- Luôn xác nhận đúng backend và workspace trước khi đọc hoặc ghi state.
- Xem `lineage` để xác nhận đúng dòng state, sau đó mới so sánh `serial`.
- Không xem serial là bộ đếm toàn cục hoặc số lần chạy plan.
- Dùng state locking để tránh các thao tác ghi đồng thời.
- Bật backup/versioning ở backend nếu nền tảng hỗ trợ và kiểm tra khả năng phục hồi.
- Không dùng `terraform state push -force` như cách xử lý lỗi thông thường.
- Không chỉnh tay lineage hoặc serial trong state JSON.
- Bảo vệ state pull và backup như dữ liệu nhạy cảm.
- Sau migration hoặc recovery, chạy plan và review toàn bộ thao tác dự kiến trước khi apply.

## 17. Kết luận

`lineage` và `serial` là hai metadata quan trọng giúp Terraform nhận diện state. Lineage xác định dòng lịch sử của state; serial xác định thứ tự snapshot trong chính dòng lịch sử đó. Terraform dùng chúng để phát hiện state khác nguồn hoặc bản snapshot cũ có nguy cơ ghi đè bản mới khi thực hiện thao tác ghi state.

Hai trường này khác với phiên bản định dạng state, phiên bản Terraform CLI, tên workspace và version ID của backend storage. Chúng cũng không thay thế state locking, backup hoặc kiểm tra drift. Khi đọc, push, migration hay khôi phục state, hãy xác minh đúng backend/workspace, so sánh lineage trước serial, giữ bản sao lưu và kiểm tra plan sau thao tác. Cách làm này giúp duy trì tính liên tục của state và giảm nguy cơ làm mất thông tin quản lý hạ tầng.
