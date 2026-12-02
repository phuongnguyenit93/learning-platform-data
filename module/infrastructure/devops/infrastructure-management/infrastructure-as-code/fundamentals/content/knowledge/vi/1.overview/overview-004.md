# Lợi ích của quản lý phiên bản, xem xét và tái tạo hạ tầng

Infrastructure as Code (IaC) mô tả hạ tầng bằng các tệp cấu hình có thể đọc, kiểm tra và thực thi. Thay vì tạo máy chủ, mạng hay quyền truy cập bằng những thao tác thủ công khó lặp lại, nhóm kỹ thuật khai báo trạng thái mong muốn trong mã và dùng công cụ IaC để đưa môi trường thực tế về trạng thái đó.

Khi mã IaC được quản lý bằng hệ thống phiên bản, mọi thay đổi được xem xét trước khi áp dụng và môi trường có thể được dựng lại từ cấu hình đã kiểm soát, hạ tầng trở nên dễ hiểu, dễ cộng tác và đáng tin cậy hơn. Ba thực hành này bổ trợ cho nhau: quản lý phiên bản lưu lại lịch sử, xem xét thay đổi giúp phát hiện rủi ro, còn tái tạo hạ tầng biến cấu hình đã kiểm chứng thành môi trường có thể triển khai lặp lại.

## 1. Quản lý phiên bản giúp kiểm soát lịch sử hạ tầng

Hệ thống quản lý phiên bản như Git lưu lại các lần thay đổi mã IaC theo từng commit. Mỗi commit có thể cho biết ai thay đổi, thay đổi vào lúc nào và mục đích của thay đổi là gì. Nhờ đó, cấu hình hạ tầng có lịch sử rõ ràng thay vì phụ thuộc vào ghi chú cá nhân hoặc trí nhớ của người vận hành.

Các lợi ích chính gồm:

- **Theo dõi nguyên nhân thay đổi:** Khi một dịch vụ mất kết nối hoặc chi phí tăng bất thường, nhóm có thể xem lại những commit gần thời điểm sự cố để tìm thay đổi liên quan.
- **So sánh trạng thái:** Git diff cho thấy chính xác dòng cấu hình nào được thêm, sửa hoặc xóa. Người rà soát có thể nhận ra một thay đổi nhỏ trong mã nhưng ảnh hưởng lớn đến tài nguyên.
- **Cộng tác có trật tự:** Mỗi người có thể làm việc trên nhánh riêng, sau đó gửi pull request hoặc merge request để thảo luận và tích hợp thay đổi.
- **Khôi phục thay đổi cấu hình:** Nếu một commit gây ra vấn đề, nhóm có thể revert commit và tạo kế hoạch triển khai lại. Việc revert mã không tự động khôi phục dữ liệu hoặc đảo ngược mọi tác động đã xảy ra, vì vậy vẫn phải xem xét kế hoạch trước khi áp dụng.
- **Tái sử dụng cấu hình đã biết:** Nhóm có thể dùng lại phiên bản mã đã được kiểm chứng để dựng môi trường thử nghiệm, môi trường mới hoặc môi trường thay thế.

Nên commit các thành phần cần thiết để hiểu và tái tạo cấu hình, chẳng hạn mã IaC, định nghĩa module, tệp biến không chứa bí mật, chính sách kiểm tra và tài liệu vận hành. Với Terraform, tệp `.terraform.lock.hcl` thường được đưa vào Git để cố định lựa chọn phiên bản provider đã được kiểm tra.

Không nên commit tệp state, thông tin xác thực, khóa riêng, token hay giá trị bí mật. Tệp state có thể chứa dữ liệu nhạy cảm ngay cả khi biến tương ứng được khai báo `sensitive`. State cần được lưu ở backend phù hợp, có kiểm soát truy cập, mã hóa và cơ chế sao lưu.

## 2. Xem xét thay đổi trước khi áp dụng giúp giảm rủi ro

Một thay đổi IaC có thể tạo tài nguyên mới, cập nhật cấu hình, thay thế máy chủ, mở cổng mạng hoặc xóa tài nguyên đang chứa dữ liệu. Vì vậy, đọc diff của mã nguồn là cần thiết nhưng chưa đủ. Nhóm cần xem cả kế hoạch mà công cụ IaC dự kiến thực hiện trên môi trường cụ thể.

Quy trình xem xét thường diễn ra như sau:

