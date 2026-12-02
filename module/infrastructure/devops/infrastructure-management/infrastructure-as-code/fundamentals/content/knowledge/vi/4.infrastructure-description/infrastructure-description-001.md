# Khai báo trạng thái mong muốn và mô tả chuỗi thao tác

Infrastructure as Code (IaC) cho phép nhóm vận hành mô tả hạ tầng bằng mã để có thể xem xét, kiểm thử, quản lý phiên bản và tái tạo. Khi viết định nghĩa hạ tầng, có hai cách tư duy thường gặp: **khai báo trạng thái mong muốn** và **mô tả chuỗi thao tác cần thực hiện**. Cách khai báo tập trung vào kết quả cuối cùng mà hệ thống cần đạt; cách mô tả chuỗi thao tác tập trung vào các bước để tạo ra kết quả đó.

Hai cách tiếp cận giải quyết những nhu cầu khác nhau và có thể được kết hợp. Công cụ IaC khai báo thường tự tính toán các thao tác dựa trên trạng thái mong muốn và trạng thái hiện tại. Kịch bản hoặc công cụ tự động hóa theo trình tự thường hữu ích khi công việc cần thứ tự rõ ràng, điều kiện, xử lý kết quả hoặc phối hợp với hệ thống khác. Hiểu được sự khác biệt giúp chọn cách mô tả phù hợp và kiểm soát thay đổi hạ tầng an toàn hơn.

## 1. Trạng thái mong muốn là gì?

Trạng thái mong muốn (desired state) là mô tả về cách hạ tầng cần tồn tại tại một thời điểm hoặc trong một giai đoạn vận hành. Mô tả này có thể bao gồm:

- Những tài nguyên cần có, chẳng hạn mạng, subnet, máy ảo, cơ sở dữ liệu và bộ cân bằng tải.
- Thuộc tính của từng tài nguyên, chẳng hạn kích thước máy, phiên bản hệ điều hành, vùng triển khai, nhãn và cấu hình lưu trữ.
- Quan hệ giữa các tài nguyên, ví dụ máy ảo nằm trong subnet nào hoặc dịch vụ nào được phép truy cập cơ sở dữ liệu.
- Số lượng và điều kiện vận hành, ví dụ luôn có ba bản sao ứng dụng hoặc dịch vụ phải được bật khi máy khởi động.
- Ràng buộc về bảo mật, tính sẵn sàng, sao lưu, chi phí và tuân thủ.

Trạng thái mong muốn là căn cứ để đánh giá hạ tầng có đang đáp ứng yêu cầu hay không. Nó cần đủ rõ để công cụ hoặc người vận hành có thể xác định kết quả cần đạt, đồng thời tránh đưa những chi tiết triển khai không cần thiết vào định nghĩa.

Ví dụ, yêu cầu “triển khai một dịch vụ web” còn quá chung chung. Một mô tả có thể kiểm tra được hơn là: dịch vụ chạy trên hai máy ảo trong subnet riêng; chỉ bộ cân bằng tải công khai được phép nhận kết nối từ Internet; máy ứng dụng chỉ nhận lưu lượng từ bộ cân bằng tải; dữ liệu được sao lưu hàng ngày. Các yêu cầu này xác định tài nguyên, số lượng, quan hệ mạng và một số điều kiện vận hành.

## 2. Khai báo trạng thái mong muốn

Trong cách tiếp cận khai báo (declarative), người viết mô tả **hệ thống cần ở trạng thái nào**. Công cụ đọc định nghĩa, đối chiếu với thông tin về hạ tầng hiện có rồi xác định các thao tác cần thiết để đưa hệ thống đến trạng thái đó.

Người viết không nhất thiết phải chỉ rõ từng lệnh API hoặc thứ tự mọi thao tác cấp phát. Thay vào đó, định nghĩa nêu tài nguyên, thuộc tính và quan hệ phụ thuộc. Công cụ có thể tính thứ tự thực hiện dựa trên đồ thị phụ thuộc và quy tắc của provider.

Ví dụ Terraform rút gọn sau khai báo một mạng và một subnet:

