# Các nhóm công cụ cấp phát, cấu hình và xây dựng ảnh máy

Hệ sinh thái Infrastructure as Code (IaC) gồm nhiều nhóm công cụ với trách nhiệm khác nhau. Có công cụ tạo và quản lý tài nguyên trên nền tảng hạ tầng; có công cụ đưa hệ điều hành và phần mềm bên trong máy về cấu hình mong muốn; có công cụ tạo ảnh máy đã được chuẩn bị sẵn để triển khai nhiều lần. Các nhóm này thường được kết hợp trong một quy trình, nhưng mỗi nhóm tạo ra một loại kết quả và quản lý một phần vòng đời riêng.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, việc hiểu hệ sinh thái công cụ giúp lựa chọn đúng cơ chế để mô tả trạng thái mong muốn, quản lý phụ thuộc và state, giảm sai lệch cấu hình, đồng thời tích hợp kiểm thử và bảo mật vào CI/CD. Không có một sản phẩm duy nhất phù hợp cho mọi lớp hạ tầng; quyết định nên dựa trên tài nguyên cần quản lý, cách vận hành, kỹ năng của nhóm và yêu cầu kiểm soát.

## 1. Ba nhóm công việc chính

Một hệ thống triển khai máy chủ thường có ba lớp công việc:

1. **Cấp phát hạ tầng (provisioning):** tạo, thay đổi và hủy các tài nguyên như mạng, subnet, máy ảo, ổ đĩa, bộ cân bằng tải, cơ sở dữ liệu và quyền truy cập.
2. **Quản lý cấu hình (configuration management):** cài đặt gói phần mềm, tạo người dùng, quản lý tệp cấu hình, thiết lập dịch vụ và duy trì trạng thái mong muốn bên trong hệ điều hành hoặc máy chủ.
3. **Xây dựng ảnh máy (machine image building):** tạo một ảnh máy có hệ điều hành, bản vá, gói nền tảng và cấu hình cơ sở đã được chuẩn bị, kiểm thử và đánh phiên bản để triển khai thành nhiều máy nhất quán.

| Nhóm công cụ | Câu hỏi chính | Đầu vào thường gặp | Kết quả chính |
|---|---|---|---|
| Cấp phát hạ tầng | Cần những tài nguyên nào và chúng liên kết ra sao? | Mã IaC, biến môi trường, thông tin xác thực, state hiện tại | Tài nguyên hạ tầng được tạo hoặc cập nhật; kế hoạch thay đổi và state |
| Quản lý cấu hình | Máy chủ cần có phần mềm và cấu hình nào? | Inventory, playbook/manifest, biến, bí mật và trạng thái máy | Hệ điều hành và dịch vụ đạt cấu hình mong muốn |
| Xây dựng ảnh máy | Cần tạo hiện vật máy chủ chuẩn nào để triển khai? | Ảnh nền, hướng dẫn cài đặt, cấu hình cơ sở, gói phần mềm | Machine image có phiên bản, sẵn sàng dùng để khởi tạo máy |

Ba nhóm có thể cùng xuất hiện trong một nền tảng tự động hóa. Hãy phân biệt theo trách nhiệm và hiện vật được quản lý, thay vì chỉ dựa vào tên sản phẩm.

## 2. Công cụ cấp phát hạ tầng

Công cụ cấp phát hạ tầng làm việc với API của cloud provider, nền tảng ảo hóa hoặc hệ thống hạ tầng để quản lý tài nguyên. Người vận hành mô tả trạng thái mong muốn bằng mã hoặc cấu hình, sau đó công cụ xác định những thao tác cần thực hiện.

Các công việc phổ biến gồm:

- tạo mạng, subnet, route, firewall rule và kết nối;
- tạo máy ảo, ổ đĩa, load balancer và dịch vụ dữ liệu;
- cấu hình quyền truy cập, role và policy;
- liên kết tài nguyên thông qua tham chiếu và đồ thị phụ thuộc;
- lập kế hoạch thêm, sửa, thay thế hoặc xóa tài nguyên;
- lưu state để đối chiếu định nghĩa trong mã với tài nguyên thực tế.

### Một số lựa chọn thường gặp

