# Tài nguyên và thuộc tính trong mô hình khai báo

Infrastructure as Code (IaC) thường mô tả hạ tầng bằng cách khai báo **tài nguyên cần có** và **các thuộc tính mong muốn** của chúng. Người viết cấu hình xác định hệ thống cần đạt trạng thái nào; công cụ IaC phân tích mô tả đó, đối chiếu với trạng thái đã biết và trạng thái thực tế, rồi xác định những thao tác cần thiết để tiến gần đến trạng thái mong muốn.

Mô hình khai báo giúp người vận hành tập trung vào kết quả cần đạt thay vì phải tự viết thứ tự từng lệnh tạo, sửa và xóa tài nguyên. Để sử dụng mô hình này chính xác, cần hiểu tài nguyên được biểu diễn ra sao, thuộc tính nào do người dùng cấu hình, thuộc tính nào do nền tảng tạo ra, và các tham chiếu giữa tài nguyên hình thành quan hệ phụ thuộc như thế nào.

## 1. Tư duy khai báo: mô tả kết quả mong muốn

Trong cách tiếp cận khai báo, cấu hình nêu trạng thái đích. Ví dụ, thay vì viết một chuỗi lệnh thủ công để tạo mạng, subnet rồi máy chủ, người dùng khai báo rằng cần có một mạng với dải địa chỉ xác định, một subnet thuộc mạng đó và một máy chủ được đặt trong subnet.

Công cụ IaC chịu trách nhiệm diễn giải cấu hình và xác định kế hoạch thực hiện. Nếu tài nguyên chưa tồn tại, công cụ có thể tạo nó; nếu một thuộc tính cần thay đổi, công cụ xác định thao tác cập nhật hoặc thay thế; nếu tài nguyên không còn được khai báo, công cụ có thể đề xuất xóa tài nguyên đang được quản lý, tùy hành vi và chính sách của công cụ.

Điều này khác với cách tiếp cận mệnh lệnh (imperative), trong đó người vận hành mô tả trực tiếp các bước cần chạy. Hai cách có thể kết hợp trong cùng một hệ thống, nhưng mỗi phần cần có ranh giới rõ ràng. Một script mệnh lệnh có thể thực hiện tác vụ khởi tạo hoặc migration, trong khi IaC khai báo tài nguyên nền tảng. Nếu cả hai cùng thay đổi một tài nguyên mà không phối hợp, trạng thái cuối có thể khó dự đoán.

Mô hình khai báo không có nghĩa là công cụ tự hiểu mọi ý định. Người viết vẫn phải chọn đúng loại tài nguyên, cung cấp thuộc tính bắt buộc, khai báo quan hệ và hiểu hành vi vòng đời mà provider hỗ trợ.

## 2. Tài nguyên là đơn vị được quản lý

**Tài nguyên (resource)** là một đối tượng hạ tầng hoặc dịch vụ mà công cụ IaC có thể quản lý thông qua provider, plugin, driver hoặc API. Ví dụ gồm mạng ảo, subnet, máy ảo, bucket, database, bản ghi DNS, role IAM và firewall rule.

Trong Terraform, một khối resource thường có dạng:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "application-network"
  }
}
~~~

Khối này có ba phần quan trọng:

- Từ khóa resource cho biết đây là khai báo một tài nguyên do provider quản lý.
- Loại tài nguyên aws_vpc xác định loại đối tượng và schema mà provider cung cấp.
- Tên cục bộ main giúp tham chiếu đến tài nguyên này trong cấu hình.

Trong Terraform, địa chỉ cấu hình của ví dụ là aws_vpc.main. Địa chỉ này giúp công cụ và người vận hành xác định tài nguyên trong cấu hình và state. Khi sử dụng count hoặc for_each, địa chỉ còn có chỉ số hoặc khóa để phân biệt từng instance.

