# Không đồng nhất việc cập nhật trạng thái với việc sửa tài nguyên

Khi phát hiện hạ tầng thực tế khác với cấu hình Infrastructure as Code (IaC), nhóm cần xác định điều gì đang sai lệch và muốn hệ thống đạt trạng thái nào. Một nhầm lẫn thường gặp là cho rằng cập nhật state đồng nghĩa với sửa tài nguyên. Hai việc này có mục đích và tác động khác nhau: cập nhật state ghi nhận những gì nền tảng đang có; sửa tài nguyên gửi thao tác tới nền tảng để thay đổi hạ tầng.

Trong Terraform, thao tác refresh đọc trạng thái thực tế qua provider rồi cập nhật thông tin mà Terraform lưu trong state. Thao tác này không tự thay đổi máy chủ, mạng, database hoặc dịch vụ đích. Ngược lại, một kế hoạch apply thông thường có thể gửi yêu cầu tạo, cập nhật, thay thế hoặc xóa tài nguyên để đưa hạ tầng về trạng thái được khai báo.

Trong module DEVOPS_IAC_FUNDAMENTALS, phân biệt rõ state refresh với resource change giúp xử lý configuration drift an toàn. Nhóm có thể chọn ghi nhận một thay đổi ngoài luồng, đưa tài nguyên về cấu hình mong muốn hoặc nhập một tài nguyên hiện có vào state mà không vô tình tạo, xóa hay thay thế hạ tầng.

## 1. Ba trạng thái cần phân biệt

Khi quản lý một tài nguyên bằng IaC, có ba góc nhìn liên quan:

1. **Cấu hình mong muốn (configuration):** trạng thái được mô tả trong mã IaC, chẳng hạn máy chủ cần dùng loại máy nào, đặt ở subnet nào và có những tag nào.
2. **Trạng thái thực tế (remote reality):** những thuộc tính hiện đang tồn tại trên nền tảng cloud hoặc hệ thống đích.
3. **State của Terraform:** bản ghi Terraform lưu để ánh xạ địa chỉ resource trong cấu hình với định danh và thuộc tính mà provider đã quan sát.

Ba trạng thái có thể khác nhau. Ví dụ, mã khai báo máy chủ loại small, người vận hành đổi thủ công thành medium trên cloud, còn state vẫn ghi nhận small từ lần apply trước.

| Góc nhìn | Ví dụ | Vai trò |
| --- | --- | --- |
| Cấu hình mong muốn | instance_type = small | Mô tả điều nhóm muốn duy trì |
| Trạng thái thực tế | Máy đang chạy loại medium | Phản ánh hạ tầng hiện có trên nền tảng |
| Terraform state | instance_type = small | Ghi nhận quan sát gần nhất được lưu trong state |

State không phải bản thân hạ tầng và cũng không phải nơi lưu cấu hình mong muốn. Nó là dữ liệu quản lý giúp Terraform biết resource nào tương ứng với đối tượng nào trên nền tảng và lần trước đã quan sát những thuộc tính gì.

## 2. Refresh là gì?

Refresh là quá trình Terraform gọi provider để đọc lại thông tin tài nguyên từ nền tảng, sau đó đối chiếu thông tin đọc được với state đang lưu. Provider thường thực hiện các thao tác đọc API để lấy ID, thuộc tính hiện tại và trạng thái tồn tại của tài nguyên.

Ví dụ, state ghi nhận máy chủ có kích thước small. Sau khi người vận hành đổi máy thành medium ngoài Terraform, refresh đọc API và nhận được giá trị medium. Khi kết quả refresh được lưu, state phản ánh medium.

Quá trình này cập nhật thông tin quản lý của Terraform. Nó không gửi lệnh đổi máy chủ từ medium về small. Tài nguyên trên nền tảng vẫn là medium sau refresh.

### 2.1. Refresh có thể phát hiện điều gì?

