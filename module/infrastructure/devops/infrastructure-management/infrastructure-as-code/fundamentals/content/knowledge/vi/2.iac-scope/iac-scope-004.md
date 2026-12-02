# Hạ tầng đám mây, tại chỗ và môi trường kết hợp

Infrastructure as Code (IaC) có thể quản lý hạ tầng ở nhiều nơi: trên nền tảng đám mây, trong trung tâm dữ liệu do tổ chức vận hành và trong môi trường kết hợp cả hai. Phạm vi áp dụng phụ thuộc vào cách tài nguyên được cung cấp, giao diện quản lý mà nền tảng hỗ trợ, quyền kiểm soát của nhóm và ranh giới trách nhiệm giữa các bên.

Điểm chung của các môi trường là nhóm mô tả tài nguyên và cấu hình mong muốn bằng mã, quản lý thay đổi có kiểm soát, rồi đối chiếu kết quả với hệ thống thực tế. Điểm khác biệt nằm ở cách kết nối tới hạ tầng, khả năng tự động hóa, thời gian cung cấp tài nguyên, quyền sở hữu và những giới hạn vận hành. Hiểu rõ các khác biệt này giúp lựa chọn công cụ, thiết kế state và xây dựng pipeline phù hợp.

## Ba mô hình triển khai hạ tầng

### Hạ tầng đám mây

Hạ tầng đám mây (cloud infrastructure) là tài nguyên tính toán, lưu trữ, mạng và dịch vụ nền tảng được cung cấp qua một nhà cung cấp đám mây. Tổ chức thường tạo và thay đổi tài nguyên bằng API, giao diện quản trị hoặc công cụ dòng lệnh. Nhà cung cấp chịu trách nhiệm vận hành một phần hoặc toàn bộ lớp vật lý; khách hàng quản lý những lớp được giao theo mô hình dịch vụ đã chọn.

Các dạng dịch vụ phổ biến có phạm vi trách nhiệm khác nhau:

- **IaaS (Infrastructure as a Service):** khách hàng quản lý nhiều thành phần như máy ảo, mạng ảo, đĩa và hệ điều hành khách; nhà cung cấp quản lý trung tâm dữ liệu và phần cứng nền tảng.
- **PaaS (Platform as a Service):** nhà cung cấp quản lý thêm hệ điều hành, runtime hoặc nền tảng thực thi; nhóm tập trung cấu hình dịch vụ, dữ liệu và ứng dụng theo khả năng mà nền tảng cung cấp.
- **Dịch vụ được quản lý:** nhà cung cấp vận hành một thành phần cụ thể như cơ sở dữ liệu, hàng đợi hoặc dịch vụ phân tích. Nhóm vẫn có thể quản lý cấu hình, quyền, mạng, chính sách sao lưu và các tham số được API hỗ trợ.

IaC thường tương tác với cloud thông qua provider hoặc API. Một định nghĩa có thể tạo mạng ảo, subnet, máy ảo, cân bằng tải, bucket lưu trữ, cơ sở dữ liệu hoặc chính sách truy cập. Khả năng quản lý phụ thuộc vào việc nhà cung cấp có API và provider tương ứng hay không, cũng như quyền mà danh tính triển khai được cấp.

Cloud phù hợp khi cần cấp phát nhanh, mở rộng linh hoạt, triển khai ở nhiều vùng hoặc sử dụng dịch vụ được quản lý. Tuy nhiên, nhóm cần kiểm soát chi phí theo tài nguyên, giới hạn API, quota, khu vực lưu trữ dữ liệu, chính sách bảo mật và sự phụ thuộc vào dịch vụ của nhà cung cấp. Việc tạo tài nguyên bằng mã không tự động bảo đảm rằng tài nguyên đó có chi phí hợp lý hoặc tuân thủ chính sách.

### Hạ tầng tại chỗ

Hạ tầng tại chỗ (on-premises infrastructure) là hạ tầng được tổ chức sở hữu hoặc trực tiếp vận hành trong trung tâm dữ liệu, phòng máy hoặc địa điểm riêng. Tài nguyên có thể gồm máy chủ vật lý, hệ thống ảo hóa, mạng chuyển mạch và định tuyến, tường lửa, thiết bị lưu trữ, hệ thống điện và làm mát.

