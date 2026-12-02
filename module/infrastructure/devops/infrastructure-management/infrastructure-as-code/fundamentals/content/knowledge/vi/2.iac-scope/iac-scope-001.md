# Phân biệt cấp phát hạ tầng và quản lý cấu hình

Trong Infrastructure as Code (IaC), một môi trường có thể được mô tả và tái tạo bằng mã thay vì phụ thuộc vào các thao tác thủ công. Tuy nhiên, để tổ chức mã rõ ràng và vận hành an toàn, cần phân biệt hai nhóm công việc thường đi cùng nhau: **cấp phát hạ tầng** (infrastructure provisioning) và **quản lý cấu hình** (configuration management).

Cấp phát hạ tầng tạo ra các tài nguyên mà hệ thống cần để hoạt động. Quản lý cấu hình đưa những tài nguyên đã có về trạng thái phần mềm và vận hành mong muốn. Hai công việc có quan hệ phụ thuộc: máy chủ phải tồn tại và sẵn sàng trước khi có thể cài đặt gói phần mềm hoặc cấu hình dịch vụ trên máy chủ đó.

## 1. Cấp phát hạ tầng là gì?

Cấp phát hạ tầng là quá trình tạo mới, thay đổi hoặc thu hồi các tài nguyên nền tảng theo mô tả đã khai báo. Tài nguyên có thể là máy ảo, mạng, subnet, bộ cân bằng tải, ổ đĩa, cơ sở dữ liệu được quản lý, tài khoản dịch vụ hoặc các quyền truy cập liên quan.

Một bản mô tả cấp phát thường trả lời các câu hỏi:

- Cần những tài nguyên nào?
- Tài nguyên nằm ở vùng, mạng hoặc môi trường nào?
- Tài nguyên nào phụ thuộc vào tài nguyên nào?
- Kích thước, dung lượng, khả năng truy cập và chính sách bảo vệ ra sao?
- Khi thay đổi yêu cầu, tài nguyên nào được tạo, cập nhật hoặc thay thế?

Ví dụ, để chạy một ứng dụng web, phần cấp phát có thể tạo một mạng riêng, hai subnet, quy tắc tường lửa, một nhóm máy ảo và một bộ cân bằng tải. Kết quả của bước này là một tập tài nguyên có định danh và quan hệ kết nối cụ thể. Máy ảo có thể đã được tạo thành công nhưng chưa chắc đã cài web server hoặc có cấu hình ứng dụng đúng.

Các công cụ như Terraform thường được dùng để mô tả và quản lý vòng đời tài nguyên hạ tầng. Công cụ sẽ so sánh mô tả mong muốn với trạng thái đã biết, lập kế hoạch thay đổi và thực hiện những thao tác cần thiết thông qua API của nền tảng.

## 2. Quản lý cấu hình là gì?

Quản lý cấu hình là quá trình thiết lập và duy trì trạng thái mong muốn bên trong máy chủ, hệ điều hành hoặc dịch vụ. Công việc này thường bắt đầu khi tài nguyên nền tảng đã tồn tại và có thể truy cập.

Một bản mô tả cấu hình thường trả lời các câu hỏi:

- Máy chủ cần cài những gói nào và phiên bản nào?
- Tài khoản, nhóm người dùng và quyền truy cập cần được thiết lập ra sao?
- Tệp cấu hình nào cần có nội dung, chủ sở hữu và quyền hạn như thế nào?
- Dịch vụ nào phải chạy, được bật khi khởi động và được nạp lại khi cấu hình đổi?
- Các thiết lập cần được áp dụng đồng nhất trên bao nhiêu máy?

Ví dụ, sau khi máy ảo web được cấp phát, phần quản lý cấu hình có thể cài Nginx, tạo tài khoản triển khai, đưa tệp cấu hình virtual host vào đúng vị trí, thiết lập dịch vụ tự khởi động và bảo đảm Nginx đang chạy.

