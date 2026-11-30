# Template ROS với parameter, output và dependency

> **Chương:** IaC và tự động hóa  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Phạm vi:** Tạo và quản lý hạ tầng Alibaba Cloud bằng Resource Orchestration Service (ROS), tập trung vào cách tham số hóa template, xuất giá trị sau triển khai và thiết kế quan hệ phụ thuộc giữa các tài nguyên. Ví dụ dùng VPC, vSwitch và Security Group để tạo nền mạng cho ứng dụng Java/Spring Boot trên ECS hoặc ACK.

## 1. Tại sao cần ROS template?

Khi triển khai ứng dụng lên Alibaba Cloud, một hệ thống có thể cần tài khoản và quyền RAM, VPC/vSwitch, ECS, OSS, RDS, container ACK, cân bằng tải và các dịch vụ tích hợp sự kiện. Nếu mọi tài nguyên được tạo thủ công trên console, môi trường development, staging và production dễ trở nên không nhất quán: vSwitch khác CIDR, Security Group mở sai cổng, quyền RAM quá rộng hoặc tài nguyên thiếu nhãn quản lý chi phí.

**Infrastructure as Code (IaC)** mô tả trạng thái mong muốn của hạ tầng trong tệp có thể kiểm soát phiên bản, review, kiểm tra và áp dụng lặp lại. **Alibaba Cloud Resource Orchestration Service (ROS)** cho phép khai báo các tài nguyên Alibaba Cloud bằng template JSON/YAML rồi triển khai chúng thành **stack**.

Trong một ROS template:

- **Parameters** biến template thành cấu hình có thể sử dụng cho nhiều môi trường.
- **Resources** khai báo các tài nguyên và thuộc tính cần tạo.
- **Outputs** trả về thông tin có ích sau khi stack triển khai, chẳng hạn VPC ID, vSwitch ID hoặc Security Group ID.
- **Ref / Fn::GetAtt** tham chiếu parameter hoặc thuộc tính tài nguyên và giúp ROS xác định quan hệ phụ thuộc.
- **DependsOn** khai báo phụ thuộc thứ tự một cách tường minh khi cần thêm điều kiện chờ ngoài các tham chiếu sẵn có.
- **Conditions, Mappings, Rules, Metadata** có thể bổ sung khả năng chọn nhánh, ánh xạ cấu hình, kiểm tra tham số và hỗ trợ biểu diễn template.

Bài này đào sâu ba phần đầu cùng dependency graph để người học có thể tự đọc, viết và kiểm tra template ROS.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt template, stack, logical ID và physical resource ID.
2. Viết parameter với kiểu dữ liệu, default và ràng buộc đầu vào.
3. Sử dụng Ref, Fn::GetAtt, Fn::Join trong một template có thể triển khai.
4. Giải thích dependency ngầm và DependsOn tường minh.
5. Xuất Outputs để kết nối hạ tầng với pipeline/ứng dụng, không lộ secrets.
6. Tạo stack, kiểm tra events, cập nhật qua change set và xử lý rollback.
7. Rà soát an toàn, quyền RAM, chi phí và drift trước khi đưa cấu hình vào production.

## 2. Template và stack không phải là một

| Khái niệm | Giải thích | Ví dụ |
|---|---|---|
| Template | Tệp YAML/JSON mô tả tài nguyên và cấu hình mong muốn | network.yaml |
| Stack | Một lần hiện thực hóa template trong tài khoản/region, với parameter cụ thể | checkout-network-dev |
| Logical ID | Tên nội bộ của tài nguyên bên trong template | AppVPC |
| Physical ID | Định danh do dịch vụ cloud cấp cho tài nguyên thật | vpc-... |
| Stack parameter | Giá trị được cung cấp khi tạo hoặc cập nhật stack | Environment=dev |
| Stack output | Giá trị được ROS trả về sau khi tạo tài nguyên | VpcId, VSwitchId |
| Dependency graph | Đồ thị mô tả resource nào phải hoàn tất trước resource nào | VPC → vSwitch |
| Change set | Tập thay đổi dự kiến trước khi áp dụng vào stack | Thêm một ingress rule |
| Drift | Trạng thái resource thật không còn khớp trạng thái stack quản lý | Sửa Security Group ngoài ROS |

Một template có thể được dùng để tạo nhiều stack khác nhau. ROS áp dụng template cho từng **tài khoản, region, quyền và parameter**; resource name hoặc logical ID giống nhau trong hai stack không có nghĩa chúng trỏ tới cùng một resource vật lý.

~~~mermaid
flowchart LR
    G["Git: ROS YAML template"] --> P["Parameters theo môi trường"]
    P --> ROS["Alibaba Cloud ROS"]
    ROS --> DEV["Stack: checkout-dev"]
    ROS --> STG["Stack: checkout-staging"]
    ROS --> PROD["Stack: checkout-production"]
    DEV --> OUT1["Outputs: VpcId, VSwitchId, SG ID"]
    STG --> OUT2["Outputs: VpcId, VSwitchId, SG ID"]
    PROD --> OUT3["Outputs: VpcId, VSwitchId, SG ID"]
~~~

**Lưu ý:** ví dụ chỉ minh họa tổ chức stack. Mỗi môi trường nên có cách quản lý quyền truy cập và lịch sử thay đổi phù hợp; không mặc định development và production được phép chia sẻ cùng RAM role hoặc network.

## 3. Cấu trúc chung của ROS template

Một ROS template thường có cấu trúc:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: Mô tả ngắn về hạ tầng sẽ tạo

Metadata: {}
Parameters: {}
Mappings: {}
Conditions: {}
Resources: {}
Outputs: {}
Rules: {}
~~~

**ROSTemplateFormatVersion** là trường bắt buộc, giá trị đang được ROS sử dụng trong các ví dụ tài liệu là **2015-09-01**. Các phần còn lại có thể tùy chọn tùy yêu cầu template. Trên thực tế, bạn thường cần **Resources** để tạo hạ tầng, và có thể sử dụng **Parameters** cùng **Outputs** để tái sử dụng và kết nối các thành phần.

| Thành phần | Chức năng | Câu hỏi tự kiểm tra |
|---|---|---|
| ROSTemplateFormatVersion | Khai báo phiên bản cú pháp template | Template dùng đúng format ROS không? |
| Description | Mục đích, phạm vi, giả định | Người review biết nó tạo gì không? |
| Parameters | Nhận giá trị đầu vào có ràng buộc | Có hard-code thứ đáng lẽ tùy môi trường không? |
| Mappings | Bảng ánh xạ cấu hình | Cần chọn AMI/image/size theo region không? |
| Conditions | Tạo resource có điều kiện | Có tài nguyên chỉ tồn tại trên production không? |
| Resources | Tài nguyên chính và thuộc tính | Đã khai báo dependency đúng chưa? |
| Outputs | Giá trị dùng sau triển khai | Có xuất quá nhiều thông tin nhạy cảm không? |
| Rules | Xác minh các điều kiện parameter kết hợp | Có tổ hợp parameter bất hợp lệ cần từ chối không? |
| Metadata | Thông tin bổ trợ như nhóm tham số | Console có đủ dễ sử dụng không? |

