# Console, Cloud Shell, CLI và OpenAPI

Trong Alibaba Cloud, cùng một tài nguyên có thể được quản lý bằng giao diện web, dòng lệnh hoặc lời gọi API. Việc hiểu **Console, Cloud Shell, Alibaba Cloud CLI và OpenAPI** giúp người học chọn đúng công cụ khi triển khai ứng dụng, quản lý VPC/ECS/OSS, tự động hóa hạ tầng, quan sát vận hành và kiểm soát chi phí. Bốn cách truy cập này có giao diện khác nhau nhưng đều phải tuân theo danh tính, quyền truy cập và phạm vi tài nguyên của Alibaba Cloud.

Bài học thuộc chương **Tổng quan Alibaba Cloud** của module **CLOUD_PROVIDERS_ALIBABA**. Ví dụ xuyên suốt là **liệt kê các máy chủ ECS (Elastic Compute Service) trong một region**. Đây là thao tác đọc, phù hợp để làm quen trước khi tạo các tài nguyên có thể phát sinh chi phí.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và sự khác biệt giữa Console, Cloud Shell, CLI và OpenAPI.
2. Chọn công cụ theo tình huống: khám phá dịch vụ, xử lý sự cố, chạy lệnh lặp lại hoặc tích hợp vào ứng dụng.
3. Thực hiện thao tác đọc thông tin ECS và hiểu sự phụ thuộc vào account, region và quyền RAM.
4. Nhận diện cách xác thực an toàn bằng RAM, vai trò (role), thông tin xác thực tạm thời và chuỗi tìm kiếm credentials của SDK.
5. Phân tích lỗi thường gặp, giới hạn API, phân trang, dấu vết kiểm toán và các yếu tố có thể phát sinh chi phí.

## 1. Bốn cách điều khiển cùng một nền tảng

| Công cụ | Cách làm việc | Tình huống phù hợp | Điều cần chú ý |
|---|---|---|---|
| **Alibaba Cloud Console** | Giao diện web để xem và thao tác với tài nguyên | Khám phá dịch vụ, cấu hình lần đầu, kiểm tra trực quan | Chọn đúng tài khoản, region và kiểm tra thay đổi trước khi xác nhận |
| **Cloud Shell** | Terminal trên trình duyệt, có sẵn nhiều công cụ cloud | Chạy nhanh các lệnh vận hành, học CLI mà không cần cài máy cục bộ | Phiên làm việc và tệp cục bộ có thể không tồn tại lâu; vẫn chịu ràng buộc quyền truy cập |
| **Alibaba Cloud CLI** | Chương trình dòng lệnh, thường gọi OpenAPI thay người dùng | Script, kiểm tra hàng loạt, tác vụ vận hành có thể lặp lại | Cấu hình credentials, region, profile và xử lý lỗi của script |
| **Alibaba Cloud OpenAPI** | Tập giao diện lập trình của từng dịch vụ, truy cập qua SDK hoặc HTTP đã ký | Tích hợp vào backend, hệ thống tự động hóa hoặc công cụ nội bộ | Chữ ký/xác thực, phiên bản API, endpoint, phân trang, giới hạn và retry |

**Quan hệ giữa các công cụ:** Console cung cấp các biểu mẫu và màn hình quản trị; Cloud Shell là môi trường terminal có thể chạy CLI; CLI biến tham số dòng lệnh thành lời gọi API; SDK và chương trình của bạn cũng có thể gọi OpenAPI. Alibaba Cloud xác minh quyền truy cập ở phía dịch vụ trước khi trả kết quả. Vì vậy việc chuyển từ Console sang CLI không làm tăng quyền của người sử dụng.

~~~mermaid
flowchart LR
    A["Người quản trị / ứng dụng"] --> B["Console"]
    A --> C["Cloud Shell"]
    A --> D["CLI trên máy / CI"]
    A --> E["SDK trong ứng dụng"]
    C --> F["Alibaba Cloud CLI"]
    D --> F
    F --> G["OpenAPI của dịch vụ"]
    E --> G
    B --> G
    G --> H{"Xác thực và kiểm tra quyền RAM"}
    H -->|Được phép| I["ECS / VPC / OSS / RDS ..."]
    H -->|Bị từ chối| J["Lỗi quyền truy cập"]