Tên cục bộ không phải mã định danh của tài nguyên trên nền tảng đích. Provider thường trả về một ID thực tế sau khi tạo tài nguyên. Ví dụ, ID của VPC do AWS cấp khác với tên cục bộ main trong mã nguồn. Công cụ lưu mối liên hệ giữa địa chỉ cấu hình và tài nguyên thực tế trong state.

Tài nguyên là một lớp trừu tượng. Một resource block có thể tương ứng với một đối tượng API, hoặc có thể điều phối nhiều thao tác bên dưới tùy cách provider triển khai. Vì vậy, cần đọc tài liệu của loại tài nguyên để hiểu nó đại diện cho điều gì và những giới hạn nào đi kèm.

## 3. Thuộc tính mô tả tài nguyên

**Thuộc tính (attribute)** là dữ liệu mô tả hoặc nhận diện một tài nguyên. Một số thuộc tính do người dùng khai báo để biểu đạt trạng thái mong muốn; một số được provider hoặc nền tảng tính toán và trả về.

Với ví dụ VPC, thuộc tính cidr_block mô tả dải địa chỉ mà người dùng muốn. Thuộc tính tags cung cấp metadata. Sau khi tạo, provider có thể trả về id, arn hoặc các thông tin khác mà nền tảng cấp.

Có thể phân loại thuộc tính theo vai trò:

| Nhóm thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Đầu vào bắt buộc | Người dùng phải cung cấp để tạo hoặc cấu hình tài nguyên | Dải CIDR của một mạng |
| Đầu vào tùy chọn | Người dùng có thể khai báo để điều chỉnh hành vi | Tag, mô tả hoặc tùy chọn giám sát |
| Thuộc tính được tính toán | Provider hoặc nền tảng trả về sau khi đọc hoặc tạo tài nguyên | ID, ARN, địa chỉ IP được cấp tự động |
| Thuộc tính nhạy cảm | Có thể chứa hoặc đại diện cho dữ liệu cần bảo vệ | Mật khẩu khởi tạo, token hoặc secret |
| Thuộc tính lồng nhau | Một nhóm cấu hình con gồm nhiều trường liên quan | Quy tắc ingress, cấu hình đĩa hoặc health check |

Schema của provider xác định thuộc tính nào bắt buộc, tùy chọn, chỉ đọc, nhạy cảm hoặc có thể thay đổi. Một thuộc tính có thể là tùy chọn nhưng vẫn có giá trị mặc định do provider hoặc nền tảng áp dụng. Vì vậy, bỏ qua một thuộc tính không nhất thiết đồng nghĩa với việc thuộc tính đó không có giá trị.

Thuộc tính được tính toán thường chưa biết trước khi tạo. Trong một kế hoạch, công cụ có thể hiển thị giá trị là chưa xác định cho đến khi thao tác thực thi hoàn tất. Các tài nguyên khác có thể tham chiếu thuộc tính đó để cấu hình tiếp.

Ví dụ, subnet cần ID của VPC. Ta có thể tham chiếu trực tiếp thuộc tính id của tài nguyên VPC:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}
~~~

Tham chiếu này giúp tránh sao chép một ID được cấp tự động vào cấu hình. Nó cũng thể hiện rằng subnet phụ thuộc vào VPC tương ứng.

## 4. Schema và provider xác định ý nghĩa thuộc tính

Provider là thành phần kết nối công cụ IaC với một nền tảng hoặc dịch vụ. Provider cung cấp các loại tài nguyên, data source và schema mô tả cách cấu hình chúng. Schema cho biết trường nào được chấp nhận, kiểu dữ liệu là gì, trường nào bắt buộc và thay đổi nào có thể khiến tài nguyên bị thay thế.

Ví dụ, provider AWS cung cấp loại tài nguyên cho VPC, subnet, instance và nhiều dịch vụ khác. Một provider khác có thể cung cấp loại tài nguyên tương đương nhưng tên trường, kiểu dữ liệu và hành vi vòng đời khác nhau. Không nên suy luận rằng hai provider có tài nguyên tên gần giống nhau sẽ xử lý mọi thuộc tính theo cùng cách.