### 3.1. YAML và JSON

ROS hỗ trợ cả YAML và JSON. YAML thường dễ đọc, dễ review đối với template dài nhưng nhạy với indent và type. Ví dụ giá trị CIDR hoặc port range nên được viết dạng chuỗi khi resource property yêu cầu String:

~~~yaml
CidrBlock: '10.20.0.0/16'
PortRange: '8080/8080'
ROSTemplateFormatVersion: '2015-09-01'
~~~

Trong template lớn, không trộn cú pháp gọi hàm của AWS CloudFormation với ROS mà không kiểm tra tài liệu. Dù có tên hàm tương tự, **resource types ALIYUN::...**, thuộc tính và giới hạn cập nhật do ROS và dịch vụ Alibaba Cloud quy định.

## 4. Parameters: đầu vào của template

### 4.1. Parameter dùng để giải quyết điều gì?

Một template xây VPC cho nhiều môi trường có thể cần:

- **Environment:** dev, staging hay prod.
- **ZoneId:** vùng khả dụng có trong region được chọn.
- **VpcCidrBlock:** dải mạng của VPC.
- **VSwitchCidrBlock:** dải subnet thuộc VPC.
- **TrustedSourceCidr:** nguồn mạng nội bộ được phép truy cập một cổng dịch vụ.
- **InstanceType hoặc ImageId:** nếu mở rộng template để tạo ECS.

Thay vì sửa trực tiếp template cho mỗi môi trường, người triển khai cung cấp giá trị parameter khi tạo/update stack. Điều này giúp code review tập trung vào kiến trúc và áp dụng chính sách khác nhau bằng giá trị có kiểm soát.

### 4.2. Các thuộc tính parameter thường dùng

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Type | Loại dữ liệu | String, Number, Boolean, CommaDelimitedList, Json |
| Default | Giá trị nếu người tạo stack không cung cấp | dev |
| AllowedValues | Chỉ chấp nhận tập giá trị liệt kê | dev, staging, prod |
| AllowedPattern | Regex áp dụng cho String nếu hỗ trợ bởi tham số cụ thể | Chỉ các ký tự phù hợp quy ước |
| MinLength / MaxLength | Ràng buộc chiều dài String | 3 đến 20 ký tự |
| MinValue / MaxValue | Ràng buộc Number | 1 đến 10 |
| Label | Tên hiển thị trong giao diện | Environment |
| Description | Mô tả ý nghĩa đầu vào | ID của availability zone |
| ConstraintDescription | Thông báo khi không đạt điều kiện | Chỉ được chọn môi trường đã duyệt |
| NoEcho | Che giá trị parameter trong một số màn hình ROS | true |
| AssociationProperty | Hỗ trợ UI chọn ID tài nguyên/loại thuộc tính được ROS hỗ trợ | ALIYUN::ECS::Instance::ZoneId |

Tài liệu ROS có thêm loại tham số liên quan **OOS Parameter Store** và metadata giúp xây giao diện nhập tham số. Nên ưu tiên cách quản lý parameter/secret phù hợp với phiên bản và môi trường thay vì cố gắng xây một bộ param quá linh hoạt.

~~~yaml
Parameters:
  Environment:
    Type: String
    Description: Môi trường sẽ triển khai
    Default: dev
    AllowedValues:
      - dev
      - staging
      - prod

  ZoneId:
    Type: String
    Description: Availability Zone trong region đã chọn

  ReplicaCount:
    Type: Number
    Default: 2
    MinValue: 1
    MaxValue: 5
~~~

ROS kiểm tra các ràng buộc có khai báo. Tuy vậy, **AllowedValues** của một CIDR không thay cho kiểm tra subnet thực tế, và tham số vùng khả dụng hợp cú pháp chưa chắc được hỗ trợ cho mọi resource/service đang triển khai.

### 4.3. NoEcho không phải hệ thống quản lý secrets

Ví dụ:

~~~yaml
Parameters:
  TemporaryPassword:
    Type: String
    NoEcho: true
    MinLength: 12
    MaxLength: 64
~~~

**NoEcho** giúp che giá trị trên các màn hình hoặc API hiển thị parameter được ROS hỗ trợ. Nó **không tự đảm bảo** secret không xuất hiện ở application logs, UserData, command line, resource property, artifact CI, stack output hoặc hệ thống khác.

Đối với mật khẩu RDS, credential ứng dụng, API key và khóa ký, nên dùng **Alibaba Cloud KMS/Secrets Manager hoặc cơ chế secret được duyệt**, cấp quyền RAM tối thiểu và không đưa secret vào Outputs. Nếu buộc phải cung cấp một secret dạng parameter, hãy kiểm tra đầy đủ nơi giá trị có thể bị lộ trong suốt lifecycle, kể cả lịch sử lệnh CI/CD.

## 5. Resources: định nghĩa tài nguyên vật lý bằng logical ID

Một resource có các thành phần thường gặp:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName: checkout-dev-vpc
      CidrBlock: '10.20.0.0/16'
~~~

Ở đây:

- **AppVPC** là logical ID, ổn định trong template; không phải VPC ID thật.
- **ALIYUN::ECS::VPC** là resource type của ROS, không có nghĩa bạn đã tạo một ECS instance.
- **Properties** là danh sách thuộc tính ROS chuyển tới API tài nguyên tương ứng.
- VPC vật lý sau khi tạo sẽ có ID như **vpc-...** do Alibaba Cloud cấp.

Khi thêm vSwitch, cần tham chiếu VPC đã tạo:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      CidrBlock: '10.20.0.0/16'

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId: 'ap-southeast-1a'
      CidrBlock: '10.20.10.0/24'
~~~

**Lưu ý:** ZoneId trong đoạn trên chỉ minh họa. Khi triển khai thật, dùng Zone ID mà tài khoản/region hỗ trợ và kiểm tra CIDR của vSwitch thuộc CIDR VPC, không trùng vùng đã dùng.

## 6. Ref: tham chiếu tham số hoặc tài nguyên

**Ref** có hai cách dùng quan trọng:

| Cách dùng | Ví dụ | Giá trị thu được |
|---|---|---|
| Tham chiếu parameter | Ref: VpcCidrBlock | Giá trị VpcCidrBlock người dùng nhập |
| Tham chiếu resource | Ref: AppVPC | Giá trị Ref của resource; với ALIYUN::ECS::VPC là VPC ID |

Ví dụ:

~~~yaml
Parameters:
  VpcCidrBlock:
    Type: String
    Default: '10.20.0.0/16'

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId: 'ap-southeast-1a'
      CidrBlock: '10.20.10.0/24'