Refresh có thể giúp Terraform nhận biết:

- Thuộc tính tài nguyên đã bị thay đổi bên ngoài.
- Tài nguyên bị xóa hoặc không còn được tìm thấy.
- Địa chỉ IP, ID, tag hoặc thuộc tính tính toán đã thay đổi.
- Trạng thái tài nguyên đang hoạt động, dừng hoặc ở trạng thái khác.
- Một số giá trị được provider đọc lại từ dịch vụ đích.

Mức độ thông tin có thể đọc phụ thuộc schema và cách triển khai provider. Không phải mọi thay đổi ngoài luồng đều được provider phát hiện hoặc biểu diễn đầy đủ trong state.

### 2.2. Refresh không tự sửa drift

Giả sử cấu hình yêu cầu máy loại small nhưng thực tế là medium:

- Refresh-only cập nhật state để ghi nhận medium.
- Plan thông thường sau đó so sánh cấu hình small với state medium và có thể đề xuất đưa máy về small, nếu provider hỗ trợ thay đổi đó.
- Apply kế hoạch thông thường mới gửi thao tác cần thiết tới nền tảng.

Nếu chỉ refresh mà dừng lại, drift vẫn còn trên hạ tầng. Terraform chỉ đã cập nhật thông tin mà nó lưu về tài nguyên.

## 3. Phân biệt các thao tác thường dùng trong Terraform

Các lệnh Terraform có thể tác động tới state, hạ tầng hoặc cả hai. Cần xác định rõ tác động trước khi chạy.

| Thao tác | Đọc API nền tảng | Thay đổi state | Thay đổi tài nguyên từ xa |
| --- | --- | --- | --- |
| terraform plan | Thường có, để refresh và đọc data source | Tạo kế hoạch dự kiến; không tự lưu state mới như một lần apply | Không thực hiện thay đổi tài nguyên |
| terraform plan -refresh-only | Có | Tạo kế hoạch cập nhật state | Không |
| terraform apply -refresh-only | Có | Lưu state phản ánh trạng thái thực tế | Không |
| terraform plan thông thường | Có, trừ khi chủ động tắt refresh | Tạo kế hoạch thay đổi | Không |
| terraform apply thông thường | Có | Cập nhật state theo kết quả thao tác | Có thể tạo, sửa, thay thế hoặc xóa |
| terraform import; hoặc apply một import block | Có để đọc và nhận diện tài nguyên | Thêm ánh xạ tài nguyên vào state | Không tạo tài nguyên mới |
| terraform state mv | Không cần sửa tài nguyên từ xa | Chuyển địa chỉ resource trong state | Không |
| terraform state rm | Không cần sửa tài nguyên từ xa | Xóa ánh xạ resource khỏi state | Không xóa tài nguyên thực tế |

Bảng trên mô tả hành vi thông thường. Provider, backend và phiên bản công cụ có thể ảnh hưởng chi tiết thực thi; cần đọc kết quả và tài liệu của phiên bản đang dùng.

## 4. Dùng refresh-only để cập nhật state có kiểm soát

Terraform hỗ trợ chế độ refresh-only để lập kế hoạch và ghi nhận những khác biệt mà provider đọc được từ nền tảng.

### 4.1. Tạo kế hoạch refresh-only

~~~bash
terraform plan -refresh-only
~~~

Lệnh này yêu cầu Terraform đọc lại trạng thái thực tế và tạo một kế hoạch mô tả các cập nhật state. Kế hoạch có thể cho thấy thuộc tính nào thay đổi hoặc resource nào không còn được tìm thấy.

Ở bước này, Terraform chưa thay đổi tài nguyên từ xa và cũng chưa lưu những cập nhật state được đề xuất. Người vận hành cần đọc kỹ kế hoạch trước khi chấp thuận.

### 4.2. Áp dụng kế hoạch refresh-only

~~~bash
terraform apply -refresh-only
~~~