IaC có thể quản lý nhiều lớp của môi trường tại chỗ, nhưng cách kết nối thường đa dạng hơn cloud:

- Nền tảng ảo hóa hoặc private cloud có thể cung cấp API để tạo máy ảo, mạng ảo và volume.
- Thiết bị mạng có thể hỗ trợ API, giao thức quản trị hoặc giao diện dòng lệnh để cấu hình VLAN, routing, firewall và các chính sách liên quan.
- Máy chủ vật lý có thể hỗ trợ giao diện quản lý phần cứng như Redfish hoặc công cụ của nhà sản xuất để kiểm kê, cấu hình và điều khiển nguồn.
- Hệ điều hành và phần mềm bên trong máy chủ có thể được cấu hình bằng công cụ quản lý cấu hình hoặc các quy trình tự động hóa qua kết nối được kiểm soát.
- Một số thao tác như lắp thiết bị, đấu nối cáp, thay ổ đĩa hoặc mở rộng nguồn điện vẫn cần quy trình vật lý và nhân sự tại trung tâm dữ liệu.

Vì vậy, IaC tại chỗ thường kết hợp nhiều công cụ. Công cụ cấp phát máy ảo có thể tạo máy và mạng; công cụ quản lý cấu hình cài đặt hệ điều hành, agent và dịch vụ; công cụ riêng của nhà cung cấp có thể quản lý thiết bị mạng hoặc lưu trữ. Không phải thiết bị nào cũng có API đầy đủ, và không phải mọi thao tác vật lý đều có thể chuyển thành mã.

> **Ví dụ:** Một nhóm có thể dùng Terraform hoặc OpenTofu để tạo máy ảo trên nền tảng ảo hóa, sau đó dùng Ansible để cấu hình hostname, tài khoản dịch vụ, gói phần mềm và cấu hình ứng dụng. Hai công cụ quản lý các lớp khác nhau nhưng phải có hợp đồng đầu vào và đầu ra rõ ràng.

On-premises phù hợp khi tổ chức cần kiểm soát trực tiếp phần cứng, có yêu cầu về vị trí dữ liệu, độ trễ nội bộ, thiết bị chuyên dụng hoặc khoản đầu tư hạ tầng hiện hữu. Nhóm phải tự chịu trách nhiệm về công suất dự phòng, vòng đời phần cứng, bảo trì, năng lực trung tâm dữ liệu và khả năng phục hồi tại địa điểm đó. Việc cấp phát máy chủ cũng bị giới hạn bởi số thiết bị và tài nguyên vật lý sẵn có.

### Môi trường kết hợp

Môi trường kết hợp (hybrid environment) kết nối hạ tầng tại chỗ với một hoặc nhiều nền tảng đám mây. Một hệ thống có thể giữ cơ sở dữ liệu hoặc hệ thống nghiệp vụ cũ trong trung tâm dữ liệu, đồng thời chạy lớp ứng dụng mới trên cloud. Một tổ chức khác có thể dùng cloud để mở rộng theo mùa, sao lưu ngoài địa điểm hoặc triển khai các dịch vụ cần tiếp cận người dùng ở nhiều khu vực.

Hybrid không chỉ là có máy chủ ở hai nơi. Các thành phần cần phối hợp thường gồm:

- Kết nối mạng giữa trung tâm dữ liệu và cloud, chẳng hạn VPN hoặc kết nối riêng do nhà cung cấp hỗ trợ.
- Định tuyến, phân giải DNS, quản lý địa chỉ IP và quy tắc tường lửa xuyên qua các vùng mạng.
- Danh tính, xác thực, phân quyền và chứng thư số cho người dùng, máy chủ và dịch vụ.
- Luồng dữ liệu, sao lưu, đồng bộ, mã hóa và yêu cầu về vị trí lưu trữ.
- Giám sát, ghi log, quản lý sự cố và quy trình thay đổi có thể áp dụng cho cả hai môi trường.

IaC giúp mô tả các thành phần này bằng mã và phối hợp vòng đời của chúng. Tuy nhiên, mỗi môi trường có thể dùng API, công cụ, nhóm vận hành và lịch thay đổi khác nhau. Do đó, kiến trúc hybrid cần xác định rõ tài nguyên nào do stack nào quản lý, dữ liệu nào được chia sẻ và thứ tự phụ thuộc giữa các stack.

## So sánh phạm vi IaC theo môi trường