~~~

Đường đi dữ liệu:

~~~mermaid
flowchart LR
    P["Parameter VpcCidrBlock"] -->|"Ref → CIDR String"| V["AppVPC"]
    V -->|"Ref → VPC physical ID"| S["AppVSwitch.VpcId"]
~~~

**Đừng nhầm:** Ref đến một resource không được đảm bảo luôn trả thuộc tính bạn mong muốn đối với mọi loại tài nguyên. Hãy kiểm tra phần **Return values** trong tài liệu đúng loại ALIYUN::...; nếu cần thuộc tính khác, dùng **Fn::GetAtt**.

## 7. Fn::GetAtt: lấy thuộc tính resource

Nếu Ref trả giá trị mặc định của resource, **Fn::GetAtt** cho phép lấy một thuộc tính đầu ra cụ thể được resource type hỗ trợ.

Cú pháp YAML dạng đầy đủ:

~~~yaml
Fn::GetAtt:
  - AppVSwitch
  - VSwitchId
~~~

Ví dụ với Outputs:

~~~yaml
Outputs:
  VSwitchId:
    Description: ID của vSwitch đã tạo
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

Các thuộc tính xuất được khác nhau theo resource type. Chẳng hạn loại **ALIYUN::ECS::VPC** hỗ trợ các output như VpcId; **ALIYUN::ECS::SecurityGroup** hỗ trợ SecurityGroupId.

### 7.1. So sánh Ref và Fn::GetAtt

~~~yaml
Outputs:
  VpcIdViaRef:
    Value:
      Ref: AppVPC

  VpcIdViaGetAtt:
    Value:
      Fn::GetAtt:
        - AppVPC
        - VpcId
~~~

Trong trường hợp **ALIYUN::ECS::VPC**, hai cách trên đều lấy VPC ID. Khi cần các thuộc tính không phải giá trị Ref mặc định, phải dùng tên attribute có trong phần output của resource type.

### 7.2. Fn::Join cho tên phụ thuộc tham số

Hàm **Fn::Join** nối các chuỗi:

~~~yaml
VpcName:
  Fn::Join:
    - '-'
    - - checkout
      - Ref: Environment
      - vpc
~~~

Nếu **Environment = dev**, VpcName thành **checkout-dev-vpc**. Cách này phù hợp đặt tên theo môi trường nhưng cần kiểm tra giới hạn chiều dài/ký tự của tài nguyên đích. Không dùng tên hiển thị làm thay thế cho physical ID khi liên kết các resource.

## 8. Outputs: giao diện kết quả của stack

Một stack thường cần trả lại thông tin để người vận hành hoặc CI/CD biết những resource đã được tạo:

~~~yaml
Outputs:
  VpcId:
    Description: VPC ID phục vụ tích hợp mạng
    Value:
      Ref: AppVPC

  VSwitchId:
    Description: ID của private vSwitch
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

### 8.1. Outputs dùng để làm gì?

- Truyền VpcId/VSwitchId cho bước cấu hình ECS hoặc môi trường ứng dụng khác.
- Cập nhật metadata triển khai để pipeline biết Security Group ID.
- Ghi nhận resource IDs vào hồ sơ vận hành hoặc hệ thống inventory được phép.
- Giúp người học kiểm tra stack mà không phải tra cứu từng resource thủ công.

**Lưu ý quan trọng về an toàn:** Outputs không phải secret store. Không xuất password, API Key, token, private key, connection string có nhúng credential hoặc toàn bộ cấu hình nhạy cảm. Dù tên tài nguyên không phải secret, metadata có thể tiết lộ topology; quyền xem stack outputs vẫn cần được kiểm soát.

### 8.2. Outputs không tự tạo kết nối giữa hai stack

Stack A xuất **VpcId** không tự động có nghĩa Stack B được phép truy cập hoặc sẽ tự đọc output này. Để dùng chung dữ liệu, pipeline có thể đọc output thông qua ROS API/CLI rồi cung cấp làm parameter đầu vào cho Stack B, hoặc dùng cơ chế tham chiếu cross-stack được ROS hỗ trợ trong thiết kế đã xác minh.

Khi thiết kế dependency giữa stack, nên chỉ rõ:

1. Nguồn thật của giá trị.
2. Ai được quyền đọc giá trị.
3. Lúc nào giá trị được cập nhật.
4. Nếu stack nguồn bị thay thế/xóa thì stack nhận phải xử lý thế nào.
5. Có cần giữ vòng đời tài nguyên nguồn dài hơn tài nguyên đích không.

## 9. Dependency: ROS xác định thứ tự tạo tài nguyên như thế nào?

### 9.1. Dependency ngầm từ Ref và Fn::GetAtt

ROS xây dựng quan hệ phụ thuộc khi một resource tham chiếu resource khác. Ví dụ:

~~~yaml
AppVSwitch:
  Type: ALIYUN::ECS::VSwitch
  Properties:
    VpcId:
      Ref: AppVPC
~~~

Đây là một **dependency ngầm**: vSwitch phải chờ VPC tồn tại để nhận được VPC ID. Bạn **không cần** thêm DependsOn: AppVPC chỉ để nhắc lại mối quan hệ đã có.

Tương tự, Fn::GetAtt từ một resource khác cũng tạo phụ thuộc vì ROS phải có resource nguồn để lấy thuộc tính.

### 9.2. DependsOn tường minh

Sử dụng **DependsOn** khi một resource cần chờ resource khác nhưng giữa chúng **không có Ref/Fn::GetAtt tạo dependency** tương ứng.

~~~yaml
Resources:
  AppIngress:
    Type: ALIYUN::ECS::SecurityGroupIngress
    DependsOn:
      - AppVSwitch
    Properties:
      SecurityGroupId:
        Ref: AppSecurityGroup
      IpProtocol: tcp
      NicType: intranet
      PortRange: '8080/8080'
      SourceCidrIp: '10.20.10.0/24'
~~~

Trong đoạn này:

- **AppIngress → AppSecurityGroup:** dependency ngầm thông qua **Ref**.
- **AppIngress → AppVSwitch:** dependency tường minh nhờ **DependsOn**.
- Đây là yêu cầu trình tự của template minh họa: chờ vSwitch hoàn tất trước khi tạo ingress rule. Về mặt API, rule không nhất thiết phải chờ vSwitch nếu không có yêu cầu của kiến trúc, nên có thể bỏ DependsOn này khi không có lý do vận hành.

DependsOn nhận **một logical ID hoặc một danh sách logical IDs**. ROS đợi tài nguyên được nêu hoàn thành việc provision trước khi bắt đầu resource phụ thuộc, theo hành vi mà resource/provider hỗ trợ.

### 9.3. Dependency graph

