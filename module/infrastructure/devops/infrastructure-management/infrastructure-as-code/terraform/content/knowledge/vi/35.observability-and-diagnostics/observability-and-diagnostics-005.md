# Điều tra apply thất bại sau khi một số tài nguyên đã được tạo

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao một lần `terraform apply` có thể tạo hoặc cập nhật được một phần tài nguyên rồi mới thất bại.
- Đối chiếu state với tài nguyên thực tế để xác định phần nào đã hoàn thành, phần nào còn thiếu và phần nào đang ở trạng thái không rõ ràng.
- Chọn cách khôi phục phù hợp: sửa nguyên nhân rồi lập kế hoạch lại, import tài nguyên đã tồn tại, hoặc xử lý một thay đổi thay thế có kiểm soát.
- Bảo vệ state, backend và khóa trong quá trình điều tra; tránh tạo trùng tài nguyên hoặc làm mất dữ liệu.
- Tổ chức log và quy trình CI/CD để lần điều tra tiếp theo có đủ bằng chứng.

## Một lần apply thất bại không có nghĩa mọi thay đổi đã được hoàn tác

Terraform xây dựng đồ thị phụ thuộc từ cấu hình và thực hiện các thao tác theo thứ tự phù hợp. Những tài nguyên không phụ thuộc trực tiếp vào nhau có thể được xử lý song song. Khi một thao tác gặp lỗi, Terraform thường dừng các thao tác chưa bắt đầu hoặc đang chờ phụ thuộc, nhưng các thao tác đã thành công có thể vẫn tồn tại ở hệ thống đích.

Ví dụ, một lần triển khai cần tạo mạng, subnet, route table và máy ảo. Terraform có thể tạo xong mạng, subnet và route table, sau đó API của nhà cung cấp từ chối tạo máy ảo vì hết quota. Hạ tầng lúc này đã thay đổi một phần. Terraform không tự động xóa toàn bộ tài nguyên vừa tạo để đưa môi trường về trạng thái ban đầu.

Đây là hành vi cần hiểu khi vận hành hạ tầng khai báo. `terraform apply` thực hiện một chuỗi thao tác có thể kéo dài và phụ thuộc vào API bên ngoài; nó không phải một giao dịch nguyên tử bao trùm tất cả nhà cung cấp. Một lỗi giữa chừng không đảm bảo có rollback toàn bộ.

Khi một resource được tạo hoặc cập nhật thành công, Terraform thường ghi nhận kết quả vào state trong quá trình apply và lưu state khi có thể. Nếu thao tác tiếp theo thất bại, state có thể đã chứa những resource hoàn thành trước đó. Tuy nhiên, nếu kết nối backend hoặc quá trình ghi state cũng gặp lỗi, tài nguyên từ xa có thể đã tồn tại nhưng chưa được ghi nhận đầy đủ. Vì vậy, không thể kết luận trạng thái chỉ từ dòng lỗi cuối cùng của terminal.

## Các nguyên nhân thường gặp

