# Ranh giới giữa cấu hình hệ điều hành, ảnh máy và cấu hình ứng dụng

Khi dùng Infrastructure as Code (IaC), nhóm có thể tạo máy ảo, mạng, ổ đĩa và các tài nguyên nền tảng bằng mã. Nhưng một máy ảo vừa được tạo chưa phải là một máy chủ sẵn sàng phục vụ ứng dụng. Hệ điều hành còn cần được thiết lập, phần mềm cần được cài đặt và ứng dụng cần nhận cấu hình phù hợp với môi trường chạy.

Ba nhóm công việc thường xuất hiện trong quy trình đó là **cấu hình hệ điều hành**, **ảnh máy** và **cấu hình ứng dụng**. Chúng liên quan chặt chẽ nhưng có vòng đời, người chịu trách nhiệm và thời điểm thay đổi khác nhau. Xác định ranh giới rõ ràng giúp nhóm biết nội dung nào cần đóng gói trước, nội dung nào cần thiết lập khi máy khởi động và nội dung nào phải được cung cấp khi ứng dụng chạy.

Trong module DEVOPS_IAC_FUNDAMENTALS, việc phân định này hỗ trợ mục tiêu tổ chức mã IaC, quản lý phụ thuộc và state, tái tạo môi trường nhất quán, đồng thời tích hợp kiểm thử và triển khai an toàn vào CI/CD.

## 1. Ba khái niệm và trách nhiệm chính

### 1.1. Cấu hình hệ điều hành

Cấu hình hệ điều hành (operating system configuration) xác định cách máy chủ hoạt động ở cấp hệ điều hành. Các thiết lập thường gặp gồm:

- Người dùng, nhóm, quyền truy cập và chính sách xác thực.
- Gói phần mềm, thư viện hệ thống và phiên bản runtime được cài trên máy.
- Dịch vụ nền, cách khởi động, giới hạn tài nguyên và thứ tự phụ thuộc giữa các dịch vụ.
- Tham số kernel, sysctl, giới hạn file descriptor và cấu hình mạng ở cấp máy.
- Firewall cục bộ, SSH, chứng thư, đồng bộ thời gian, ghi log và giám sát.
- Điểm mount, quyền trên hệ thống tệp và chính sách cập nhật bản vá.

Những thiết lập này thường áp dụng cho một lớp máy chủ hoặc một vai trò máy, chẳng hạn máy chủ web, máy chủ worker hay máy chủ cơ sở dữ liệu. Cấu hình hệ điều hành quyết định môi trường nền mà tiến trình ứng dụng sử dụng.

Cấu hình hệ điều hành có thể được thiết lập khi tạo ảnh máy, trong lần khởi động đầu tiên hoặc sau khi máy đã chạy. Các công cụ quản lý cấu hình như Ansible, Puppet hoặc Chef thường được dùng để áp dụng những thiết lập này theo cách có thể lặp lại. Một số nền tảng cũng hỗ trợ chính sách cấu hình và quản lý máy chủ từ xa.

### 1.2. Ảnh máy

Ảnh máy (machine image) là mẫu đã được chuẩn bị để khởi tạo một máy tính hoặc máy ảo. Tùy nền tảng, ảnh có thể bao gồm hệ điều hành, phân vùng và hệ thống tệp, gói phần mềm, thư viện, runtime, agent giám sát và các thiết lập nền đã được kiểm tra.

Thay vì cài đặt lại toàn bộ hệ điều hành và các gói cơ bản mỗi lần tạo máy, nhóm có thể tạo ảnh chuẩn (golden image), kiểm thử ảnh rồi dùng phiên bản ảnh đó cho nhiều máy. Công cụ xây dựng ảnh như Packer có thể tự động hóa quá trình tạo ảnh từ một cấu hình đầu vào xác định.

Ảnh máy là một **artifact có phiên bản**. Một ảnh đã phát hành nên được nhận diện bằng phiên bản hoặc ID bất biến, có thông tin nguồn gốc và kết quả kiểm thử. Khi cần vá hệ điều hành hoặc nâng cấp runtime nền, nhóm tạo và phát hành ảnh mới rồi triển khai thay thế theo kế hoạch.