| Khía cạnh | Cloud | On-premises | Hybrid |
|---|---|---|---|
| Nơi đặt tài nguyên | Trung tâm dữ liệu của nhà cung cấp | Trung tâm dữ liệu hoặc địa điểm của tổ chức | Kết hợp nhiều địa điểm và nền tảng |
| Giao diện quản lý | Thường có API và provider tương đối đồng nhất trong từng nền tảng | Có thể gồm API, CLI, giao thức quản trị và công cụ riêng của nhà sản xuất | Nhiều giao diện và miền quản trị cùng tồn tại |
| Cấp phát | Thường nhanh, theo yêu cầu và quota | Phụ thuộc công suất có sẵn, phần cứng và quy trình vật lý | Phụ thuộc cả tốc độ cloud lẫn năng lực tại chỗ |
| Công cụ | Terraform/OpenTofu, Pulumi, CloudFormation, Bicep và công cụ native | Terraform/OpenTofu, Ansible, công cụ ảo hóa, mạng, lưu trữ và quản lý cấu hình | Kết hợp provider cloud, công cụ tại chỗ và tự động hóa cấu hình |
| Ràng buộc chính | Chi phí, quota, region, IAM, API và dịch vụ riêng của nhà cung cấp | Phần cứng, công suất, tương thích thiết bị, bảo trì và quyền truy cập mạng | Kết nối, DNS, IPAM, danh tính, dữ liệu và quyền sở hữu xuyên môi trường |
| Rủi ro drift | Thay đổi trên console, API hoặc dịch vụ tự động | Thay đổi trực tiếp trên thiết bị, hypervisor hoặc hệ điều hành | Drift có thể xuất hiện ở cả hai phía và tại lớp kết nối |

Không có một mô hình nào luôn tốt hơn các mô hình còn lại. Lựa chọn phụ thuộc vào yêu cầu ứng dụng, quy định dữ liệu, độ trễ, chi phí, năng lực đội ngũ, mức độ kiểm soát cần thiết và hệ thống hiện có.

## IaC quản lý những lớp nào?

Để xác định phạm vi, nên chia hạ tầng thành các lớp có trách nhiệm rõ ràng. Một phân chia thường gặp là:

| Lớp | Ví dụ tài nguyên | Cách IaC thường tham gia |
|---|---|---|
| Cơ sở vật lý | Máy chủ, rack, nguồn điện, cáp, thiết bị lưu trữ | Kiểm kê, quản lý cấu hình thiết bị có hỗ trợ API; các thao tác lắp đặt vẫn theo quy trình vật lý |
| Nền tảng tính toán | Hypervisor, cụm ảo hóa, máy ảo, autoscaling group | Tạo và cấu hình tài nguyên qua API hoặc công cụ nền tảng |
| Mạng và kết nối | VPC/VNet, VLAN, subnet, router, firewall, VPN, DNS | Khai báo địa chỉ, tuyến, chính sách và quan hệ kết nối |
| Lưu trữ và dữ liệu | Disk, volume, object storage, database, backup policy | Tạo tài nguyên, cấu hình mã hóa, quyền, sao lưu và tham số dịch vụ |
| Hệ điều hành và runtime | Người dùng, package, service, agent, runtime | Dùng công cụ quản lý cấu hình hoặc image build để tạo trạng thái chuẩn |
| Nền tảng ứng dụng | Kubernetes cluster, namespace, ingress, dịch vụ nền tảng | Quản lý cụm và cấu hình nền tảng bằng công cụ phù hợp với từng lớp |
| Danh tính và bảo mật | Role, policy, service account, certificate, secret reference | Cấp quyền, thiết lập chính sách và liên kết tới hệ thống quản lý bí mật |

Ranh giới giữa các lớp có thể thay đổi theo kiến trúc. Chẳng hạn, một dịch vụ cơ sở dữ liệu được quản lý trên cloud có thể che giấu hệ điều hành và phần cứng, trong khi cơ sở dữ liệu chạy trên máy chủ tại chỗ khiến tổ chức phải quản lý thêm các lớp đó. Khi thiết kế IaC, cần ghi rõ phần nào nhóm kiểm soát, phần nào nhà cung cấp kiểm soát và phần nào được quản lý bởi một nhóm khác.