| Nhóm nguyên nhân | Dấu hiệu trong log hoặc hệ thống | Điều cần xác minh |
|---|---|---|
| Quyền truy cập | API trả về `AccessDenied`, `Forbidden`, `Unauthorized` hoặc lỗi tương tự | Danh tính chạy Terraform, policy, role, token và phạm vi quyền tại đúng tài khoản/project |
| Hạn mức và dung lượng | Lỗi quota, hết địa chỉ IP, thiếu dung lượng hoặc không còn loại máy phù hợp | Quota theo vùng, giới hạn dịch vụ, IP khả dụng và dung lượng thực tế |
| Cấu hình hoặc tham số | API từ chối thuộc tính, tên không hợp lệ, cấu hình không tương thích | Giá trị input, provider version, schema tài nguyên và cấu hình theo môi trường |
| Mạng và dịch vụ phụ thuộc | Timeout, DNS failure, không kết nối được endpoint hoặc dịch vụ chưa sẵn sàng | Đường mạng từ runner, firewall, DNS, endpoint và trạng thái dịch vụ phụ thuộc |
| API không ổn định hoặc giới hạn tốc độ | `429`, `5xx`, throttling hoặc lỗi tạm thời | Request ID, retry policy, giới hạn API và thời điểm dịch vụ phục hồi |
| Thời gian chờ | Provider báo operation timeout trong khi thao tác phía nhà cung cấp có thể vẫn đang chạy | Trạng thái operation ở hệ thống đích, thời gian khởi tạo và timeout cấu hình |
| State hoặc backend | Lỗi lock, lỗi ghi state, mất kết nối backend hoặc phiên bản state không như dự kiến | Backend, quyền đọc/ghi, lock, versioning, lineage và serial của state |
| Phụ thuộc hoặc cạnh tranh | Resource được tạo trước khi dịch vụ phụ thuộc sẵn sàng, hoặc nhiều lần chạy cùng sửa một state | Đồ thị phụ thuộc, `depends_on` khi thực sự cần, và cơ chế khóa/concurrency |

Một lỗi có thể có nhiều nguyên nhân liên quan. Ví dụ, thao tác tạo node pool timeout do API chậm; trong lúc đó pipeline khác khởi chạy cùng workspace và chờ khóa. Cần nối log Terraform với log sự kiện của nhà cung cấp theo thời gian, resource address và request ID.

## Quy trình điều tra an toàn

Khi apply thất bại sau khi đã có thay đổi, hãy giữ nguyên bằng chứng và xác định trạng thái trước khi chạy thêm lệnh thay đổi.

### 1. Ghi nhận lần chạy bị lỗi

Lưu lại:

- Commit hoặc phiên bản cấu hình đã dùng, thư mục root module và các module liên quan.
- Workspace, backend, tài khoản/project, vùng và danh tính thực thi.
- Lệnh đã chạy, thời điểm bắt đầu/kết thúc, mã thoát và toàn bộ log liên quan.
- Resource address cuối cùng được xử lý thành công và resource address báo lỗi.
- Phiên bản Terraform, provider và runner; các biến đầu vào cần thiết để tái hiện.
- Request ID hoặc operation ID từ API nhà cung cấp nếu có.

Không đưa token, mật khẩu, private key hoặc giá trị Secret vào báo cáo. Nếu cần chia sẻ log, hãy che dữ liệu nhạy cảm trước khi gửi. Với `TF_LOG`, log mức chi tiết có thể chứa thông tin cấu hình hoặc dữ liệu nhạy cảm; chỉ bật trong thời gian ngắn, giới hạn quyền truy cập file và xóa bản sao theo chính sách lưu trữ.

### 2. Đảm bảo đang kiểm tra đúng state

Xác minh backend, workspace và danh tính truy cập trước khi đọc hoặc sửa state. Một thao tác trên nhầm workspace hoặc nhầm tài khoản có thể khiến tình hình phức tạp hơn.

Kiểm tra xem có lần apply nào khác đang chạy hay không. Với backend hỗ trợ khóa, giữ nguyên khóa đang được một tiến trình hợp lệ sử dụng. Không dùng `terraform force-unlock` chỉ vì thấy lệnh trước thất bại; trước tiên phải xác nhận tiến trình giữ khóa đã dừng và lock thực sự bị bỏ lại. Nếu có nhiều pipeline, kiểm tra cơ chế concurrency để không có hai lần apply cùng thao tác trên một state.

Trước bất kỳ thao tác phục hồi có thể thay đổi state, cần có bản sao lưu phù hợp. Với backend hỗ trợ versioning, xác định phiên bản state trước và sau lần chạy lỗi. Có thể lấy bản state hiện tại bằng `terraform state pull` rồi lưu ở nơi bảo vệ riêng, nhưng file này có thể chứa dữ liệu nhạy cảm; phải giới hạn quyền đọc, mã hóa và tuân thủ chính sách lưu trữ. Không đưa bản state vào Git hoặc log pipeline.