~~~mermaid
flowchart TD
    V["AppVPC"] --> S["AppVSwitch"]
    V --> SG["AppSecurityGroup"]
    SG --> I["AppIngress"]
    S -->|"DependsOn tường minh"| I
    I --> O["Output/Sử dụng network cho workload"]
~~~

Các resource **AppVSwitch** và **AppSecurityGroup** cùng phụ thuộc **AppVPC** nhưng không phụ thuộc lẫn nhau, nên ROS có thể lên kế hoạch tạo song song khi phù hợp.

**Dependency không phải điều kiện sức khỏe ứng dụng.** Nếu ROS báo ECS/ACK resource đã provision, điều đó chưa khẳng định Spring Boot đã kết nối được RDS hoặc API readiness thành công. Tác vụ warm-up, migration, health checks và kiểm thử sau deploy phải có cơ chế riêng.

### 9.4. Lỗi dependency cần tránh

- **Vòng lặp:** A DependsOn B và B DependsOn A. Không thể sắp xếp thứ tự hợp lệ.
- **Thừa DependsOn:** mọi resource đều phụ thuộc tuần tự, làm chậm stack và tăng độ phức tạp.
- **Thiếu dependency hành vi:** lệnh bootstrap cần quyền/policy sẵn sàng nhưng template không thể hiện trình tự.
- **Đọc sai hướng:** resource B DependsOn A nghĩa là **A phải hoàn tất trước B**, không phải ngược lại.
- **Tham chiếu logical ID không tồn tại:** gây lỗi validation hoặc stack operation.
- **Phụ thuộc điều kiện:** nếu resource được DependsOn có Condition=False, cách xử lý phải tuân theo semantics ROS, không mặc định dependency đó khiến resource kia bị bỏ qua.

Theo tài liệu ROS, việc target của DependsOn có Condition=False **không tự ngăn** resource phụ thuộc được tạo. Nếu muốn tạo/hủy cả hai đồng thời theo môi trường, hãy dùng **Conditions** phù hợp cho từng resource liên quan.

## 10. Ví dụ hoàn chỉnh: một template mạng cho Java/Spring Boot

Ví dụ sau tạo:

- Một VPC.
- Một vSwitch trong VPC.
- Một Security Group gắn vào VPC.
- Một ingress rule giới hạn TCP 8080 từ dải mạng nội bộ được chọn.
- Các Outputs để tái sử dụng khi triển khai ECS/ACK.

Đây là **template học tập tối giản về network**, không tạo ECS/RDS/OSS và không tự triển khai Spring Boot. Người học cần chọn **ZoneId hiện có tại region** và xác nhận CIDR không trùng resource khác. Cấu hình Security Group mặc định và mọi rule thực tế phải được kiểm tra trước production.

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: >
  Mạng cơ bản cho ứng dụng Java trên Alibaba Cloud:
  VPC, vSwitch, Security Group và ingress nội bộ.

Parameters:
  Environment:
    Type: String
    Description: Tên môi trường triển khai
    Default: dev
    AllowedValues:
      - dev
      - staging
      - prod

  ZoneId:
    Type: String
    Description: Zone ID khả dụng trong region đã chọn
    AssociationProperty: ALIYUN::ECS::Instance::ZoneId

  VpcCidrBlock:
    Type: String
    Description: CIDR IPv4 của VPC
    Default: '10.20.0.0/16'

  VSwitchCidrBlock:
    Type: String
    Description: Subnet CIDR; phải thuộc VPC CIDR
    Default: '10.20.10.0/24'

  TrustedSourceCidr:
    Type: String
    Description: CIDR nguồn nội bộ được phép truy cập TCP 8080
    Default: '10.20.10.0/24'

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - vpc
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId:
        Ref: ZoneId
      VSwitchName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - vsw
      CidrBlock:
        Ref: VSwitchCidrBlock

  AppSecurityGroup:
    Type: ALIYUN::ECS::SecurityGroup
    Properties:
      VpcId:
        Ref: AppVPC
      SecurityGroupName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - sg

  AppIngress:
    Type: ALIYUN::ECS::SecurityGroupIngress
    DependsOn:
      - AppVSwitch
    Properties:
      SecurityGroupId:
        Ref: AppSecurityGroup
      IpProtocol: tcp
      NicType: intranet
      PortRange: '8080/8080'
      SourceCidrIp:
        Ref: TrustedSourceCidr
      Policy: accept
      Priority: 1

Outputs:
  VpcId:
    Description: VPC ID của môi trường
    Value:
      Ref: AppVPC

  VSwitchId:
    Description: vSwitch ID để cấp cho workload
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId

  SecurityGroupId:
    Description: Security Group ID của workload
    Value:
      Fn::GetAtt:
        - AppSecurityGroup
        - SecurityGroupId

  EnvironmentName:
    Description: Môi trường được triển khai
    Value:
      Ref: Environment
~~~

### 10.1. Giải thích từng parameter

| Parameter | Kiểu | Có default | Cần chú ý |
|---|---|---|---|
| Environment | String | dev | AllowedValues giới hạn dev/staging/prod |
| ZoneId | String | Không | Người triển khai phải nhập/chọn AZ hợp lệ |
| VpcCidrBlock | String | 10.20.0.0/16 | ROS không tự bảo đảm phù hợp mọi mạng hiện có |
| VSwitchCidrBlock | String | 10.20.10.0/24 | Phải thuộc VPC CIDR, không xung đột |
| TrustedSourceCidr | String | 10.20.10.0/24 | Chỉ là nguồn được phép; cần đánh giá reachability |

**TrustedSourceCidr là một input nhạy cảm về bảo mật cấu hình**, dù không phải mật khẩu. Nếu người triển khai tùy ý thay bằng **0.0.0.0/0**, rule có thể mở rộng phạm vi truy cập. Cần thêm kiểm tra IaC/policy của tổ chức để ngăn cấu hình không được phê duyệt.

### 10.2. Quan hệ dependency của ví dụ

| Resource | Cần chờ | Cơ chế |
|---|---|---|
| AppVPC | Không | Resource gốc |
| AppVSwitch | AppVPC | Ref: AppVPC trong VpcId |
| AppSecurityGroup | AppVPC | Ref: AppVPC trong VpcId |
| AppIngress | AppSecurityGroup | Ref: AppSecurityGroup |
| AppIngress | AppVSwitch | DependsOn tường minh |

**Không đặt DependsOn cho Outputs:** Outputs lấy giá trị từ các resource và được ROS đánh giá theo lifecycle của stack. Nếu resource output không được tạo vì Condition, cần thiết kế Output Condition hoặc cách xử lý phù hợp.

### 10.3. Những điều template chưa làm