Lệnh này thực hiện chế độ refresh-only và ghi kết quả đọc được vào state. Nó cập nhật thông tin quản lý để phản ánh thực tế hiện tại; nó không sửa tài nguyên từ xa theo cấu hình mong muốn.

Có thể tạo saved plan rồi apply đúng kế hoạch đã review:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show -no-color refresh.tfplan
terraform apply refresh.tfplan
~~~

Plan file có thể chứa thông tin nhạy cảm và cần được bảo vệ tương tự state. Chỉ dùng artifact gắn với đúng commit, backend, workspace và môi trường đã kiểm tra.

### 4.3. Khi nào refresh-only phù hợp?

Refresh-only phù hợp khi nhóm chủ động muốn state phản ánh thay đổi đã xảy ra ngoài Terraform, chẳng hạn:

- Một thay đổi thủ công đã được phê duyệt và nhóm quyết định giữ nguyên trạng thái mới.
- Một thao tác phục hồi hoặc thay đổi từ hệ thống khác đã hoàn tất.
- Cần đồng bộ state sau khi tài nguyên được chỉnh sửa ngoài luồng.
- Cần xác định tài nguyên nào đã bị xóa trước khi lập kế hoạch tiếp theo.

Refresh-only không phải lựa chọn mặc định để sửa mọi drift. Nếu thay đổi bên ngoài không được phép và cần đưa hạ tầng về cấu hình khai báo, nhóm vẫn phải tạo plan thông thường và áp dụng thay đổi sau khi review.

## 5. Khi nào cần sửa tài nguyên thực tế?

Nếu cấu hình mong muốn vẫn đúng và thay đổi ngoài luồng không được chấp thuận, mục tiêu là đưa tài nguyên thực tế về cấu hình đã khai báo.

Ví dụ:

- Cấu hình yêu cầu security group chỉ cho phép nguồn truy cập từ mạng nội bộ, nhưng người vận hành đã mở cổng cho toàn Internet.
- Cấu hình yêu cầu mã hóa storage, nhưng thuộc tính mã hóa bị tắt ngoài Terraform.
- Cấu hình yêu cầu ba replica, nhưng số lượng thực tế bị giảm còn hai.
- Cấu hình yêu cầu máy chủ dùng loại small, nhưng tài nguyên đã bị đổi thành medium ngoài quy trình.

Quy trình thông thường:

1. Xác nhận cấu hình là trạng thái mong muốn hiện hành.
2. Đọc lại trạng thái thực tế và state bằng plan.
3. Phân tích thay đổi dự kiến trong plan thông thường.
4. Kiểm tra thao tác update, replace hoặc destroy có tác động gì.
5. Phê duyệt theo mức rủi ro.
6. Apply kế hoạch đã được chấp thuận.
7. Đọc lại API và chạy kiểm tra sau thay đổi.

~~~bash
terraform plan -out=drift-fix.tfplan
terraform show -no-color drift-fix.tfplan
terraform apply drift-fix.tfplan
~~~

Apply thông thường mới là bước có thể thay đổi tài nguyên. Nếu plan đề xuất thay thế hoặc xóa, cần hiểu rõ tác động trước khi thực hiện.

## 6. Ví dụ: thay đổi thủ công kích thước máy chủ

Giả sử cấu hình khai báo:

~~~hcl
resource "example_instance" "app" {
  name          = "app-server"
  instance_type = "small"
}
~~~

State trước khi drift cũng ghi nhận instance_type là small. Sau đó, người vận hành đổi máy chủ trên cloud thành medium.

### 6.1. Trường hợp muốn giữ thay đổi thủ công

Nếu việc đổi kích thước đã được phê duyệt và nhóm quyết định cập nhật cấu hình để duy trì medium:

1. Cập nhật mã IaC để khai báo medium.
2. Chạy plan để đọc trạng thái thực tế và đối chiếu cấu hình mới.
3. Xác nhận không có thay đổi hạ tầng ngoài dự kiến.
4. Apply theo quy trình của nhóm nếu còn thay đổi cần ghi nhận.
5. Kiểm tra plan tiếp theo không còn đề xuất thay đổi cho thuộc tính này.

Có thể dùng refresh-only để cập nhật state trước hoặc trong quá trình đánh giá, nhưng phải cập nhật cấu hình nếu muốn mã nguồn phản ánh trạng thái mới lâu dài.

### 6.2. Trường hợp muốn khôi phục cấu hình ban đầu

Nếu thay đổi thủ công không được chấp thuận và cấu hình small vẫn là yêu cầu:

1. Giữ nguyên cấu hình small.
2. Chạy plan thông thường để Terraform đọc trạng thái medium.
3. Xác nhận plan đề xuất thay đổi về small và đánh giá ảnh hưởng.
4. Apply sau khi được phê duyệt.
5. Đọc lại API để xác nhận máy chủ đã trở về small.

Trong trường hợp này, refresh-only không sửa máy chủ. Nó chỉ có thể ghi nhận medium vào state; thao tác apply thông thường mới thực hiện việc đưa máy về small.

## 7. Khi tài nguyên bị xóa ngoài Terraform

Một tình huống khác là tài nguyên vẫn có trong cấu hình và state nhưng đã bị xóa trực tiếp trên nền tảng.

Khi refresh, provider có thể báo tài nguyên không còn tồn tại. Kế hoạch refresh-only có thể đề xuất loại bỏ ánh xạ của tài nguyên đó khỏi state. Nếu áp dụng refresh-only, Terraform ghi nhận rằng tài nguyên không còn được quản lý như một đối tượng hiện hữu trong state.

Sau đó, plan thông thường sẽ so sánh cấu hình với state mới. Nếu cấu hình vẫn khai báo tài nguyên, Terraform có thể đề xuất tạo lại nó.

Ví dụ:

1. Cấu hình khai báo một database.
2. State lưu ID của database.
3. Người vận hành xóa database ngoài Terraform.
4. Refresh-only đọc API và phát hiện database không còn tồn tại.
5. State được cập nhật để phản ánh việc không còn resource hiện hữu.
6. Plan thông thường có thể đề xuất tạo database mới vì cấu hình vẫn yêu cầu nó.

Trước khi chấp nhận refresh-only, cần xác minh đúng account, vùng, project và danh tính provider. Nếu pipeline trỏ nhầm môi trường hoặc provider không có đủ quyền đọc, tài nguyên có thể bị hiểu nhầm là không tồn tại. Không cập nhật state khi chưa xác định nguyên nhân.

Nếu database bị xóa ngoài ý muốn và cần phục hồi dữ liệu, việc tạo lại từ cấu hình không thay thế quy trình khôi phục backup. Cần đánh giá dữ liệu, snapshot và phương án restore riêng.

## 8. Các thao tác state-only không sửa hạ tầng

Một số lệnh quản lý state thay đổi cách Terraform theo dõi tài nguyên mà không gửi lệnh tạo hoặc xóa tài nguyên từ xa. Chúng rất hữu ích khi refactor cấu hình hoặc nhận quản lý một tài nguyên đã tồn tại, nhưng có thể làm thay đổi kế hoạch ở lần chạy sau.

### 8.1. Import tài nguyên hiện có

Import liên kết một tài nguyên đang tồn tại trên nền tảng với một địa chỉ resource trong state. Nó không tạo tài nguyên mới.

Ví dụ với lệnh import:

~~~bash
terraform import example_instance.app i-0123456789abcdef0
~~~

Lệnh trên yêu cầu provider đọc tài nguyên có ID được cung cấp rồi thêm ánh xạ vào state. Sau import, cần viết hoặc điều chỉnh cấu hình sao cho mô tả đúng tài nguyên hiện có. Chạy plan để xem Terraform có muốn thay đổi thuộc tính nào hay không.