Không nên để hai công cụ cùng quản lý một thuộc tính của cùng một tài nguyên nếu không có cơ chế phối hợp được thiết kế rõ ràng. Ví dụ, nếu IaC cấu hình một quy tắc firewall trong khi một hệ thống khác liên tục ghi đè quy tắc đó, hai hệ thống sẽ tạo ra drift lặp lại. Hãy chỉ định một nguồn sự thật cho từng tài nguyên hoặc từng nhóm thuộc tính.

## Thiết kế kiến trúc IaC cho môi trường hybrid

Một hệ thống hybrid thường có nhiều stack IaC độc lập. Ví dụ, stack mạng cloud quản lý VPC và VPN; stack tại chỗ quản lý VLAN và gateway; stack danh tính quản lý vai trò; stack ứng dụng quản lý máy ảo hoặc dịch vụ. Các stack trao đổi những giá trị cần thiết như dải mạng, địa chỉ endpoint, định danh tài nguyên hoặc tên DNS.

Sơ đồ dưới đây minh họa cách tổ chức ở mức khái niệm:

```mermaid
flowchart TB
    G[Git: mã IaC và module dùng chung] --> P[CI/CD: kiểm tra, plan và phê duyệt]
    P --> R1[Runner trong vùng cloud]
    P --> R2[Runner trong mạng quản trị tại chỗ]
    R1 --> C[Cloud APIs]
    R2 --> O[API nền tảng ảo hóa, mạng và lưu trữ]
    C <-->|VPN hoặc kết nối riêng| O
    C --> V[Cloud resources]
    O --> H[On-premises resources]
    V --> M[Giám sát và phát hiện drift]
    H --> M
    M --> G
```

Khi triển khai kiến trúc như vậy, cần lưu ý:

1. **Chia stack theo quyền sở hữu và vòng đời.** Mạng lõi, nền tảng máy ảo, dịch vụ dữ liệu và ứng dụng có thể có chủ sở hữu, lịch thay đổi và mức độ rủi ro khác nhau. Tách stack giúp giới hạn phạm vi của một lần plan hoặc apply.
2. **Khai báo hợp đồng giữa các stack.** Đầu ra của stack mạng có thể là dải IP hoặc ID kết nối; stack ứng dụng tiêu thụ những giá trị đó qua cơ chế chia sẻ được kiểm soát. Chỉ chia sẻ dữ liệu cần thiết và tránh xuất bí mật qua output thông thường.
3. **Làm rõ thứ tự phụ thuộc.** Kết nối mạng, DNS và danh tính có thể phải sẵn sàng trước khi triển khai ứng dụng. Pipeline cần điều phối thứ tự, đồng thời có bước kiểm tra rằng dịch vụ phụ thuộc đã thực sự hoạt động.
4. **Giữ state theo phạm vi quản lý.** Mỗi stack hoặc môi trường nên có state riêng phù hợp với quyền truy cập và vòng đời. Không nên dùng một state duy nhất cho toàn bộ cloud, trung tâm dữ liệu và mọi nhóm ứng dụng nếu điều đó làm phạm vi ảnh hưởng quá lớn.
5. **Đặt runner ở vị trí có thể tiếp cận mục tiêu.** Runner cloud cần xác thực tới API cloud; runner tại chỗ cần đường mạng và quyền quản trị tới hệ thống nội bộ. Có thể dùng runner riêng trong từng vùng để không phải mở rộng mạng quản trị ra bên ngoài.
6. **Quản lý thay đổi xuyên môi trường.** Một thay đổi địa chỉ IP, tuyến mạng hoặc chứng thư có thể ảnh hưởng cả hai phía. Kế hoạch cần được review cùng các stack liên quan và triển khai theo trình tự đã xác định.

Ví dụ, một ứng dụng web chạy trên cloud cần truy cập cơ sở dữ liệu tại chỗ. IaC có thể quản lý mạng cloud, subnet ứng dụng, VPN hoặc kết nối riêng, tuyến mạng, quy tắc firewall và cấu hình DNS. Phần cơ sở dữ liệu vẫn có thể do một nhóm khác vận hành. Nhóm ứng dụng cần nhận endpoint và thông tin kết nối qua cơ chế được phê duyệt; mật khẩu hoặc khóa truy cập phải lấy từ secret manager, không ghi vào output hay mã nguồn.

## Lựa chọn công cụ theo môi trường