Ảnh máy không nhất thiết chứa toàn bộ phần mềm ứng dụng. Có nhóm đóng gói cả ứng dụng vào ảnh để mỗi lần phát hành tạo ra một ảnh mới; nhóm khác chỉ đưa hệ điều hành, agent và runtime nền vào ảnh rồi triển khai ứng dụng sau khi máy được tạo. Cả hai cách đều có thể hợp lý nếu ranh giới được quy định rõ và quy trình phát hành có thể tái lập.

### 1.3. Cấu hình ứng dụng

Cấu hình ứng dụng (application configuration) điều khiển hành vi của phần mềm trong một môi trường cụ thể. Ví dụ:

- Địa chỉ dịch vụ phụ thuộc, tên máy chủ cơ sở dữ liệu và cổng kết nối.
- Mức log, timeout, số kết nối tối đa và giới hạn xử lý đồng thời.
- Feature flag, chế độ vận hành, tên hàng đợi và tham số nghiệp vụ.
- Tên bucket, namespace, endpoint API hoặc vùng dữ liệu mà ứng dụng sử dụng.
- Thông tin xác thực và khóa truy cập mà ứng dụng cần để kết nối dịch vụ.

Một phần cấu hình có thể được lưu cùng mã nguồn dưới dạng mặc định an toàn hoặc schema. Các giá trị thay đổi theo môi trường thường được cung cấp lúc triển khai hoặc lúc chạy, qua biến môi trường, tệp cấu hình, dịch vụ quản lý cấu hình hay API chuyên dụng.

Cần phân biệt cấu hình thông thường với bí mật (secret). Endpoint hoặc mức log thường không phải bí mật, trong khi mật khẩu, token, private key và chuỗi kết nối có thông tin xác thực cần được bảo vệ. Secret nên được lưu trong secret manager hoặc hệ thống quản lý bí mật tương đương và cấp cho ứng dụng theo danh tính phù hợp. Không nên đóng secret vào ảnh máy hoặc commit vào kho mã nguồn.

## 2. So sánh ranh giới theo vòng đời và thời điểm thay đổi

| Tiêu chí | Cấu hình hệ điều hành | Ảnh máy | Cấu hình ứng dụng |
| --- | --- | --- | --- |
| Đối tượng chính | Hệ điều hành và dịch vụ nền của máy | Mẫu dùng để khởi tạo máy | Hành vi của tiến trình ứng dụng |
| Nội dung tiêu biểu | Người dùng, gói, dịch vụ, kernel, firewall, mount | Hệ điều hành đã cài đặt, bản vá, agent, runtime và thiết lập nền | Endpoint, timeout, feature flag, mức log, tham số nghiệp vụ |
| Thời điểm áp dụng | Khi tạo ảnh, khi khởi động hoặc trong vòng đời máy | Trước khi tạo máy từ ảnh | Khi triển khai hoặc khi ứng dụng khởi động/chạy |
| Nhịp thay đổi thường gặp | Theo chính sách nền tảng, bảo mật và vai trò máy | Theo chu kỳ vá lỗi, nâng cấp nền và phát hành ảnh | Theo bản phát hành ứng dụng hoặc thay đổi từng môi trường |
| Phạm vi ảnh hưởng | Một máy hoặc một nhóm máy cùng vai trò | Các máy mới được tạo từ phiên bản ảnh | Một ứng dụng, một dịch vụ hoặc một môi trường |
| Chủ sở hữu thường gặp | Nhóm nền tảng hoặc vận hành hệ thống | Nhóm nền tảng và nhóm phát hành ảnh | Nhóm phát triển hoặc vận hành dịch vụ |
| Cách kiểm tra | Kiểm tra trạng thái máy, dịch vụ và chính sách hệ điều hành | Quét, kiểm thử và xác minh metadata của ảnh | Kiểm tra schema, giá trị, kết nối và hành vi ứng dụng |

