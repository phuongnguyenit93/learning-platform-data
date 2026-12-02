# Tệp cấu hình, ngôn ngữ chuyên biệt và ngôn ngữ lập trình tổng quát

Infrastructure as Code (IaC) mô tả hạ tầng bằng văn bản có thể quản lý phiên bản, kiểm tra và thực thi. Cùng một mục tiêu, chẳng hạn tạo mạng riêng, subnet và máy chủ, có thể được biểu diễn bằng nhiều cách: tệp cấu hình theo một schema, ngôn ngữ chuyên biệt cho hạ tầng hoặc ngôn ngữ lập trình tổng quát. Mỗi cách có mức độ biểu đạt, khả năng tái sử dụng và yêu cầu công cụ khác nhau.

Khi chọn cách mô tả hạ tầng, cần phân biệt **định dạng tệp**, **ngôn ngữ mô tả** và **ngôn ngữ lập trình**. YAML hoặc JSON chủ yếu là định dạng biểu diễn dữ liệu; HCL là ngôn ngữ chuyên biệt có cú pháp và ngữ nghĩa phục vụ cấu hình; TypeScript, Python hay Go là ngôn ngữ lập trình tổng quát có thể được dùng thông qua framework IaC. Chúng có thể xuất hiện cùng nhau trong một quy trình, nhưng không có vai trò hoàn toàn giống nhau.

## 1. Ba cách biểu diễn thường gặp trong IaC

### Tệp cấu hình và định dạng dữ liệu

Tệp cấu hình thường chứa các cặp khóa-giá trị, danh sách và cấu trúc lồng nhau để mô tả tham số hoặc tài nguyên. YAML và JSON là hai định dạng phổ biến vì dễ trao đổi giữa công cụ, pipeline và dịch vụ.

Ví dụ YAML mô tả một Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
~~~

Tệp này mô tả một Deployment với ba bản sao và một container. Kubernetes API cùng controller diễn giải đối tượng khai báo và điều chỉnh trạng thái cụm để phù hợp. YAML ở đây là cú pháp tuần tự hóa dữ liệu; ý nghĩa của các trường apiVersion, kind và spec được xác định bởi schema của Kubernetes.

JSON có thể biểu diễn cấu trúc tương tự, đồng thời thường được dùng khi công cụ hoặc API yêu cầu dữ liệu máy đọc. Một số nền tảng hỗ trợ trực tiếp cấu hình dạng YAML hoặc JSON, ví dụ CloudFormation có thể nhận template ở cả hai định dạng. Terraform cũng hỗ trợ cấu hình JSON theo schema riêng thông qua tệp có đuôi .tf.json.

YAML hoặc JSON tự thân không định nghĩa đầy đủ hành vi IaC. Chúng cần một công cụ biết schema, quy tắc kiểm tra và cách chuyển dữ liệu thành thao tác trên nền tảng đích. Một tệp YAML tùy ý không tự trở thành mô hình hạ tầng chỉ vì nó chứa các trường có tên giống tài nguyên.

### Ngôn ngữ chuyên biệt (DSL)

Domain-Specific Language (DSL) là ngôn ngữ được thiết kế cho một miền vấn đề cụ thể. DSL cho IaC cung cấp cú pháp và khái niệm gần với tài nguyên hạ tầng, thuộc tính, module, biến, output và quan hệ phụ thuộc.