~~~

Sơ đồ thể hiện luồng khái niệm: Console có thể dùng các giao diện nội bộ bên cạnh OpenAPI công khai; người học không cần giả định mọi thao tác giao diện tạo ra đúng một lời gọi API.

## 2. Các khái niệm chung phải xác định trước khi thao tác

**Alibaba Cloud account** là phạm vi sở hữu, thanh toán và quản trị tài nguyên. Đăng nhập thành công chỉ chứng minh danh tính; quyền thực hiện thao tác còn được quyết định bởi chính sách cho RAM user/role, các điều kiện của policy và cấu hình dịch vụ.

**RAM (Resource Access Management)** quản lý danh tính và phân quyền. Với bài thực hành, người học nên sử dụng một danh tính có quyền đọc ECS thay vì tài khoản chủ (root account) có đặc quyền rộng. **STS (Security Token Service)** hỗ trợ phát hành credentials tạm thời khi ứng dụng hoặc nhân sự đảm nhận một role.

**Region** là khu vực triển khai tài nguyên, chẳng hạn `ap-southeast-1` (Singapore). Danh sách ECS trong một region không tự động đại diện cho tất cả region. Trong nhiều dịch vụ, region và endpoint của lời gọi API cần tương thích.

**Resource ID** xác định tài nguyên cụ thể, ví dụ ID của một ECS instance. **RequestId** thường xuất hiện trong phản hồi API và có ích khi tra cứu sự cố với nhật ký hoặc bộ phận hỗ trợ.

Một thao tác thành công thường đòi hỏi đồng thời ba điều kiện:

- **Đúng danh tính và quyền:** có quyền gọi hành động API tương ứng, chẳng hạn `ecs:DescribeInstances`.
- **Đúng phạm vi:** đúng account, region, tài nguyên và endpoint.
- **Đúng đầu vào:** tên API, tham số, phiên bản hoặc định dạng dữ liệu hợp lệ.

Trong thực tế, trường hợp “không thấy ECS” có thể đơn giản do đang xem nhầm region hoặc account. Không nên mặc định rằng tài nguyên đã biến mất.

## 3. Alibaba Cloud Console: quan sát và thao tác trực quan

Console là điểm bắt đầu phù hợp khi mới làm quen với Alibaba Cloud: người dùng đăng nhập, chọn dịch vụ, xem danh sách tài nguyên và dùng biểu mẫu để cấu hình. Ví dụ một quản trị viên muốn kiểm tra máy chủ:

1. Đăng nhập Alibaba Cloud Console bằng danh tính RAM được cấp quyền và bật MFA theo chính sách tổ chức.
2. Mở dịch vụ **Elastic Compute Service (ECS)**.
3. Kiểm tra account và chọn region cần quan sát, ví dụ Singapore (`ap-southeast-1`).
4. Mở danh sách **Instances**, kiểm tra Instance ID, trạng thái, VPC, loại máy và thông tin liên quan.
5. Nếu cần kiểm tra nguyên nhân máy không kết nối được, đối chiếu tiếp VPC, vSwitch, security group và giám sát; không vội thay đổi quy tắc truy cập.

Các đường dẫn menu và nút trên Console có thể thay đổi theo giao diện và dịch vụ. Cốt lõi của quy trình là xác định **dịch vụ → region → danh sách tài nguyên → chi tiết/hoạt động**.

Console giúp kiểm tra kết quả bằng mắt, nhưng thao tác lặp lại trên nhiều region hoặc nhiều account sẽ khó tái lập và khó kiểm toán nếu chỉ ghi nhớ các lần nhấp chuột. Vì thế cần biết dùng CLI và API cho các quy trình có thể lặp lại.

### Khi nào nên ưu tiên Console?