Đây là cách phân loại theo trách nhiệm và vòng đời, không phải ba ranh giới kỹ thuật tuyệt đối. Ví dụ, một agent giám sát có thể được cài vào ảnh để bảo đảm mọi máy đều có agent ngay từ đầu; cấu hình endpoint của agent lại có thể được cấp khi khởi động. Một ứng dụng có thể được đóng gói trong ảnh, nhưng các giá trị theo môi trường vẫn cần được truyền lúc chạy.

Điểm quan trọng là xác định **nội dung nào ổn định và dùng chung**, **nội dung nào thay đổi theo môi trường**, và **nội dung nào phải thay đổi độc lập với artifact ứng dụng**.

## 3. Chọn nơi đặt cấu hình theo đặc tính của thay đổi

Một quyết định phân ranh giới tốt nên xét ít nhất năm yếu tố:

1. **Tần suất thay đổi:** thành phần ít thay đổi, dùng chung cho nhiều máy có thể phù hợp để đóng gói vào ảnh. Giá trị thay đổi thường xuyên nên được cấp riêng.
2. **Mức độ phụ thuộc:** thiết lập cần có trước khi hệ điều hành hoặc agent hoạt động có thể phải nằm trong ảnh hoặc bước bootstrap. Cấu hình phụ thuộc môi trường đích thường chỉ xác định được khi triển khai.
3. **Khả năng tái sử dụng:** nếu nhiều môi trường cần cùng một nền tảng hệ điều hành, ảnh chuẩn giúp tránh cài đặt khác nhau giữa các máy.
4. **Mức nhạy cảm:** dữ liệu xác thực và khóa bí mật phải được quản lý theo cơ chế cấp phát và thu hồi phù hợp, không gắn cố định vào ảnh.
5. **Quyền sở hữu và khả năng khôi phục:** nhóm chịu trách nhiệm một thành phần cần có cách kiểm thử, phát hành, quan sát và quay lui thay đổi của thành phần đó.

Có thể dùng quy tắc định hướng sau:

- Đặt vào ảnh máy những thành phần nền ổn định, đã kiểm thử và cần đồng nhất trên mọi máy được tạo từ ảnh.
- Quản lý riêng cấu hình hệ điều hành cần thay đổi theo vai trò máy, theo chính sách bảo mật hoặc theo trạng thái của từng môi trường.
- Cấp cấu hình ứng dụng tại thời điểm triển khai hoặc chạy nếu giá trị phụ thuộc môi trường, cần thay đổi độc lập với bản phát hành hoặc cần được quản lý tập trung.
- Cấp secret từ hệ thống quản lý bí mật khi máy hoặc ứng dụng có danh tính phù hợp; giới hạn quyền và thời gian tồn tại của thông tin xác thực.

Không nên biến quy tắc này thành một giới hạn cứng. Ví dụ, nếu một ứng dụng nhỏ được phát hành cùng hệ điều hành chuyên dụng trong một ảnh bất biến, việc đóng gói artifact ứng dụng vào ảnh có thể giúp triển khai đồng bộ. Tuy nhiên, endpoint, secret và những giá trị khác nhau giữa môi trường vẫn cần được tách ra.

## 4. Các mô hình triển khai thường dùng

### 4.1. Đóng gói cấu hình nền vào ảnh máy

Trong mô hình image baking, pipeline xây dựng ảnh cài đặt hệ điều hành, bản vá, gói nền, runtime và agent cần thiết. Ảnh sau đó được quét bảo mật, kiểm thử và phát hành với một phiên bản xác định.

Luồng cơ bản:

~~~mermaid
flowchart TD
    A["Cấu hình nền và phiên bản gói"] --> B["Pipeline xây dựng ảnh"]
    B --> C["Quét và kiểm thử ảnh"]
    C --> D["Phát hành ảnh có phiên bản"]
    D --> E["IaC tạo máy từ ảnh"]
    E --> F["Bootstrap tối thiểu"]
    F --> G["Triển khai ứng dụng và cấu hình môi trường"]
    G --> H["Kiểm thử sức khỏe dịch vụ"]
~~~

Ưu điểm của cách làm này là máy có thể khởi động nhanh hơn, trạng thái nền nhất quán hơn và nhóm có thể kiểm tra ảnh trước khi dùng trong môi trường thật. Khi cần quay lui, nhóm có thể tạo máy từ phiên bản ảnh trước đó nếu phiên bản đó vẫn được hỗ trợ và dữ liệu của dịch vụ được xử lý phù hợp.