Ví dụ HCL của Terraform:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"

  tags = {
    Name = "platform-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}
~~~

HCL được thiết kế để mô tả cấu hình theo cấu trúc rõ ràng. Người đọc có thể nhận ra loại tài nguyên, tên cục bộ và các thuộc tính mà không cần đọc một chương trình dài. Tham chiếu aws_vpc.main.id còn cho công cụ biết subnet phụ thuộc vào VPC.

Các DSL hoặc ngôn ngữ mô tả hạ tầng khác gồm Bicep cho Azure, ngôn ngữ template của AWS CloudFormation, và các ngôn ngữ cấu hình dành cho hệ thống hoặc nền tảng cụ thể. Mỗi công cụ có mô hình tài nguyên, cú pháp, kiểu dữ liệu và giới hạn riêng. Một template CloudFormation không thể tự động được hiểu như HCL, dù cả hai có thể mô tả một mạng và máy chủ.

DSL thường thu hẹp phạm vi biểu đạt để làm cho cấu hình dễ đọc, dễ phân tích và dễ kiểm tra theo quy tắc của miền. Đổi lại, các phép tính hoặc thuật toán phức tạp có thể cần được thể hiện qua biến, module, hàm có sẵn hoặc công cụ bổ trợ thay vì viết tùy ý như trong ngôn ngữ lập trình tổng quát.

### Ngôn ngữ lập trình tổng quát (GPL)

General-Purpose Language (GPL) là ngôn ngữ được thiết kế để giải quyết nhiều loại bài toán, không chỉ riêng hạ tầng. TypeScript, JavaScript, Python, Go và C# là những ví dụ phổ biến.

Một framework IaC có thể cung cấp thư viện để chương trình dùng các lớp, hàm hoặc đối tượng biểu diễn tài nguyên. Pulumi cho phép khai báo hạ tầng bằng TypeScript, Python, Go, C# và một số ngôn ngữ khác. AWS CDK cho phép định nghĩa tài nguyên AWS bằng các ngôn ngữ lập trình được hỗ trợ rồi tổng hợp thành template CloudFormation.

Ví dụ TypeScript với Pulumi:

~~~typescript
import * as aws from "@pulumi/aws";

const network = new aws.ec2.Vpc("platform-network", {
    cidrBlock: "10.30.0.0/16",
    tags: {
        Name: "platform-network",
    },
});

const applicationSubnet = new aws.ec2.Subnet("application-subnet", {
    vpcId: network.id,
    cidrBlock: "10.30.1.0/24",
});

export const vpcId = network.id;
export const subnetId = applicationSubnet.id;
~~~

Trong ví dụ này, chương trình TypeScript dùng các lớp tài nguyên của Pulumi. Giá trị network.id được framework theo dõi như một đầu ra có thể chưa sẵn sàng cho đến khi tài nguyên được tạo. Pulumi xây dựng quan hệ phụ thuộc từ việc sử dụng đầu ra đó và quản lý vòng đời tài nguyên thông qua engine cùng provider.

GPL cho phép sử dụng hàm, vòng lặp, điều kiện, kiểu dữ liệu, package, kiểm thử và công cụ phát triển của hệ sinh thái ngôn ngữ. Điều này hữu ích khi cấu hình có nhiều quy tắc sinh tài nguyên, cần trừu tượng hóa theo thư viện hoặc phải tích hợp logic với hệ thống phần mềm hiện có.

Tuy nhiên, sức mạnh biểu đạt lớn cũng tạo thêm trách nhiệm. Chương trình có thể chứa nhánh điều kiện, phép tính, vòng lặp và lời gọi hàm làm cho kết quả hạ tầng khó quan sát nếu logic bị phân tán. Nhóm cần thiết kế API module rõ ràng, hạn chế tác dụng phụ và bảo đảm cùng một đầu vào tạo ra mô tả nhất quán.

## 2. Phân biệt định dạng dữ liệu với ngôn ngữ mô tả

Một định dạng dữ liệu quy định cách biểu diễn cấu trúc và giá trị. Một ngôn ngữ mô tả còn có quy tắc về ý nghĩa của các cấu trúc đó và cách công cụ xử lý chúng.

| Khái niệm | Cung cấp điều gì? | Ví dụ trong IaC |
|---|---|---|
| Định dạng tuần tự hóa | Cách biểu diễn dữ liệu thành văn bản có cấu trúc | YAML, JSON |
| DSL | Cú pháp và khái niệm dành riêng cho một miền | HCL, Bicep |
| GPL | Cấu trúc và khả năng lập trình cho nhiều loại bài toán | TypeScript, Python, Go |
| Schema | Quy định trường, kiểu, ràng buộc và cấu trúc dữ liệu hợp lệ | Kubernetes OpenAPI schema, schema tài nguyên của provider |
| Framework hoặc engine IaC | Diễn giải mã mô tả, xây dựng kế hoạch và quản lý vòng đời | Terraform, Pulumi, AWS CDK kết hợp CloudFormation |

Các khái niệm này có thể kết hợp. Ví dụ, AWS CDK dùng TypeScript làm ngôn ngữ đầu vào, thư viện CDK cung cấp các abstraction hạ tầng, còn quá trình tổng hợp tạo ra template CloudFormation. Template đó có thể được biểu diễn bằng JSON hoặc YAML. Ngôn ngữ đầu vào và định dạng đầu ra có vai trò khác nhau trong cùng một chuỗi xử lý.

Tương tự, Kubernetes nhận manifest YAML hoặc JSON, kiểm tra chúng theo schema API rồi lưu đối tượng khai báo. Controller trong cụm theo dõi các đối tượng và điều chỉnh tài nguyên đang chạy. Vì vậy, khi nói một hệ thống “dùng YAML”, cần xác định YAML là định dạng cấu hình của công cụ nào và thành phần nào chịu trách nhiệm diễn giải nó.

## 3. So sánh DSL và GPL trong mô tả hạ tầng

| Tiêu chí | DSL cho IaC | GPL kết hợp framework IaC |
|---|---|---|
| Mục tiêu thiết kế | Tập trung vào cấu hình và tài nguyên của một miền | Giải quyết nhiều loại bài toán |
| Cách mô tả | Khối tài nguyên, thuộc tính, biến và tham chiếu | Hàm, lớp, đối tượng, kiểu dữ liệu và thư viện |
| Khả năng biểu đạt | Có chủ đích và giới hạn theo DSL | Rộng, có thể dùng logic lập trình tổng quát |
| Đọc và rà soát | Thường dễ nhận biết tài nguyên và thuộc tính trực tiếp | Có thể cần hiểu thêm luồng chương trình và abstraction |
| Tái sử dụng | Module, biến, local và chức năng có sẵn của DSL | Hàm, class, package, module và abstraction tự xây dựng |
| Kiểm thử | Format, validate, plan, policy và kiểm tra cấu hình | Có thể thêm unit test, type checking, lint và kiểm thử tích hợp |
| Phụ thuộc công cụ | Cú pháp và engine của DSL | Runtime, package, compiler hoặc interpreter và framework IaC |
| Rủi ro chính | Giới hạn biểu đạt hoặc lặp cấu hình khi abstraction chưa đủ | Logic ẩn, phụ thuộc phần mềm và khó rà soát nếu abstraction quá phức tạp |

Không thể kết luận DSL luôn khai báo còn GPL luôn mệnh lệnh. HCL của Terraform thường dùng để mô tả trạng thái mong muốn theo cách khai báo. GPL cũng có thể tạo ra một mô hình khai báo thông qua API của Pulumi hoặc CDK. Ngược lại, một DSL có thể cung cấp biểu thức hoặc cơ chế điều khiển có tính thủ tục. Cần xem ngữ nghĩa của công cụ và framework cụ thể thay vì chỉ dựa vào loại ngôn ngữ.

## 4. Luồng xử lý từ mã mô tả đến hạ tầng

Các cách biểu diễn khác nhau nhưng thường đi qua một chuỗi xử lý có các giai đoạn tương tự:

~~~mermaid
flowchart TD
    A["Người phát triển viết mô tả"] --> B{"Hình thức đầu vào"}
    B --> C["YAML / JSON"]
    B --> D["DSL: HCL, Bicep"]
    B --> E["GPL: TypeScript, Python"]
    C --> F["Parser và schema"]
    D --> F
    E --> G["Runtime và framework IaC"]
    G --> H["Mô hình tài nguyên"]
    F --> H
    H --> I["Đồ thị phụ thuộc và kế hoạch"]
    I --> J["Provider / API"]
    J --> K["Hệ thống đích"]
    K --> L["Đọc trạng thái và cập nhật state"]
~~~

Ở mức khái quát:

1. **Viết mô tả:** người phát triển khai báo tài nguyên và thuộc tính bằng định dạng hoặc ngôn ngữ mà công cụ hỗ trợ.
2. **Phân tích đầu vào:** parser đọc cú pháp; schema hoặc trình biên dịch kiểm tra cấu trúc, kiểu và ràng buộc.
3. **Xây dựng mô hình:** framework hoặc engine chuyển nội dung thành mô hình tài nguyên có thể xử lý.
4. **Tạo quan hệ:** công cụ xác định phụ thuộc giữa tài nguyên dựa trên tham chiếu và các khai báo phụ thuộc tường minh.
5. **Lập kế hoạch:** engine đối chiếu mô hình mong muốn với state và thông tin đọc từ nền tảng để xác định thao tác.
6. **Thực thi:** provider hoặc API gửi yêu cầu đến hệ thống đích.
7. **Ghi nhận:** công cụ cập nhật state hoặc trạng thái theo dõi và trả về kết quả.

Chi tiết có thể khác. Một số công cụ biên dịch mã nguồn thành template trước khi triển khai; một số engine đánh giá chương trình và tạo đồ thị tài nguyên trực tiếp. Pipeline cũng có thể thêm bước format, lint, kiểm tra bảo mật, policy và phê duyệt trước khi apply.

## 5. Ví dụ cùng một ý định qua các hình thức khác nhau

Giả sử yêu cầu là tạo một mạng riêng với dải địa chỉ 10.30.0.0/16. Một biểu diễn dạng YAML có thể là:

~~~yaml
network:
  name: platform-network
  cidr: 10.30.0.0/16
~~~

Đây chỉ là dữ liệu mô tả theo schema giả định. Nó chỉ có thể tạo mạng nếu có một công cụ hoặc chương trình biết cách đọc trường network, kiểm tra giá trị và gọi API phù hợp.

Với Terraform HCL, có thể khai báo tài nguyên AWS cụ thể:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}
~~~