1. Người thực hiện tạo nhánh và commit thay đổi có phạm vi rõ ràng.
2. Pull request hiển thị diff để người khác kiểm tra ý định, cách tổ chức mã và ảnh hưởng đến các thành phần liên quan.
3. Pipeline chạy định dạng, kiểm tra cú pháp, kiểm thử và tạo execution plan từ cấu hình cùng state của môi trường đích.
4. Người rà soát kiểm tra kế hoạch, yêu cầu điều chỉnh nếu cần và phê duyệt theo quy trình của nhóm.
5. Pipeline triển khai kế hoạch đã được chấp thuận bằng danh tính có quyền hạn phù hợp.

```mermaid
flowchart TD
    A[Thay đổi mã IaC] --> B[Commit và tạo pull request]
    B --> C[Kiểm tra định dạng và tính hợp lệ]
    C --> D[Tạo execution plan]
    D --> E[Rà soát diff và plan]
    E -->|Cần sửa| A
    E -->|Được duyệt| F[Apply bằng pipeline có kiểm soát]
    F --> G[Kiểm tra kết quả và ghi nhận]
```

Khi đọc diff và execution plan, cần chú ý:

- **Phạm vi tác động:** Những tài nguyên nào được tạo, cập nhật, thay thế hoặc xóa? Thay đổi có lan sang môi trường khác hay module dùng chung không?
- **Tác động đến dữ liệu và tính sẵn sàng:** Việc thay thế cơ sở dữ liệu, đĩa lưu trữ, địa chỉ IP hoặc cụm máy có làm gián đoạn dịch vụ hay mất dữ liệu không?
- **Phụ thuộc và thứ tự:** Tài nguyên phụ thuộc đã được khai báo đúng chưa? Một thay đổi có làm sai thứ tự khởi tạo hoặc phá vỡ kết nối giữa các thành phần không?
- **Bảo mật và quyền hạn:** Quy tắc firewall, quyền IAM, tài khoản dịch vụ và đường truy cập mới có tuân theo nguyên tắc quyền tối thiểu không?
- **Chi phí và giới hạn:** Kế hoạch có tăng số lượng tài nguyên, chuyển sang loại máy đắt hơn hoặc vượt quota của nhà cung cấp không?
- **Sai lệch cấu hình:** Kế hoạch có phát hiện khác biệt giữa cấu hình khai báo, state và hạ tầng thực tế không? Khác biệt đó có chủ đích hay là dấu hiệu của thao tác ngoài quy trình?
- **Phiên bản phụ thuộc:** Provider, module và công cụ có được cố định hoặc giới hạn phiên bản phù hợp để giảm thay đổi ngoài dự kiến không?

Execution plan phản ánh cấu hình, state và môi trường tại thời điểm tạo kế hoạch. Nếu cấu hình hoặc state thay đổi trước khi triển khai, kế hoạch cũ có thể không còn phù hợp. Pipeline nên gắn kế hoạch với commit và môi trường cụ thể, kiểm tra tính hợp lệ trước khi apply, đồng thời tạo lại plan khi có thay đổi làm nó lỗi thời.

## 3. Tái tạo hạ tầng giúp môi trường nhất quán

Tái tạo hạ tầng là khả năng dùng mã IaC và các phụ thuộc đã xác định để xây dựng lại một môi trường theo trạng thái mong muốn. Điều này hữu ích trong nhiều tình huống:

- **Tạo môi trường mới:** Dựng môi trường phát triển, kiểm thử hoặc staging với cấu trúc gần giống production.
- **Khôi phục sau sự cố:** Tạo lại các thành phần hạ tầng khi máy chủ hoặc vùng triển khai gặp sự cố, dựa trên cấu hình và dữ liệu sao lưu còn sử dụng được.
- **Mở rộng hệ thống:** Dùng lại module và cấu hình đã kiểm chứng để triển khai thêm môi trường hoặc vùng mới.
- **Onboarding thành viên:** Thành viên mới có thể đọc mã, hiểu cách các tài nguyên liên kết và dựng môi trường được cấp quyền mà không phải làm theo một chuỗi thao tác thủ công dài.
- **Kiểm thử thay đổi:** Tạo môi trường tạm thời để kiểm tra thay đổi trước khi triển khai lên môi trường dùng chung.

Khả năng tái tạo phụ thuộc vào việc quản lý đầy đủ các đầu vào. Mã nguồn cần xác định rõ phiên bản provider và module, biến theo môi trường, phụ thuộc giữa tài nguyên và những điều kiện cần có từ bên ngoài. Các điều kiện đó có thể gồm tài khoản cloud, quyền IAM, quota, DNS, chứng chỉ, image, gói phần mềm và dịch vụ bên thứ ba.

Ví dụ, một cấu trúc thư mục có thể tách module dùng chung khỏi cấu hình của từng môi trường:

```text
infra/
  modules/
    network/
    compute/
    database/
  environments/
    dev/
      main.tf
      variables.tf
      terraform.tfvars.example
    staging/
      main.tf
      variables.tf
    production/
      main.tf
      variables.tf
  policies/
  tests/
  README.md
```