Phiên bản provider cũng ảnh hưởng đến schema và hành vi. Một phiên bản mới có thể bổ sung thuộc tính, thay đổi cách xác thực hoặc ngừng hỗ trợ một trường cũ. Do đó, dự án nên khai báo ràng buộc phiên bản provider và cập nhật có kiểm soát. Trước khi nâng phiên bản, cần đọc thay đổi tương thích và kiểm tra kế hoạch phát sinh.

Trong Terraform, khối terraform và required_providers có thể khai báo nguồn và ràng buộc phiên bản provider. Ví dụ minh họa:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Ràng buộc phiên bản cần phù hợp với quy trình quản lý dependency của dự án. Tệp khóa provider được tạo trong quá trình khởi tạo giúp ghi nhận phiên bản cụ thể đã chọn, để các lần chạy có thể cài cùng phiên bản trong điều kiện tương thích.

## 5. Quan hệ giữa tài nguyên và thuộc tính tham chiếu

Một hạ tầng hiếm khi chỉ gồm một tài nguyên độc lập. Các tài nguyên thường kết nối thông qua ID, tên, địa chỉ, ARN hoặc các thuộc tính đầu ra. Ví dụ:

~~~mermaid
flowchart TD
    A["VPC<br/>aws_vpc.main"] -->|"id"| B["Subnet<br/>aws_subnet.application"]
    B -->|"id"| C["Máy ảo<br/>aws_instance.application"]
    C -->|"private_ip"| D["Cấu hình ứng dụng"]
    E["Security group"] -->|"id"| C
~~~

Khi một thuộc tính tham chiếu đầu ra của tài nguyên khác, công cụ có thể suy ra quan hệ phụ thuộc và sắp xếp thứ tự thao tác. Trong ví dụ trên, VPC phải sẵn sàng trước khi subnet được tạo; subnet phải có trước khi máy ảo được đặt vào đó.

Các tham chiếu cũng giúp cấu hình thích nghi khi giá trị đầu ra thay đổi. Nếu ID của VPC được cấp lại trong một môi trường mới, subnet vẫn lấy ID từ tài nguyên tương ứng thay vì giữ một giá trị cũ được sao chép thủ công.

Không phải mọi quan hệ đều được thể hiện bằng thuộc tính tham chiếu. Nếu một tài nguyên cần chờ một tài nguyên khác vì lý do vận hành nhưng không có trường cấu hình nào tham chiếu trực tiếp, Terraform hỗ trợ meta-argument depends_on để khai báo phụ thuộc tường minh. Chỉ nên dùng khi quan hệ đó thực sự cần thiết và không thể được biểu đạt rõ bằng tham chiếu dữ liệu.

Tham chiếu sai có thể tạo ra một đồ thị hợp lệ về cú pháp nhưng không đúng về ý định. Ví dụ, một máy chủ có thể được gắn vào subnet của môi trường thử nghiệm thay vì môi trường sản xuất nếu tham chiếu nhầm module hoặc workspace. Cần xem xét cả tên, đầu vào và ranh giới môi trường khi rà soát cấu hình.

## 6. Thuộc tính đầu vào, đầu ra và data source

Trong mô hình khai báo, cần phân biệt ba khái niệm:

- **Đầu vào (input):** giá trị được cung cấp cho tài nguyên, thường là literal, biến hoặc tham chiếu từ tài nguyên khác.
- **Đầu ra (output):** giá trị được công bố để module hoặc người gọi sử dụng, ví dụ ID của mạng hoặc endpoint của dịch vụ.
- **Data source:** truy vấn thông tin về một đối tượng đã tồn tại để sử dụng trong cấu hình mà không khai báo công cụ tạo đối tượng đó.

Ví dụ, một module mạng có thể nhận dải CIDR làm đầu vào và xuất ID VPC:

~~~hcl
variable "vpc_cidr" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

Một module ứng dụng có thể nhận vpc_id đó để tạo subnet. Cách truyền đầu ra qua đầu vào giúp các module giao tiếp mà không cần biết chi tiết nội bộ của nhau.

Data source được dùng khi cần đọc một tài nguyên đã tồn tại, chẳng hạn lấy thông tin một VPC được nhóm nền tảng quản lý:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
~~~

Data source đọc thông tin của đối tượng và cho phép cấu hình tham chiếu đến thuộc tính của nó. Nó không đồng nghĩa với việc module hiện tại sở hữu vòng đời của VPC. Phân biệt resource và data source giúp tránh vô tình tạo, thay thế hoặc xóa một tài nguyên do nhóm khác quản lý.

## 7. Từ thay đổi thuộc tính đến hành động vòng đời

Khi mã nguồn thay đổi, công cụ so sánh trạng thái mong muốn với thông tin trong state và trạng thái đọc được từ nền tảng. Kết quả là kế hoạch thay đổi. Một thay đổi thuộc tính có thể dẫn đến:

| Kết quả dự kiến | Ý nghĩa |
|---|---|
| Không thay đổi | Tài nguyên đã phù hợp với mô tả và không cần thao tác |
| Tạo mới | Tài nguyên được khai báo nhưng chưa tồn tại trong phạm vi quản lý |
| Cập nhật tại chỗ | Provider có thể thay đổi thuộc tính mà không thay thế tài nguyên |
| Thay thế | Thay đổi thuộc tính yêu cầu hủy tài nguyên cũ và tạo tài nguyên mới |
| Xóa | Tài nguyên đang được quản lý không còn trong cấu hình hoặc bị yêu cầu loại bỏ |

Hành vi cụ thể phụ thuộc schema và API của provider. Một thay đổi tên hoặc dải mạng có thể yêu cầu thay thế trong khi thay đổi tag có thể chỉ cập nhật tại chỗ. Không nên dự đoán hành vi chỉ dựa vào tên thuộc tính; hãy kiểm tra kế hoạch và tài liệu của loại tài nguyên.

Ví dụ, nếu đổi dải CIDR của một VPC, kế hoạch có thể đề xuất thay thế VPC. Việc đó ảnh hưởng đến subnet, máy chủ và các tài nguyên phụ thuộc. Trước khi áp dụng, cần xem toàn bộ đồ thị thay đổi, dữ liệu đang tồn tại và phương án chuyển đổi.

Nếu một tài nguyên bị xóa khỏi cấu hình, công cụ có thể đề xuất xóa đối tượng tương ứng đang được quản lý. Vì vậy, xóa một khối resource là thay đổi vòng đời có tác động thực tế, không chỉ là xóa vài dòng văn bản. Với tài nguyên chứa dữ liệu hoặc dùng chung, cần xem xét chính sách bảo vệ, retention và quyền sở hữu trước khi thực thi.

## 8. State liên kết khai báo với tài nguyên thực tế

State là bản ghi giúp công cụ IaC theo dõi những tài nguyên mà nó quản lý. Trong Terraform, state liên kết địa chỉ tài nguyên trong cấu hình với ID và các thuộc tính đã biết từ nền tảng. Nó hỗ trợ xác định tài nguyên nào tương ứng với khai báo nào và làm cơ sở cho kế hoạch tiếp theo.

State không phải là bản khai báo mong muốn và cũng không phải bản sao đầy đủ của nền tảng. Mã nguồn mô tả ý định; state ghi nhận ánh xạ và thông tin đã biết; nền tảng đích chứa trạng thái thực tế. Ba nguồn thông tin này có thể khác nhau khi có thao tác ngoài IaC hoặc khi một lần thực thi bị gián đoạn.