- Chưa tạo Internet-facing ALB, ECS instance hay cluster ACK.
- Chưa kết nối VPC với RDS, OSS, SLS hoặc các dịch vụ ngoài.
- Chưa cấu hình egress, DNS, NAT, TLS hoặc identity/RAM role cho ứng dụng.
- Chưa áp dụng NetworkPolicy giữa Pods trong ACK; Security Group không thay thế Kubernetes NetworkPolicy.
- Chưa bảo đảm chỉ có duy nhất một ingress rule: phải kiểm tra default Security Group behavior và mọi rule có hiệu lực.
- Chưa xác minh Spring Boot chạy đúng port hoặc có liveness/readiness.
- Chưa cấu hình cost tags hoặc tài khoản quản lý ngân sách theo chính sách tổ chức.

Đây là điểm khởi đầu an toàn để học ROS, không phải một blueprint production có thể triển khai nguyên trạng cho mọi hệ thống.

## 11. Thêm Conditions để phân biệt dev và production

Một template có thể cần một resource chỉ xuất hiện trong production, ví dụ thành phần giám sát bổ sung. ROS cho phép dùng **Conditions** để điều khiển tạo tài nguyên.

~~~yaml
Parameters:
  Environment:
    Type: String
    Default: dev
    AllowedValues:
      - dev
      - prod

Conditions:
  IsProduction:
    Fn::Equals:
      - Ref: Environment
      - prod
~~~

Trên resource mong muốn:

~~~yaml
Resources:
  OptionalAuditResource:
    Type: ALIYUN::ECS::SecurityGroup
    Condition: IsProduction
    Properties:
      VpcId:
        Ref: AppVPC
      SecurityGroupName: prod-audit-sg
~~~

Đây là **đoạn bổ sung**, không phải file template độc lập. Nó yêu cầu resource **AppVPC** đã được định nghĩa và có parameter/condition tương ứng; nếu lắp vào template hoàn chỉnh phần 10, phải hợp nhất các trường cùng tên, không được khai báo trùng Parameters/Resources.

Chú ý:

- Conditions giúp tránh nhân bản cả template chỉ để bỏ/tạo một tài nguyên.
- Nếu Output tham chiếu resource có thể không tồn tại, cần gắn Condition phù hợp cho Output hoặc thiết kế giá trị điều kiện.
- Một DependsOn trỏ tới resource không được tạo do Condition **không mặc định làm tài nguyên phụ thuộc bị bỏ qua**; cần mô hình hóa điều kiện ở từng tài nguyên.

## 12. Có nên sử dụng DependsOn với mọi resource?

Không. Sử dụng Ref/Fn::GetAtt khi có quan hệ dữ liệu và chỉ thêm DependsOn khi cần **quan hệ thứ tự ngoài quan hệ dữ liệu**.

### 12.1. Trường hợp chỉ Ref là đủ

~~~yaml
AppSecurityGroup:
  Type: ALIYUN::ECS::SecurityGroup
  Properties:
    VpcId:
      Ref: AppVPC
~~~

Vì Security Group cần VPC ID, dependency đã thể hiện tự nhiên.

### 12.2. Trường hợp DependsOn có ý nghĩa

Ví dụ một tác vụ cần chờ một rule mạng hoặc một resource cấp quyền hoàn tất dù không dùng output của nó. Khi đó:

~~~yaml
SomeDependentResource:
  Type: ALIYUN::ECS::Instance
  DependsOn:
    - AppIngress
  Properties:
    # Các properties khác của ECS bị lược bỏ trong đoạn minh họa.
    VSwitchId:
      Ref: AppVSwitch
~~~

**Đây là đoạn giải thích dependency, không phải định nghĩa ECS hoàn chỉnh.** Khi sử dụng thật, còn cần ImageId, InstanceType, SecurityGroupId và các thuộc tính/billing/resource limits phù hợp. Nếu chỉ để ECS có VSwitchId, Ref tự tạo dependency với vSwitch; thêm DependsOn rule ingress chỉ có ích khi instance **phải** chờ rule sẵn sàng.

### 12.3. Cẩn trọng với readiness ngoài ROS

Một số phụ thuộc không thể giải quyết chỉ bằng DependsOn:

- Đợi ứng dụng Java đăng ký service hoặc khởi động Actuator.
- Đợi RDS hoàn tất migration được chạy bởi pipeline.
- Đợi secret được xoay vòng và Pod đã nạp secret mới.
- Đợi ALB health check và SLO đạt ngưỡng sau deploy.

Dùng **health checks, init job, CI/CD gates, migration tooling và giám sát** phù hợp. ROS chỉ quản lý trạng thái tài nguyên theo API và semantics của resource type.

## 13. Kiểm tra template trước khi tạo stack

Một quy trình chuẩn nên gồm nhiều tầng:

1. **Static review:** YAML hợp lệ, indent đúng, không có khóa trùng, logical IDs nhất quán.
2. **ROS validation:** kiểm tra cấu trúc template và parameter với chức năng ROS được cung cấp.
3. **Resource compatibility:** xác minh ALIYUN::... Type/Properties, availability zone, quotas và giá trị parameter thực tế.
4. **Security/IaC policy:** rà soát SG không mở rộng quá mức, quyền RAM tối thiểu, secrets không hard-code.
5. **Change review:** nếu cập nhật stack đang chạy, xem change set, replacement/delete/modify.
6. **Post-deployment verification:** xác nhận output, trạng thái resource, network reachability và readiness của ứng dụng.

### 13.1. ValidateTemplate

Alibaba Cloud ROS cung cấp API **ValidateTemplate**; có thể gọi qua console hoặc Alibaba Cloud CLI được cấu hình quyền phù hợp. Một ví dụ dùng template đã upload lên OSS mà principal có quyền đọc:

~~~bash
aliyun ros ValidateTemplate \
  --RegionId ap-southeast-1 \
  --TemplateURL oss://your-template-bucket/ros/network.yaml
~~~

**Đây là cú pháp Bash với placeholder**, cần thay bucket/path, xác nhận API/region hỗ trợ và cấu hình CLI credentials an toàn. Bạn cũng có thể dùng TemplateBody theo quy định kích thước/format của API. Không đặt API Key/AccessKey trực tiếp vào command, không đăng template chứa secret lên bucket public.

**Giới hạn:** syntax validation thành công không bảo đảm quota còn đủ, quyền tạo resource hợp lệ, property có thể cập nhật không thay thế hay mạng chạy được. Cần kiểm tra trong context stack trước khi triển khai production.

### 13.2. Checklist trước khi triển khai

| Hạng mục | Câu hỏi |
|---|---|
| Scope | Đúng account/region và môi trường? |
| Parameter | Value đúng? ZoneId có thật? CIDR hợp lệ, không trùng? |
| Type | Resource types/attributes còn được hỗ trợ? |
| Graph | Có vòng phụ thuộc hoặc DependsOn thừa không? |
| Security | SG, IAM, storage policy theo quyền tối thiểu? |
| Secrets | Không có mật khẩu/key trong template, Outputs hoặc CI logs? |
| Cost | Có resource nào tính phí, quota hoặc mất tiền khi bỏ quên? |
| Ownership | Ai tạo, xem, cập nhật và xóa stack? |
| Rollback | Nếu tạo/update lỗi, điều gì bị xóa hoặc giữ lại? |
| Evidence | Template version, stack ID, parameter set, approval được ghi nhận? |