### 3. Đọc state để biết Terraform đang quản lý gì

Một số lệnh chỉ đọc thường dùng:

```bash
terraform workspace show
terraform state list
terraform state show 'module.network.aws_subnet.private[0]'
terraform show
```

`terraform state list` cho biết các resource address hiện có trong state. `terraform state show` hiển thị thuộc tính đã ghi nhận của một resource cụ thể. `terraform show` trình bày snapshot state hiện tại. Các lệnh này giúp trả lời Terraform đang giữ binding nào, ID từ xa là gì và thuộc tính nào đã được ghi nhận.

Hãy đối chiếu kết quả với log apply. Nếu log xác nhận subnet được tạo thành công và state có đúng resource address cùng ID, đó là bằng chứng tốt rằng Terraform đã ghi nhận subnet. Nếu log báo thao tác thành công nhưng state không có resource, cần điều tra thêm việc ghi state hoặc backend trước khi chạy lại.

### 4. Kiểm tra tài nguyên thực tế ở nhà cung cấp

State là bản ghi Terraform dùng để liên kết resource address với đối tượng từ xa; nó không thay thế việc xác minh hệ thống đích. Dùng console, API hoặc công cụ quan sát của nhà cung cấp để kiểm tra:

- Đối tượng có tồn tại không và ID có trùng với state không?
- Trạng thái của đối tượng là sẵn sàng, đang tạo, lỗi hay đang bị xóa?
- Các thuộc tính quan trọng có đúng với cấu hình mong muốn không?
- Sự kiện của nhà cung cấp có ghi nhận operation thất bại, timeout hoặc bị hủy không?
- Tài nguyên có phụ thuộc nào chưa sẵn sàng hoặc có nguy cơ ảnh hưởng workload đang chạy không?

Nếu provider báo timeout, đừng mặc định thao tác phía nhà cung cấp đã dừng. Một số API xử lý bất đồng bộ: Terraform có thể hết thời gian chờ trong khi operation vẫn tiếp tục. Hãy xác minh trạng thái operation và chờ hệ thống đích ổn định trước khi quyết định bước tiếp theo.

### 5. Tạo plan mới và đọc toàn bộ tác động

Sau khi xác minh quyền truy cập, backend và tài nguyên từ xa, chạy `terraform plan` để xem Terraform dự kiến làm gì tiếp theo. Plan thực hiện refresh theo hành vi provider và cấu hình, nên lỗi đọc từ API cũng cần được xử lý trước khi tin vào kết quả.

Có thể lưu plan để review nhất quán:

```bash
terraform plan -out=recovery.tfplan
terraform show recovery.tfplan
```

Đọc kỹ các hành động `create`, `update`, `delete` và `replace`. Đặc biệt kiểm tra resource đã được tạo trong lần apply lỗi có bị đề xuất tạo lại hay thay thế không. Nếu plan đề xuất xóa hoặc thay thế tài nguyên đang chứa dữ liệu, hãy dừng và xác minh nguyên nhân trước khi apply.

Một plan mới là ảnh chụp của cấu hình, state và dữ liệu provider tại thời điểm lập kế hoạch. Nếu có thay đổi cấu hình, biến đầu vào, phiên bản provider hoặc trạng thái môi trường sau lần apply lỗi, kết quả có thể khác với plan trước đó. Chỉ áp dụng plan đã được review trong đúng ngữ cảnh và còn phù hợp với trạng thái hiện tại.

## Chọn cách khôi phục theo tình trạng thực tế

### Trường hợp A: Resource đã tạo và đã có trong state

Đây là trường hợp đơn giản nhất. Ví dụ, mạng và subnet đã được tạo thành công, cả hai đều xuất hiện trong state, còn máy ảo thất bại do quota.

1. Xác minh mạng và subnet tồn tại, đúng ID và đúng cấu hình.
2. Xử lý nguyên nhân quota bằng cách yêu cầu tăng hạn mức, chọn loại máy phù hợp hoặc điều chỉnh cấu hình đã được phê duyệt.
3. Chạy plan mới và xác nhận Terraform chỉ thực hiện các thay đổi còn cần thiết.
4. Review rồi apply plan mới.