Nếu cần đưa một tài nguyên đã tồn tại vào quản lý, nhóm cần dùng quy trình import được công cụ hỗ trợ để tạo ánh xạ giữa địa chỉ cấu hình và ID thực tế. Trước khi import, cần viết cấu hình phù hợp và xác minh tài nguyên đúng môi trường. Nếu chỉ tạo thêm một khai báo mà không import tài nguyên hiện hữu, công cụ có thể hiểu rằng cần tạo một đối tượng mới.

State có thể chứa dữ liệu nhạy cảm tùy loại tài nguyên và provider. Cần lưu state trong backend có kiểm soát truy cập, mã hóa và cơ chế khóa phù hợp; hạn chế tải hoặc chia sẻ bản sao state ngoài quy trình.

## 9. Những lỗi thường gặp khi mô hình hóa tài nguyên

- **Nhầm tên cục bộ với ID thực tế:** tên trong mã nguồn chỉ giúp định danh trong cấu hình; ID do nền tảng cấp cần được lấy từ thuộc tính đầu ra.
- **Khai báo thiếu thuộc tính bắt buộc:** cấu hình có thể không vượt qua kiểm tra schema hoặc không thể tạo tài nguyên.
- **Sao chép giá trị động vào nhiều nơi:** ID, địa chỉ hoặc ARN có thể thay đổi theo môi trường; nên tham chiếu từ tài nguyên hoặc data source thích hợp.
- **Nhầm resource với data source:** data source đọc đối tượng hiện hữu, còn resource mô tả đối tượng mà công cụ quản lý vòng đời.
- **Không xem xét thuộc tính thay thế:** một thay đổi nhỏ trong mã có thể gây thay thế tài nguyên và ảnh hưởng các phụ thuộc.
- **Quản lý trùng một tài nguyên:** nhiều state hoặc nhiều công cụ cùng sở hữu một đối tượng có thể tạo ra xung đột và sai lệch.
- **Đưa bí mật trực tiếp vào cấu hình:** giá trị nhạy cảm có thể xuất hiện trong repository, log hoặc state; nên dùng cơ chế secret được kiểm soát.
- **Bỏ qua khác biệt phiên bản provider:** schema và hành vi tài nguyên có thể thay đổi khi nâng cấp provider.

Khi rà soát một mô hình tài nguyên, hãy kiểm tra loại tài nguyên và provider, các thuộc tính bắt buộc, giá trị đầu vào, thuộc tính được tính toán, tham chiếu phụ thuộc, địa chỉ state và hành vi vòng đời. Kế hoạch thay đổi giúp xác nhận công cụ sẽ thực hiện những thao tác nào trước khi các thao tác đó tác động đến môi trường thật.

## 10. Tư duy mô hình hóa có thể tái sử dụng

Một mô hình tài nguyên dễ bảo trì thường có các đặc điểm:

- Mỗi tài nguyên có mục đích, tên và phạm vi sở hữu rõ ràng.
- Thuộc tính cấu hình được tách thành biến đầu vào khi cần dùng lại giữa môi trường.
- Các giá trị đầu ra quan trọng được công bố qua output hoặc giao diện module.
- Quan hệ giữa tài nguyên được biểu đạt bằng tham chiếu để công cụ suy ra thứ tự phụ thuộc.
- Tài nguyên dùng chung được truy vấn hoặc nhận đầu vào qua giao diện đã thống nhất.
- Phiên bản provider được kiểm soát và state được bảo vệ.
- Thay đổi vòng đời được xem xét qua kế hoạch trước khi thực thi.

Mô hình khai báo là nền tảng để tổ chức module, quản lý phụ thuộc, kiểm soát state và phát hiện sai lệch cấu hình. Khi hiểu rõ tài nguyên và thuộc tính, người vận hành có thể đọc cấu hình để biết hệ thống cần có gì, lần theo tham chiếu để hiểu các thành phần liên kết ra sao và đọc kế hoạch để đánh giá tác động trước khi thay đổi hạ tầng.