Với các phiên bản Terraform hỗ trợ import block, có thể khai báo quá trình import trong cấu hình và review kế hoạch trước khi apply. Dù dùng cách nào, import vẫn là thao tác nhận quản lý một tài nguyên hiện hữu, không phải lệnh tạo tài nguyên.

### 8.2. Chuyển địa chỉ resource trong state

Khi refactor cấu trúc mã, địa chỉ resource có thể thay đổi dù tài nguyên thực tế vẫn là một. Lệnh state mv hoặc moved block giúp chuyển ánh xạ từ địa chỉ cũ sang địa chỉ mới.

Ví dụ:

~~~bash
terraform state mv example_instance.app module.application.example_instance.app
~~~

Thao tác này thay đổi địa chỉ trong state. Nó không đổi tên máy chủ, không chuyển vùng và không tạo tài nguyên mới. Cần xác minh địa chỉ đích khớp cấu hình sau refactor và chạy plan để bảo đảm Terraform không đề xuất thay thế không mong muốn.

### 8.3. Bỏ ánh xạ khỏi state

~~~bash
terraform state rm example_instance.app
~~~

Lệnh state rm xóa ánh xạ của resource khỏi state nhưng không xóa tài nguyên trên nền tảng. Tài nguyên thực tế vẫn tồn tại.

Nếu cấu hình vẫn khai báo resource đó, plan tiếp theo có thể đề xuất tạo một tài nguyên khác vì Terraform không còn biết tài nguyên cũ tương ứng với địa chỉ này. Nếu muốn tiếp tục quản lý tài nguyên cũ, cần import lại đúng ID hoặc dùng quy trình phù hợp.

### 8.4. Thay nguồn provider trong state

Lệnh state replace-provider có thể cập nhật địa chỉ nguồn provider được ghi nhận trong state. Nó thay đổi metadata quản lý provider, không trực tiếp thay đổi tài nguyên từ xa. Sau thao tác này, cần kiểm tra dependency, khởi tạo lại provider và tạo plan để xác nhận tương thích.

### 8.5. Vì sao state-only vẫn cần review?

State-only không gửi lệnh thay đổi hạ tầng trong lúc chạy, nhưng nó ảnh hưởng cách Terraform hiểu và quản lý tài nguyên ở những lần plan/apply sau. Một thao tác state sai có thể khiến Terraform tạo trùng, bỏ quản lý một tài nguyên quan trọng hoặc đề xuất destroy/create ngoài dự kiến.

Trước khi chạy state command:

- Xác nhận đúng backend, workspace và địa chỉ resource.
- Bảo đảm không có tiến trình khác đang ghi cùng state.
- Sao lưu state theo quy trình.
- Đọc kỹ tác động của lệnh.
- Chạy plan sau thao tác để kiểm tra kết quả.

## 9. Cẩn trọng với lệnh refresh cũ và tùy chọn bỏ refresh

Terraform từng cung cấp lệnh refresh độc lập để đồng bộ state với trạng thái thực tế. Lệnh này đã bị khuyến nghị thay thế bằng quy trình refresh-only vì có thể cập nhật state trực tiếp mà không có bước xem xét kế hoạch như workflow hiện đại.

Ưu tiên dùng:

~~~bash
terraform plan -refresh-only
terraform apply -refresh-only
~~~

Cách này cho phép xem trước thay đổi state và quyết định có ghi nhận hay không. Không nên chạy lệnh refresh cũ như một biện pháp chữa drift thường xuyên, đặc biệt khi chưa xác minh backend, workspace và quyền đọc của provider.

Terraform cũng có tùy chọn tắt refresh trong plan/apply. Ví dụ, tùy chọn -refresh=false có thể bỏ qua việc đọc lại trạng thái từ provider. Điều này có thể hữu ích trong một số tình huống có chủ đích, nhưng state sẽ không phản ánh thay đổi mới nhất từ nền tảng. Plan có thể bỏ sót drift hoặc đưa ra quyết định dựa trên thông tin cũ.