Terraform thường nhận ra các resource đã được ghi vào state và không tạo lại chúng nếu không có thay đổi cần thiết. Dù vậy, luôn đọc plan vì refresh có thể phát hiện drift hoặc trạng thái từ xa đã thay đổi kể từ lần chạy trước.

### Trường hợp B: Resource tồn tại từ xa nhưng chưa có trong state

Tình huống này có thể xảy ra nếu API đã tạo đối tượng nhưng provider hoặc backend gặp lỗi trước khi binding được lưu đầy đủ. Nếu chạy lại apply ngay, Terraform có thể đề xuất tạo thêm một đối tượng cùng mục đích. API có thể từ chối do tên đã tồn tại, hoặc vô tình tạo ra tài nguyên trùng lặp nếu nhà cung cấp cho phép.

Trước hết xác minh đối tượng từ xa thực sự là tài nguyên mà cấu hình muốn quản lý: đúng tài khoản, vùng, ID, thuộc tính và mục đích. Sau đó import nó vào đúng resource address. Với Terraform hiện đại, có thể khai báo import block để việc nhập được review cùng cấu hình:

```hcl
import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

Ví dụ trên dùng ID của một bucket đã tồn tại; định dạng ID phụ thuộc provider và loại resource. Có thể dùng `terraform import` theo hướng dẫn của provider trong quy trình phù hợp. Sau khi import, chạy plan để so sánh cấu hình với thuộc tính thực tế. Điều chỉnh cấu hình cho khớp hoặc lập kế hoạch thay đổi có chủ đích. Import chỉ tạo binding trong state; nó không tự chứng minh mọi thuộc tính của tài nguyên đã đúng.

Không import một đối tượng chỉ vì tên của nó giống tài nguyên dự kiến. Import nhầm ID hoặc nhầm resource address có thể khiến Terraform quản lý sai đối tượng.

### Trường hợp C: State có resource nhưng tài nguyên từ xa không còn tồn tại

Có thể một người vận hành đã xóa tài nguyên ngoài Terraform, nhà cung cấp tự dọn tài nguyên lỗi, hoặc thao tác trước đó đã hoàn tất một phần rồi bị rollback ở phía API.

Kiểm tra sự kiện và nguyên nhân mất tài nguyên. Sau đó đọc plan để biết Terraform sẽ tạo lại, cập nhật hay thay thế đối tượng. Nếu resource là database, volume hoặc tài nguyên có dữ liệu, cần xác minh chính sách backup và khả năng khôi phục trước khi cho phép tạo mới hoặc thay thế.

Không dùng `terraform state rm` như một cách chung để xử lý resource bị mất. Lệnh này xóa binding khỏi state nhưng không xóa tài nguyên từ xa. Nó phù hợp với một quyết định chuyển giao quyền quản lý có chủ đích, sau khi đã hiểu hệ quả và có quy trình tiếp nhận khác.

### Trường hợp D: Resource tồn tại nhưng đang ở trạng thái chưa hoàn chỉnh

Một API có thể tạo đối tượng chính rồi thất bại khi cấu hình một phần tiếp theo. Ví dụ, một dịch vụ được tạo nhưng chưa gắn được policy hoặc chưa hoàn tất tích hợp mạng. Provider có thể báo lỗi dù đối tượng chính đã xuất hiện.

Xác minh trạng thái chi tiết và tài liệu của provider để hiểu resource address đại diện cho phần nào của đối tượng. Có thể cần chờ operation hoàn tất, sửa quyền hoặc cấu hình phụ thuộc rồi lập plan mới. Nếu provider không thể đọc/import trạng thái hiện tại, hãy theo runbook của nhà cung cấp để hoàn thiện hoặc dọn đối tượng; ghi lại mọi thao tác ngoài Terraform và đồng bộ state sau đó.

Không xóa thủ công một tài nguyên chưa hoàn chỉnh nếu chưa xác định phụ thuộc và tác động đến những resource đã tạo thành công.

### Trường hợp E: Backend hoặc thao tác ghi state thất bại

Nếu apply báo lỗi khi lưu state, trước tiên xác minh backend có thể đọc được state hiện tại và có bản version nào được ghi sau lần chạy lỗi. Kiểm tra lock, quyền ghi, kết nối mạng, dung lượng hoặc giới hạn của backend. Không tự chép một file state cũ lên backend đang có thay đổi mới.

So sánh lineage, serial và phiên bản backend nếu có. State cũ có thể không chứa các resource đã tạo trong lần apply; state mới có thể đã được ghi dù runner mất kết nối trước khi nhận phản hồi. Chỉ phục hồi hoặc ghi state sau khi xác định rõ bản nào là nguồn đúng và đã loại trừ một tiến trình khác đang cập nhật.

Nếu cần khôi phục từ version trước, hãy thực hiện theo quy trình backend của tổ chức, giữ bản hiện tại để đối chiếu và lập kế hoạch đồng bộ lại các tài nguyên từ xa. Đây là thao tác có ảnh hưởng lớn vì state quyết định Terraform liên kết cấu hình với tài nguyên nào.

## Sơ đồ quyết định

```mermaid
flowchart TD
    A[Apply thất bại sau một số thao tác] --> B[Giữ log và xác định backend/workspace]
    B --> C[Kiểm tra lock và state]
    C --> D[Đối chiếu tài nguyên từ xa]
    D --> E{Resource đã tồn tại từ xa?}
    E -->|Không| F{State còn binding?}
    F -->|Có| G[Kiểm tra drift, plan tạo lại hoặc phục hồi]
    F -->|Không| H[Sửa nguyên nhân rồi plan]
    E -->|Có| I{Đã có trong state?}
    I -->|Có| J[Kiểm tra trạng thái và plan phần còn lại]
    I -->|Không| K[Xác minh ID rồi import đúng address]
    G --> L[Review plan và apply có kiểm soát]
    H --> L
    J --> L
    K --> M[Plan sau import và review sai khác]
    M --> L
