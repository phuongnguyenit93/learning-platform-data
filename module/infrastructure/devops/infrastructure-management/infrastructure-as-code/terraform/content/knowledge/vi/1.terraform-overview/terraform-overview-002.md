# Phân biệt hạ tầng khai báo với thao tác cấp phát thủ công

## 1. Vì sao cần phân biệt hai cách quản lý hạ tầng?

Một hệ thống thường cần nhiều thành phần để hoạt động: máy chủ, mạng, bộ cân bằng tải, cơ sở dữ liệu, quyền truy cập và nơi lưu trữ dữ liệu. Những thành phần này có thể được tạo bằng cách thao tác trên giao diện của nhà cung cấp đám mây, chạy lệnh qua CLI hoặc mô tả trong mã cấu hình.

Khi hạ tầng còn nhỏ, một người có thể tự mở bảng điều khiển, tạo từng tài nguyên rồi ghi lại các lựa chọn đã dùng. Cách làm này dễ bắt đầu nhưng khó duy trì khi số lượng môi trường tăng lên, nhiều người cùng thay đổi hạ tầng hoặc cần dựng lại hệ thống sau sự cố. Một thao tác bị bỏ sót, một giá trị được chọn khác lần trước hoặc một thay đổi không được ghi lại đều có thể khiến các môi trường lệch nhau.

**Hạ tầng khai báo** giải quyết vấn đề bằng cách lưu trạng thái mong muốn của hạ tầng trong các tệp cấu hình có thể đọc, xem xét, quản lý phiên bản và thực thi lặp lại. Terraform là công cụ Infrastructure as Code (IaC) sử dụng cách tiếp cận khai báo này: người vận hành mô tả tài nguyên cần có, còn Terraform phân tích cấu hình và xác định các thao tác cần thực hiện để đưa hạ tầng được quản lý đến gần trạng thái đó.

Trong phạm vi quản lý hạ tầng bằng Terraform và HCL, cần hiểu rõ sự khác nhau giữa mô tả kết quả mong muốn và tự thực hiện từng bước cấp phát. Sự phân biệt này là nền tảng để sử dụng provider, resource, module, `plan` và `apply` một cách có kiểm soát.

## 2. Cấp phát hạ tầng thủ công

Cấp phát thủ công là cách người vận hành trực tiếp yêu cầu hệ thống tạo hoặc thay đổi tài nguyên. Ví dụ, để tạo một máy chủ ảo, người vận hành có thể:

1. Đăng nhập vào bảng điều khiển của nhà cung cấp đám mây.
2. Chọn khu vực triển khai và dịch vụ máy ảo.
3. Chọn image hệ điều hành, loại máy và cấu hình lưu trữ.
4. Chọn mạng con, nhóm bảo mật và khóa truy cập.
5. Đặt tên, gắn nhãn rồi xác nhận tạo máy.
6. Lặp lại các bước tương tự cho môi trường kiểm thử hoặc môi trường dự phòng.

Mỗi thao tác thường tạo ra thay đổi ngay trên hệ thống. Người thực hiện phải nhớ hoặc ghi lại các lựa chọn để có thể lặp lại quy trình. Nếu một thành viên khác làm theo hướng dẫn nhưng chọn sai image, kích thước máy hoặc mạng con, kết quả có thể khác với môi trường ban đầu.

Cấp phát thủ công có một số đặc điểm:

- **Phụ thuộc vào thao tác của con người:** kết quả dễ bị ảnh hưởng bởi thứ tự, lựa chọn và kinh nghiệm của người thực hiện.
- **Khó tái tạo chính xác:** tài liệu hướng dẫn có thể không phản ánh những thay đổi đã thực hiện sau đó.
- **Khó xem xét trước:** nếu thao tác trực tiếp trên giao diện, nhóm thường chỉ thấy thay đổi sau khi đã xác nhận.
- **Khó truy vết đầy đủ:** lịch sử của nhà cung cấp có thể ghi nhận một số hoạt động, nhưng không thay thế được một bản mô tả cấu hình có chủ đích và được quản lý cùng mã nguồn.
- **Tốn công khi mở rộng:** càng nhiều tài nguyên và môi trường, càng nhiều bước phải thực hiện và đối chiếu.

Điều đó không có nghĩa cấp phát thủ công luôn sai. Nó có thể phù hợp khi thử nghiệm nhanh, học cách sử dụng một dịch vụ, xử lý tình huống khẩn cấp hoặc tạo một tài nguyên dùng một lần. Rủi ro tăng lên khi hạ tầng quan trọng được duy trì lâu dài mà trạng thái thực tế chỉ tồn tại trong giao diện và trí nhớ của người vận hành.