Không nên dùng -refresh=false để che drift hoặc né lỗi provider. Nếu phải dùng, cần ghi rõ lý do, hiểu giới hạn và có bước refresh/đối chiếu riêng trước khi thay đổi quan trọng.

## 10. Rủi ro khi refresh sai môi trường hoặc sai danh tính

Refresh phụ thuộc vào những gì provider có thể đọc từ API. Nếu thông tin kết nối sai, kết quả có thể không phản ánh tài nguyên mà nhóm dự định quản lý.

Các tình huống cần chú ý:

- Backend hoặc workspace trỏ sang môi trường khác.
- Credential thuộc account khác hoặc thiếu quyền đọc.
- Region, project hoặc subscription được cấu hình sai.
- API bị lỗi hoặc trả dữ liệu không đầy đủ.
- Provider có lỗi khi đọc trạng thái hoặc diễn giải thuộc tính.
- Tài nguyên đang được di chuyển hoặc xóa bởi một tiến trình khác.

Nếu provider báo không tìm thấy tài nguyên, không nên lập tức áp dụng refresh-only. Trước tiên, xác minh định danh, account, vùng, quyền và trạng thái thực tế qua nguồn có thẩm quyền. Một kết quả đọc không chính xác có thể khiến state mất ánh xạ tài nguyên đang tồn tại.

State có thể chứa secret và dữ liệu nhạy cảm. Bản sao lưu state, plan refresh-only và log cần được bảo vệ bằng phân quyền, mã hóa và thời hạn lưu giữ phù hợp.

## 11. Quy trình xử lý drift an toàn

Khi phát hiện drift, nhóm có thể làm theo quy trình:

1. **Dừng thay đổi cạnh tranh.** Kiểm tra không có pipeline khác đang apply hoặc thay đổi cùng state.
2. **Xác minh đích.** Kiểm tra backend, workspace, account, region, project và danh tính provider.
3. **Xác định mục tiêu.** Quyết định giữ thay đổi ngoài luồng hay đưa tài nguyên về cấu hình mong muốn.
4. **Đọc log và trạng thái thực tế.** Xác định thay đổi xảy ra khi nào, do ai và tài nguyên nào bị ảnh hưởng.
5. **Tạo plan phù hợp.** Dùng plan thông thường nếu cần xem thay đổi hạ tầng; dùng plan refresh-only nếu cần xem cập nhật state.
6. **Rà soát tác động.** Kiểm tra tài nguyên mất ánh xạ, thuộc tính thay đổi, thao tác replace/destroy và dữ liệu nhạy cảm.
7. **Sao lưu state khi cần.** Thực hiện theo quy trình backend trước thao tác state có ảnh hưởng lớn.
8. **Phê duyệt.** Đảm bảo người chịu trách nhiệm hiểu rõ thao tác chỉ cập nhật state hay thực sự thay đổi hạ tầng.
9. **Thực hiện đúng loại thao tác.** Apply refresh-only để ghi nhận thực tế; apply plan thông thường để sửa tài nguyên theo cấu hình; hoặc cập nhật mã nếu thay đổi mới được chấp thuận.
10. **Xác minh.** Đọc lại API, chạy plan tiếp theo và kiểm tra dịch vụ.

~~~mermaid
flowchart TD
    A["Phát hiện drift"] --> B["Xác minh backend, workspace và danh tính"]
    B --> C["Xác định trạng thái mong muốn"]
    C --> D{"Muốn giữ thay đổi ngoài luồng?"}
    D -->|Có| E["Cập nhật cấu hình nếu cần"]
    E --> F["Plan refresh-only"]
    F --> G["Review và apply refresh-only"]
    G --> H["Plan thông thường"]
    D -->|Không| I["Plan thông thường"]
    I --> J["Review thay đổi sửa tài nguyên"]
    J --> K["Apply sau phê duyệt"]
    H --> L["Xác minh API và dịch vụ"]
    K --> L