Đổi lại, mỗi lần vá hoặc nâng cấp thành phần trong ảnh có thể cần xây dựng, kiểm thử và phát hành ảnh mới. Vì vậy, pipeline phải tự động hóa việc tạo ảnh, ghi nhận nguồn gốc artifact, quét lỗ hổng và quản lý vòng đời phiên bản cũ. Không nên sửa trực tiếp một ảnh đã phát hành rồi tiếp tục dùng cùng ID như thể nội dung không đổi.

Ảnh nên chứa những thành phần có thể dùng chung an toàn. Không đưa private key, mật khẩu môi trường, token dài hạn, dữ liệu người dùng hoặc cấu hình chỉ đúng với một máy cụ thể vào ảnh.

### 4.2. Cấu hình máy trong lần khởi động đầu tiên

Một số thiết lập chỉ có thể xác định sau khi nền tảng cấp máy, chẳng hạn đăng ký máy vào hệ thống quản lý, gắn nhãn môi trường, lấy cấu hình mạng hoặc khởi chạy agent với danh tính của máy. Cơ chế user data, cloud-init hoặc công cụ bootstrap tương đương thường được dùng cho công việc ban đầu này.

Bootstrap nên ngắn gọn và có thể chạy an toàn khi được gọi lại. Nó có thể xác minh phiên bản, kết nối tới dịch vụ quản lý, đăng ký máy và kích hoạt bước cấu hình tiếp theo. Những thao tác cài đặt phức tạp, cần kiểm soát phiên bản hoặc cần hội tụ trạng thái lâu dài thường nên được chuyển cho công cụ quản lý cấu hình hay pipeline ảnh.

Bootstrap có thể thất bại vì mạng chưa sẵn sàng, dịch vụ bên ngoài chưa phản hồi hoặc quyền chưa có hiệu lực. Do đó, cần có timeout, retry có giới hạn, log đủ để chẩn đoán và tín hiệu báo trạng thái hoàn tất. Không nên coi việc máy ảo ở trạng thái running là bằng chứng bootstrap đã hoàn tất.

### 4.3. Quản lý cấu hình hệ điều hành sau khi tạo máy

Với mô hình configuration management, IaC tạo tài nguyên nền tảng và máy từ ảnh cơ sở. Sau đó, công cụ như Ansible, Puppet hoặc Chef áp dụng trạng thái hệ điều hành mong muốn: tạo người dùng, cài gói, thiết lập dịch vụ, cập nhật tham số và cấu hình bảo mật.

Một cấu hình tốt nên có tính idempotent: chạy nhiều lần với cùng đầu vào sẽ đưa máy về cùng trạng thái mong muốn mà không tạo thêm thay đổi không cần thiết. Tính idempotent giúp khôi phục sau lỗi và phát hiện drift dễ hơn.

Mô hình này phù hợp khi cấu hình hệ điều hành thay đổi độc lập với ảnh, hoặc khi cần quản lý một tập máy đang tồn tại. Tuy nhiên, nếu mọi máy được chỉnh sửa thủ công theo thời gian, môi trường có thể dần khác nhau. Nhóm cần lịch áp dụng cấu hình, kiểm tra trạng thái, ghi nhận phiên bản và quy trình thay thế máy khi cấu hình nền thay đổi lớn.

### 4.4. Cấp cấu hình ứng dụng khi triển khai hoặc lúc chạy

Artifact ứng dụng nên được xây dựng và kiểm thử một lần, sau đó có thể triển khai qua nhiều môi trường. Mỗi môi trường cung cấp các giá trị riêng qua cấu hình được quản lý: endpoint, tên hàng đợi, mức log, feature flag hoặc giới hạn tài nguyên.

Có hai cách cấp phổ biến:

- **Lúc triển khai hoặc khởi động:** pipeline hoặc hệ thống điều phối tạo tệp cấu hình, biến môi trường hay tham số khởi chạy cho phiên bản ứng dụng.
- **Lúc chạy:** ứng dụng lấy cấu hình từ dịch vụ quản lý cấu hình hoặc secret manager theo danh tính của workload. Cách này hỗ trợ cập nhật độc lập, nhưng ứng dụng cần xác định cách làm mới, cache và xử lý khi dịch vụ cấu hình tạm thời không sẵn sàng.

Schema và quy tắc kiểm tra cấu hình nên được kiểm tra trước khi triển khai. Ứng dụng cần từ chối giá trị sai theo cách dễ chẩn đoán, thay vì khởi động với một cấu hình thiếu hoặc âm thầm dùng giá trị mặc định không an toàn.

## 5. Ranh giới trong môi trường container

Với container, ranh giới được tổ chức khác máy ảo nhưng nguyên tắc vẫn tương tự:

- Container image thường chứa ứng dụng, runtime và các dependency cần thiết để chạy ứng dụng.
- Cấu hình theo môi trường được đưa vào khi tạo workload hoặc khi container chạy.
- Secret được cấp qua cơ chế quản lý bí mật của nền tảng hoặc tích hợp secret manager.
- Cấu hình kernel, node, mạng, lưu trữ và agent của máy chủ thuộc lớp nền tảng container hoặc hệ điều hành của node.

Ví dụ, image của một dịch vụ API có thể chứa binary, thư viện và chứng thư CA công khai cần thiết. Khi chạy ở staging hay production, workload nhận endpoint của cơ sở dữ liệu và mức log phù hợp với môi trường. Thông tin xác thực cơ sở dữ liệu được cấp riêng từ secret manager.

Trong Kubernetes, ConfigMap thường được dùng cho dữ liệu cấu hình không nhạy cảm, còn Secret là đối tượng dành cho dữ liệu nhạy cảm. Việc dùng đối tượng Secret không tự động giải quyết toàn bộ bảo mật: cần cấu hình quyền truy cập, mã hóa khi lưu trữ theo khả năng của cụm, giới hạn namespace và tránh để secret xuất hiện trong log hoặc manifest được chia sẻ rộng rãi.

Không nên nhúng cấu hình production vào container image. Nếu làm vậy, cùng một phiên bản ứng dụng phải được build riêng cho từng môi trường, khiến việc kiểm thử và đối chiếu artifact giữa staging với production khó hơn.

## 6. Ví dụ thực tế: triển khai một dịch vụ web trên máy ảo

Giả sử nhóm cần triển khai dịch vụ web gồm máy chủ ứng dụng, bộ cân bằng tải và cơ sở dữ liệu được quản lý. Có thể phân công nội dung theo các lớp sau:

| Thành phần | Nơi quản lý phù hợp | Ví dụ |
| --- | --- | --- |
| Hạ tầng | Mã IaC | Mạng, subnet, firewall hoặc security group, máy ảo, load balancer, IAM role và tham chiếu tới cơ sở dữ liệu |
| Ảnh máy | Pipeline xây dựng ảnh | Hệ điều hành đã vá, runtime được ghim phiên bản, agent giám sát, cấu hình nền đã kiểm thử |
| Cấu hình hệ điều hành theo vai trò | Configuration management hoặc bootstrap | Người dùng dịch vụ, quyền thư mục, giới hạn file, dịch vụ nền, cấu hình log và hardening |
| Artifact ứng dụng | Pipeline build và release | Gói ứng dụng có phiên bản hoặc digest xác định |
| Cấu hình ứng dụng | Hệ thống cấu hình theo môi trường | Endpoint cơ sở dữ liệu, tên hàng đợi, mức log và timeout |
| Bí mật | Secret manager | Mật khẩu hoặc token kết nối, khóa ký và thông tin xác thực cần thiết |

Quy trình triển khai có thể diễn ra như sau:

1. Pipeline ảnh xây dựng phiên bản ảnh máy mới từ cấu hình hệ điều hành đã quản lý, cài các gói nền cần thiết, quét lỗ hổng và kiểm thử dịch vụ hệ thống.
2. IaC tham chiếu phiên bản ảnh đã phát hành để tạo mạng, quy tắc truy cập, máy ảo, danh tính workload và các tài nguyên liên quan.
3. Khi máy khởi động, bootstrap đăng ký máy với hệ thống quản lý và xác nhận các điều kiện nền tảng đã sẵn sàng.
4. Công cụ quản lý cấu hình áp dụng thiết lập hệ điều hành theo vai trò máy nếu những thiết lập đó không được đóng gói trong ảnh.
5. Pipeline phát hành triển khai artifact ứng dụng đã kiểm thử và cấp cấu hình riêng của môi trường.
6. Ứng dụng lấy secret bằng danh tính được cấp, sau đó pipeline chạy smoke test, kiểm tra health endpoint và xác nhận kết nối tới dependency.

Khi thay đổi mức log của ứng dụng, nhóm có thể cập nhật cấu hình ứng dụng và kiểm thử cách nạp lại giá trị. Khi cần vá kernel hoặc cập nhật agent nền, nhóm xây dựng ảnh mới và thay máy theo chiến lược triển khai phù hợp. Khi thay đổi chính sách firewall, nhóm cập nhật mã IaC, rà soát kế hoạch rồi áp dụng. Mỗi thay đổi đi theo vòng đời của thành phần chịu trách nhiệm.

## 7. Tổ chức mã và pipeline theo ranh giới

Ranh giới rõ ràng nên thể hiện trong cấu trúc kho mã và pipeline. Một cấu trúc tham khảo:

~~~text
infrastructure/
  environments/
    staging/
    production/
  modules/
    network/
    compute/
    identity/

images/
  base-linux/
  web-runtime/

os-config/
  roles/
    web-server/
    monitoring-agent/

applications/
  web-api/
    source/
    config-schema/
~~~

Đây chỉ là ví dụ tổ chức trách nhiệm. Một tổ chức có thể dùng nhiều repository hoặc một monorepo; điều cần giữ là phiên bản, quyền sở hữu và quy trình phát hành của mỗi lớp phải rõ ràng.

Một pipeline tổng quát có thể gồm các chặng:

| Chặng | Việc kiểm tra hoặc tạo ra | Điều kiện chuyển tiếp |
| --- | --- | --- |
| Kiểm tra thay đổi | Format, validate, lint, kiểm thử module IaC và cấu hình hệ điều hành | Mã hợp lệ, policy cơ bản đạt |
| Xây dựng ảnh | Tạo ảnh từ phiên bản gói và cấu hình đã ghim | Ảnh quét và kiểm thử đạt, metadata được lưu |
| Rà soát hạ tầng | Tạo plan, kiểm tra quyền và tác động tới tài nguyên | Kế hoạch được người có trách nhiệm chấp thuận |
| Cấp tài nguyên | Tạo hoặc cập nhật hạ tầng bằng IaC | Tài nguyên nền tảng đạt điều kiện sẵn sàng |
| Thiết lập máy | Bootstrap và áp dụng cấu hình hệ điều hành | Máy đạt chính sách và health check |
| Phát hành ứng dụng | Triển khai artifact, cấp cấu hình và secret | Kiểm thử chức năng, kết nối và sức khỏe đạt |
| Vận hành | Quan sát, phát hiện drift, vá lỗi và khôi phục | Có tín hiệu và quy trình xử lý sự cố |

Các chặng có thể được tách thành pipeline độc lập để mỗi nhóm phát hành theo nhịp riêng. Khi tách, cần quản lý rõ đầu ra và phụ thuộc: pipeline hạ tầng tham chiếu phiên bản ảnh nào; pipeline ứng dụng cần phiên bản nền tảng nào; cấu hình nào phải tồn tại trước khi ứng dụng khởi động.

Nếu dùng Terraform hoặc công cụ IaC tương tự để tạo tài nguyên, có thể gặp khả năng chạy lệnh cài đặt hoặc provisioner trên máy. Những thao tác này hữu ích cho bootstrap đơn giản trong một số tình huống, nhưng nếu dùng để quản lý toàn bộ vòng đời hệ điều hành và ứng dụng, mã hạ tầng sẽ khó kiểm thử, khó chạy lại và khó phân định lỗi. Nên dùng cơ chế bootstrap tối thiểu hoặc tích hợp rõ ràng với công cụ quản lý cấu hình và pipeline phát hành chuyên trách.