- Khám phá cấu hình của một dịch vụ chưa quen và đối chiếu các trường dữ liệu.
- Xem biểu đồ CloudMonitor, hóa đơn, sự kiện hoặc trạng thái tài nguyên.
- Thực hiện tác vụ ít lặp lại cần xác nhận trực quan.

Với thay đổi có ảnh hưởng lớn như xóa ECS, chỉnh security group hay tạo instance tính phí, cần xem kỹ tác động, phạm vi region và kế hoạch khôi phục trước khi xác nhận.

## 4. Cloud Shell: terminal trong trình duyệt

**Alibaba Cloud Cloud Shell** cung cấp một môi trường dòng lệnh được mở từ Console. Thường có sẵn Alibaba Cloud CLI cùng các tiện ích hỗ trợ nên có thể thực hành nhanh mà không phải chuẩn bị máy tính cá nhân. Quyền thao tác trong Cloud Shell phụ thuộc vào cơ chế xác thực phiên và các quyền được cấp cho danh tính đang sử dụng.

Quy trình minh họa:

1. Từ Alibaba Cloud Console, mở Cloud Shell và hoàn tất các bước khởi tạo phiên nếu hệ thống yêu cầu.
2. Kiểm tra trạng thái CLI và quyền truy cập được cấp cho phiên.
3. Thử các lệnh **chỉ đọc**:

~~~bash
# Xem phiên bản CLI hiện có
aliyun --version

# Liệt kê các region mà API ECS trả về
aliyun ecs DescribeRegions

# Liệt kê tối đa 10 ECS instance trong region Singapore
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10
~~~

Phản hồi từ `DescribeInstances` thường có dạng JSON, gồm thông tin tổng số instance, danh sách instance và mã yêu cầu. Ví dụ rút gọn dưới đây chỉ minh họa cấu trúc, không phải kết quả của một tài khoản thực:

~~~json
{
  "TotalCount": 1,
  "Instances": {
    "Instance": [
      {
        "InstanceId": "i-example123",
        "InstanceName": "demo-web",
        "Status": "Running"
      }
    ]
  },
  "RequestId": "example-request-id"
}
~~~

Nếu kết quả không có instance, hãy đối chiếu region trên lệnh với region đang chọn trong Console. Nếu nhận lỗi quyền, kiểm tra RAM policy được gắn với danh tính sử dụng.

**Lưu ý về phiên Cloud Shell:** đây là môi trường phục vụ thao tác và thử nghiệm; không nên xem bộ nhớ cục bộ của phiên là nơi lưu script, backup hay secrets lâu dài. Nên lưu mã nguồn trong hệ thống quản lý phiên bản phù hợp, tránh đưa credentials vào lịch sử lệnh hoặc nội dung có thể chia sẻ.

## 5. Alibaba Cloud CLI: quản trị có thể lặp lại

Alibaba Cloud CLI, thường được gọi bằng lệnh `aliyun`, cho phép gọi API dịch vụ từ terminal trên máy cá nhân, máy quản trị hoặc môi trường chạy tác vụ. Khi làm việc ngoài Cloud Shell, cần cài CLI từ kênh chính thức và xác định cơ chế lấy credentials phù hợp.

Một cách cấu hình tương tác là:

~~~bash
# Khởi tạo hoặc điều chỉnh cấu hình CLI trên máy đã cài aliyun
aliyun configure

# Kiểm tra API ECS bằng thao tác chỉ đọc
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10
~~~

Lệnh cấu hình có thể hỏi cơ chế xác thực, region mặc định, định dạng đầu ra và các thông số khác tùy phiên bản CLI. Với môi trường thực tế, ưu tiên **role và credentials tạm thời**, đồng thời tuân theo quy trình quản lý bí mật của tổ chức. Không lưu AccessKey trong repository, script có thể chia sẻ hoặc log.

### Hiểu cú pháp của một lệnh API

Trong ví dụ `aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10`:

| Thành phần | Ý nghĩa |
|---|---|
| `aliyun` | Chương trình Alibaba Cloud CLI |
| `ecs` | Dịch vụ Elastic Compute Service |
| `DescribeInstances` | Tên hành động OpenAPI để truy vấn thông tin ECS instance |
| `--RegionId ap-southeast-1` | Tham số chỉ region Singapore |
| `--PageSize 10` | Đề nghị API trả về tối đa 10 bản ghi trên một trang, trong giới hạn dịch vụ |

Lệnh trên là một ví dụ **read-only**. Không nên biến lệnh này thành công cụ kiểm kê đầy đủ nếu chưa xử lý phân trang. Khi số lượng instance lớn hơn số bản ghi trên trang, cần truyền `PageNumber` phù hợp, lặp qua các trang và kiểm tra tổng số trả về theo quy tắc API đang sử dụng.

### Profile, môi trường và script

CLI có cơ chế cấu hình để hỗ trợ nhiều ngữ cảnh làm việc. Một nhóm vận hành thường tách môi trường học tập, thử nghiệm và production để giảm khả năng thao tác nhầm. Trước khi chạy script hàng loạt, nên in ra hoặc xác nhận thông tin account, region và danh tính thực thi theo cơ chế mà môi trường hỗ trợ.

Ví dụ script cần lấy toàn bộ ECS ở nhiều region phải:

1. Xác định danh sách region thật sự cần kiểm kê.
2. Gọi `DescribeInstances` riêng cho từng region.
3. Xử lý mọi trang kết quả và lỗi API.
4. Ghi lại region, Instance ID, thời gian thu thập và RequestId khi có.
5. Thực hiện giới hạn tốc độ và retry có kiểm soát để tránh bị throttle.

Với tác vụ triển khai hạ tầng phức tạp, script CLI có thể hữu ích nhưng cần quản lý trạng thái, quyền và khả năng khôi phục. Khi quy mô tăng, nên cân nhắc công cụ Infrastructure as Code phù hợp thay vì dựa vào chuỗi lệnh thủ công khó kiểm soát.

## 6. OpenAPI: giao diện để chương trình tương tác với dịch vụ

**OpenAPI** trong bối cảnh Alibaba Cloud là tập các giao diện lập trình do từng dịch vụ công bố. Tài liệu của mỗi API quy định tên thao tác, tham số bắt buộc, định dạng phản hồi, mã lỗi, quyền cần có, giới hạn và thông tin phiên bản API. Không nên mặc định mọi dịch vụ sử dụng cùng một giao thức hoặc cùng tên tham số.

Ví dụ ECS có thao tác `DescribeInstances`. Ứng dụng gọi API này để xây dựng bảng kiểm kê máy chủ, thống kê trạng thái hoặc kiểm tra tài nguyên trước khi triển khai. Khi lập trình, nên ưu tiên **SDK chính thức** hoặc thư viện hỗ trợ chữ ký yêu cầu thay vì tự lắp chuỗi ký xác thực.

### OpenAPI Explorer

**OpenAPI Explorer** là công cụ khám phá và thử lời gọi API theo tài liệu của Alibaba Cloud. Một quy trình an toàn:

1. Tìm dịch vụ ECS và thao tác `DescribeInstances`.
2. Kiểm tra yêu cầu quyền, endpoint, region và tham số.
3. Điền `RegionId = ap-southeast-1`, chọn tham số phân trang nhỏ.
4. Gửi lời gọi chỉ đọc bằng danh tính được phép.
5. Xem phản hồi, RequestId và mã lỗi (nếu có).
6. Tham khảo mẫu SDK do công cụ cung cấp, sau đó điều chỉnh theo cơ chế xác thực của ứng dụng.

Một hành động trên Explorer vẫn gọi dịch vụ thật. Với API tạo, sửa hoặc xóa tài nguyên, cần đọc kỹ tác động và phí có thể phát sinh trước khi thực thi.

### Ví dụ: gọi ECS OpenAPI bằng Python SDK