Các công cụ như Ansible, Puppet và Chef thường được dùng cho nhóm công việc này. Chúng có thể kiểm tra trạng thái hiện tại rồi thực hiện những thay đổi cần thiết để hệ thống đạt trạng thái khai báo.

## 3. So sánh hai phạm vi công việc

| Khía cạnh | Cấp phát hạ tầng | Quản lý cấu hình |
|---|---|---|
| Mục tiêu | Làm cho tài nguyên nền tảng tồn tại và kết nối đúng | Làm cho hệ điều hành và dịch vụ bên trong tài nguyên có cấu hình đúng |
| Đối tượng thường gặp | Mạng, subnet, máy ảo, ổ đĩa, load balancer, dịch vụ cloud | Gói phần mềm, người dùng, tệp cấu hình, service, tham số runtime |
| Câu hỏi chính | Cần tạo hoặc thay đổi tài nguyên nào? | Tài nguyên hiện có phải được thiết lập như thế nào? |
| Kết quả | Tài nguyên có định danh, thuộc tính và quan hệ phụ thuộc | Máy chủ hoặc dịch vụ có cấu hình và trạng thái vận hành mong muốn |
| Thời điểm thường chạy | Khi tạo môi trường hoặc thay đổi cấu trúc hạ tầng | Sau khi máy chủ/dịch vụ sẵn sàng và mỗi khi cấu hình cần cập nhật |
| Kiểu thay đổi điển hình | Tạo subnet, đổi loại máy ảo, tăng dung lượng ổ đĩa | Cài bản vá, sửa cấu hình Nginx, tạo người dùng, bật dịch vụ |
| Cơ chế theo dõi | Thường có state để ánh xạ tài nguyên thực với cấu hình đã khai báo | Thường kiểm tra trạng thái trên máy đích và áp dụng tác vụ còn thiếu; cơ chế cụ thể tùy công cụ |
| Ví dụ công cụ | Terraform, OpenTofu, Pulumi, công cụ IaC của nhà cung cấp cloud | Ansible, Puppet, Chef, Salt |

Ranh giới trong bảng là ranh giới về **trách nhiệm**, không phải một quy tắc cứng rằng mỗi công cụ chỉ làm được một loại việc. Một số công cụ cấp phát có thể truyền dữ liệu khởi tạo vào máy ảo; một số công cụ quản lý cấu hình cũng có thể gọi API để tạo tài nguyên cloud. Khi một công cụ có thể làm cả hai, nhóm vận hành vẫn cần xác định rõ phần nào chịu trách nhiệm cho từng tài nguyên và từng thuộc tính.

### State và trạng thái cấu hình

Trong cấp phát hạ tầng, state thường giúp công cụ ghi nhận tài nguyên nào tương ứng với khối khai báo nào, cùng các định danh và thuộc tính cần thiết để lập kế hoạch thay đổi. Với Terraform, tệp state là dữ liệu vận hành quan trọng; cần lưu trữ và bảo vệ phù hợp, đặc biệt khi nhiều người cùng làm việc.

Trong quản lý cấu hình, công cụ thường đọc trạng thái thực tế trên máy đích, so sánh với khai báo rồi áp dụng tác vụ để hội tụ về trạng thái mong muốn. Ví dụ, nếu Nginx chưa được cài thì công cụ cài đặt; nếu đã cài đúng và đang chạy thì lần chạy tiếp theo không cần thực hiện lại thay đổi đó. Một số nền tảng quản lý cấu hình có thêm máy chủ điều khiển hoặc cơ sở dữ liệu riêng, vì vậy không nên giả định mọi công cụ đều có cùng mô hình state.

## 4. Tính lặp lại và khả năng hội tụ

Cả cấp phát hạ tầng lẫn quản lý cấu hình đều cần hỗ trợ vận hành lặp lại. Khi chạy lại cùng một mô tả mà đầu vào không đổi, hệ thống không nên tạo thêm tài nguyên trùng lặp hoặc liên tục thay đổi cấu hình đã đúng.