~~~

Sơ đồ này phân biệt hai mục tiêu: cập nhật state để chấp nhận thực tế đã được phê duyệt, và thay đổi hạ tầng để khôi phục cấu hình mong muốn. Trong cả hai trường hợp, plan và xác minh vẫn cần thiết.

## 12. Ví dụ tổng hợp: thay đổi thủ công rule mạng

Giả sử mã IaC khai báo security group chỉ cho phép HTTPS từ dải mạng nội bộ. Một người vận hành mở thêm nguồn truy cập rộng hơn trên console để điều tra sự cố.

Nhóm cần quyết định thay đổi đó có được giữ lại không:

**Nếu thay đổi không được chấp thuận:** chạy plan thông thường để xem Terraform sẽ đóng rule ngoài luồng. Review tác động và apply theo quy trình. Sau apply, kiểm tra lại rule trên API và xác minh dịch vụ vẫn truy cập được từ nguồn hợp lệ.

**Nếu thay đổi được chấp thuận:** cập nhật mã IaC để thể hiện rule mới, sau đó chạy plan và kiểm tra policy. Có thể dùng refresh-only để ghi nhận trạng thái thực tế vào state, nhưng nếu chỉ refresh mà không sửa cấu hình, lần plan thông thường tiếp theo vẫn có thể đề xuất thay đổi theo cấu hình cũ.

Trong cả hai trường hợp, cần xem xét liệu việc mở nguồn truy cập có tạo rủi ro bảo mật hay không. Quyết định giữ một thay đổi ngoài luồng phải dựa trên phê duyệt và chính sách, không chỉ dựa vào việc state đã được cập nhật thành công.

## 13. Checklist trước khi cập nhật state hoặc sửa tài nguyên

- Đã phân biệt rõ mục tiêu là cập nhật state hay thay đổi tài nguyên thực tế chưa?
- Backend, workspace, account, region và provider identity có đúng không?
- Provider có đọc được trạng thái thực tế đầy đủ không?
- Thay đổi ngoài luồng có được phê duyệt và có cần cập nhật mã nguồn không?
- Plan refresh-only có đề xuất xóa ánh xạ resource nào không?
- Plan thông thường có đề xuất create, update, replace hoặc destroy không?
- Có nguy cơ mất dữ liệu hoặc thay đổi quyền truy cập không?
- State đã được sao lưu và khóa khi thao tác cần thiết chưa?
- Các lệnh state-only có được kiểm tra địa chỉ và mục tiêu trước khi chạy không?
- Sau thao tác, API và plan tiếp theo có xác nhận trạng thái nhất quán không?

## Kết luận

Cập nhật state và sửa tài nguyên là hai loại thao tác khác nhau. Refresh đọc trạng thái từ provider và giúp Terraform ghi nhận thực tế; refresh-only có thể lưu những quan sát đó vào state mà không thay đổi tài nguyên từ xa. Plan/apply thông thường có thể đề xuất và thực hiện thay đổi để đưa hạ tầng về cấu hình mong muốn. Các lệnh import, state mv và state rm thay đổi ánh xạ quản lý, không trực tiếp tạo hoặc xóa tài nguyên trên nền tảng.

Khi xử lý configuration drift, nhóm cần quyết định rõ có chấp nhận thay đổi ngoài luồng hay muốn khôi phục cấu hình khai báo. Sau đó chọn đúng loại plan, review tác động, bảo vệ state và xác minh cả dữ liệu quản lý lẫn hạ tầng thực tế. Việc phân biệt hai lớp này tránh được thao tác sửa nhầm tài nguyên, mất ánh xạ state hoặc tạo/xóa tài nguyên ngoài dự kiến.