Dưới đây là ví dụ minh họa cách dùng Alibaba Cloud SDK hiện đại. Mã này **không nhúng AccessKey**; credential provider sẽ lấy thông tin xác thực từ các nguồn đã được cấu hình hợp lệ, chẳng hạn môi trường hoặc role. Cần cài các thư viện SDK tương ứng trước khi chạy.

~~~bash
python -m pip install alibabacloud-credentials alibabacloud-tea-openapi alibabacloud-ecs20140526
~~~

~~~python
from alibabacloud_credentials.client import Client as CredentialClient
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_ecs20140526.client import Client as EcsClient
from alibabacloud_ecs20140526 import models as ecs_models

region_id = "ap-southeast-1"

# Lấy credentials theo cấu hình của môi trường chạy.
credential = CredentialClient()

# Endpoint ECS tương ứng với region dùng trong ví dụ.
config = open_api_models.Config(credential=credential)
config.endpoint = "ecs.ap-southeast-1.aliyuncs.com"

client = EcsClient(config)
request = ecs_models.DescribeInstancesRequest(
    region_id=region_id,
    page_number=1,
    page_size=10,
)

response = client.describe_instances(request)
print("TotalCount:", response.body.total_count)
print("RequestId:", response.body.request_id)
~~~

Điểm cần hiểu trong đoạn mã:

- `CredentialClient` phụ trách tìm nguồn xác thực theo cơ chế SDK hỗ trợ; tài khoản/role thực tế vẫn cần quyền ECS tương ứng.
- `config.endpoint` chọn địa chỉ OpenAPI của ECS; `region_id` xác định region của dữ liệu cần đọc.
- `DescribeInstancesRequest` biểu diễn tham số đã được định kiểu thay vì tự tạo chuỗi HTTP.
- `response.body` chứa dữ liệu phản hồi của API; ứng dụng cần bổ sung xử lý ngoại lệ, phân trang, retry và log an toàn trước khi dùng production.

Endpoint, tên package và khả năng của credentials provider cần được đối chiếu với tài liệu SDK/phiên bản thư viện mà dự án thực tế chọn. Khi chạy trên ECS, container hoặc chức năng serverless, ưu tiên cấp role thích hợp cho workload để tránh phát tán khóa truy cập lâu dài.

### Vì sao SDK thường tốt hơn tự ký HTTP?

Các OpenAPI yêu cầu thông tin xác thực và quy tắc ký yêu cầu. SDK giúp quản lý những chi tiết dễ sai như chữ ký, mã hóa tham số, endpoint, lỗi và kiểu dữ liệu. Nếu bắt buộc gọi HTTP trực tiếp, lập trình viên phải tuân theo **chính xác giao thức ký và phiên bản API được công bố cho dịch vụ đó**, tuyệt đối không gửi AccessKey Secret như một tham số công khai.

## 7. Danh tính, RAM và thực hành bảo mật tối thiểu

Dùng công cụ nào cũng cần phân biệt **authentication** (xác minh ai đang gọi) với **authorization** (người gọi có được thực hiện hành động đó hay không). Tương quan phổ biến:

| Kênh truy cập | Cơ chế danh tính cần chú ý |
|---|---|
| Console | Phiên đăng nhập account hoặc RAM user, MFA và chính sách RAM liên quan |
| Cloud Shell | Ngữ cảnh xác thực của phiên Cloud Shell và quyền thực tế được cấp |
| CLI | Profile/cấu hình, credentials ngắn hạn hoặc cơ chế xác thực được hỗ trợ |
| SDK/OpenAPI | Credential provider, RAM role/STS hoặc nguồn credentials được cấu hình cho workload |

Một chính sách RAM tối thiểu dành cho bài tập **liệt kê ECS** có thể được thiết kế theo hướng sau (mẫu minh họa, cần kiểm tra chính sách phù hợp với tổ chức và API thực tế):

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "ecs:DescribeRegions"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Một số thao tác `Describe` hỗ trợ hoặc yêu cầu phạm vi tài nguyên rộng; với API khác cần kiểm tra khả năng giới hạn resource và điều kiện trong tài liệu quyền. Không nên sao chép ví dụ này thành chính sách quản trị toàn hệ thống mà chưa đánh giá nhu cầu thực tế.

