# Phân biệt cấu hình có cấu trúc với một tập lệnh tự động hóa

Khi tự động hóa hạ tầng, nhóm vận hành có thể viết một tập lệnh gọi các lệnh CLI theo thứ tự, hoặc mô tả tài nguyên bằng một cấu hình có cấu trúc để công cụ chuyên dụng đọc và thực thi. Cả hai cách đều có thể giảm thao tác thủ công, nhưng chúng thể hiện ý định, theo dõi trạng thái và xử lý thay đổi theo những cách khác nhau.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, Infrastructure as Code (IaC) tập trung mô tả trạng thái hạ tầng mong muốn, quản lý quan hệ phụ thuộc, state và sai lệch cấu hình để tái tạo môi trường nhất quán. Hiểu ranh giới giữa cấu hình có cấu trúc và tập lệnh tự động hóa giúp chọn đúng cách biểu diễn, kiểm tra và vận hành hạ tầng.

## Cấu hình có cấu trúc là gì?

**Cấu hình có cấu trúc (structured configuration)** mô tả các đối tượng cần quản lý cùng thuộc tính, quan hệ và ràng buộc của chúng theo một mô hình mà công cụ có thể phân tích. Thay vì liệt kê từng lệnh cần chạy, người viết khai báo tài nguyên nào cần tồn tại và các thuộc tính mong muốn của tài nguyên đó.

Một cấu hình IaC thường có những thành phần sau:

- **Tài nguyên:** đối tượng được quản lý, chẳng hạn mạng ảo, subnet, máy ảo, cơ sở dữ liệu hoặc quyền truy cập.
- **Thuộc tính:** thông số mô tả tài nguyên, như CIDR, kích thước máy, vùng triển khai hoặc nhãn.
- **Tham chiếu:** liên kết giữa các tài nguyên, chẳng hạn subnet thuộc một VPC hoặc máy ảo sử dụng subnet.
- **Đầu vào và đầu ra:** biến cấu hình nhận giá trị từ môi trường và các giá trị được xuất để thành phần khác sử dụng.
- **Ràng buộc và metadata:** phiên bản provider, điều kiện hợp lệ, nhãn, chính sách hoặc thông tin phục vụ kiểm soát.