## 8. Bảo mật và quản lý thay đổi xuyên suốt các lớp

Phân ranh giới tốt cũng giúp giảm nguy cơ rò rỉ dữ liệu và giới hạn phạm vi ảnh hưởng khi có sự cố.

- **Không đóng bí mật vào ảnh:** ảnh có thể được sao chép và dùng để tạo nhiều máy. Secret cố định trong ảnh có thể bị lộ cho mọi môi trường hoặc tồn tại lâu hơn thời hạn cần thiết.
- **Dùng danh tính thay cho thông tin xác thực dài hạn khi có thể:** máy hoặc workload nên lấy quyền truy cập theo danh tính được cấp, với phạm vi và thời hạn tối thiểu.
- **Kiểm soát state và log:** file state, kế hoạch triển khai, log bootstrap và đầu ra công cụ có thể chứa giá trị nhạy cảm. Hạn chế quyền đọc, mã hóa nơi lưu trữ và lọc dữ liệu trước khi ghi log.
- **Ghim phiên bản artifact:** dùng phiên bản hoặc digest xác định cho ảnh, gói ứng dụng và dependency. Không phụ thuộc vào tag thay đổi như latest trong quy trình production.
- **Kiểm thử trước khi phát hành:** quét lỗ hổng ảnh, kiểm tra cấu hình hệ điều hành, xác thực schema ứng dụng và chạy thử trong môi trường tương ứng.
- **Có phương án quay lui:** giữ lại phiên bản ảnh và artifact trước đó trong thời hạn phù hợp; quản lý tương thích dữ liệu khi rollback ứng dụng hoặc thay máy.
- **Theo dõi drift:** phát hiện thay đổi thủ công ở hạ tầng, cấu hình hệ điều hành và cấu hình ứng dụng. Xác định nguồn có thẩm quyền trước khi ghi đè hoặc đồng bộ lại.

Không phải mọi thay đổi đều có thể quay lui chỉ bằng cách triển khai artifact cũ. Thay đổi schema cơ sở dữ liệu, định dạng dữ liệu, kernel hoặc chính sách bảo mật có thể tạo ra tác động khó đảo ngược. Kế hoạch phát hành cần xét tương thích ngược, sao lưu và cách khôi phục dữ liệu.

## 9. Chẩn đoán lỗi theo đúng lớp

Khi dịch vụ không hoạt động, phân loại vấn đề theo lớp giúp thu hẹp phạm vi tìm kiếm:

| Triệu chứng | Lớp nên kiểm tra trước | Ví dụ kiểm tra |
| --- | --- | --- |
| Máy không khởi động hoặc không thể đăng nhập | Ảnh máy và hệ điều hành | Phiên bản ảnh, trạng thái boot, console log, cấu hình SSH và tài khoản |
| Dịch vụ nền không chạy | Cấu hình hệ điều hành | Trạng thái service, log hệ thống, quyền file, dependency và cổng lắng nghe |
| Máy chạy nhưng không kết nối được dịch vụ khác | Hạ tầng và cấu hình hệ điều hành | Route, DNS, firewall, security group, proxy và chứng thư |
| Ứng dụng khởi động nhưng kết nối sai môi trường | Cấu hình ứng dụng | Endpoint, namespace, biến môi trường và phiên bản cấu hình |
| Ứng dụng báo lỗi xác thực | Quản lý secret và danh tính | Quyền lấy secret, thời hạn token, phiên bản secret và chính sách truy cập |
| Máy mới hoạt động khác máy cũ | Ảnh và cấu hình hệ điều hành | Sai khác phiên bản ảnh, gói, cấu hình, bootstrap và drift |

Ví dụ, nếu một ứng dụng không kết nối được cơ sở dữ liệu, không nên mặc định thay ảnh máy. Hãy kiểm tra trước endpoint và secret ứng dụng đang nhận; tiếp đó xác nhận DNS, route và firewall; sau đó kiểm tra quyền danh tính và trạng thái cơ sở dữ liệu. Chỉ thay đổi lớp hệ điều hành hoặc ảnh khi có bằng chứng cho thấy lỗi nằm ở runtime, thư viện, chứng thư hay dịch vụ nền.