**Nguyên tắc áp dụng:**

- Ưu tiên **least privilege**: chỉ cấp các hành động, tài nguyên và điều kiện cần thiết cho bài thực hành.
- Dùng **RAM role và STS** cho hệ thống chạy tự động nếu nền tảng triển khai hỗ trợ.
- Bật MFA cho tài khoản quản trị; hạn chế dùng account chủ cho công việc hằng ngày.
- Không đưa AccessKey, security token hoặc dữ liệu nhạy cảm vào Git, ảnh chụp màn hình, nhật ký, lỗi hiển thị hoặc vé hỗ trợ công khai.
- Phân tách quyền giữa môi trường học tập, staging và production; rà soát và thu hồi thông tin xác thực khi không còn cần.
- Kiểm tra lịch sử hành động qua **ActionTrail** và chỉ số hoạt động qua **CloudMonitor** khi có cấu hình/giấy phép phù hợp.

## 8. Từ lời gọi API đến vận hành có thể tin cậy

Lệnh chạy thành công một lần chưa đủ để đưa vào tác vụ định kỳ hoặc backend. Các yếu tố cần thiết gồm:

| Vấn đề | Biểu hiện / nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Sai account hoặc region | Danh sách trống dù Console ở nơi khác có ECS | Đối chiếu account, region, endpoint và điều kiện lọc |
| Không đủ quyền RAM | API trả lỗi về authorization/permission | Tra hành động API, policy, role và điều kiện áp dụng; chỉ bổ sung quyền cần thiết |
| Credentials sai hoặc hết hạn | Lỗi xác thực/chữ ký/token | Kiểm tra nguồn credentials, thời hạn STS, đồng hồ hệ thống và cấu hình SDK/CLI |
| Tham số không hợp lệ | Mã lỗi liên quan `InvalidParameter`, region hoặc định dạng | Đối chiếu tài liệu của đúng API và phiên bản đang gọi |
| Thiếu phân trang | Chỉ thấy một phần tài nguyên | Sử dụng `PageNumber`/`PageSize` hoặc token phân trang theo quy định từng API |
| Bị giới hạn tốc độ | Lỗi throttling khi gọi quá nhanh | Giảm tần suất, dùng exponential backoff và jitter; tuân thủ quota dịch vụ |
| Timeout/lỗi tạm thời | Mạng hoặc dịch vụ không phản hồi đúng hạn | Đặt timeout, log RequestId, retry có giới hạn; phân biệt lỗi có thể retry |
| Thực thi lệnh gây thay đổi | Tạo tài nguyên tính phí, thay đổi quyền hoặc xóa nhầm | Xác định môi trường, xem trước tác động, sử dụng cơ chế xác nhận và idempotency nếu API hỗ trợ |

**Đặc biệt với thao tác ghi:** một lần timeout không chứng minh yêu cầu trước đó thất bại. Không lặp vô điều kiện lệnh tạo hoặc xóa tài nguyên. Nên dùng client token/idempotency key khi API hỗ trợ hoặc kiểm tra trạng thái tài nguyên trước khi quyết định chạy lại.

**Theo dõi chi phí:** đọc danh sách ECS thường không tạo máy chủ mới, nhưng việc tạo ECS, lưu trữ, truyền dữ liệu, địa chỉ mạng, database hoặc bật dịch vụ khác có thể làm tăng chi phí. Khi xây dựng script hoặc ứng dụng, cần kiểm soát số lượng tài nguyên, region, vòng đời và ngân sách; kiểm tra các sản phẩm có thể phát sinh phí trước khi bật.

## 9. Thực hành tổng hợp: kiểm kê ECS qua bốn kênh

**Bối cảnh:** một nhóm phát triển muốn xác định các ECS đang chạy trong region Singapore trước khi cấu hình hệ thống giám sát và tính chi phí hạ tầng. Nhóm chỉ có quyền đọc trên tài khoản lab.