Ví dụ, Terraform dùng HCL để khai báo một mạng và subnet:

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "subnet_cidr" {
  type    = string
  default = "10.20.1.0/24"
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "platform-network"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  tags = {
    Name = "application-subnet"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

Cấu hình nêu rõ hai tài nguyên và các thuộc tính cần có. Biểu thức `aws_vpc.main.id` tạo quan hệ phụ thuộc: subnet cần VPC tồn tại trước để có thể được tạo. Terraform có thể suy ra đồ thị phụ thuộc từ tham chiếu này và sắp xếp các thao tác phù hợp. Người viết không cần tự lấy VPC ID rồi truyền vào lệnh tạo subnet.

Đây là cách mô tả gần với câu hỏi **“trạng thái cuối cùng cần đạt là gì?”**. Công cụ IaC phân tích cấu hình, đọc state và trạng thái thực tế, rồi xác định những thay đổi cần thực hiện để tiến gần đến trạng thái mong muốn.

## Tập lệnh tự động hóa là gì?

**Tập lệnh tự động hóa (automation script)** thường mô tả một chuỗi hành động cần thực hiện. Người viết chỉ rõ lệnh nào chạy trước, lệnh nào chạy sau, dữ liệu đầu ra của bước trước được chuyển sang bước tiếp theo ra sao và cần xử lý lỗi thế nào.

Ví dụ, một shell script có thể gọi AWS CLI để tạo VPC rồi tạo subnet trong VPC đó:

```bash
#!/usr/bin/env bash
set -euo pipefail

VPC_ID=$(aws ec2 create-vpc \
  --cidr-block 10.20.0.0/16 \
  --query 'Vpc.VpcId' \
  --output text)

aws ec2 create-tags \
  --resources "$VPC_ID" \
  --tags Key=Name,Value=platform-network

aws ec2 create-subnet \
  --vpc-id "$VPC_ID" \
  --cidr-block 10.20.1.0/24
```

Script thể hiện rõ trình tự: tạo VPC, lấy ID từ kết quả, gắn tag, rồi tạo subnet. Người viết chịu trách nhiệm truyền dữ liệu giữa các bước và bảo đảm lệnh sau chỉ chạy khi điều kiện cần thiết đã thỏa mãn.

Đoạn script trên chỉ minh họa chuỗi thao tác. Nếu chạy lại, nó có thể tạo thêm VPC mới thay vì nhận diện và điều chỉnh VPC đã tồn tại. Một script dùng trong production cần bổ sung cơ chế kiểm tra tài nguyên hiện có, xác định quyền sở hữu, xử lý lỗi giữa chừng và quy định cách chạy lại an toàn.

## So sánh hai cách biểu diễn

| Khía cạnh | Cấu hình có cấu trúc | Tập lệnh tự động hóa |
| --- | --- | --- |
| Cách diễn đạt | Khai báo tài nguyên và trạng thái mong muốn | Liệt kê các hành động và thứ tự thực hiện |
| Trọng tâm | Đối tượng, thuộc tính, quan hệ và ràng buộc | Lệnh, điều kiện, vòng lặp, dữ liệu và luồng điều khiển |
| Phụ thuộc | Thường được biểu diễn bằng tham chiếu để công cụ xây dựng đồ thị | Thường được thể hiện bằng thứ tự lệnh và logic do người viết thiết kế |
| So sánh với trạng thái thực tế | Công cụ IaC có thể đọc state và refresh tài nguyên để lập kế hoạch | Script phải tự truy vấn và so sánh nếu cần biết trạng thái hiện tại |
| Lặp lại | Công cụ có thể hội tụ về trạng thái mong muốn theo mô hình quản lý | Mức an toàn khi chạy lại phụ thuộc logic idempotence do người viết xây dựng |
| Xem trước thay đổi | Thường có plan hoặc cơ chế preview chuyên biệt | Cần chế độ dry-run hoặc phần kiểm tra do script cung cấp |
| Theo dõi | Có state hoặc metadata quản lý tài nguyên | Có thể cần lưu ID, checkpoint, log và trạng thái thực thi riêng |
| Phạm vi sử dụng | Phù hợp quản lý vòng đời hạ tầng dài hạn | Phù hợp chuỗi tác vụ, điều phối, xử lý một lần hoặc thao tác đặc thù |

Sự khác biệt chính nằm ở **mô hình thực thi và quản lý trạng thái**, không nằm đơn thuần ở phần mở rộng của file. Một file YAML có thể mô tả danh sách tác vụ theo trình tự; một chương trình Python có thể dùng thư viện IaC để khai báo tài nguyên theo mô hình mong muốn. Cần xem nội dung đó thể hiện trạng thái tài nguyên hay chỉ dẫn các bước thực hiện.

## Công cụ IaC xử lý cấu hình như thế nào?

Với một công cụ quản lý theo mô hình khai báo như Terraform, quy trình tổng quát gồm các bước:

1. **Đọc và phân tích cấu hình:** kiểm tra cú pháp, kiểu dữ liệu, biến, module và các khai báo tài nguyên.
2. **Giải quyết tham chiếu và phụ thuộc:** xác định tài nguyên nào cần tài nguyên khác và xây dựng đồ thị thực thi.
3. **Đọc state và trạng thái thực tế:** xác định những tài nguyên đã được công cụ quản lý, đồng thời truy vấn nền tảng qua provider khi cần.
4. **Tính toán kế hoạch:** so sánh trạng thái mong muốn với trạng thái đã biết để đề xuất tạo, cập nhật, thay thế hoặc xóa.
5. **Áp dụng thay đổi:** gọi API thông qua provider theo thứ tự phù hợp và cập nhật state sau các thao tác.

Ví dụ, nếu subnet tham chiếu `aws_vpc.main.id`, Terraform biết subnet phụ thuộc VPC. Khi tạo mới cả hai, công cụ có thể tạo VPC trước rồi mới tạo subnet. Nếu VPC chưa thay đổi và đã được quản lý, công cụ có thể giữ nguyên VPC trong khi xử lý thay đổi ở subnet.

State là thành phần quan trọng của mô hình này. Nó liên kết địa chỉ tài nguyên trong cấu hình với đối tượng trên hệ thống đích và lưu thông tin cần thiết để lập kế hoạch. State cần được lưu ở backend phù hợp, có kiểm soát truy cập và cơ chế khóa khi nhiều người cùng thao tác. Mất hoặc ghi đè state có thể khiến công cụ không còn ánh xạ đúng các tài nguyên đang tồn tại.

Một tập lệnh shell thông thường được thực thi theo các bước mà người viết chỉ định. Nếu muốn script biết VPC đã tồn tại hay chưa, script phải gọi API hoặc CLI để truy vấn; nếu muốn tránh tạo trùng, script phải so sánh kết quả và quyết định hành động. Nếu muốn khôi phục sau khi bước thứ ba thất bại, script phải lưu checkpoint hoặc viết logic bù trừ. Các khả năng này hoàn toàn có thể được xây dựng, nhưng trách nhiệm thiết kế thuộc về tác giả script hoặc thư viện mà script sử dụng.

## Idempotence và khả năng hội tụ

**Idempotence (tính lặp an toàn)** nghĩa là thực hiện cùng một thao tác nhiều lần trong cùng điều kiện không tạo ra thêm thay đổi ngoài ý muốn sau lần đầu. Đây là thuộc tính quan trọng của tự động hóa hạ tầng vì pipeline có thể chạy lại do retry, lỗi mạng hoặc thao tác vận hành.

Một lệnh tạo VPC mới thường không idempotent theo ý nghĩa nghiệp vụ: mỗi lần chạy có thể tạo một VPC khác. Script muốn chạy lại an toàn phải kiểm tra xem tài nguyên có tồn tại và có đúng thuộc quyền quản lý của quy trình hay không trước khi tạo mới.

Ví dụ, logic khái quát cho một script idempotent có thể là:

```text
Tìm tài nguyên theo khóa nhận diện đã quy ước
    Nếu chưa tồn tại:
        Tạo tài nguyên
    Nếu đã tồn tại và cấu hình đúng:
        Không thay đổi
    Nếu đã tồn tại nhưng cấu hình khác:
        Cập nhật hoặc báo lỗi theo chính sách
Xác nhận trạng thái sau thao tác
```

Với công cụ IaC có state và cơ chế đối chiếu, người vận hành thường mô tả trạng thái mong muốn rồi chạy plan/apply để công cụ tính toán thay đổi. Một lần apply tiếp theo khi cấu hình và trạng thái đã đồng nhất thường không cần thay đổi gì. Tuy nhiên, điều này không có nghĩa mọi cấu hình IaC đều tự động an toàn: provider, API, dữ liệu ngoài băng và thao tác không được quản lý có thể tạo ra khác biệt. Cần đọc plan và kiểm tra kết quả sau khi áp dụng.

**Hội tụ (convergence)** nhấn mạnh quá trình đưa hệ thống về trạng thái mong muốn. Một công cụ quản lý cấu hình có thể liên tục kiểm tra và điều chỉnh để đạt trạng thái khai báo. Script cũng có thể thực hiện hội tụ nếu được viết theo kiểu truy vấn trạng thái, so sánh và điều chỉnh; đó là một lựa chọn thiết kế cần được triển khai rõ ràng.

## Khi nào nên dùng cấu hình có cấu trúc?

Cấu hình có cấu trúc thường phù hợp khi nhóm cần quản lý vòng đời của tài nguyên lâu dài và có nhiều môi trường hoặc người cùng thay đổi. Những trường hợp điển hình gồm:

- Tạo và quản lý mạng, máy tính, lưu trữ, cơ sở dữ liệu, danh tính và quyền truy cập.
- Duy trì cấu hình nhất quán giữa development, staging và production.
- Theo dõi quan hệ phụ thuộc giữa các tài nguyên.
- Xem trước thay đổi, rà soát thao tác thay thế hoặc xóa trước khi apply.
- Phát hiện và xử lý configuration drift giữa mã, state và hệ thống thực tế.
- Tổ chức module, review qua Git và kiểm soát phiên bản cấu hình.

Với các yêu cầu này, mô hình tài nguyên và state có thể giúp nhóm hiểu điều gì đang được quản lý, thay đổi nào sắp diễn ra và tài nguyên nào chịu ảnh hưởng.

## Khi nào nên dùng tập lệnh tự động hóa?

Script phù hợp với công việc có trình tự nghiệp vụ rõ ràng, thao tác đặc thù hoặc cần phối hợp nhiều công cụ. Ví dụ:

- Kiểm tra điều kiện trước khi chạy pipeline hoặc trước khi bảo trì.
- Tạo báo cáo, truy vấn API và tổng hợp kết quả từ nhiều hệ thống.
- Chuyển đổi dữ liệu, di chuyển dữ liệu hoặc chạy tác vụ bảo trì có thời điểm bắt đầu và kết thúc.
- Điều phối build, kiểm thử, đóng gói và phát hành artifact.
- Thực hiện một thao tác chưa được provider hoặc công cụ IaC hỗ trợ trực tiếp.
- Gọi quy trình phê duyệt, thông báo hoặc xác minh hậu triển khai.

Script cũng có thể hỗ trợ IaC, chẳng hạn kiểm tra đầu vào trước `terraform plan`, chọn workspace theo quy tắc đã duyệt hoặc tổng hợp đầu ra sau triển khai. Nên để công cụ IaC sở hữu vòng đời tài nguyên và dùng script làm lớp điều phối khi cần.

## Kết hợp hai cách tiếp cận trong một quy trình

Trong CI/CD, cấu hình có cấu trúc và script thường bổ sung cho nhau. Ví dụ, pipeline triển khai một môi trường có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Commit mã IaC và ứng dụng] --> B[Script kiểm tra đầu vào và định dạng]
    B --> C[Validate và kiểm thử cấu hình IaC]
    C --> D[Tạo plan]
    D --> E[Rà soát và phê duyệt thay đổi]
    E --> F[Apply hạ tầng]
    F --> G[Build và kiểm thử ứng dụng]
    G --> H[Triển khai ứng dụng]
    H --> I[Kiểm tra sức khỏe và ghi nhận kết quả]
```

Trong luồng này:

- Cấu hình IaC mô tả tài nguyên cần có và quan hệ giữa chúng.
- Công cụ IaC tính toán và áp dụng thay đổi hạ tầng.
- Script hoặc công cụ CI/CD điều phối các bước, kiểm tra điều kiện và truyền dữ liệu giữa các giai đoạn.
- Bước triển khai ứng dụng phát hành phiên bản phần mềm lên nền tảng đã sẵn sàng.

Việc phân chia này giúp mỗi thành phần có trách nhiệm rõ ràng. Nếu một script cũng tạo subnet trong khi Terraform đang quản lý subnet đó, hai quy trình có thể đưa tài nguyên về những cấu hình khác nhau. Khi cần chuyển quyền quản lý, hãy thực hiện import hoặc di chuyển state theo quy trình có kiểm soát để chỉ có một nguồn sở hữu vòng đời của tài nguyên.

## Các thực hành cần thiết để vận hành an toàn

Với cấu hình có cấu trúc:

- Quản lý mã trong Git, review diff và khóa phiên bản công cụ/provider phù hợp.
- Khai báo biến, kiểu dữ liệu và ràng buộc đầu vào; tránh hard-code giá trị riêng của từng môi trường.
- Dùng module và quy ước đặt tên nhất quán để làm rõ phạm vi tài nguyên.
- Lưu state ở backend phù hợp, bật khóa khi có hỗ trợ và giới hạn quyền đọc/ghi.
- Tạo plan và rà soát thao tác tạo, cập nhật, thay thế, xóa trước khi apply.
- Phát hiện drift và quy định cách xử lý thay đổi ngoài băng.

Với script:

- Bật chế độ xử lý lỗi phù hợp, kiểm tra mã thoát và không bỏ qua lỗi của lệnh con.
- Kiểm tra đầu vào, xác thực phạm vi đích và tránh ghép chuỗi không an toàn khi gọi shell/API.
- Thiết kế retry có giới hạn, timeout, log và xử lý chạy lại an toàn.
- Cung cấp chế độ dry-run nếu thao tác có thể gây thay đổi lớn.
- Xử lý trạng thái chạy dở, dọn dẹp tài nguyên tạm và xác định cách phục hồi.
- Kiểm thử các nhánh lỗi, trường hợp tài nguyên đã tồn tại và trường hợp API trả kết quả không như dự kiến.

Với cả hai cách tiếp cận, không ghi mật khẩu, token hoặc khóa truy cập vào file cấu hình, mã script hay log. Dùng secret manager hoặc cơ chế danh tính của nền tảng, cấp quyền tối thiểu cho từng giai đoạn và kiểm tra quyền truy cập trong CI/CD.

## Những nhầm lẫn thường gặp

- **File YAML không mặc nhiên là cấu hình khai báo.** Một playbook YAML có thể là danh sách tác vụ được thực hiện theo thứ tự. Cần xét mô hình và cách công cụ diễn giải nội dung.
- **Script không mặc nhiên thiếu idempotence.** Tác giả có thể xây dựng logic kiểm tra và hội tụ, nhưng phải tự thiết kế và kiểm thử các trường hợp chạy lại.
- **Cấu hình khai báo không loại bỏ hoàn toàn logic.** Ngôn ngữ cấu hình có thể có biến, biểu thức, vòng lặp và điều kiện. Những tính năng này hỗ trợ mô tả tài nguyên; công cụ vẫn quản lý theo mô hình tài nguyên của nó.
- **Một pipeline không phải là một mô hình quản lý tài nguyên.** Pipeline điều phối công việc; state và cấu hình IaC theo dõi vòng đời tài nguyên.
- **Chạy thành công một lần không chứng minh môi trường có thể tái tạo.** Cần kiểm tra state, quyền, phụ thuộc, dữ liệu đầu vào và khả năng chạy lại trong môi trường tương đương.
- **Không nên để nhiều công cụ cùng thay đổi một tài nguyên.** Xác định rõ công cụ nào sở hữu cấu hình mong muốn và cách công cụ khác tham chiếu đến kết quả.

## Bài tập phân loại

Xác định cách tiếp cận chính cho từng hoạt động và giải thích lý do:

| Hoạt động | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Khai báo VPC, subnet và quan hệ giữa chúng | Cấu hình có cấu trúc | Mô tả tài nguyên và phụ thuộc để công cụ lập kế hoạch |
| Chạy kiểm tra endpoint sau triển khai rồi ghi báo cáo | Script tự động hóa | Là chuỗi hành động kiểm tra và xử lý kết quả |
| Quản lý kích thước máy ảo giữa nhiều môi trường | Cấu hình có cấu trúc | Cần theo dõi trạng thái mong muốn và thay đổi có kiểm soát |
| Chuyển đổi dữ liệu trước một lần nâng cấp | Script hoặc công cụ migration | Là tác vụ có trình tự và logic xử lý dữ liệu |
| Tạo plan, yêu cầu phê duyệt rồi apply | Kết hợp | IaC tạo kế hoạch tài nguyên; pipeline điều phối phê duyệt và thực thi |
| Phát hiện tài nguyên đã tồn tại trước khi tạo mới | Có thể dùng cả hai | Công cụ IaC đối chiếu state; script có thể truy vấn API nếu tự triển khai logic đó |

Trước khi chọn cách làm, hãy xác định ba điều: đối tượng nào cần được quản lý lâu dài, trạng thái và quan hệ của đối tượng được lưu ở đâu, và quy trình cần mô tả trạng thái mong muốn hay điều phối một chuỗi hành động. Với tài nguyên hạ tầng có vòng đời dài, cấu hình có cấu trúc cùng state thường tạo nền tảng quản lý rõ ràng. Với tác vụ điều phối hoặc nghiệp vụ theo trình tự, script là công cụ bổ trợ phù hợp. Kết hợp đúng ranh giới giúp hạ tầng dễ rà soát, kiểm thử và tái tạo hơn.