Hai khái niệm thường gặp là:

- **Idempotency (tính lũy đẳng):** thực hiện cùng một thao tác nhiều lần vẫn cho cùng kết quả cuối. Ví dụ, khai báo một gói phải ở trạng thái present không có nghĩa là cài lại gói đó ở mọi lần chạy.
- **Convergence (hội tụ):** quá trình đưa trạng thái thực tế tiến về trạng thái mong muốn. Nếu một người sửa thủ công tệp cấu hình sau khi tự động hóa đã chạy, lần áp dụng tiếp theo có thể khôi phục nội dung được khai báo.

Không phải mọi thao tác cấp phát đều không gây gián đoạn khi lặp lại. Thay đổi thuộc tính của tài nguyên có thể khiến nền tảng thay thế tài nguyên, khởi động lại máy hoặc làm gián đoạn kết nối. Vì vậy, tính lặp lại phải đi cùng việc đọc kế hoạch thay đổi và hiểu tác động vòng đời của tài nguyên.

## 5. Ví dụ: triển khai một máy chủ web

Giả sử nhóm phát triển cần một máy chủ web trong mạng riêng. Có thể chia công việc thành hai lớp.

### Lớp cấp phát bằng Terraform

Ví dụ sau minh họa việc khai báo một máy ảo. Các biến và thông tin mạng được cung cấp từ cấu hình môi trường:

~~~hcl
resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [var.web_security_group_id]

  tags = {
    Name        = "web-01"
    Environment = var.environment
  }
}
~~~

Khối khai báo này yêu cầu nền tảng tạo một máy ảo với image, loại máy, subnet và security group đã chọn. Nó không tự mô tả đầy đủ cách cài Nginx, nội dung tệp cấu hình web hay trạng thái của ứng dụng bên trong hệ điều hành.

Trước khi áp dụng, người vận hành xem kế hoạch để biết tài nguyên nào sẽ được tạo, cập nhật hoặc thay thế. Sau khi cấp phát, địa chỉ hoặc định danh của máy ảo có thể được đưa vào inventory để bước cấu hình sử dụng.

### Lớp quản lý cấu hình bằng Ansible

Khi máy chủ đã khởi động và có thể kết nối qua SSH, playbook có thể thiết lập Nginx:

~~~yaml
- name: Configure web servers
  hosts: web
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Install the site configuration
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload Nginx

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

Playbook giả định inventory đã có nhóm web với máy chủ có thể truy cập. Tác vụ cài gói bảo đảm Nginx hiện diện; tác vụ service bảo đảm dịch vụ đang chạy và được bật khi khởi động; tác vụ template quản lý nội dung tệp cấu hình. Handler chỉ nạp lại Nginx khi tệp cấu hình thay đổi.

### Luồng phối hợp

~~~mermaid
flowchart TD
    A["Khai báo hạ tầng mong muốn"] --> B["Rà soát kế hoạch cấp phát"]
    B --> C["Terraform tạo mạng và máy ảo"]
    C --> D["Chờ máy chủ sẵn sàng"]
    D --> E["Đưa địa chỉ máy vào inventory"]
    E --> F["Ansible cài gói và áp dụng cấu hình"]
    F --> G["Kiểm tra dịch vụ và ứng dụng"]
    G --> H["Theo dõi sai lệch và cập nhật khi cần"]
~~~

Luồng này cho thấy hai lớp tự động hóa có đầu ra và điều kiện đầu vào khác nhau. Cấp phát cung cấp tài nguyên và thông tin kết nối; quản lý cấu hình sử dụng những thông tin đó để thiết lập phần mềm. Một máy ảo ở trạng thái running chưa đủ để kết luận ứng dụng đã sẵn sàng: cần kiểm tra kết nối, dịch vụ, cổng lắng nghe và phản hồi ở cấp ứng dụng.

## 6. Xác định ranh giới khi thiết kế IaC

Khi quyết định một thay đổi thuộc cấp phát hay quản lý cấu hình, hãy xem xét đối tượng trực tiếp bị thay đổi:

- Nếu thay đổi tạo, xóa hoặc điều chỉnh một tài nguyên của nền tảng, đó thường là cấp phát hạ tầng. Ví dụ: thêm subnet, đổi loại máy ảo, tăng kích thước volume hoặc tạo load balancer.
- Nếu thay đổi thiết lập nội dung hoặc hành vi bên trong máy chủ/dịch vụ, đó thường là quản lý cấu hình. Ví dụ: cài Nginx, thay tệp cấu hình, thêm tài khoản hệ thống hoặc điều chỉnh tham số dịch vụ.
- Nếu thay đổi nằm ở ranh giới giữa hai lớp, hãy xác định rõ chủ sở hữu của từng thuộc tính. Ví dụ: Terraform có thể truyền user_data để chạy một bước bootstrap ban đầu, còn Ansible quản lý cấu hình Nginx dài hạn. Cần tránh để cả hai cùng ghi đè một tệp hoặc cùng quản lý một thiết lập mà không có quy ước rõ ràng.

Một số quyết định thực tế:

| Thay đổi cần thực hiện | Lớp phù hợp thường gặp | Lý do |
|---|---|---|
| Tạo mạng và subnet cho ứng dụng | Cấp phát hạ tầng | Đây là tài nguyên mạng của nền tảng |
| Tạo máy ảo với loại máy cụ thể | Cấp phát hạ tầng | Xác định tài nguyên tính toán |
| Cài Nginx trên Linux | Quản lý cấu hình | Thay đổi gói phần mềm trong hệ điều hành |
| Quản lý nội dung /etc/nginx/nginx.conf | Quản lý cấu hình | Thay đổi tệp cấu hình dịch vụ |
| Tạo security group cho cổng HTTPS | Cấp phát hạ tầng | Điều chỉnh chính sách mạng ở nền tảng |
| Tạo người dùng triển khai trên Linux | Quản lý cấu hình | Thay đổi tài khoản trong hệ điều hành |
| Tăng dung lượng volume cloud | Cấp phát hạ tầng | Thay đổi dung lượng tài nguyên lưu trữ |
| Mở rộng filesystem bên trong máy | Quản lý cấu hình hoặc quy trình vận hành máy chủ | Thay đổi cấu trúc lưu trữ ở cấp hệ điều hành |

Với các trường hợp sát ranh giới, hãy ghi rõ công cụ nào sở hữu tài nguyên, công cụ nào sở hữu thuộc tính và thứ tự thực hiện. Một thuộc tính nên có một nguồn quản lý có thẩm quyền để tránh hai quy trình liên tục ghi đè lẫn nhau.

## 7. Tổ chức quy trình an toàn

Một quy trình IaC có thể tổ chức theo các bước sau:

1. **Khai báo và rà soát đầu vào:** xác định môi trường, vùng triển khai, kích thước tài nguyên, quyền truy cập và các phụ thuộc. Không đưa bí mật trực tiếp vào mã nguồn.
2. **Rà soát kế hoạch cấp phát:** kiểm tra thao tác tạo, cập nhật, thay thế hoặc xóa. Đặc biệt chú ý thay đổi có thể làm mất dữ liệu hoặc gây gián đoạn.
3. **Cấp phát và chờ sẵn sàng:** áp dụng cấu hình hạ tầng, sau đó kiểm tra máy chủ hoặc dịch vụ đã thực sự có thể truy cập. Việc API trả về thành công chưa đảm bảo hệ điều hành đã sẵn sàng.
4. **Áp dụng cấu hình:** cung cấp inventory hoặc thông tin kết nối cho công cụ quản lý cấu hình; chạy các tác vụ cài đặt, tạo tài khoản và triển khai tệp cấu hình.
5. **Kiểm tra kết quả:** xác minh dịch vụ đang chạy, cổng cần thiết có thể truy cập và ứng dụng phản hồi đúng. Có thể dùng chế độ kiểm tra trước khi áp dụng nếu công cụ và module hỗ trợ đầy đủ.
6. **Theo dõi sai lệch:** định kỳ so sánh trạng thái thực tế với mô tả mong muốn. Khi phát hiện thay đổi thủ công, xác định đó là thay đổi có chủ đích cần đưa vào mã hay sai lệch cần khôi phục.