**Bước A — Console.** Mở ECS, chọn Singapore, ghi lại số lượng instance và Instance ID quan sát được. Nếu chưa có instance, ghi nhận kết quả bằng 0; không cần tạo mới chỉ để thử bài tập.

**Bước B — Cloud Shell.** Mở một phiên Cloud Shell và chạy:

~~~bash
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10 --PageNumber 1
~~~

Kiểm tra `TotalCount`, trường `Instances.Instance` (nếu có) và `RequestId`. Nếu tổng số lớn hơn số bản ghi trả về, gọi trang tiếp theo rồi tổng hợp.

**Bước C — CLI trên máy cá nhân hoặc môi trường lab được cấp phép.** Dùng cấu hình credentials riêng cho lab và chạy cùng thao tác. Đối chiếu danh sách với Cloud Shell, chú ý rằng hai phiên có thể đang dùng **danh tính/account khác nhau** dù cùng region.

**Bước D — OpenAPI Explorer hoặc SDK.** Tìm `DescribeInstances`, gửi tham số tương đương và so sánh các Instance ID. Với SDK, đọc phản hồi và lưu dữ liệu cần thiết, tránh log bất kỳ credential nào.

**Bảng quan sát đề xuất:**

| Kênh | Account/role đã xác minh | Region | Tổng ECS | Kết quả |
|---|---|---|---|---|
| Console | Điền từ môi trường lab | `ap-southeast-1` | … | Pass / cần kiểm tra |
| Cloud Shell | Điền từ phiên thực tế | `ap-southeast-1` | … | Pass / cần kiểm tra |
| CLI | Điền từ profile/role | `ap-southeast-1` | … | Pass / cần kiểm tra |
| OpenAPI | Điền từ danh tính SDK/Explorer | `ap-southeast-1` | … | Pass / cần kiểm tra |

**Tiêu chí hoàn thành:** người học xác định được lý do dữ liệu có thể khác nhau giữa các kênh, chỉ ra hành động RAM cần cho lệnh đọc, hiểu cách kiểm soát phân trang và có thể mô tả nơi tìm RequestId khi gặp lỗi.

### Câu hỏi tự kiểm tra

1. Vì sao đăng nhập được Console vẫn có thể gặp lỗi khi gọi `DescribeInstances`?
2. Cloud Shell và CLI cài trên laptop khác nhau về môi trường chạy, lưu tệp và cách quản lý credentials như thế nào?
3. Khi Console hiển thị 23 instance nhưng CLI chỉ trả về 10 bản ghi, nên kiểm tra điều gì?
4. Trong backend chạy trên ECS hoặc nền tảng container, vì sao RAM role và STS thường phù hợp hơn việc nhúng AccessKey vào mã nguồn?
5. Vì sao cần phân biệt thao tác OpenAPI chỉ đọc với thao tác tạo/xóa khi thiết kế retry?

## 10. Kết nối với các chủ đề tiếp theo

Console giúp quan sát trạng thái ban đầu của **VPC, ECS, OSS và cơ sở dữ liệu**; Cloud Shell và CLI hỗ trợ thao tác vận hành có thể lặp lại; OpenAPI và SDK đưa các khả năng đó vào ứng dụng, hệ thống tự động hóa và luồng sự kiện. Khi chuyển sang container, serverless hoặc giám sát, nguyên tắc không đổi: **danh tính đúng, quyền tối thiểu, region rõ ràng, API đúng phiên bản và theo dõi được kết quả**.

Tài liệu tra cứu phù hợp khi triển khai thực tế gồm: hướng dẫn Alibaba Cloud Console/Cloud Shell, tài liệu Alibaba Cloud CLI, OpenAPI Explorer và API Reference của ECS, RAM/STS, các bộ SDK chính thức, ActionTrail và CloudMonitor. Hãy đối chiếu tham số, quyền, endpoint và giới hạn với phiên bản dịch vụ đang dùng trước khi đưa các ví dụ vào production.