```hcl
variable "network_cidr" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

resource "aws_vpc" "application" {
  cidr_block = var.network_cidr

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.subnet_cidr

  tags = {
    Name = "application-subnet"
  }
}
```

Định nghĩa cho biết cần có một VPC và một subnet thuộc VPC đó. Tham chiếu `aws_vpc.application.id` thể hiện phụ thuộc: subnet cần định danh của VPC. Terraform có thể dựa vào quan hệ này để tạo VPC trước rồi tạo subnet. Nếu tài nguyên đã tồn tại và phù hợp với định nghĩa, công cụ có thể không cần tạo mới.

Một quy trình điển hình với công cụ khai báo gồm:

1. Viết hoặc cập nhật định nghĩa trạng thái mong muốn.
2. Kiểm tra cú pháp và tính hợp lệ của cấu hình.
3. Đọc thông tin tài nguyên hiện tại và tạo kế hoạch thay đổi.
4. Rà soát kế hoạch, xác nhận đúng môi trường và tác động.
5. Áp dụng kế hoạch đã được chấp thuận.
6. Xác minh hạ tầng sau thay đổi.

Với Terraform, `terraform plan` cho biết những thao tác dự kiến; `terraform apply` thực hiện các thay đổi đã được chấp thuận. Đây là những lệnh trong quy trình làm việc, nhưng cấu hình Terraform vẫn mô tả trạng thái đích thay vì liệt kê trực tiếp từng lệnh tạo VPC, subnet hay máy ảo.

### Ưu điểm và giới hạn

Khai báo trạng thái mong muốn giúp định nghĩa hạ tầng dễ đọc, có thể tái sử dụng và thuận lợi khi so sánh giữa các môi trường. Công cụ có thể tính toán thay đổi dựa trên trạng thái hiện tại, hỗ trợ phát hiện drift và hạn chế việc người viết phải tự duy trì thứ tự từng lệnh.

Tuy nhiên, cách khai báo không tự bảo đảm mọi thay đổi đều an toàn. Một thuộc tính thay đổi có thể khiến công cụ thay thế tài nguyên hoặc xóa dữ liệu. Kế hoạch vẫn cần được xem xét, đặc biệt khi liên quan đến lưu trữ, mạng, danh tính và tài nguyên production. Ngoài ra, không phải mọi quy trình vận hành đều có thể biểu diễn gọn bằng trạng thái cuối; một số công việc cần thao tác theo thứ tự hoặc có điều kiện.

## 3. Mô tả chuỗi thao tác

Trong cách tiếp cận mệnh lệnh hoặc theo thủ tục (imperative/procedural), người viết mô tả **các bước cần chạy và thứ tự thực hiện**. Mỗi bước thường gọi một lệnh, API, chương trình hoặc công cụ để tạo hay thay đổi hệ thống.

Ví dụ, một kịch bản shell có thể thực hiện các thao tác chuẩn bị máy chủ theo trình tự:

```bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx
```

Kịch bản trên lần lượt cập nhật danh sách gói, cài Nginx, bật dịch vụ khi khởi động và khởi chạy dịch vụ. Người viết trực tiếp mô tả các thao tác. `set -euo pipefail` giúp kịch bản dừng khi một số lỗi xảy ra, nhưng không tự giải quyết mọi tình huống một phần công việc đã hoàn tất.

Một chuỗi thao tác thường cần xác định rõ:

- **Thứ tự:** thao tác nào phải hoàn tất trước thao tác nào.
- **Điều kiện:** khi nào một bước được phép chạy hoặc phải bỏ qua.
- **Đầu vào và đầu ra:** bước trước cung cấp dữ liệu gì cho bước sau.
- **Xử lý lỗi:** dừng, thử lại, khôi phục hoặc thực hiện thao tác bù khi có lỗi.
- **Tính lặp lại:** điều gì xảy ra nếu toàn bộ chuỗi được chạy lần thứ hai.