Một công cụ IaC có thể hỗ trợ nhiều nền tảng, nhưng mức độ hỗ trợ không đồng đều. Cần đánh giá provider, tài liệu, tốc độ cập nhật API, khả năng đọc trạng thái, khả năng phát hiện drift và chất lượng cộng đồng trước khi dùng trong hệ thống quan trọng.

| Nhóm công cụ | Vai trò thường gặp | Lưu ý khi lựa chọn |
|---|---|---|
| Terraform và OpenTofu | Khai báo tài nguyên qua provider trên cloud, nền tảng ảo hóa và một số hệ thống mạng | Kiểm tra mức độ đầy đủ của provider, backend state, locking và cách xử lý thay đổi ngoài mã |
| Pulumi | Mô tả tài nguyên bằng ngôn ngữ lập trình và thư viện provider | Đánh giá kỹ năng ngôn ngữ, quản lý package, state và cách review kết quả thực thi |
| CloudFormation, Bicep và công cụ native | Quản lý tài nguyên theo hệ sinh thái cloud cụ thể | Có thể tích hợp sâu với dịch vụ native nhưng ít thuận tiện hơn khi cần quản lý nhiều nền tảng khác nhau |
| Ansible, Chef và Puppet | Cấu hình hệ điều hành, phần mềm, thiết bị hoặc duy trì trạng thái cấu hình | Cần quy định rõ phạm vi so với công cụ provisioning để tránh hai công cụ cùng quản lý một thuộc tính |
| Packer và công cụ xây dựng image | Tạo image máy ảo hoặc image máy chủ đã chuẩn hóa | Giúp giảm số bước cấu hình lúc khởi tạo; image vẫn cần cập nhật, kiểm tra và quản lý phiên bản |

Có thể dùng nhiều công cụ trong cùng một hệ thống. Điều cần thiết là xác định công cụ nào chịu trách nhiệm cho từng lớp, cách truyền dữ liệu giữa chúng, nơi lưu state và cách xử lý khi một bước thất bại. Một danh sách công cụ dài không tự tạo ra kiến trúc tốt nếu quyền sở hữu và luồng thay đổi không rõ ràng.

## Quản lý state và phụ thuộc xuyên môi trường

State là dữ liệu mà công cụ IaC sử dụng để ánh xạ khai báo trong mã với tài nguyên thực tế đã được quản lý. Trong hệ thống nhiều môi trường, state cần được tách theo ranh giới có ý nghĩa, chẳng hạn theo môi trường, tài khoản cloud, cụm ảo hóa hoặc nhóm tài nguyên có cùng chủ sở hữu.

Một số nguyên tắc quan trọng:

- Dùng backend phù hợp với từng công cụ, có kiểm soát truy cập, mã hóa, sao lưu và khóa khi cập nhật nếu nền tảng hỗ trợ.
- Phân quyền đọc và ghi state theo nguyên tắc tối thiểu. Người chỉ review thay đổi có thể không cần quyền sửa state.
- Không chia sẻ state bằng cách gửi tệp qua email hoặc lưu trong kho mã nguồn công khai.
- Dùng output, data source hoặc giao diện tích hợp được kiểm soát để trao đổi thông tin giữa các stack. Tránh phụ thuộc vào việc đọc trực tiếp cấu trúc nội bộ của state khác.
- Ghi lại quan hệ phụ thuộc xuyên cloud và on-premises, bao gồm chủ sở hữu, đầu vào, đầu ra và thứ tự triển khai.
- Chuẩn bị phương án sao lưu và phục hồi state. Mất state không đồng nghĩa tài nguyên vật lý đã biến mất, nhưng công cụ có thể mất ánh xạ để quản lý chúng an toàn.

Trong hybrid, một lần triển khai có thể cần nhiều backend hoặc nhiều hệ thống xác thực. Không nên giả định rằng một giao dịch IaC có thể cập nhật nguyên tử mọi tài nguyên trên nhiều nền tảng. Nếu một bước thành công và bước sau thất bại, nhóm cần biết trạng thái dở dang, cách tiếp tục hoặc khôi phục, và cách tránh tạo tài nguyên trùng lặp.

## Phát hiện và xử lý configuration drift