Với Pulumi TypeScript, cùng ý định được biểu diễn bằng một đối tượng tài nguyên:

~~~typescript
import * as aws from "@pulumi/aws";

const network = new aws.ec2.Vpc("platform-network", {
    cidrBlock: "10.30.0.0/16",
});

export const networkId = network.id;
~~~

Ba đoạn mã không thể thay thế trực tiếp cho nhau. Đoạn YAML cần chương trình có schema tương ứng; HCL cần Terraform và provider AWS; TypeScript cần runtime, package Pulumi và provider phù hợp. Mỗi hình thức có hợp đồng đầu vào và cách thực thi riêng, dù mục tiêu hạ tầng tương tự nhau.

Ví dụ này cũng cho thấy mức độ trừu tượng khác nhau. YAML chỉ chứa dữ liệu theo một schema do công cụ quy định. HCL biểu diễn trực tiếp loại tài nguyên AWS. TypeScript biểu diễn tài nguyên thông qua API của thư viện Pulumi và có thể kết hợp với các cấu trúc lập trình khác.

## 6. Chọn cách mô tả theo đặc điểm công việc

### Khi tệp cấu hình hoặc YAML/JSON phù hợp

Định dạng dữ liệu phù hợp khi:

- Công cụ đích đã có schema ổn định và hỗ trợ trực tiếp YAML hoặc JSON.
- Cấu hình chủ yếu là dữ liệu, ít cần tính toán hoặc logic điều kiện.
- Nhiều hệ thống cần trao đổi cấu hình theo định dạng chung.
- Nhóm muốn tạo, kiểm tra hoặc chuyển đổi dữ liệu bằng công cụ tiêu chuẩn.