| Công cụ hoặc nhóm công cụ | Đặc điểm sử dụng |
|---|---|
| Terraform và OpenTofu | Dùng cấu hình khai báo, provider và state để quản lý tài nguyên trên nhiều nền tảng |
| Pulumi | Mô tả hạ tầng bằng các ngôn ngữ lập trình được hỗ trợ, tổ chức cấu hình thành chương trình và thành phần có thể tái sử dụng |
| Công cụ IaC gốc của cloud provider | Ví dụ AWS CloudFormation hoặc Azure Bicep; tích hợp sâu với dịch vụ và mô hình tài nguyên của nền tảng tương ứng |
| Công cụ tự động hóa có khả năng provisioning | Một số công cụ quản lý cấu hình hoặc workflow có thể gọi API để tạo tài nguyên, tùy phạm vi và cách thiết kế |

Các công cụ trên khác nhau về ngôn ngữ mô tả, cách quản lý state, hệ sinh thái provider, cơ chế tái sử dụng và trải nghiệm lập kế hoạch. Khi chọn, cần kiểm tra khả năng quản lý tài nguyên thực tế của nền tảng đang dùng, cơ chế lưu state, hỗ trợ import tài nguyên hiện hữu, phân quyền và quy trình review.

Ví dụ đơn giản theo cú pháp gần HCL:

```hcl
variable "network_cidr" {
  type = string
}

resource "example_network" "main" {
  cidr_block = var.network_cidr
  name       = "application-network"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.60.1.0/24"
}

output "network_id" {
  value = example_network.main.id
}
```

Đây là ví dụ minh họa với tên resource giả định, không phải cấu hình có thể áp dụng trực tiếp cho một provider cụ thể. Tham chiếu `example_network.main.id` cho phép công cụ nhận biết subnet phụ thuộc vào mạng và sắp xếp thứ tự cấp phát.

### Vai trò của state và kế hoạch thay đổi

Công cụ provisioning thường cần biết những tài nguyên nào đang được quản lý và thuộc tính đã quan sát được. State lưu mối liên hệ giữa địa chỉ tài nguyên trong mã và đối tượng thật, giúp công cụ tính toán chênh lệch khi cấu hình thay đổi.

Kế hoạch thay đổi (plan/preview) cho người vận hành thấy trước tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc xóa. Đây là điểm kiểm soát quan trọng trước khi áp dụng. Cần bảo vệ state như dữ liệu nhạy cảm, sử dụng lưu trữ phù hợp, phân quyền, mã hóa, sao lưu và khóa thao tác đồng thời theo khả năng của công cụ.

Provisioning thường quản lý vòng đời của tài nguyên ở lớp hạ tầng. Nó không nhất thiết chịu trách nhiệm duy trì mọi thiết lập bên trong hệ điều hành, như nội dung tệp cấu hình ứng dụng hoặc trạng thái dịch vụ. Những công việc đó thường thuộc lớp quản lý cấu hình hoặc cơ chế khởi tạo máy.

## 3. Công cụ quản lý cấu hình

Công cụ quản lý cấu hình (configuration management) thiết lập và duy trì trạng thái mong muốn bên trong máy chủ hoặc hệ điều hành. Nó thường làm việc sau khi máy đã được cấp phát, nhưng cũng có thể được dùng trong quá trình xây dựng ảnh máy.

Các tác vụ thường gặp:

- cài đặt, cập nhật hoặc gỡ gói phần mềm;
- tạo nhóm, người dùng, thư mục và quyền truy cập;
- quản lý tệp cấu hình và template;
- thiết lập biến môi trường, chứng chỉ và cấu hình dịch vụ;
- khởi động, dừng hoặc bật dịch vụ khi khởi động hệ thống;
- áp dụng bản vá và cấu hình bảo mật;
- kiểm tra máy có còn đáp ứng baseline mong muốn hay không.

### Một số lựa chọn thường gặp

| Công cụ | Cách tiếp cận phổ biến | Điểm cần cân nhắc |
|---|---|---|
| Ansible | Thường kết nối agentless qua SSH hoặc WinRM và thực thi playbook | Dễ bắt đầu, phù hợp tự động hóa theo tác vụ; cần tổ chức inventory, role và biến rõ ràng |
| Puppet | Thường dùng agent để áp dụng manifest và duy trì cấu hình | Phù hợp môi trường cần quản lý trạng thái liên tục trên nhiều máy |
| Chef | Dùng recipe/cookbook để mô tả và áp dụng cấu hình, thường thông qua client | Linh hoạt, cần quản trị vòng đời cookbook và hạ tầng quản lý |
| Salt | Có thể vận hành theo mô hình master/minion hoặc các cách kết nối khác | Hỗ trợ quản lý cấu hình và thực thi lệnh ở quy mô lớn; cần thiết kế quyền và phạm vi thực thi |