## 3. Hạ tầng khai báo là gì?

Với cách tiếp cận khai báo, người vận hành mô tả **muốn hệ thống có những tài nguyên nào và các thuộc tính quan trọng của chúng ra sao**. Tệp cấu hình tập trung vào kết quả cần đạt thay vì liệt kê toàn bộ thao tác trên giao diện.

Ví dụ, thay vì ghi hướng dẫn “mở trang máy ảo, chọn image A, chọn loại máy B, sau đó đặt tên C”, cấu hình Terraform mô tả một tài nguyên máy ảo với image, loại máy và nhãn tương ứng. Terraform đọc cấu hình, đối chiếu với state và thông tin từ provider, xây dựng đồ thị phụ thuộc, rồi tính toán kế hoạch thay đổi.

Terraform sử dụng HCL (HashiCorp Configuration Language) để mô tả cấu hình. Một cấu hình thường gồm các thành phần như:

- **Provider:** plugin giúp Terraform giao tiếp với một nền tảng hoặc dịch vụ, chẳng hạn nhà cung cấp đám mây.
- **Resource:** mô tả một đối tượng hạ tầng mà Terraform quản lý, chẳng hạn máy ảo, mạng hoặc bucket lưu trữ.
- **Module:** nhóm các cấu hình liên quan thành một đơn vị có thể tái sử dụng.
- **Input variable và output:** cho phép truyền giá trị vào cấu hình và công bố những giá trị cần dùng ở nơi khác.

Khi cấu hình thay đổi, Terraform tính toán sự khác biệt giữa cấu hình mong muốn và trạng thái mà nó đang theo dõi. Kết quả được trình bày trong kế hoạch (`plan`) để người vận hành xem xét trước khi thực thi (`apply`).

### Ví dụ: mô tả một máy ảo bằng HCL

Đoạn cấu hình sau minh họa cách mô tả một máy ảo AWS. Giá trị `ami_id` được cung cấp từ bên ngoài để cấu hình có thể sử dụng image phù hợp với khu vực triển khai.

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "ami_id" {
  type        = string
  description = "ID của image máy ảo hợp lệ trong khu vực triển khai"
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
  }
}
```

Trong ví dụ này, `aws` là provider; `aws_instance.web` là địa chỉ resource trong cấu hình; `ami`, `instance_type` và `tags` là các thuộc tính mô tả máy ảo mong muốn. Terraform dùng provider để giao tiếp với AWS và xác định cách tạo, đọc, cập nhật hoặc xóa đối tượng tương ứng.

Đây là ví dụ minh họa cấu trúc HCL, chưa phải cấu hình triển khai hoàn chỉnh cho mọi tài khoản. Khi thực hành, cần có thông tin xác thực phù hợp, một AMI hợp lệ trong khu vực đã chọn và các điều kiện mạng, quyền truy cập cần thiết của tài khoản.

## 4. Terraform biến cấu hình khai báo thành thay đổi như thế nào?

Một quy trình Terraform thường đi qua các bước sau:

```mermaid
flowchart TD
    A[Viết cấu hình HCL] --> B[terraform init]
    B --> C[terraform validate]
    C --> D[terraform plan]
    D --> E{Kế hoạch đã được xem xét?}
    E -- Chưa --> A
    E -- Rồi --> F[terraform apply]
    F --> G[Provider gọi API của nền tảng]
    G --> H[Hạ tầng và state được cập nhật]