## 14. Tạo stack, đọc Outputs và xem Events

Một luồng thực hành qua ROS console:

1. Chọn đúng Alibaba Cloud account/region và vào **Resource Orchestration Service (ROS)**.
2. Tạo template mới hoặc sử dụng template đã lưu, tải YAML và kiểm tra cú pháp.
3. Chọn **Create Stack** với template đó.
4. Đặt tên stack rõ ràng, ví dụ **checkout-network-dev**.
5. Nhập Environment, ZoneId, VpcCidrBlock, VSwitchCidrBlock, TrustedSourceCidr.
6. Rà soát chính sách RAM role, điều kiện compliance precheck nếu môi trường hỗ trợ và các tùy chọn stack.
7. Xác nhận tạo. ROS lập kế hoạch từ dependency graph và tạo tài nguyên.
8. Theo dõi trạng thái stack, events và resources; không kết luận thành công khi chỉ thấy yêu cầu tạo đã gửi.
9. Sau khi stack thành công, mở **Outputs** để lấy VpcId/VSwitchId/SecurityGroupId.
10. Đối chiếu outputs với resource thật và kiểm tra Security Group effective rules.

Các trạng thái điển hình như **CREATE_COMPLETE**, **CREATE_FAILED**, **ROLLBACK_COMPLETE** và các trạng thái UPDATE/DELETE tương ứng giúp phân biệt kết quả; tên trạng thái cụ thể cần xem theo API/console phiên bản hiện hành.

### 14.1. Ai đọc Outputs?

- Người vận hành cần biết tài nguyên mới tạo.
- Pipeline tiếp theo dùng VSwitchId để tạo workload ECS hoặc thiết lập dịch vụ.
- Hệ thống inventory hoặc tài liệu triển khai lưu reference cho troubleshooting.
- Security reviewer kiểm chứng resource ID, region và thời điểm.

Đừng đưa Outputs vào public frontend hoặc tài liệu mở nếu chúng có thể lộ thông tin topology nội bộ, và tuyệt đối không xuất credentials.

## 15. Cập nhật stack bằng change set

Khi stack đã chạy, **đừng chỉnh trực tiếp Security Group trong console rồi bỏ qua ROS** nếu resource thuộc quyền quản lý của stack. Cách đó tạo drift và làm mất tính tái lập.

Một vòng update có kiểm soát:

~~~mermaid
flowchart LR
    A["Sửa template hoặc parameter"] --> B["Validate + code review"]
    B --> C["Tạo change set"]
    C --> D{"Xem Add/Modify/Delete/Replace"}
    D -- "Không an toàn" --> E["Sửa lại và tạo change set mới"]
    E --> C
    D -- "Đạt" --> F["Phê duyệt"]
    F --> G["Execute change set"]
    G --> H["Xem events + outputs + verify"]
~~~

Change set cho biết các thay đổi ROS dự định thực hiện **trước khi chạy**, giúp người review xem resource nào có thể thêm, sửa, xóa hoặc bị thay thế. Nó **không bảo đảm** update sẽ thành công: quota, quyền RAM, property không hỗ trợ cập nhật, giới hạn vùng hoặc lỗi dịch vụ vẫn có thể khiến update thất bại.

Các bước:

1. Chọn stack đang ở trạng thái được phép update.
2. Tạo change set từ template/parameters mới.
3. Mở danh sách thay đổi và kiểm tra rủi ro **replacement**, nhất là RDS, dữ liệu OSS, VPC và network.
4. Đảm bảo yêu cầu an toàn, chi phí và rollback được chấp thuận.
5. Chỉ **execute change set** sau approval.
6. Theo dõi events và kiểm tra lại outputs, health, application SLI/metrics.
7. Ghi lại template commit, change set ID, kết quả và thời điểm.

**Lưu ý vận hành:** sau khi execute một change set, các change sets khác của cùng stack có thể bị ROS tự động vô hiệu/xóa vì không còn phản ánh trạng thái mới. Nếu cần điều chỉnh tiếp, tạo change set mới.

### 15.1. Không dựa vào rollback như bảo đảm dữ liệu

ROS có thể thử rollback khi update thất bại, nhưng không phải mọi thay đổi đều có thể khôi phục nguyên vẹn dữ liệu hoặc trạng thái dịch vụ. Đặc biệt:

- Thay đổi có **replacement** có thể tạo resource mới hoặc làm mất địa chỉ/ID cũ.
- Thao tác xóa các resource chứa dữ liệu có thể có chính sách giữ lại riêng.
- DB migration do pipeline chạy ngoài ROS thường không được ROS tự rollback.
- Thay đổi networking có thể làm gián đoạn lưu lượng ngay cả khi stack cuối cùng trở về trạng thái cũ.

Vì vậy cần backup/restore, bảo vệ dữ liệu, change review và runbook phù hợp; không dựa vào nút rollback duy nhất.

## 16. DeletionPolicy, vòng đời tài nguyên và chi phí

Một số tài nguyên quan trọng không nên bị xóa chỉ vì stack bị xóa nhầm. ROS hỗ trợ **DeletionPolicy** trên resource theo loại/hành vi tương ứng. Ví dụ minh họa:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    DeletionPolicy: Retain
    Properties:
      CidrBlock: '10.20.0.0/16'
~~~

Với **Retain**, ROS không xóa resource tương ứng khi xóa stack theo semantics được hỗ trợ. Nhưng resource được giữ lại vẫn tồn tại trong tài khoản, có thể yêu cầu quản lý thủ công và **có thể tiếp tục phát sinh chi phí** nếu nó hoặc tài nguyên liên quan là loại tính phí.

Không dùng Retain cho mọi thứ mà không có owner và quy trình thu hồi; điều đó tạo tài nguyên mồ côi. Đối với RDS, OSS và dữ liệu quan trọng, cần chính sách retention/backup phù hợp từng loại resource. Với VPC/vSwitch/SG, resource thường có thể bị từ chối xóa nếu còn phụ thuộc khác; lập kế hoạch cleanup theo dependency graph thay vì xóa mù.

### 16.1. Tính chi phí của template

Bản demo mạng chỉ có VPC/vSwitch/Security Group và ingress rule. Nó không tạo ECS instance hoặc DB trả phí trong nội dung template hiện tại. Tuy vậy, một stack production có thể thêm NAT gateway, ALB, ECS, RDS, OSS, ACK, log services và bandwidth. Khi mở rộng, cần:

- Dự toán theo loại resource và region.
- Dùng tag environment/project/owner/cost-center khi resource hỗ trợ.
- Xem xét phí truyền dữ liệu, lưu trữ, request, egress và log retention.
- Tạo lịch cleanup stack lab, nhưng không tự xóa stack có dữ liệu quan trọng.
- Theo dõi hạn mức quota và resource limits để tránh tạo stack thất bại giữa chừng.

## 17. Bảo mật ROS template và quy trình CI/CD

### 17.1. Quyền tối thiểu

Tài khoản hoặc RAM role chạy ROS cần quyền tạo/cập nhật đúng nhóm tài nguyên trong phạm vi. Không cấp quyền AdministratorAccess chỉ để một template mạng đơn giản tạo VPC/vSwitch/SG. Nếu ROS assume một RAM role được chỉ định, phải kiểm tra trust policy, quyền thao tác và khả năng người dùng khác lạm dụng role đó.

### 17.2. Dữ liệu nhạy cảm

- Không hard-code RAM AccessKey, mật khẩu RDS, private key, API token vào Parameters Default hoặc Properties.
- Không xuất secrets qua Outputs.
- Không commit file chứa credentials vào Git, artifact hay template library công khai.
- Với thông tin bí mật, dùng KMS/Secrets Manager hoặc pattern được phê duyệt.
- Lưu change set/template artifacts kèm kiểm soát truy cập và audit thích hợp.

### 17.3. Lint, scan và review

Một pipeline mẫu:

~~~text
Commit template
  -> YAML parser / duplicate-key detection
  -> ROS ValidateTemplate
  -> security/IaC policy scan
  -> diff / approval
  -> create change set
  -> human review for production
  -> execute change set
  -> verify outputs/resources
  -> app health + monitoring
  -> store evidence
~~~

Kiểm tra IaC policy có thể chặn security group mở quá rộng, resource thiếu tag, bucket public hoặc unencrypted DB khi chúng thuộc policy tổ chức. Tính đầy đủ của scan phụ thuộc loại resource được hỗ trợ và rules thực tế, nên vẫn cần review kiến trúc.

### 17.4. Drift detection

Nếu admin chỉnh Security Group ngoài ROS, template có thể không còn phản ánh thực tế. ROS có khả năng **drift detection** theo loại tài nguyên được hỗ trợ; cần biết resource nào kiểm tra được và thuộc tính nào nằm ngoài coverage.

Quy trình:

1. Phát hiện drift hoặc nhận event thay đổi qua ActionTrail/Cloud Config.
2. Xác định ai đổi, vì sao và tác động đến môi trường.
3. Quyết định sửa ngược về baseline hay cập nhật template theo quyết định được duyệt.
4. Chạy validation/change set nếu cần, áp thay đổi.
5. Kiểm tra lại resource và chức năng; lưu evidence.

Không tự động sửa drift bằng cách ghi đè cấu hình production trong khi sự cố đang được khắc phục khẩn cấp mà thiếu sự phối hợp với on-call.

## 18. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng khắc phục |
|---|---|---|
| Template báo lỗi định dạng | Indent YAML, tag sai, trùng key | Parse YAML, dùng ROS ValidateTemplate |
| Stack không thể tạo vSwitch | ZoneId sai, CIDR không thuộc VPC, subnet trùng | Xác minh zone và mạng tại region |
| Ref không nhận được giá trị đúng | Nhầm parameter/logical ID/resource return | Đọc tài liệu Ref/Return values của resource |
| Fn::GetAtt báo thuộc tính sai | Tên attribute không được hỗ trợ | Xem Return values của đúng ALIYUN::... type |
| Resource chờ hoặc failed dependency | DependsOn vòng, resource nguồn failed | Xem events và graph, sửa thứ tự |
| SG rule quá rộng | TrustedSourceCidr bị đặt 0.0.0.0/0 | Policy scan, kiểm tra nguồn truy cập |
| Update làm thay resource | Property thay đổi không hỗ trợ in-place | Review change set, backup/plan migration |
| Outputs không có giá trị mong đợi | Stack chưa complete, sai logical/attribute | Kiểm tra Resources, Events và output definitions |
| Script CI dùng credentials trong log | Dùng CLI với secret inline | Chuyển sang RAM role/secret store và redaction |
| Xóa stack vẫn còn resource | DeletionPolicy Retain hoặc còn dependency | Kiểm tra retained resources và kế hoạch cleanup |
| Stack báo success nhưng app lỗi | ROS chỉ tạo hạ tầng, app chưa ready | Kiểm tra deployment, RDS, networking, traces |
| Stack drift so với Git | Chỉnh resource bằng console ngoài quy trình | Drift detection và reconciliation có review |

## 19. Bài thực hành: triển khai mạng cho Java application

**Bài toán:** đội ứng dụng có Spring Boot service sẽ chạy trên ECS hoặc ACK trong môi trường dev. Họ cần stack ROS tạo VPC, vSwitch, Security Group và chỉ mở cổng 8080 cho nguồn mạng nội bộ được duyệt.

### Bước 1 — Chọn thông số

Sử dụng giá trị minh họa sau, chỉ triển khai nếu region và zone thực tế hỗ trợ:

| Parameter | Dev mẫu | Staging mẫu |
|---|---|---|
| Environment | dev | staging |
| ZoneId | Chọn AZ hợp lệ từ ROS console | Chọn AZ hợp lệ khác hoặc cùng region tùy kiến trúc |
| VpcCidrBlock | 10.20.0.0/16 | 10.30.0.0/16 |
| VSwitchCidrBlock | 10.20.10.0/24 | 10.30.10.0/24 |
| TrustedSourceCidr | 10.20.10.0/24 | 10.30.10.0/24 |

**Không** dùng cấu hình staging mà giữ TrustedSourceCidr = 10.20.10.0/24 nếu nguồn staging thật ở 10.30.10.0/24, trừ khi thiết kế mạng có lý do rõ ràng.

### Bước 2 — Đọc template

Với ví dụ phần 10, chỉ ra:

- Ref nào đọc parameter.
- Ref nào đọc physical ID của resource.
- Fn::GetAtt nào lấy một attribute.
- Resource nào có DependsOn tường minh.
- Outputs nào sẽ có sau khi stack được tạo.

### Bước 3 — Validate

Kiểm tra cú pháp YAML và dùng ROS ValidateTemplate trong region phù hợp. Đối chiếu Type/Properties của VPC, vSwitch, Security Group và SecurityGroupIngress với tài liệu ROS đang áp dụng.

### Bước 4 — Tạo stack lab

Tạo **checkout-network-dev** trên tài khoản lab có quyền được cấp. Nhập ZoneId và các CIDR không xung đột. Xem tab Events và Resources để quan sát thứ tự.

### Bước 5 — Kiểm tra kết quả

Sau CREATE_COMPLETE, đối chiếu:

1. Output **VpcId** trùng với ID VPC thật.
2. Output **VSwitchId** trùng vSwitch thuộc VPC.
3. Output **SecurityGroupId** trùng Security Group gắn VPC.
4. Ingress có TCP 8080 từ đúng TrustedSourceCidr.
5. Các Security Group rules khác không mở rộng phạm vi trái mong muốn.