Đây là cách triển khai thường gặp, không phải giới hạn tuyệt đối của từng sản phẩm. Phiên bản, plugin và kiến trúc triển khai có thể mở rộng các cách kết nối hoặc vận hành.

### Tính lặp lại và hội tụ

Một nguyên tắc quan trọng của quản lý cấu hình là **idempotency** (tính lặp lại an toàn): chạy cùng một cấu hình nhiều lần trong cùng điều kiện sẽ không tạo ra thay đổi mới sau khi máy đã đạt trạng thái mong muốn. Ví dụ, tác vụ khai báo một gói phải được cài đặt sẽ kiểm tra trạng thái hiện tại và chỉ cài khi gói còn thiếu.

Quản lý cấu hình thường hướng đến **hội tụ (convergence)**: đưa máy từ trạng thái hiện tại về trạng thái được khai báo. Khi một tệp cấu hình bị sửa thủ công, lượt chạy tiếp theo có thể phát hiện và khôi phục nội dung mong muốn, tùy chính sách của nhóm.

Ví dụ playbook Ansible minh họa việc đảm bảo gói và dịch vụ được cài đặt, bật và chạy:

```yaml
---
- name: Configure application hosts
  hosts: app_servers
  become: true
  tasks:
    - name: Ensure web server package is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure web server is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Các module khai báo trạng thái `present`, `enabled` và `started`; chúng thể hiện kết quả cần đạt thay vì yêu cầu chạy một chuỗi lệnh cài đặt cố định mỗi lần. Playbook là ví dụ minh họa; tên gói và dịch vụ cần phù hợp hệ điều hành đích.

### Quản lý cấu hình và drift

Máy chủ có thể lệch khỏi cấu hình chuẩn do thao tác thủ công, cập nhật ngoài quy trình hoặc lỗi vận hành. Công cụ quản lý cấu hình có thể kiểm tra trạng thái, báo cáo khác biệt và áp dụng lại cấu hình mong muốn.

Không phải mọi khác biệt đều nên tự động ghi đè. Với thay đổi có chủ ý, nhóm cần xác nhận nguồn thay đổi và cập nhật mã cấu hình hoặc quy trình tương ứng. Với thay đổi trái phép hoặc không mong muốn, cần điều tra nguyên nhân và khôi phục theo chính sách. Tài khoản, khóa, mật khẩu và chứng chỉ phải lấy từ hệ thống quản lý bí mật phù hợp; không nhúng bí mật trực tiếp vào playbook, manifest hoặc log.

## 4. Công cụ xây dựng ảnh máy

Ảnh máy (machine image) là mẫu dùng để tạo máy ảo hoặc máy chủ với một hệ điều hành và tập phần mềm đã được chuẩn bị. Ảnh máy có thể bao gồm bản vá hệ điều hành, runtime, agent giám sát, chứng thư gốc, cấu hình nền và các thành phần dùng chung của ứng dụng.

Công cụ xây dựng ảnh máy tự động hóa quy trình tạo hiện vật này từ một ảnh nền hoặc nguồn cài đặt. Một quy trình chuẩn thường gồm:

1. Chọn ảnh nền, phiên bản hệ điều hành và cấu hình build.
2. Khởi tạo môi trường build tạm thời.
3. Cài bản vá, gói phần mềm và cấu hình cơ sở.
4. Chạy kiểm tra, quét lỗ hổng và xác minh cấu hình.
5. Xóa dữ liệu tạm, khóa, token và thông tin xác thực khỏi ảnh.
6. Tạo ảnh máy, gắn metadata và phiên bản.
7. Phát hành ảnh để pipeline provisioning sử dụng.

### Công cụ thường gặp

- **Packer:** tự động hóa việc tạo machine image từ các builder và provisioner phù hợp với nền tảng đích. Có thể tích hợp script hoặc công cụ quản lý cấu hình trong quá trình build.
- **Dịch vụ image builder của cloud provider:** cung cấp quy trình tạo, kiểm tra và phân phối ảnh máy theo dịch vụ và hạ tầng của nhà cung cấp.
- **Công cụ quản lý image nội bộ:** một số tổ chức xây dựng pipeline riêng để chuẩn hóa ảnh, ký hoặc xác thực hiện vật, kiểm thử và phân phối đến nhiều môi trường.

Ảnh máy nên được xem là hiện vật có phiên bản. Mỗi bản phát hành cần truy vết được ảnh nền, mã build, phiên bản gói, kết quả kiểm tra và người hoặc pipeline tạo ra nó. Khi triển khai, nên tham chiếu phiên bản ảnh cụ thể để các môi trường có thể tái tạo cùng một nền tảng.

### Ảnh máy khác ảnh container

Machine image và container image phục vụ hai lớp khác nhau:

| Tiêu chí | Machine image | Container image |
|---|---|---|
| Đơn vị triển khai | Máy ảo hoặc máy chủ | Container chạy trên container runtime |
| Thành phần thường chứa | Hệ điều hành, gói nền tảng, agent và cấu hình máy | Ứng dụng, thư viện và user space cần cho container |
| Công cụ xây dựng ví dụ | Packer và dịch vụ image builder | Docker BuildKit, Buildah và các công cụ tương tự |
| Nơi sử dụng | Hypervisor hoặc cloud compute service | Container runtime hoặc nền tảng điều phối container |

Container image không thay thế hoàn toàn machine image. Máy chủ hoặc node chạy container vẫn cần hệ điều hành và cấu hình nền phù hợp; container image đóng gói ứng dụng và phụ thuộc ở lớp container.

## 5. Cách ba nhóm công cụ phối hợp

Một quy trình triển khai có thể kết hợp cả ba nhóm theo thứ tự sau:

```mermaid
flowchart TD
    A[Thay đổi mã ứng dụng hoặc cấu hình nền] --> B[Xây dựng machine image]
    B --> C[Kiểm tra và quét ảnh]
    C --> D[Phát hành ảnh có phiên bản]
    D --> E[Công cụ provisioning tạo mạng và máy]
    E --> F[Quản lý cấu hình áp dụng thiết lập runtime]
    F --> G[Kiểm thử dịch vụ và xác minh]
    G --> H[Đưa môi trường vào vận hành]