Module mô tả thành phần có thể tái sử dụng; thư mục môi trường kết hợp các module đó với giá trị cấu hình riêng. Ví dụ, dev có thể dùng máy nhỏ và ít bản sao, trong khi production cần nhiều bản sao, chính sách mạng chặt hơn và cấu hình sao lưu riêng. Cấu trúc chung giúp tránh sao chép mã, còn cấu hình riêng giúp mỗi môi trường đáp ứng đúng yêu cầu của nó.

Tuy nhiên, **tái tạo hạ tầng không đồng nghĩa tự động tái tạo toàn bộ dữ liệu và trạng thái nghiệp vụ**. Mã IaC có thể dựng lại máy chủ, mạng và dịch vụ lưu trữ, nhưng dữ liệu trong cơ sở dữ liệu cần quy trình sao lưu và phục hồi riêng. Một số tài nguyên còn phụ thuộc vào định danh, địa chỉ hoặc dịch vụ bên ngoài không thể tái tạo giống hệt. Vì vậy, kế hoạch khôi phục phải bao gồm cả mã, state, bí mật, dữ liệu sao lưu và các bước xác minh sau triển khai.

## 4. Quản lý state và phát hiện drift để giữ cấu hình đáng tin cậy

Với các công cụ IaC có state, cần phân biệt ba khái niệm:

- **Cấu hình khai báo:** Mô tả trạng thái mà nhóm mong muốn đạt được.
- **State:** Lưu thông tin mà công cụ dùng để liên kết các khai báo trong mã với tài nguyên đã quản lý, cùng những thuộc tính cần thiết cho lần chạy tiếp theo.
- **Hạ tầng thực tế:** Những tài nguyên và cấu hình đang tồn tại trên nền tảng triển khai.

Khi ai đó thay đổi tài nguyên trực tiếp trên giao diện cloud hoặc qua một công cụ khác, hạ tầng thực tế có thể khác với mã và state. Sự khác biệt này được gọi là *configuration drift* (sai lệch cấu hình). Drift cũng có thể xuất hiện do thay đổi ngoài ý muốn, cập nhật thủ công trong lúc xử lý sự cố hoặc một hệ thống tự động khác điều chỉnh tài nguyên.

Để quản lý state an toàn, nhóm nên:

- Lưu state trong backend dùng chung có xác thực, phân quyền và mã hóa phù hợp.
- Bật cơ chế khóa state nếu backend hỗ trợ để tránh nhiều tiến trình đồng thời ghi đè trạng thái.
- Sao lưu state và xác định quy trình phục hồi; chỉ người có trách nhiệm mới được thực hiện thao tác sửa hoặc thay thế state.
- Không đưa state vào Git hay chia sẻ qua kênh không được bảo vệ.
- Kiểm tra drift định kỳ hoặc trước các thay đổi quan trọng; xác minh nguyên nhân trước khi quyết định cập nhật mã hay đưa hạ tầng về cấu hình đã khai báo.

Không phải mọi drift đều nên bị xóa ngay. Một thay đổi thủ công có thể là biện pháp khẩn cấp đã được chấp thuận nhưng chưa cập nhật vào mã. Nhóm cần xác nhận thay đổi đó có được giữ lại hay không, sau đó phản ánh quyết định vào cấu hình và quy trình. Việc áp dụng plan mà chưa hiểu nguyên nhân drift có thể làm mất một thay đổi cần thiết hoặc gây gián đoạn dịch vụ.

## 5. Kiểm thử và tự động hóa để bảo vệ quy trình

Quản lý phiên bản và review sẽ hiệu quả hơn khi đi cùng các bước kiểm tra tự động. Một pipeline IaC có thể thực hiện nhiều lớp kiểm tra:

| Lớp kiểm tra | Mục đích | Ví dụ |
|---|---|---|
| Định dạng và chất lượng mã | Giữ mã nhất quán, dễ đọc | `terraform fmt -check`, lint |
| Kiểm tra cấu hình | Phát hiện lỗi cú pháp và cấu hình không hợp lệ | `terraform init`, `terraform validate` |
| Kiểm thử module | Kiểm tra đầu vào, đầu ra và hành vi mong đợi | Unit test, kiểm thử module trong môi trường tạm |
| Kiểm tra chính sách | Ngăn cấu hình vi phạm quy định | Chặn storage công khai, yêu cầu mã hóa, giới hạn vùng triển khai |
| Kế hoạch thay đổi | Cho biết tác động dự kiến lên môi trường | `terraform plan` |
| Kiểm tra sau triển khai | Xác nhận dịch vụ hoạt động đúng | Health check, kiểm tra kết nối và quan sát metric |