Trong CI/CD, hai lớp có thể là hai giai đoạn liên tiếp hoặc hai pipeline có điều kiện phụ thuộc. Pipeline cấp phát cần xuất ra thông tin kết nối cần thiết; pipeline cấu hình chỉ nên chạy khi tài nguyên đã sẵn sàng. Với môi trường dùng chung, cần có cơ chế khóa hoặc phối hợp để tránh nhiều lần chạy đồng thời cùng sửa một state hay một nhóm máy chủ.

Bí mật như private key, mật khẩu, token và thông tin kết nối cơ sở dữ liệu cần được lấy từ hệ thống quản lý bí mật hoặc cơ chế cấp phát bí mật phù hợp. Không ghi giá trị bí mật vào mã nguồn, đầu ra kế hoạch, log CI hoặc tệp state nếu chưa hiểu cách công cụ lưu và bảo vệ dữ liệu đó.

## 8. Những lỗi thường gặp

**Coi máy chủ được tạo thành công là ứng dụng đã sẵn sàng.** Cấp phát chỉ chứng minh tài nguyên đã được nền tảng tạo theo yêu cầu. Cần đợi hệ điều hành khởi động, thiết lập kết nối và hoàn thành cấu hình trước khi kiểm tra ứng dụng.

**Để nhiều công cụ cùng quản lý một thuộc tính.** Ví dụ, một quy trình bootstrap ghi nội dung vào tệp Nginx trong khi playbook Ansible cũng quản lý chính tệp đó. Lần chạy sau có thể ghi đè thay đổi của lần chạy trước. Hãy phân công một nguồn quản lý có thẩm quyền cho từng thuộc tính.

**Không xử lý thời gian sẵn sàng và phụ thuộc.** Máy ảo có thể đã được tạo nhưng SSH chưa hoạt động, hoặc dịch vụ cloud chưa hoàn tất khởi tạo. Quy trình cần có bước kiểm tra readiness và thử lại có giới hạn thay vì giả định tài nguyên dùng được ngay sau khi API tạo trả về.

**Chỉ sửa môi trường bằng thao tác thủ công.** Thay đổi thủ công không được phản ánh vào mã sẽ tạo ra sai lệch cấu hình. Khi thay đổi đó là yêu cầu hợp lệ, hãy cập nhật mã và quy trình; nếu không, hãy đưa hệ thống về trạng thái đã khai báo sau khi đánh giá tác động.

**Bỏ qua kế hoạch thay thế hoặc xóa tài nguyên.** Một thay đổi nhỏ trong mã có thể khiến công cụ phải thay thế máy ảo hoặc tài nguyên lưu trữ. Cần xem kế hoạch, kiểm tra chính sách bảo vệ dữ liệu và xác định thời điểm triển khai trước khi áp dụng.

## 9. Ghi nhớ

Cấp phát hạ tầng chịu trách nhiệm làm cho các tài nguyên nền tảng tồn tại đúng cấu trúc, thuộc tính và quan hệ phụ thuộc. Quản lý cấu hình chịu trách nhiệm thiết lập và duy trì trạng thái phần mềm, hệ điều hành và dịch vụ bên trong những tài nguyên đó.

Khi kết hợp hai lớp, hãy giữ ranh giới sở hữu rõ ràng, truyền đầu ra của bước cấp phát sang bước cấu hình, kiểm tra trạng thái sẵn sàng trước khi triển khai và theo dõi sai lệch sau triển khai. Cách tổ chức này giúp môi trường có thể được tái tạo nhất quán, thay đổi có thể được rà soát và sự cố dễ được truy nguyên hơn.