Configuration drift xảy ra khi trạng thái thực tế khác với trạng thái được mô tả hoặc quản lý trong mã. Drift có thể đến từ thao tác thủ công trên cloud console, thay đổi trực tiếp trong hypervisor, lệnh cấu hình trên switch, công cụ vận hành khác, cập nhật của nhà cung cấp hoặc thay đổi ngoài quy trình.

Khả năng phát hiện drift phụ thuộc vào API và provider. Một công cụ chỉ có thể so sánh những thuộc tính mà nó đọc được và hiểu được. Thiết bị không cung cấp API đầy đủ, thuộc tính bị ẩn hoặc trạng thái phần cứng không được biểu diễn trong provider có thể không xuất hiện trong kế hoạch. Vì vậy, báo cáo không phát hiện drift không chứng minh rằng toàn bộ môi trường không có sai lệch.

Quy trình xử lý nên gồm:

1. Phát hiện khác biệt bằng kế hoạch định kỳ, kiểm tra cấu hình hoặc hệ thống giám sát chuyên dụng.
2. Xác định tài nguyên, thuộc tính, môi trường và dịch vụ chịu ảnh hưởng.
3. Truy tìm nguồn thay đổi và xác nhận thay đổi đó có được phê duyệt hay không.
4. Quyết định cập nhật mã để phản ánh trạng thái mới đã được chấp thuận, hay khôi phục hạ tầng về trạng thái chuẩn.
5. Thực hiện thay đổi qua công cụ và quy trình có thẩm quyền; kiểm tra lại cả hai phía nếu thay đổi liên quan đến kết nối hybrid.
6. Cập nhật tài liệu, chính sách hoặc quy trình vận hành nếu nguyên nhân drift có thể lặp lại.

Không nên tự động ghi đè mọi sai lệch ngay khi phát hiện. Một thay đổi ngoài mã có thể là biện pháp khắc phục sự cố đã được phê duyệt nhưng chưa kịp cập nhật vào Git. Ngược lại, một thay đổi thủ công không được phép có thể mở ra lỗ hổng hoặc làm mất khả năng kết nối. Cần điều tra trước khi chọn hướng hội tụ.

## Bảo mật khi tự động hóa nhiều môi trường

IaC có thể sở hữu quyền rất rộng trên cloud và mạng quản trị tại chỗ. Nếu cùng một pipeline dùng một tài khoản có quyền toàn cục, sự cố trong mã hoặc workflow có thể tác động tới nhiều hệ thống. Nên tách danh tính và quyền theo nền tảng, môi trường và công việc.

Các biện pháp cần xem xét:

- **Danh tính riêng cho từng pipeline:** dùng role hoặc workload identity trên cloud khi hỗ trợ; dùng tài khoản dịch vụ riêng, có giới hạn và có thể thu hồi cho hệ thống tại chỗ.
- **Bí mật tập trung:** lưu thông tin xác thực trong secret manager hoặc kho bí mật phù hợp. Cấp bí mật cho runner tại thời điểm chạy và tránh ghi chúng vào mã, state output hoặc log.
- **Quyền tối thiểu:** tách quyền đọc để lập kế hoạch khỏi quyền áp dụng thay đổi nếu công cụ và quy trình cho phép; giới hạn phạm vi tài nguyên mà danh tính có thể sửa.
- **Phân vùng mạng quản trị:** runner tại chỗ chỉ nên có đường truy cập cần thiết tới API hoặc thiết bị mục tiêu. Tránh mở cổng quản trị từ Internet chỉ để pipeline có thể kết nối.
- **Kiểm soát nguồn mã:** bảo vệ nhánh, workflow và dependency; không cấp bí mật production cho mã từ pull request không đáng tin cậy.
- **Kiểm toán:** ghi nhận phiên bản mã, người phê duyệt, danh tính thực thi, kế hoạch, kết quả và thời điểm triển khai.
- **Bảo vệ dữ liệu:** mã hóa state và dữ liệu truyền qua kết nối hybrid; xem xét vị trí lưu trữ, thời hạn lưu và quyền truy cập log.

Đặc biệt, state và log có thể chứa địa chỉ nội bộ, định danh tài nguyên, tham số kết nối hoặc dữ liệu nhạy cảm. Cần phân loại và bảo vệ chúng theo chính sách dữ liệu của tổ chức.

## Tổ chức pipeline CI/CD cho cloud, on-premises và hybrid