```

1. **Viết cấu hình:** mô tả tài nguyên và các thuộc tính mong muốn bằng HCL.
2. **Khởi tạo (`terraform init`):** tải các provider cần thiết và chuẩn bị thư mục làm việc.
3. **Kiểm tra (`terraform validate`):** kiểm tra cấu trúc và tính hợp lệ của cấu hình Terraform.
4. **Lập kế hoạch (`terraform plan`):** so sánh cấu hình với state và thông tin hạ tầng mà provider đọc được, sau đó trình bày các thao tác dự kiến.
5. **Áp dụng (`terraform apply`):** thực hiện các thao tác trong kế hoạch được chấp thuận và cập nhật state.

Điểm khác biệt quan trọng nằm ở bước lập kế hoạch. Với thao tác thủ công, người vận hành thường thực hiện thay đổi trực tiếp rồi mới kiểm tra kết quả. Với Terraform, nhóm có thể xem trước những tài nguyên sẽ được tạo, cập nhật hoặc xóa, đánh giá ảnh hưởng và quyết định có thực hiện hay không.

Terraform cũng phân tích quan hệ phụ thuộc giữa các tài nguyên để xác định thứ tự thao tác phù hợp. Chẳng hạn, một máy ảo cần tham chiếu đến mạng con thì Terraform có thể xác định mạng con phải sẵn sàng trước khi tạo máy ảo. Người viết cấu hình nên khai báo các tham chiếu thể hiện quan hệ thực tế thay vì tự quản lý toàn bộ thứ tự bằng một danh sách lệnh.

Hạ tầng khai báo không có nghĩa là không cần ra lệnh. Người vận hành vẫn chạy `init`, `plan` và `apply`, đồng thời phải cung cấp thông tin xác thực và quyết định thời điểm triển khai. Tính khai báo nằm ở cách mô tả trạng thái mong muốn và cách Terraform tính toán các thay đổi cần thiết.

## 5. So sánh hai cách tiếp cận

| Khía cạnh | Cấp phát thủ công | Hạ tầng khai báo với Terraform |
|---|---|---|
| Cách mô tả | Người vận hành thực hiện từng thao tác hoặc lệnh | Tệp HCL mô tả tài nguyên và thuộc tính mong muốn |
| Cách thay đổi | Thay đổi trực tiếp trên giao diện hoặc qua lệnh | Terraform tính toán kế hoạch rồi thực thi qua provider |
| Khả năng lặp lại | Phụ thuộc vào tài liệu và việc lặp đúng thao tác | Có thể dùng lại cùng cấu hình, biến và module |
| Xem xét trước khi thay đổi | Thường phải tự kiểm tra từng lựa chọn | Có thể đọc `plan` để xem thay đổi dự kiến |
| Làm việc nhóm | Dễ phát sinh khác biệt giữa người thực hiện | Có thể quản lý cấu hình bằng hệ thống kiểm soát phiên bản và quy trình review |
| Phụ thuộc | Người vận hành tự sắp xếp các bước | Terraform xây dựng đồ thị phụ thuộc từ cấu hình và tham chiếu |
| Phát hiện sai lệch | Cần đối chiếu thủ công hoặc dùng công cụ riêng | Có thể phát hiện drift khi chạy quy trình plan và đọc trạng thái thực tế |
| Chi phí ban đầu | Thường thấp với một vài tài nguyên | Cần thiết kế cấu hình, state, quyền truy cập và quy trình vận hành |

Một điểm cần phân biệt là **IaC không đồng nghĩa với tự động hóa theo cách khai báo**. Có thể viết script gọi lần lượt các lệnh CLI để tự động hóa thao tác thủ công; cách đó giảm công sức nhưng script vẫn thường mô tả các bước phải làm. Ngược lại, Terraform tập trung mô tả tài nguyên mong muốn và tự tính toán các thao tác dựa trên cấu hình, state và khả năng của provider.

## 6. Vai trò của state và hiện tượng drift

Để biết tài nguyên nào đang được quản lý và liên kết địa chỉ resource trong cấu hình với đối tượng thật trên nền tảng, Terraform sử dụng **state**. State lưu thông tin ánh xạ và các thuộc tính mà Terraform cần cho những lần lập kế hoạch tiếp theo. Vì vậy, state là một phần quan trọng của quy trình IaC; cần bảo vệ quyền truy cập, sao lưu phù hợp và chọn cách lưu trữ đáp ứng nhu cầu làm việc nhóm.

Giả sử Terraform đang quản lý một máy ảo có loại máy `t3.micro`. Sau đó, một người đăng nhập vào bảng điều khiển AWS và đổi loại máy trực tiếp thành `t3.small`. Hạ tầng thực tế lúc này không còn khớp với cấu hình Terraform. Sự khác biệt giữa trạng thái được mô tả hoặc theo dõi và trạng thái thật được gọi là **drift**.

Khi chạy lại `terraform plan`, Terraform có thể đọc thông tin từ provider, nhận ra thuộc tính đã thay đổi và trình bày phương án đưa tài nguyên về cấu hình mong muốn. Người vận hành cần xem xét kế hoạch để xác định thay đổi bên ngoài có chủ đích hay là sai lệch cần khắc phục. Không nên mặc định chấp nhận mọi kế hoạch, vì một số thay đổi có thể gây gián đoạn hoặc thay thế tài nguyên.

Terraform không tự chạy liên tục để giám sát và sửa mọi sai lệch. Việc phát hiện và xử lý drift diễn ra khi nhóm chủ động chạy quy trình Terraform hoặc tích hợp quy trình đó vào hệ thống tự động hóa. Do đó, hạ tầng khai báo chỉ phát huy tác dụng khi cấu hình, state và cách vận hành được duy trì nhất quán.

Nếu nhiều người cùng thao tác trên một state, nhóm cần dùng backend phù hợp và cơ chế khóa state khi backend hỗ trợ để tránh các lần ghi đồng thời làm mất tính nhất quán. Không nên xem state là tệp tạm có thể tùy tiện xóa hoặc chỉnh sửa bằng tay.

## 7. Khi nào nên dùng từng cách?

Cấp phát thủ công có thể hợp lý khi cần thử nhanh một tính năng, kiểm tra giao diện của dịch vụ hoặc xử lý một sự cố cần hành động tức thời. Tuy nhiên, nếu tài nguyên đó trở thành một phần của môi trường dùng chung hoặc cần duy trì lâu dài, nhóm nên ghi nhận và đưa cấu hình vào quy trình quản lý phù hợp.

Terraform phù hợp khi hạ tầng cần được tạo lại ở nhiều môi trường, có nhiều người cùng cộng tác, cần xem xét thay đổi trước khi triển khai hoặc cần lưu lịch sử cấu hình. Các cấu hình và module có thể được quản lý bằng Git, được review như mã nguồn và được tích hợp vào CI/CD để kiểm tra kế hoạch trước khi áp dụng.

Khi chuyển một hạ tầng đang tồn tại sang Terraform, không nên chỉ viết cấu hình rồi chạy `apply` mà chưa hiểu tài nguyên nào đang tồn tại và Terraform sẽ làm gì. Cần kiểm kê tài nguyên, viết cấu hình khớp với mục tiêu quản lý, đưa các đối tượng hiện có vào state bằng quy trình import phù hợp, sau đó đọc kỹ kế hoạch. Việc import liên kết tài nguyên hiện có với state; nó không tự thay thế việc viết và kiểm tra cấu hình mong muốn.

Nếu buộc phải thay đổi trực tiếp trên bảng điều khiển trong lúc vận hành, nhóm cần ghi nhận lý do, cập nhật cấu hình Terraform tương ứng khi thay đổi đó được giữ lại và chạy plan để xác nhận hai phía đã đồng bộ. Nếu thay đổi chỉ là tạm thời, nhóm cần có quyết định rõ ràng về việc khôi phục trạng thái khai báo.

## 8. Những hiểu lầm thường gặp

- **“Khai báo nghĩa là Terraform tự duy trì hạ tầng mọi lúc.”** Không đúng. Terraform thực hiện đối chiếu và thay đổi khi được chạy; bản thân nó không phải bộ điều khiển liên tục như một hệ thống reconciliation chạy nền.
- **“Có file Terraform thì mọi tài nguyên trong tài khoản đều được quản lý.”** Không đúng. Terraform chỉ quản lý những tài nguyên được đưa vào phạm vi state và cấu hình tương ứng.
- **“Chạy apply chỉ tạo tài nguyên mới.”** Không đúng. Tùy khác biệt giữa cấu hình, state và hạ tầng thực tế, kế hoạch có thể tạo, cập nhật hoặc xóa tài nguyên. Một số thay đổi có thể yêu cầu thay thế tài nguyên.
- **“Dùng cùng một cấu hình sẽ luôn tạo ra môi trường giống hệt nhau.”** Chưa chắc. Kết quả còn phụ thuộc biến đầu vào, phiên bản provider, quyền, khu vực, dịch vụ sẵn có và những điều kiện bên ngoài khác.
- **“Có thể xóa state để Terraform tự tìm lại toàn bộ hạ tầng.”** Không nên làm vậy. Mất state có thể khiến Terraform không còn ánh xạ đáng tin cậy đến các đối tượng đang tồn tại; cần xử lý phục hồi hoặc import theo quy trình có kiểm soát.

## 9. Ghi nhớ

Cấp phát thủ công yêu cầu người vận hành thực hiện từng thao tác để tạo hoặc thay đổi tài nguyên. Hạ tầng khai báo lưu trạng thái mong muốn trong cấu hình, cho phép công cụ như Terraform đối chiếu cấu hình với state và hạ tầng thực tế, lập kế hoạch rồi thực thi thay đổi thông qua provider.

Giá trị chính của cách tiếp cận khai báo là khả năng tái sử dụng cấu hình, xem xét thay đổi trước khi triển khai, quản lý lịch sử và phối hợp giữa nhiều người. Để đạt được điều đó, nhóm vẫn cần quản lý state cẩn thận, phát hiện drift và kiểm tra kế hoạch trước khi áp dụng.

Khi đánh giá một quy trình cấp phát, hãy tự hỏi: trạng thái mong muốn được lưu ở đâu, ai có thể xem xét thay đổi, làm thế nào để dựng lại môi trường và làm sao nhận ra khi tài nguyên thực tế đã lệch khỏi cấu hình? Nếu các câu hỏi này có câu trả lời rõ ràng trong quy trình Terraform, hạ tầng sẽ dễ kiểm soát và duy trì hơn.