```

Trong quy trình này:

- Công cụ image builder tạo một ảnh máy chuẩn và công bố phiên bản.
- Công cụ provisioning tạo mạng, subnet, máy ảo và các tài nguyên liên quan, đồng thời truyền ID ảnh cần dùng.
- Công cụ quản lý cấu hình thiết lập phần còn lại trên máy, chẳng hạn cấu hình môi trường, kết nối dịch vụ hoặc giá trị thay đổi theo từng môi trường.
- Pipeline điều phối các bước, áp dụng điều kiện kiểm tra, phê duyệt và xử lý lỗi.

Không phải hệ thống nào cũng cần cả ba bước ở mọi lần phát hành. Nếu ảnh đã chứa đầy đủ cấu hình nền và ứng dụng, công việc cấu hình sau khi tạo máy có thể rất ít. Nếu môi trường thay đổi thường xuyên theo từng máy, công cụ quản lý cấu hình có thể đảm nhận nhiều bước sau provisioning. Cần chọn ranh giới phù hợp để tránh cùng một thuộc tính bị quản lý đồng thời bởi nhiều hệ thống.

### Ví dụ: triển khai nhóm máy chủ ứng dụng

Giả sử một nhóm cần triển khai ba máy chủ ứng dụng trong một mạng riêng:

1. Pipeline image builder lấy ảnh hệ điều hành nền, cài runtime và agent giám sát, áp dụng bản vá, chạy kiểm tra rồi phát hành ảnh `app-server-2026.12.1`.
2. Công cụ provisioning tạo mạng, subnet, firewall rule và ba máy ảo sử dụng đúng phiên bản ảnh đã phát hành. State ghi nhận tài nguyên và các thuộc tính do nền tảng cấp.
3. Công cụ quản lý cấu hình kết nối đến các máy, đặt cấu hình môi trường, lấy bí mật từ secret manager và bảo đảm dịch vụ ứng dụng đang chạy.
4. Pipeline chạy kiểm tra sức khỏe, xác nhận các máy đăng ký với load balancer và lưu lại kết quả triển khai.

Nếu cần tái tạo môi trường, nhóm có thể dùng cùng phiên bản ảnh, cùng mã provisioning và cùng phiên bản cấu hình. Nếu cần thay đổi runtime theo môi trường, các giá trị đó được truyền qua đầu vào được quản lý và kiểm soát quyền truy cập.

## 6. Ranh giới trách nhiệm và tránh quản lý chồng lấn

Một thuộc tính hoặc thành phần nên có một nguồn quản lý chính được xác định rõ. Nếu provisioning tool và configuration management tool cùng cố gắng quản lý một tệp hoặc một thuộc tính, chúng có thể liên tục ghi đè lẫn nhau. Nếu một máy đã được chuẩn hóa trong image build nhưng lại cài đặt một phiên bản khác sau khi khởi động, kết quả thực tế sẽ khó dự đoán.

Có thể xác định ranh giới như sau:

| Thành phần | Nguồn quản lý phù hợp thường gặp |
|---|---|
| Mạng, subnet, route, firewall, máy ảo, ổ đĩa | Mã provisioning IaC |
| Phiên bản hệ điều hành nền, gói dùng chung, agent cơ sở | Pipeline xây dựng machine image |
| Tệp cấu hình runtime, biến theo môi trường, dịch vụ trên máy | Configuration management hoặc cơ chế cấu hình ứng dụng |
| Bí mật và thông tin xác thực | Secret manager hoặc nền tảng quản lý danh tính; chỉ tham chiếu trong pipeline/cấu hình |
| Thứ tự build, cấp phát, cấu hình, kiểm thử và phê duyệt | Pipeline hoặc workflow orchestration |

Đây là cách phân công tham khảo. Một tổ chức có thể chọn đưa nhiều cấu hình vào image để triển khai bất biến, hoặc quản lý nhiều cấu hình lúc chạy. Điều quan trọng là ghi rõ nguồn chân lý cho từng phần và cách cập nhật khi yêu cầu thay đổi.

### Immutable infrastructure và cấu hình tại thời điểm chạy

Với cách tiếp cận **immutable infrastructure**, máy đã triển khai ít được chỉnh sửa trực tiếp. Khi cần thay đổi hệ điều hành, gói nền hoặc cấu hình cơ sở, nhóm tạo ảnh mới có phiên bản rồi thay máy cũ bằng máy mới theo chiến lược triển khai phù hợp.

Cách tiếp cận này giúp giảm khác biệt giữa các máy được tạo từ cùng một ảnh và làm rõ nguồn gốc hiện vật. Tuy nhiên, không phải mọi dữ liệu đều nên đóng vào image. Bí mật, endpoint, thông tin theo môi trường và dữ liệu thay đổi thường xuyên nên được cung cấp qua cơ chế runtime an toàn.

Với cấu hình tại thời điểm chạy, công cụ quản lý cấu hình áp dụng hoặc duy trì trạng thái sau khi máy được cấp phát. Cách này linh hoạt khi cấu hình thay đổi độc lập với image, nhưng cần kiểm soát drift, thời gian hội tụ, quyền truy cập và khả năng tái lập.

Hai cách tiếp cận có thể kết hợp: image chứa hệ điều hành và phần mềm nền đã kiểm thử; provisioning tạo máy; configuration management cung cấp các giá trị runtime và cấu hình riêng của môi trường.

## 7. Tiêu chí lựa chọn công cụ

Trước khi chọn công cụ, nhóm nên đánh giá theo các tiêu chí sau:

1. **Nền tảng đích:** công cụ có hỗ trợ cloud, hypervisor, hệ điều hành và dịch vụ đang sử dụng không?
2. **Phạm vi quản lý:** công cụ quản lý tài nguyên cloud, cấu hình bên trong máy hay hiện vật image? Có trùng trách nhiệm với công cụ hiện tại không?
3. **Mô hình khai báo:** cấu hình thể hiện trạng thái mong muốn hay chỉ là chuỗi lệnh thủ công? Có hỗ trợ tính lặp lại và kiểm tra trước khi áp dụng không?
4. **State và khả năng phục hồi:** state được lưu ở đâu, có khóa, sao lưu, phân quyền và khôi phục được không? Có thể import tài nguyên hiện hữu không?
5. **Khả năng tái sử dụng:** có module, role, template, image version hoặc thành phần dùng chung không?
6. **Bảo mật:** hỗ trợ quản lý danh tính, quyền tối thiểu, secret manager, log kiểm toán và quét lỗ hổng ra sao?
7. **Tích hợp CI/CD:** có thể chạy validation, plan, build, test, phê duyệt và triển khai theo pipeline không?
8. **Vận hành và kỹ năng:** nhóm có đủ kỹ năng, tài liệu, hỗ trợ cộng đồng hoặc hỗ trợ thương mại để duy trì lâu dài không?
9. **Chi phí và độ phức tạp:** chi phí giấy phép, hạ tầng chạy công cụ, thời gian bảo trì và chi phí đào tạo có phù hợp không?

Không nên chọn công cụ chỉ vì phổ biến hoặc vì có nhiều tính năng. Một bộ công cụ nhỏ, có ranh giới trách nhiệm rõ và được nhóm vận hành tốt thường dễ kiểm soát hơn một hệ thống có nhiều sản phẩm chồng lấn.

## 8. Tích hợp vào quy trình CI/CD an toàn

Các nhóm công cụ cần được kết nối bằng pipeline có kiểm soát. Một pipeline tham khảo có thể thực hiện:

- **Kiểm tra mã:** định dạng, kiểm tra cú pháp, validation, lint và kiểm tra chính sách IaC.
- **Xây dựng image:** tạo ảnh từ đầu vào đã khóa phiên bản, ghi nhận metadata và tạo artifact có thể truy vết.
- **Kiểm tra image:** quét lỗ hổng, kiểm tra bản vá, xác minh cấu hình và loại bỏ bí mật hoặc dữ liệu tạm.
- **Rà soát provisioning plan:** hiển thị tài nguyên sẽ thay đổi, đánh giá thao tác destroy/replace và yêu cầu phê duyệt khi cần.
- **Áp dụng cấu hình:** kết nối đến đúng inventory, dùng quyền tối thiểu và lấy bí mật từ hệ thống được phê duyệt.
- **Kiểm thử sau triển khai:** xác minh dịch vụ, quyền, kết nối và trạng thái tài nguyên; lưu log và kết quả.

Một số kiểm soát cần duy trì xuyên suốt:

- Pin phiên bản công cụ, provider, module, collection và image nền để giảm thay đổi ngoài dự kiến.
- Không lưu access key, mật khẩu hoặc token trực tiếp trong repository hay image.
- Dùng danh tính riêng cho từng pipeline và giới hạn quyền theo môi trường.
- Không tự động áp dụng kế hoạch có thay đổi phá hủy khi chưa có kiểm soát phù hợp.
- Ghi lại nguồn mã, phiên bản image, đầu vào triển khai, người phê duyệt và kết quả kiểm thử.
- Bảo vệ state và artifact; giới hạn ai có thể đọc, sửa hoặc phát hành chúng.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Công cụ provisioning và công cụ quản lý cấu hình là một | Provisioning quản lý tài nguyên hạ tầng; configuration management chủ yếu quản lý trạng thái bên trong hệ điều hành và phần mềm |
| Chạy script cài đặt một lần là đã có quản lý cấu hình | Quản lý cấu hình cần mô tả trạng thái, kiểm tra trạng thái hiện tại và có cách xử lý khi cấu hình lệch |
| Machine image là container image | Machine image dùng để tạo máy ảo/máy chủ; container image đóng gói ứng dụng và user space cho container runtime |
| Đã đóng mọi thứ vào image thì không cần quản lý bí mật | Bí mật và dữ liệu theo môi trường cần được cấp phát an toàn khi chạy, không đóng cứng vào image |
| Có nhiều công cụ thì quy trình tự động sẽ tốt hơn | Công cụ chồng lấn trách nhiệm có thể ghi đè lẫn nhau và làm khó truy vết; cần xác định nguồn quản lý chính |
| Image mới luôn tự động thay thế máy đang chạy an toàn | Việc thay máy cần chiến lược triển khai, kiểm tra sức khỏe, chuyển lưu lượng và phương án khôi phục phù hợp |

## 10. Tự kiểm tra

Với một dịch vụ chạy trên máy ảo, hãy thử xác định:

- Công cụ nào chịu trách nhiệm tạo mạng, máy ảo, ổ đĩa và quyền truy cập?
- Phần mềm nền và bản vá nào nên được đưa vào machine image?
- Cấu hình nào thay đổi theo môi trường và cần được áp dụng lúc chạy?
- Nếu máy bị chỉnh sửa thủ công, công cụ nào phát hiện hoặc khôi phục sai lệch?
- Image và state được lưu, đánh phiên bản, phân quyền và sao lưu ra sao?
- Pipeline kiểm tra, phê duyệt và xác minh kết quả ở những bước nào?

Khi phân định rõ các trách nhiệm này, nhóm có thể chọn và kết hợp công cụ phù hợp, tái tạo môi trường nhất quán và kiểm soát thay đổi hạ tầng xuyên suốt vòng đời triển khai.