## 10. Những sai lầm thường gặp khi phân định ranh giới

**Đưa cấu hình theo môi trường vào ảnh máy.** Cách này làm ảnh gắn với staging hoặc production, khiến mỗi môi trường phải có ảnh riêng và dễ phát sinh khác biệt không cần thiết. Hãy tách endpoint, feature flag và secret khỏi ảnh.

**Đóng secret vào image hoặc user data.** Ảnh và dữ liệu khởi động có thể được lưu, sao chép hoặc hiển thị trong hệ thống quản lý. Hãy cấp bí mật qua secret manager và danh tính workload, đồng thời hạn chế log.

**Dùng bootstrap để làm mọi việc.** Một script dài vừa cài hệ điều hành, cấu hình dịch vụ, triển khai ứng dụng và cập nhật secret thường khó chạy lại và khó xác định lỗi. Hãy tách bước tạo ảnh, cấu hình hệ điều hành và phát hành ứng dụng theo vòng đời của chúng.

**Cài đặt thủ công sau khi máy đã chạy.** Các thao tác thủ công làm trạng thái máy khác với mã và khó tái tạo. Hãy đưa thiết lập vào ảnh, mã quản lý cấu hình hoặc quy trình triển khai được kiểm soát.

**Dùng tag ảnh có thể thay đổi.** Nếu tag trỏ sang ảnh mới mà không được ghi nhận, cùng một bản IaC có thể tạo máy từ nội dung khác nhau. Hãy ghim ID, phiên bản hoặc digest bất biến.

**Cho rằng cấu hình đúng đồng nghĩa dịch vụ sẵn sàng.** Máy có thể đã tạo và dịch vụ nền đã chạy nhưng ứng dụng vẫn sai endpoint hoặc thiếu quyền. Hãy kiểm tra sức khỏe ở từng lớp và chạy smoke test ở cấp ứng dụng.

## 11. Câu hỏi rà soát trước khi phát hành

Trước khi đưa một thay đổi vào môi trường dùng thật, nhóm có thể tự kiểm tra:

- Thành phần nào thuộc hạ tầng, ảnh máy, cấu hình hệ điều hành và cấu hình ứng dụng?
- Mỗi thành phần có một nguồn khai báo và một nhóm chịu trách nhiệm rõ ràng chưa?
- Phiên bản ảnh, gói hệ điều hành, runtime và artifact ứng dụng có thể xác định lại được không?
- Giá trị nào thay đổi theo môi trường đã được tách khỏi ảnh và artifact?
- Secret có được cấp theo danh tính và quyền tối thiểu, không nằm trong mã, ảnh hay log không?
- Bootstrap có timeout, retry, log và tín hiệu hoàn tất rõ ràng không?
- Cấu hình hệ điều hành có thể áp dụng lặp lại và kiểm tra drift không?
- Ứng dụng xác thực cấu hình trước khi phục vụ lưu lượng chưa?
- Pipeline có kiểm thử, phê duyệt và phương án quay lui phù hợp với mức độ ảnh hưởng không?

## Kết luận

Cấu hình hệ điều hành xác định cách máy chủ hoạt động; ảnh máy đóng gói một trạng thái nền đã chuẩn bị để khởi tạo máy; cấu hình ứng dụng điều khiển hành vi của phần mềm trong môi trường cụ thể. Ba lớp có thể chứa một số thành phần liên quan, nhưng cần được phân định theo vòng đời, tần suất thay đổi, mức nhạy cảm và trách nhiệm sở hữu.

Một quy trình IaC có thể tái tạo tốt khi mã hạ tầng tham chiếu ảnh có phiên bản rõ ràng, cấu hình hệ điều hành được quản lý và kiểm thử, còn cấu hình ứng dụng cùng secret được cấp theo môi trường bằng cơ chế phù hợp. Khi từng lớp có nguồn khai báo, pipeline và kiểm tra riêng, nhóm dễ phát hiện sai lệch, xử lý sự cố và phát hành thay đổi an toàn hơn.