Ví dụ, manifest Kubernetes phù hợp với YAML vì API Kubernetes đã xác định ý nghĩa các trường và controller chịu trách nhiệm điều chỉnh trạng thái. Template CloudFormation dạng YAML hoặc JSON cũng phù hợp khi nhóm dùng CloudFormation làm engine triển khai.

Khi cấu hình YAML/JSON lớn, cần kiểm tra schema và quy tắc tham chiếu bằng công cụ phù hợp. YAML có các đặc điểm cú pháp như thụt lề, kiểu dữ liệu tự suy luận và anchor/alias; chúng có thể gây lỗi khó nhận biết nếu nhóm không thống nhất quy ước. JSON có cấu trúc chặt chẽ hơn nhưng không hỗ trợ comment trong chuẩn JSON thông dụng, nên có thể kém thuận tiện cho tài liệu chú giải trực tiếp.

### Khi DSL phù hợp

DSL thường phù hợp khi:

- Công việc chủ yếu là khai báo tài nguyên, thuộc tính và phụ thuộc.
- Công cụ cung cấp schema, module và cơ chế plan rõ ràng.
- Cấu hình cần được nhiều người rà soát mà không yêu cầu họ đọc chương trình ứng dụng.
- Nhóm muốn giới hạn cách biểu đạt để cấu hình có tính nhất quán.