### Bước 6 — Thử thay đổi

Thay đổi một parameter ít rủi ro như **EnvironmentName** không nhất thiết là update nhẹ nếu nó được dùng tạo **VpcName/VSwitchName/SecurityGroupName**; hãy xem change set thay vì dự đoán.

Tạo change set, xem có resource bị Modify/Replace/Delete không. Chỉ execute khi change set an toàn và được người hướng dẫn cho phép.

### Bước 7 — Thử dependency

Trong bản sao template lab, tạm bỏ **DependsOn: AppVSwitch** ở AppIngress rồi kiểm tra cấu trúc graph: AppIngress vẫn phụ thuộc AppSecurityGroup qua Ref, nhưng không còn dependency tường minh với AppVSwitch. Giải thích vì sao hai resource có thể chạy song song; không tự chạy trên production để “xem điều gì xảy ra”.

### Bước 8 — Cleanup có kiểm soát

Khi kết thúc lab, kiểm tra resource chưa bị workload khác sử dụng, xóa stack bằng quy trình được phép, xác nhận không còn tài nguyên phụ thuộc hoặc Retain ngoài kế hoạch. Ghi lại những gì được tạo/xóa và chi phí nếu có.

### Tiêu chí nghiệm thu

- Giải thích đúng Parameter, Resource, Ref, Fn::GetAtt, Outputs và DependsOn.
- Template hợp lệ theo kiểm tra của ROS trên môi trường lab.
- Stack tạo được VPC, vSwitch và SG với CIDR/zone đã chọn.
- Outputs khớp physical IDs; không chứa secret.
- Dependency graph không có vòng và không có DependsOn không cần thiết được thêm tùy tiện.
- Update được review bằng change set; không gây replacement bất ngờ.
- Có thể kiểm tra rules bảo mật, resource ownership và cleanup.

## 20. Câu hỏi tự kiểm tra

1. Template khác stack ở điểm nào? Hai stack dùng cùng template có trùng physical resource IDs không?
2. Khi nào cần Parameter thay vì hard-code property?
3. Ref tới parameter trả giá trị gì? Ref tới AppVPC trả về gì?
4. Fn::GetAtt khác Ref như thế nào? Vì sao không thể tự đoán tên attribute?
5. Outputs của stack dùng cho những bước nào trong pipeline triển khai Java/ECS/ACK?
6. Vì sao không nên xuất database password hoặc AccessKey qua Outputs?
7. AppVSwitch có Ref: AppVPC, vậy có cần DependsOn: AppVPC không?
8. Trong graph AppIngress DependsOn AppVSwitch, resource nào phải hoàn tất trước?
9. Một vòng phụ thuộc A → B → A sẽ ảnh hưởng stack như thế nào?
10. Vì sao ROS CREATE_COMPLETE không chứng minh Spring Boot readiness?
11. NoEcho có ngăn được credential lộ qua logs hoặc resource properties không?
12. Tại sao ZoneId hợp cú pháp vẫn có thể khiến resource provisioning thất bại?
13. Change set có chắc chắn dự báo được lỗi quota hoặc quyền RAM không?
14. Nếu thay CIDR của VPC đang dùng, cần kiểm tra rủi ro nào trước execute?
15. DeletionPolicy: Retain làm gì và có tác động nào đến cost/cleanup?
16. Nếu một Security Group được chỉnh trực tiếp trên console, Git/ROS có thể gặp vấn đề gì?
17. Vì sao security group ingress nội bộ cần kiểm tra cả SourceCidrIp và các rule hiện có?
18. Vì sao một resource condition=False trong DependsOn không mặc định khiến resource phụ thuộc bị bỏ qua?

## 21. Tóm tắt quy trình thực hành

~~~mermaid
flowchart TD
    A["Thiết kế resources & inputs"] --> B["Viết Parameters / Resources / Outputs"]
    B --> C["Ref / GetAtt / DependsOn → dependency graph"]
    C --> D["YAML parse + ROS ValidateTemplate"]
    D --> E["Security / cost / quota review"]
    E --> F["Create stack hoặc change set"]
    F --> G["Inspect Events / Resources / Outputs"]
    G --> H["Kiểm thử network và ứng dụng"]
    H --> I["Giám sát drift, update và cleanup"]
~~~

Nguyên tắc chọn thiết kế: **dùng Parameters cho thứ thay đổi theo môi trường, dùng Ref/GetAtt cho dependency theo dữ liệu, dùng DependsOn chỉ khi cần thứ tự rõ ràng, và dùng Outputs làm giao diện trả về không chứa secret**. Với hệ thống lớn hơn, nên phân tách stacks theo vòng đời và quyền sở hữu, có pipeline review/change set và bằng chứng triển khai.

## Tài liệu tham khảo

- [Alibaba Cloud ROS — Template structure](https://www.alibabacloud.com/help/en/ros/user-guide/template-structure): format và các section.
- [Alibaba Cloud ROS — Parameters](https://www.alibabacloud.com/help/en/ros/user-guide/overview-10): kiểu, ràng buộc và NoEcho.
- [Alibaba Cloud ROS — Outputs](https://www.alibabacloud.com/help/en/ros/user-guide/outputs): khai báo output values.
- [Alibaba Cloud ROS — Fn::GetAtt](https://www.alibabacloud.com/help/en/ros/user-guide/function-getatt): lấy attribute tài nguyên.
- [Alibaba Cloud ROS — Resources](https://www.alibabacloud.com/help/en/ros/user-guide/resources): DependsOn, DeletionPolicy và các thuộc tính resource.
- [Alibaba Cloud ROS — Getting started with templates](https://www.alibabacloud.com/help/en/ros/user-guide/getting-started-with-templates): Ref/GetAtt và dependency ngầm.
- [Alibaba Cloud ROS — ALIYUN::ECS::VPC](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-vpc): properties và outputs VPC.
- [Alibaba Cloud ROS — ALIYUN::ECS::SecurityGroup](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-securitygroup): thuộc tính Security Group.
- [Alibaba Cloud ROS — ALIYUN::ECS::SecurityGroupIngress](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-securitygroupingress): cú pháp ingress rule.
- [Alibaba Cloud ROS — Create a stack](https://www.alibabacloud.com/help/en/ros/user-guide/use-a-template-to-create-a-stack): stack workflow.
- [Alibaba Cloud ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/): xem tác động update.
- [Alibaba Cloud ROS — View stack information](https://www.alibabacloud.com/help/en/ros/user-guide/view-stack-information): resources, parameters, outputs, events và drift.
- [Alibaba Cloud ROS — ValidateTemplate](https://www.alibabacloud.com/help/en/ros/api-operation-examples-template-operations): validate template qua API/CLI.