Pipeline IaC cần kiểm tra mã, tạo kế hoạch và thực thi thay đổi với đúng quyền trong từng môi trường. Một quy trình tổng quát có thể gồm:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate và kiểm tra chính sách]
    B --> C[Tạo plan cho từng stack]
    C --> D[Review diff và phụ thuộc xuyên môi trường]
    D --> E{Được phê duyệt?}
    E -- Không --> F[Chỉnh sửa hoặc đóng yêu cầu]
    F --> A
    E -- Có --> G[Runner thực thi theo vùng và quyền]
    G --> H[Kiểm tra kết nối và trạng thái dịch vụ]
    H --> I[Log, audit và theo dõi drift]
```

Đối với cloud, runner thường cần truy cập API của nhà cung cấp và lấy danh tính triển khai an toàn. Đối với on-premises, runner có thể cần chạy bên trong mạng quản trị, truy cập proxy, chứng thư nội bộ hoặc API riêng của thiết bị. Với hybrid, pipeline có thể chia thành các job riêng cho từng vùng, sau đó điều phối thứ tự và truyền kết quả qua giao diện được kiểm soát.

Trước khi áp dụng, người review cần nhìn thấy môi trường đích, tài nguyên bị tạo hoặc xóa, thay đổi quyền và các stack phụ thuộc. Nếu state hoặc hạ tầng thay đổi sau khi plan được tạo, cần tạo kế hoạch mới và review lại. Khi triển khai nhiều stack, nên xác định bước nào có thể chạy song song và bước nào phải chờ kết nối hoặc dịch vụ phụ thuộc sẵn sàng.

Không phải mọi thay đổi đều có thể rollback bằng cách chạy lại mã cũ. Ví dụ, xóa volume, thay đổi sơ đồ mạng hoặc thay thế thiết bị có thể gây mất dữ liệu hoặc gián đoạn. Pipeline cần có bước sao lưu, phương án chuyển tiếp, cửa sổ bảo trì hoặc quy trình phục hồi phù hợp với mức độ rủi ro.

## Ví dụ: ứng dụng cloud sử dụng cơ sở dữ liệu tại chỗ

Giả sử một doanh nghiệp triển khai lớp web trên cloud nhưng giữ cơ sở dữ liệu nghiệp vụ trong trung tâm dữ liệu. IaC được phân chia thành các phạm vi:

| Phạm vi | Tài nguyên được quản lý | Trách nhiệm |
|---|---|---|
| Kết nối cloud | VPC/VNet, subnet, gateway, VPN hoặc kết nối riêng, route | Nhóm nền tảng cloud |
| Mạng tại chỗ | VLAN, gateway, route, firewall và chính sách truy cập | Nhóm mạng trung tâm dữ liệu |
| Máy chủ ứng dụng | Máy ảo hoặc dịch vụ tính toán, cân bằng tải, nhóm bảo mật | Nhóm nền tảng ứng dụng |
| Cấu hình ứng dụng | Runtime, biến cấu hình không bí mật, agent giám sát và dịch vụ | Nhóm ứng dụng |
| Cơ sở dữ liệu | Endpoint, quyền truy cập, cấu hình và sao lưu theo quy trình riêng | Nhóm dữ liệu |

Luồng triển khai có thể diễn ra như sau:

1. Nhóm cloud và nhóm mạng thống nhất dải IP, tuyến, cổng và đầu mối vận hành.
2. Pipeline tạo kế hoạch cho mạng cloud và cấu hình kết nối tại chỗ. Hai nhóm review tác động xuyên môi trường.
3. Sau khi kết nối được áp dụng, pipeline kiểm tra định tuyến, DNS và khả năng truy cập theo chính sách.
4. Stack ứng dụng tạo tài nguyên chạy web và cấu hình endpoint cơ sở dữ liệu.
5. Ứng dụng nhận thông tin xác thực từ secret manager, thực hiện health check và kiểm tra kết nối tới cơ sở dữ liệu.
6. Hệ thống giám sát theo dõi độ trễ, lỗi kết nối và thay đổi cấu hình ở cả hai phía.

Trong ví dụ này, IaC quản lý phần hạ tầng và cấu hình mà từng nhóm có quyền kiểm soát. Nó không tự động chuyển dữ liệu cơ sở dữ liệu, quyết định quyền nghiệp vụ hoặc thay thế quy trình phê duyệt của nhóm dữ liệu. Những công việc đó cần quy trình chuyên biệt và được phối hợp với thay đổi hạ tầng.

## Các sai lầm thường gặp khi mở rộng IaC qua nhiều môi trường

- **Cho rằng mọi nền tảng có cùng khả năng API:** provider có thể thiếu thuộc tính hoặc không hỗ trợ đầy đủ vòng đời tài nguyên. Hãy thử nghiệm thao tác đọc, tạo, cập nhật và xóa trước khi đưa vào pipeline quan trọng.
- **Dùng một state quá lớn:** phạm vi state rộng làm tăng xung đột, quyền truy cập và tác động của lỗi. Chia theo môi trường, chủ sở hữu và vòng đời tài nguyên.
- **Để nhiều công cụ cùng sửa một thuộc tính:** điều này tạo drift lặp lại và khó xác định nguồn sự thật. Phân công trách nhiệm quản lý rõ ràng.
- **Mở mạng quản trị quá rộng:** runner cần truy cập API tại chỗ nhưng không có nghĩa phải phơi bày thiết bị quản trị ra Internet. Dùng runner trong mạng phù hợp và giới hạn tuyến, cổng.
- **Không tính đến năng lực vật lý:** mã yêu cầu thêm máy chủ hoặc dung lượng lưu trữ nhưng trung tâm dữ liệu không còn công suất. Cần kiểm tra quota cloud và năng lực tại chỗ trước khi áp dụng.
- **Coi hybrid là một lần apply duy nhất:** các nền tảng có thể có state, quyền và lịch thay đổi độc lập. Cần chia bước, xác định phụ thuộc và xử lý trạng thái dở dang.
- **Bỏ qua độ trễ và vị trí dữ liệu:** tài nguyên được tạo thành công không bảo đảm ứng dụng đáp ứng yêu cầu hiệu năng hoặc quy định dữ liệu. Cần kiểm tra đường đi dữ liệu và nơi lưu trữ.
- **Tự động khôi phục drift mà không điều tra:** thao tác ghi đè có thể làm mất một thay đổi khắc phục sự cố hợp lệ. Xác minh nguyên nhân và phê duyệt trước khi hội tụ trạng thái.

## Cách xác định phạm vi IaC phù hợp

Khi bắt đầu một dự án, nhóm nên lập danh mục tài nguyên và trả lời các câu hỏi sau:

1. Tài nguyên nằm ở cloud, tại chỗ hay trải trên cả hai môi trường?
2. Ai sở hữu tài nguyên và ai có quyền thay đổi nó?
3. Nền tảng cung cấp API hoặc cơ chế tự động hóa nào? Những thuộc tính nào công cụ có thể đọc và quản lý?
4. Tài nguyên phụ thuộc vào mạng, danh tính, DNS, dữ liệu hoặc hệ thống nào khác?
5. State sẽ lưu ở đâu, ai được đọc hoặc ghi và cần sao lưu như thế nào?
6. Runner sẽ chạy ở đâu, cần kết nối tới đâu và lấy thông tin xác thực bằng cách nào?
7. Thay đổi cần kiểm tra, phê duyệt và triển khai theo thứ tự nào? Phương án phục hồi là gì?
8. Drift được phát hiện bằng công cụ nào và ai chịu trách nhiệm xử lý?

Nên bắt đầu với một phạm vi có chủ sở hữu rõ ràng và rủi ro có thể kiểm soát, chẳng hạn mạng của một môi trường thử nghiệm hoặc cụm máy ảo của một nhóm. Sau khi quy trình plan, review, state, bảo mật và phục hồi hoạt động ổn định, có thể mở rộng sang các stack khác. Với hybrid, cần thử nghiệm luồng kết nối và phối hợp giữa các nhóm trước khi tự động hóa những thay đổi có ảnh hưởng rộng.

IaC không yêu cầu mọi tài nguyên phải được quản lý bằng cùng một công cụ hoặc cùng một pipeline. Mục tiêu là làm rõ trạng thái mong muốn, nguồn sự thật, quyền sở hữu và cách thay đổi được kiểm soát ở từng môi trường. Khi những ranh giới đó được thiết kế tốt, cloud, on-premises và hybrid đều có thể tham gia một quy trình hạ tầng có thể lặp lại, truy vết và kiểm chứng.