HCL của Terraform là lựa chọn thường gặp khi nhóm cần quản lý nhiều loại tài nguyên qua provider và state. Bicep phù hợp khi hạ tầng tập trung trên Azure. Ngôn ngữ template CloudFormation phù hợp với quy trình sử dụng AWS CloudFormation.

### Khi GPL phù hợp

GPL có thể hữu ích khi:

- Cấu hình cần tạo nhiều tài nguyên theo dữ liệu hoặc quy tắc phức tạp.
- Nhóm cần abstraction, helper library hoặc kiểu dữ liệu để giảm lặp.
- Có nhu cầu kiểm thử logic bằng framework kiểm thử của ngôn ngữ.
- Hạ tầng cần tích hợp với hệ thống phần mềm, dữ liệu hoặc quy trình tự động hóa hiện có.
- Nhóm đã có kỹ năng và quy trình quản lý dependency cho ngôn ngữ đó.

Pulumi hoặc AWS CDK có thể phù hợp với nhóm phát triển phần mềm muốn dùng TypeScript, Python hoặc ngôn ngữ được framework hỗ trợ để mô hình hóa hạ tầng. Tuy nhiên, nên tránh tạo một framework nội bộ quá tổng quát khiến người đọc khó truy ra tài nguyên thực tế và thay đổi mà engine sẽ thực thi.

## 7. Những yếu tố cần đánh giá trước khi quyết định

Việc chọn cách biểu diễn nên dựa trên các yếu tố sau:

| Yếu tố | Câu hỏi cần trả lời |
|---|---|
| Hệ sinh thái nền tảng | Công cụ có hỗ trợ đầy đủ dịch vụ và vòng đời tài nguyên cần quản lý không? |
| Kỹ năng nhóm | Thành viên có thể đọc, viết, rà soát và xử lý lỗi của ngôn ngữ đã chọn không? |
| Khả năng tái sử dụng | Module, thư viện hoặc schema có giúp tránh lặp cấu hình mà vẫn dễ hiểu không? |
| Tính xác định | Cùng đầu vào có tạo ra mô hình tài nguyên và kế hoạch nhất quán không? |
| Khả năng kiểm thử | Có thể format, lint, validate, unit test, plan và kiểm tra policy trong pipeline không? |
| Khả năng quan sát | Người rà soát có nhận ra tài nguyên, phụ thuộc và tác động thay đổi từ kết quả công cụ không? |
| Quản lý dependency | Có thể cố định và nâng cấp phiên bản provider, package, runtime và module có kiểm soát không? |
| Vận hành state | Công cụ có cơ chế state, khóa, import, backup và phân quyền phù hợp với tổ chức không? |

Tính xác định là yếu tố đặc biệt quan trọng. Chương trình GPL có thể đọc đồng hồ hệ thống, gọi API ngoài, tạo giá trị ngẫu nhiên hoặc phụ thuộc vào môi trường máy chạy. Nếu các giá trị đó thay đổi giữa những lần đánh giá, kế hoạch hạ tầng có thể không ổn định. Nên đưa các giá trị cần thiết thành đầu vào rõ ràng, cố định dependency và hạn chế tác dụng phụ trong giai đoạn mô tả.

Khả năng kiểm thử cũng cần được nhìn ở nhiều lớp. Unit test có thể kiểm tra hàm tạo cấu hình hoặc quy tắc chọn kích thước máy; validate kiểm tra cú pháp và schema; plan cho thấy thao tác hạ tầng dự kiến; policy test kiểm tra các yêu cầu như mã hóa hoặc giới hạn mạng. Không một lớp kiểm tra đơn lẻ nào thay thế được toàn bộ các lớp còn lại.

## 8. Kết hợp nhiều hình thức mà vẫn giữ ranh giới rõ ràng

Một hệ thống thực tế có thể dùng nhiều hình thức:

- HCL quản lý tài nguyên cloud và state.
- YAML mô tả Kubernetes manifest hoặc playbook của một công cụ cấu hình.
- TypeScript hoặc Python tạo template, sinh dữ liệu đầu vào hoặc tự động hóa quy trình.
- JSON trao đổi dữ liệu giữa API, pipeline và công cụ.

Kết hợp nhiều hình thức không có nghĩa là nhiều công cụ nên cùng quản lý một tài nguyên. Cần xác định nguồn sự thật và quyền sở hữu cho từng đối tượng. Ví dụ, Terraform có thể tạo cụm Kubernetes và cấp endpoint; công cụ Kubernetes dùng manifest YAML để quản lý Deployment bên trong cụm. Terraform và công cụ Kubernetes quản lý các lớp tài nguyên khác nhau, liên kết với nhau qua đầu ra và đầu vào đã xác định.

Nếu một chương trình GPL sinh ra tệp YAML hoặc JSON, cần xem xét quy trình sinh và kiểm tra artifact. Nên tạo đầu ra có thể tái lập từ cùng đầu vào, lưu log phiên bản công cụ và kiểm tra artifact trước khi triển khai. Không nên chỉnh sửa thủ công đầu ra được sinh nếu lần chạy tiếp theo sẽ ghi đè thay đổi đó.

## 9. Những lỗi thường gặp khi chọn và sử dụng ngôn ngữ

- **Coi YAML hoặc JSON là một engine IaC:** định dạng chỉ biểu diễn dữ liệu; cần công cụ biết schema và cách áp dụng.
- **Nhầm DSL với GPL:** DSL tập trung vào một miền; GPL có khả năng lập trình rộng hơn, nhưng framework IaC vẫn quyết định ngữ nghĩa quản lý tài nguyên.
- **Cho rằng mọi ngôn ngữ đều khai báo hoặc mệnh lệnh:** phong cách phụ thuộc API và mô hình thực thi của công cụ.
- **Lạm dụng logic động:** điều kiện và vòng lặp phức tạp có thể làm cho tài nguyên sinh ra khó rà soát.
- **Tạo abstraction quá sâu:** nhiều lớp wrapper khiến người vận hành không nhìn thấy rõ thuộc tính và hành vi tài nguyên.
- **Không cố định dependency:** thay đổi provider hoặc package có thể làm schema và kế hoạch thay đổi ngoài dự kiến.
- **Thiếu kiểm tra schema và policy:** cấu hình có thể hợp lệ về cú pháp nhưng vi phạm yêu cầu vận hành hoặc bảo mật.
- **Không quản lý đầu ra sinh tự động:** artifact có thể khác nhau giữa máy cá nhân và pipeline nếu đầu vào hoặc phiên bản công cụ không được kiểm soát.

## 10. Nguyên tắc tổ chức mã mô tả hạ tầng

Một dự án IaC dễ bảo trì nên:

- Chọn hình thức mô tả phù hợp với nền tảng, mức độ phức tạp và kỹ năng nhóm.
- Dùng schema hoặc kiểu dữ liệu để kiểm tra đầu vào càng sớm càng tốt.
- Giữ tên tài nguyên, biến và output nhất quán, phản ánh đúng mục đích.
- Tách cấu hình theo module hoặc thành phần có ranh giới sở hữu rõ ràng.
- Dùng tham chiếu và giao diện module để biểu diễn phụ thuộc thay vì sao chép ID.
- Hạn chế logic ẩn, tác dụng phụ và truy cập dữ liệu ngoài trong quá trình tạo mô hình.
- Cố định phiên bản công cụ, provider, package và module; nâng cấp theo quy trình có kiểm tra.
- Tích hợp format, lint, validate, kiểm thử, plan và policy vào CI/CD.
- Rà soát artifact và kế hoạch thay đổi trước khi áp dụng lên môi trường đích.

Tệp cấu hình, DSL và GPL là những cách biểu diễn khác nhau để chuyển yêu cầu hạ tầng thành mô hình mà công cụ có thể xử lý. Hiểu rõ vai trò của định dạng dữ liệu, ngôn ngữ và engine giúp nhóm lựa chọn công cụ phù hợp, giữ cấu hình dễ đọc, kiểm thử được và duy trì thay đổi hạ tầng có thể dự đoán.