Mô tả theo trình tự phù hợp với công việc có nhiều bước phụ thuộc, quy trình bảo trì, di chuyển dữ liệu, phối hợp API hoặc các thao tác cần phản ứng theo kết quả trung gian. Đổi lại, người viết phải quản lý trạng thái và trường hợp lỗi cẩn thận. Nếu kịch bản luôn chạy lệnh tạo mới mà không kiểm tra tài nguyên đã tồn tại, lần chạy tiếp theo có thể thất bại hoặc tạo ra tài nguyên trùng lặp.

## 4. So sánh hai cách mô tả

| Khía cạnh | Khai báo trạng thái mong muốn | Mô tả chuỗi thao tác |
|---|---|---|
| Trọng tâm | Kết quả hệ thống cần đạt | Các bước để tạo ra kết quả |
| Câu hỏi chính | Hạ tầng cần có những gì và ở trạng thái nào? | Cần thực hiện lệnh hoặc thao tác nào, theo thứ tự nào? |
| Thứ tự thực hiện | Công cụ thường suy ra từ quan hệ phụ thuộc | Người viết hoặc workflow xác định rõ |
| Đối chiếu trạng thái | Thường là chức năng cốt lõi của công cụ | Cần tự xây dựng hoặc dùng thêm công cụ kiểm tra |
| Chạy lặp lại | Thường thuận lợi nếu công cụ và provider hỗ trợ quản lý trạng thái đúng cách | Phụ thuộc cách viết lệnh, kiểm tra điều kiện và xử lý trạng thái đã có |
| Ví dụ | Terraform, định nghĩa Kubernetes | Shell script, các lệnh gọi API theo thứ tự |
| Phù hợp khi | Quản lý vòng đời tài nguyên và trạng thái hạ tầng | Điều phối thao tác, quy trình nhiều bước và công việc có điều kiện |

Đây là khác biệt về cách mô tả và trách nhiệm, không phải ranh giới tuyệt đối giữa các sản phẩm. Một công cụ có thể hỗ trợ cả hai cách tiếp cận. Một kịch bản có thể gọi công cụ khai báo để quản lý tài nguyên; một công cụ khai báo cũng có thể chạy các bước provisioner hoặc tích hợp với quy trình bên ngoài trong một số trường hợp.

## 5. Tính lặp lại và tính hội tụ

Một đặc tính quan trọng khi mô tả hạ tầng là khả năng chạy lại quy trình mà không tạo ra thay đổi ngoài dự kiến.

**Idempotency (tính lũy đẳng)** nghĩa là thực hiện cùng một thao tác nhiều lần tạo ra kết quả tương đương với thực hiện một lần, khi các điều kiện liên quan không đổi. Ví dụ, thao tác “đảm bảo gói Nginx đã được cài đặt” có thể được chạy nhiều lần mà không cài thêm một bản sao. Ngược lại, thao tác “tạo một máy ảo mới” có thể tạo thêm máy mỗi lần chạy nếu không có cơ chế nhận diện tài nguyên đã tồn tại.

**Convergence (tính hội tụ)** là quá trình đưa hệ thống về gần hoặc đạt trạng thái mong muốn. Một công cụ quản lý cấu hình có thể kiểm tra từng thuộc tính rồi sửa những điểm chưa phù hợp. Một bộ điều khiển Kubernetes liên tục quan sát số bản sao thực tế và tạo thêm hoặc loại bỏ pod để số lượng phù hợp với khai báo.

Ví dụ Ansible dưới đây dùng các module khai báo trạng thái cho từng tác vụ, dù playbook vẫn tổ chức các tác vụ theo trình tự:

```yaml
- name: Ensure web service is ready
  hosts: web_servers
  become: true
  tasks:
    - name: Ensure nginx package is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx starts at boot and is running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Ansible thực hiện task cài gói trước rồi đến task quản lý dịch vụ. Các module nhận trạng thái cần đạt (`present`, `enabled`, `started`) và thường chỉ thay đổi hệ thống khi phát hiện khác biệt. Đây là ví dụ cho thấy mô tả theo chuỗi thao tác vẫn có thể chứa các bước khai báo trạng thái.

Idempotency không có nghĩa mọi thao tác đều an toàn khi chạy lại. Gửi email, tạo bản sao lưu mới, xoay khóa hoặc tăng số lượng bản ghi có thể tạo tác động mới mỗi lần. Với những thao tác này, cần khóa định danh yêu cầu, kiểm tra trạng thái, dùng cơ chế chống thực hiện trùng hoặc thiết kế bước bù phù hợp.

## 6. Quan hệ phụ thuộc và thứ tự thao tác

Khi mô tả hạ tầng, cần phân biệt phụ thuộc giữa tài nguyên với thứ tự của quy trình vận hành.

**Phụ thuộc tài nguyên** thể hiện một đối tượng cần thông tin hoặc sự tồn tại của đối tượng khác. Ví dụ, subnet cần VPC; máy ảo cần subnet; bản ghi DNS có thể cần địa chỉ của bộ cân bằng tải. Công cụ IaC khai báo thường tạo đồ thị phụ thuộc từ các tham chiếu và dùng đồ thị đó để xác định thứ tự thao tác.

**Thứ tự quy trình** thể hiện một bước công việc chỉ được chạy khi bước khác đạt điều kiện. Ví dụ, cần kiểm tra kết nối mạng trước khi chạy kiểm thử tích hợp; cần phê duyệt kế hoạch trước khi áp dụng; cần xác minh dịch vụ trước khi kết thúc phát hành. Đây là trách nhiệm thường thuộc pipeline hoặc công cụ điều phối.

```mermaid
flowchart TD
    A[Định nghĩa mạng] --> B[Tạo VPC]
    B --> C[Tạo subnet]
    C --> D[Tạo máy ứng dụng]
    D --> E[Kiểm tra kết nối]
    E --> F{Kiểm tra đạt?}
    F -- Có --> G[Tiếp tục phát hành]
    F -- Không --> H[Dừng và xử lý lỗi]