Các bước chạy tự động cần sử dụng quyền tối thiểu. Pipeline tạo plan có thể chỉ cần quyền đọc và quyền truy vấn phù hợp; bước apply cần quyền thay đổi tài nguyên và nên được bảo vệ bằng phê duyệt, giới hạn môi trường hoặc quy tắc nhánh. Có thể dùng danh tính ngắn hạn do nền tảng CI/CD cấp thay cho khóa truy cập dài hạn.

Bí mật như mật khẩu, token và khóa riêng cần lấy từ secret manager hoặc kho bí mật của CI/CD tại thời điểm chạy. Mã nguồn chỉ nên tham chiếu đến tên hoặc đường dẫn bí mật. Không ghi giá trị bí mật vào tệp `.tfvars` được commit, log pipeline, đầu ra plan được chia sẻ công khai hay thông báo pull request. Đánh dấu biến là `sensitive` giúp hạn chế hiển thị trong một số đầu ra, nhưng không thay thế việc bảo vệ state và quyền truy cập.

## 6. Ví dụ quy trình làm việc với một thay đổi IaC

Giả sử nhóm cần thêm một subnet riêng cho dịch vụ ứng dụng. Người thực hiện có thể:

```bash
# Tạo nhánh cho thay đổi có phạm vi cụ thể
git switch -c feat/add-private-subnet

# Chỉnh sửa module hoặc cấu hình môi trường, sau đó kiểm tra diff
git diff --check
git diff

# Kiểm tra cấu hình Terraform
terraform fmt -check -recursive
terraform init
terraform validate

# Tạo kế hoạch và xem tác động dự kiến
terraform plan -out=tfplan
terraform show tfplan
```

Sau đó, người thực hiện commit mã và mở pull request. Người rà soát kiểm tra diff, plan, chính sách mạng, phạm vi địa chỉ IP, kết nối định tuyến và ảnh hưởng đến tài nguyên hiện có. Nếu được chấp thuận, pipeline triển khai đúng thay đổi đã kiểm tra trong môi trường mục tiêu, ghi nhận kết quả và chạy health check.

Các lệnh trên minh họa một quy trình Terraform cơ bản; tham số backend, workspace, xác thực và cách chuyển plan giữa các job phải được cấu hình theo nền tảng của nhóm. Tệp `tfplan` là artifact triển khai có thể chứa thông tin nhạy cảm, vì vậy không nên commit vào Git hoặc lưu ở nơi mọi người đều truy cập được. Nếu state thay đổi khiến plan không còn hợp lệ, cần tạo và rà soát plan mới.

## 7. Những nguyên tắc cần duy trì

Để nhận được lợi ích lâu dài, nhóm nên duy trì các nguyên tắc sau:

1. **Mọi thay đổi có thể quản lý bằng mã đều đi qua hệ thống phiên bản.** Hạn chế thao tác thủ công; nếu có ngoại lệ khẩn cấp, ghi nhận và đồng bộ lại mã sau đó.
2. **Commit nhỏ và có ý nghĩa.** Mỗi thay đổi nên giải thích được mục đích, phạm vi và tác động dự kiến.
3. **Review cả mã lẫn plan.** Diff cho biết người viết muốn thay đổi gì; plan cho biết công cụ dự kiến thực hiện gì trên môi trường hiện tại.
4. **Tách cấu hình theo môi trường và tái sử dụng module.** Tránh sao chép toàn bộ mã giữa dev, staging và production.
5. **Bảo vệ state và bí mật.** Dùng backend an toàn, phân quyền, khóa state, sao lưu và secret manager.
6. **Kiểm thử trước khi triển khai.** Tự động hóa kiểm tra định dạng, tính hợp lệ, chính sách và hành vi của module.
7. **Xác minh sau khi áp dụng.** Kiểm tra trạng thái tài nguyên và hoạt động của dịch vụ, đồng thời theo dõi drift theo chu kỳ.
8. **Chuẩn bị khả năng phục hồi.** Có phiên bản mã đã biết, state có thể phục hồi, dữ liệu sao lưu và hướng dẫn dựng lại môi trường.

Quản lý phiên bản tạo ra lịch sử có thể truy vết; xem xét thay đổi giúp nhóm hiểu tác động trước khi triển khai; còn mã IaC được tổ chức tốt cùng state và phụ thuộc được quản lý cho phép tái tạo môi trường một cách nhất quán. Kết hợp ba thực hành này giúp hạ tầng dễ cộng tác, dễ kiểm toán, dễ kiểm thử và có khả năng phục hồi tốt hơn khi hệ thống hoặc yêu cầu thay đổi.