```

Nếu chưa xác định được state có phải bản mới nhất hoặc tài nguyên từ xa có thuộc đúng môi trường, hãy dừng ở bước điều tra. Không nên dùng apply như một phép thử để tìm hiểu hệ thống đang ở trạng thái nào.

## Ví dụ: tạo mạng thành công nhưng máy ảo thất bại

Giả sử cấu hình triển khai một mạng riêng, subnet, route table và máy ảo. Đồ thị phụ thuộc khiến Terraform tạo mạng trước, subnet sau đó, rồi mới tạo máy ảo. Nhà cung cấp trả lỗi quota ở bước máy ảo.

Sau khi apply thất bại, nhóm vận hành kiểm tra log và thấy:

- Resource mạng có thao tác create thành công và ID xuất hiện trong state.
- Subnet có thao tác create thành công và ID xuất hiện trong state.
- Máy ảo không được tạo; API trả lỗi quota.
- Route table cũng đã được tạo, nhưng cần kiểm tra association để chắc chắn cấu hình mạng hoàn chỉnh.

Nhóm không chạy apply lặp lại ngay. Họ xác minh các ID trên console nhà cung cấp, kiểm tra route và association, sau đó xem plan mới. Nếu plan chỉ còn tạo máy ảo và không có thay đổi ngoài dự kiến ở mạng, nhóm xử lý quota rồi review plan. Nếu plan lại đề xuất tạo mạng hoặc subnet, họ điều tra vì sao state và hệ thống đích không khớp trước khi tiếp tục.

Một biến thể khác là máy ảo đã được tạo từ xa nhưng runner mất kết nối khi provider chờ API phản hồi. State không có resource máy ảo. Trong trường hợp đó, cần tìm ID máy ảo trong sự kiện nhà cung cấp, xác minh đúng đối tượng và import vào resource address tương ứng. Nếu không tìm thấy đối tượng hoặc nó đang ở trạng thái lỗi, xử lý theo trạng thái thực tế thay vì giả định thao tác đã thành công.

## Các lệnh hỗ trợ điều tra và giới hạn của chúng

| Lệnh | Mục đích | Lưu ý |
|---|---|---|
| `terraform workspace show` | Xác nhận workspace hiện tại | Workspace không thay thế việc xác minh backend và tài khoản đích |
| `terraform state list` | Liệt kê resource address trong state | Không chứng minh đối tượng từ xa vẫn tồn tại |
| `terraform state show ADDRESS` | Xem binding và thuộc tính đã lưu | Không phải bản kiểm tra trực tiếp toàn bộ trạng thái API hiện tại |
| `terraform state pull` | Đọc snapshot state hiện tại | Đầu ra có thể chứa bí mật; bảo vệ file và quyền truy cập |
| `terraform plan` | Refresh theo provider và xem hành động dự kiến | Không apply; vẫn có thể thất bại nếu API không đọc được |
| `terraform show PLANFILE` | Đọc nội dung plan đã lưu | Plan file cũng có thể chứa dữ liệu nhạy cảm |
| `terraform import` | Tạo binding giữa resource address và đối tượng đã tồn tại | Phải dùng đúng ID, address và cú pháp import của provider |
| `terraform force-unlock` | Gỡ một state lock bị bỏ lại | Chỉ dùng sau khi xác nhận không còn tiến trình hợp lệ giữ lock |

`-target` đôi khi được dùng trong xử lý sự cố để giới hạn một thao tác, nhưng nó làm thay đổi phạm vi lập kế hoạch và có thể bỏ qua những phần cấu hình cần thiết để đưa toàn hệ thống về trạng thái nhất quán. Chỉ dùng khi có lý do rõ ràng, hiểu các phụ thuộc và có kế hoạch chạy lại plan đầy đủ sau đó. Không dùng `-target` như phản xạ mặc định sau mỗi lần apply thất bại.

Tương tự, giảm `-parallelism` có thể hữu ích khi đã xác định vấn đề do giới hạn API hoặc thao tác đồng thời, nhưng không sửa được lỗi quyền, quota, cấu hình sai hay state bị lệch. Hãy dựa vào bằng chứng trước khi thay đổi mức song song.

## Cải thiện quan sát và quy trình CI/CD

Một pipeline tốt phải giúp người vận hành trả lời được lần chạy nào đã thay đổi state và tài nguyên nào đã được xử lý trước khi lỗi xuất hiện.

- Gắn mỗi lần chạy với commit, workspace, backend, runner, phiên bản Terraform và provider.
- Lưu log apply đầy đủ cùng mã thoát, thời điểm và resource address báo lỗi; che thông tin nhạy cảm trước khi lưu hoặc chia sẻ.
- Thu thập request ID/operation ID từ nhà cung cấp để liên kết log Terraform với audit log và sự kiện dịch vụ.
- Dùng concurrency group hoặc cơ chế khóa để không có hai pipeline cùng apply một state.
- Lưu plan artifact có kiểm soát, review plan trước apply và bảo đảm plan được áp dụng trong đúng ngữ cảnh đã tạo ra nó.
- Bảo vệ backend bằng mã hóa, versioning, quyền tối thiểu và cơ chế phục hồi đã được diễn tập.
- Khi apply lỗi, dừng bước tự động retry. Chuyển sang bước điều tra state và tài nguyên từ xa trước khi quyết định chạy lại.
- Ghi nhận thao tác phục hồi ngoài Terraform, chẳng hạn import hoặc sửa đối tượng qua console, để người review hiểu vì sao state thay đổi.

Nếu cần bật `TF_LOG=DEBUG` hoặc log của provider, chỉ bật trong một lần chạy điều tra có kiểm soát. Giới hạn thời gian, vị trí lưu, người có quyền đọc và thời gian giữ log; kiểm tra khả năng lộ thông tin nhạy cảm trước khi đính kèm vào ticket.

## Những sai lầm cần tránh

**Chạy apply lặp lại ngay sau khi thấy lỗi.** Lần chạy tiếp theo có thể tạo trùng đối tượng nếu resource đã tồn tại nhưng chưa được ghi vào state. Hãy đối chiếu state và hệ thống đích trước.

**Cho rằng Terraform tự rollback mọi resource đã tạo.** Apply không phải giao dịch nguyên tử trên toàn bộ API nhà cung cấp. Các thao tác đã hoàn thành có thể vẫn tồn tại.

**Sửa state bằng tay để làm cho plan sạch.** State là dữ liệu quản lý quan trọng. Chỉnh sửa trực tiếp có thể phá vỡ binding hoặc làm mất thông tin; ưu tiên lệnh và quy trình state được Terraform hỗ trợ.

**Dùng `state rm` để xử lý mọi resource bị lỗi.** Lệnh này bỏ binding khỏi state, không xóa đối tượng từ xa. Dùng sai có thể khiến Terraform đề xuất tạo tài nguyên mới trong khi tài nguyên cũ vẫn tồn tại.

**Gỡ lock khi chưa xác minh tiến trình.** Nếu một apply khác vẫn chạy, force-unlock có thể cho phép hai tiến trình ghi cùng state.

**Áp dụng plan mà không đọc hành động delete/replace.** Một plan có thể hợp lệ về cú pháp nhưng vẫn gây mất dữ liệu hoặc gián đoạn dịch vụ. Review tác động trước khi apply.

**Bỏ qua log của nhà cung cấp.** Lỗi hiển thị từ Terraform thường chỉ là lớp thông báo cuối cùng. Request ID và audit event giúp tìm nguyên nhân ở API thực tế.

## Checklist phục hồi trước khi apply lại

- [ ] Đã lưu log, commit, workspace, backend, provider version và thời điểm lần chạy lỗi.
- [ ] Đã xác nhận đúng tài khoản, vùng, workspace và danh tính thực thi.
- [ ] Đã xác minh không có apply khác đang chạy và lock hiện tại hợp lệ.
- [ ] Đã kiểm tra state hiện tại và có bản sao lưu được bảo vệ khi cần thao tác phục hồi.
- [ ] Đã đối chiếu từng resource liên quan với trạng thái thực tế ở nhà cung cấp.
- [ ] Đã phân loại resource: tồn tại và có trong state, tồn tại nhưng thiếu binding, không còn tồn tại, hoặc đang ở trạng thái chưa hoàn chỉnh.
- [ ] Đã xử lý nguyên nhân gốc như quyền, quota, mạng, timeout hoặc lỗi backend.
- [ ] Đã tạo plan mới và review toàn bộ hành động create/update/delete/replace.
- [ ] Đã có người phù hợp review các thay đổi ảnh hưởng đến dữ liệu hoặc dịch vụ đang chạy.
- [ ] Đã ghi lại import, thao tác thủ công và quyết định phục hồi để state và cấu hình có thể tiếp tục được quản lý nhất quán.

## Kết luận

Khi `terraform apply` thất bại sau khi một số tài nguyên đã được tạo, môi trường có thể đang ở trạng thái trung gian. Cách xử lý an toàn bắt đầu bằng việc giữ log, xác nhận đúng backend và workspace, đọc state rồi đối chiếu từng đối tượng với hệ thống đích. Từ đó mới chọn sửa nguyên nhân và lập plan lại, import đối tượng đã tồn tại nhưng thiếu binding, hoặc phục hồi một resource bị mất hay chưa hoàn chỉnh.

State, khóa và plan là những bằng chứng quan trọng trong quá trình điều tra. Bảo vệ chúng và review mọi hành động dự kiến giúp lần apply tiếp theo tiếp tục từ trạng thái thực tế, hạn chế tạo trùng tài nguyên, mất dữ liệu và làm gián đoạn dịch vụ.