```

Trong sơ đồ, quan hệ VPC → subnet → máy ứng dụng là phụ thuộc tài nguyên. Bước kiểm tra kết nối và điều kiện tiếp tục phát hành thuộc luồng công việc. Nếu trộn lẫn hai loại quan hệ, cấu hình có thể trở nên khó hiểu hoặc bỏ sót điều kiện vận hành quan trọng.

## 7. Kết hợp khai báo và chuỗi thao tác

Trong thực tế, quy trình IaC thường kết hợp hai cách mô tả:

1. Dùng định nghĩa khai báo để mô tả mạng, máy chủ, quyền, lưu trữ và các tài nguyên nền tảng.
2. Dùng công cụ IaC để tính toán kế hoạch thay đổi và áp dụng tài nguyên theo quan hệ phụ thuộc.
3. Dùng pipeline để tổ chức kiểm tra, phê duyệt, áp dụng và xác minh theo đúng điều kiện.
4. Dùng công cụ quản lý cấu hình hoặc kịch bản để chuẩn bị hệ điều hành, cài phần mềm và thực hiện tác vụ sau cấp phát khi cần.
5. Thu thập kết quả và đưa các thay đổi lâu dài trở lại mã nguồn IaC hoặc cấu hình được quản lý.

Ví dụ, pipeline triển khai ứng dụng có thể chạy kiểm tra định dạng và xác thực mã IaC, tạo kế hoạch, chờ phê duyệt, áp dụng hạ tầng, cấu hình máy chủ rồi kiểm tra endpoint của ứng dụng. IaC quản lý trạng thái tài nguyên; công cụ cấu hình chuẩn bị phần mềm; pipeline điều phối thứ tự và điều kiện giữa các bước.

Không nên dùng một tập lệnh tùy ý để thay đổi lâu dài tài nguyên mà IaC đang quản lý mà không cập nhật định nghĩa tương ứng. Làm như vậy tạo ra configuration drift: trạng thái thực tế không còn khớp với mã. Khi cần thao tác trực tiếp trong tình huống khẩn cấp, nhóm nên ghi nhận lý do, người thực hiện và thời hạn; sau đó cập nhật mã hoặc khôi phục trạng thái đã thống nhất qua quy trình kiểm soát.

## 8. Chọn cách mô tả phù hợp

Có thể dùng các câu hỏi sau khi thiết kế một quy trình:

- **Có thể mô tả rõ trạng thái cuối cùng không?** Nếu có, ưu tiên khai báo tài nguyên và thuộc tính để công cụ đối chiếu trạng thái.
- **Có phụ thuộc tài nguyên không?** Thể hiện bằng tham chiếu hoặc cơ chế phụ thuộc được công cụ hỗ trợ, tránh tự duy trì thứ tự thủ công khi không cần thiết.
- **Có bước cần kết quả trung gian hoặc quyết định không?** Dùng chuỗi thao tác hoặc workflow để mô tả điều kiện, phê duyệt, chờ và xử lý lỗi.
- **Chạy lại có an toàn không?** Xác định tác động của lần chạy thứ hai, thêm kiểm tra trạng thái hoặc cơ chế chống lặp khi cần.
- **Có thể thất bại giữa chừng không?** Xác định tài nguyên hoặc bước nào đã hoàn tất, cách tiếp tục, khôi phục hay thực hiện thao tác bù.
- **Ai được phép thực hiện?** Cấp quyền tối thiểu cho người và pipeline, quản lý bí mật an toàn và lưu nhật ký để truy vết.

Với thay đổi hạ tầng có ảnh hưởng lớn, luôn tạo kế hoạch, rà soát tài nguyên bị thêm, cập nhật, thay thế hoặc xóa trước khi áp dụng. Sau triển khai, kiểm tra trạng thái tài nguyên và hoạt động thực tế của dịch vụ. Việc một lệnh kết thúc thành công chưa đủ chứng minh toàn bộ hệ thống đã đạt yêu cầu.

## 9. Tình huống thực tế

Một nhóm cần tạo môi trường thử nghiệm cho ứng dụng web. Nhóm khai báo một mạng riêng, hai subnet, hai máy ứng dụng và một bộ cân bằng tải. Các tham chiếu giữa tài nguyên giúp công cụ xác định thứ tự cấp phát. Nhóm tạo kế hoạch và xác nhận không có thao tác xóa tài nguyên đang chứa dữ liệu trước khi áp dụng.

Sau khi máy chủ được tạo, pipeline chạy playbook Ansible để cài Nginx và bảo đảm dịch vụ đang hoạt động. Tiếp theo, pipeline kiểm tra endpoint qua bộ cân bằng tải. Nếu kiểm tra thất bại, quy trình dừng và lưu kết quả để nhóm xử lý; nếu thành công, môi trường được đánh dấu sẵn sàng cho kiểm thử ứng dụng.

Ở ví dụ này, định nghĩa Terraform mô tả trạng thái hạ tầng; playbook mô tả các tác vụ cấu hình theo trình tự; pipeline điều phối các giai đoạn và điều kiện. Mỗi phần có trách nhiệm rõ ràng, giúp nhóm xác định nơi cần cập nhật khi yêu cầu thay đổi.

## 10. Những điểm cần ghi nhớ

- Khai báo trạng thái mong muốn mô tả kết quả cần đạt; công cụ xác định các thao tác để đưa hạ tầng đến trạng thái đó.
- Mô tả chuỗi thao tác chỉ rõ lệnh, thứ tự, điều kiện và cách xử lý lỗi.
- Hai cách tiếp cận có thể kết hợp trong cùng một quy trình IaC.
- Tính lặp lại, idempotency và khả năng hội tụ giúp quy trình ổn định khi chạy nhiều lần.
- Phụ thuộc giữa tài nguyên khác với điều kiện và thứ tự của workflow.
- Kế hoạch thay đổi, kiểm soát quyền, quản lý bí mật và xác minh sau triển khai là những phần quan trọng của quy trình an toàn.

Khi mô tả hạ tầng, hãy bắt đầu từ trạng thái mà hệ thống cần đạt, sau đó xác định những bước thực sự cần được điều phối. Cách tổ chức này giúp định nghĩa hạ tầng dễ hiểu, quy trình có thể lặp lại và thay đổi có thể được rà soát trước khi tác động đến môi trường đang vận hành.
