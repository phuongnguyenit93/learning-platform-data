# Vai trò của IaC trong chu trình phát triển và vận hành phần mềm

Infrastructure as Code (IaC, hạ tầng dưới dạng mã) là cách mô tả và quản lý hạ tầng bằng các tệp cấu hình có thể đọc, kiểm soát phiên bản, rà soát và thực thi tự động. Thay vì tạo máy chủ, mạng, cơ sở dữ liệu hay quyền truy cập bằng các thao tác thủ công trên giao diện quản trị, nhóm phát triển mô tả trạng thái hạ tầng mong muốn trong mã. Công cụ IaC đối chiếu mô tả đó với môi trường thực tế rồi tạo kế hoạch thay đổi để đưa môi trường về trạng thái đã khai báo.

Trong chu trình phát triển và vận hành phần mềm, IaC tạo ra một cách làm thống nhất để xây dựng, kiểm thử, triển khai, mở rộng, khôi phục và thu hồi môi trường. Giá trị của IaC nằm ở việc biến các quyết định về hạ tầng thành phần có thể xem xét và lặp lại của quy trình phát triển phần mềm, đồng thời giúp nhóm vận hành kiểm soát thay đổi trong suốt vòng đời hệ thống.

## 1. Vấn đề IaC giải quyết trong phát triển và vận hành

Khi hạ tầng được tạo thủ công, kết quả thường phụ thuộc vào người thực hiện, tài liệu hướng dẫn và trạng thái của từng môi trường. Một máy chủ thử nghiệm có thể được cấu hình khác máy chủ sản xuất vì một bước bị bỏ sót; một quy tắc tường lửa có thể chỉ được thêm trên giao diện quản trị mà không được ghi lại; hoặc một nhóm không thể tái tạo môi trường sau khi nhân sự phụ trách rời dự án.

Những khác biệt này gây ra một số vấn đề phổ biến:

- **Môi trường thiếu nhất quán:** máy phát triển, kiểm thử, staging và production có cấu hình khác nhau ngoài dự kiến. Lỗi chỉ xuất hiện ở một môi trường trở nên khó tái hiện.
- **Thay đổi khó kiểm soát:** người khác khó biết tài nguyên nào được tạo, vì sao cấu hình thay đổi và ai đã thực hiện thay đổi đó.
- **Khôi phục chậm:** khi cần dựng lại môi trường, nhóm phải tìm tài liệu, thao tác lại và xác minh từng bước.
- **Phụ thuộc vào tri thức cá nhân:** quy trình nằm trong kinh nghiệm của một vài người thay vì được thể hiện trong tài liệu và mã nguồn chung.
- **Sai lệch cấu hình tích lũy:** thao tác trực tiếp trên môi trường có thể làm trạng thái thực tế khác với cấu hình mà nhóm đang quản lý.

IaC xử lý các vấn đề này bằng cách lưu mô tả hạ tầng cùng mã ứng dụng trong quy trình quản lý thay đổi. Một thay đổi về mạng, máy chủ, cơ sở dữ liệu hay quyền truy cập có thể được tạo thành một thay đổi mã, đưa vào review, kiểm thử và triển khai theo quy trình đã định.

IaC không tự động làm cho mọi cấu hình trở nên đúng hoặc an toàn. Chất lượng vẫn phụ thuộc vào thiết kế, kiểm tra, quyền thực thi và cách nhóm rà soát kế hoạch thay đổi. IaC cung cấp cơ chế để những quyết định đó có thể được xem xét và thực hiện nhất quán.

## 2. IaC tham gia vào những giai đoạn nào của vòng đời phần mềm?

IaC có ích từ lúc xác định yêu cầu hạ tầng cho đến khi hệ thống ngừng hoạt động. Mỗi giai đoạn sử dụng cùng mô tả hạ tầng nhưng đặt ra câu hỏi khác nhau.

| Giai đoạn | Vai trò của IaC | Kết quả mong đợi |
|---|---|---|
| Phân tích yêu cầu và thiết kế | Mô hình hóa tài nguyên, mạng, lưu trữ, quyền truy cập, khả năng mở rộng và các phụ thuộc cần thiết cho ứng dụng | Thiết kế hạ tầng rõ ràng, có thể thảo luận và kiểm tra |
| Phát triển | Dựng môi trường cục bộ, môi trường dùng chung hoặc môi trường phát triển theo cấu hình đã khai báo | Nhà phát triển có môi trường gần với cấu hình dự kiến |
| Kiểm thử | Tạo môi trường kiểm thử hoặc môi trường tạm thời với cấu hình có thể lặp lại | Kết quả kiểm thử ít bị ảnh hưởng bởi khác biệt hạ tầng |
| Tích hợp và triển khai liên tục | Kiểm tra mã IaC, tạo kế hoạch thay đổi và áp dụng thay đổi qua pipeline có kiểm soát | Hạ tầng được thay đổi theo quy trình có thể truy vết |
| Vận hành | Theo dõi sai lệch, điều chỉnh dung lượng, cập nhật cấu hình và quyền truy cập | Môi trường tiếp tục phù hợp với yêu cầu hiện tại |
| Khôi phục và kết thúc dịch vụ | Tái tạo tài nguyên cần thiết hoặc thu hồi tài nguyên không còn sử dụng | Khả năng phục hồi tốt hơn và giảm tài nguyên bị bỏ quên |

### 2.1. Phân tích yêu cầu và thiết kế hạ tầng

Yêu cầu của ứng dụng cần được chuyển thành yêu cầu hạ tầng cụ thể. Ví dụ, một dịch vụ web có thể cần vùng mạng riêng, bộ cân bằng tải, một nhóm máy chủ ứng dụng, cơ sở dữ liệu, nơi lưu trữ tệp và các chính sách truy cập. Mô tả IaC giúp nhóm biểu diễn những thành phần đó, mối quan hệ giữa chúng và các tham số thay đổi theo môi trường.

Ở giai đoạn này, mã IaC hỗ trợ trao đổi giữa nhà phát triển, kiến trúc sư và nhóm vận hành. Người review có thể nhận ra ứng dụng đang mở cổng nào, tài nguyên có được đặt trong mạng phù hợp hay quyền truy cập có quá rộng hay không trước khi tài nguyên được tạo.

### 2.2. Phát triển và kiểm thử

Mỗi nhóm có thể dùng cùng cấu trúc IaC để tạo môi trường phát triển, kiểm thử và staging. Các giá trị như kích thước máy chủ, tên miền, số bản sao hoặc thông tin kết nối có thể được cung cấp theo từng môi trường, trong khi cấu trúc chung được tái sử dụng.

Điều này giảm tình trạng “chạy được trên máy tôi” do môi trường được tạo theo các bước khác nhau. Khi một lỗi phụ thuộc vào cấu hình mạng hoặc phiên bản dịch vụ, nhóm có thể dựng lại môi trường tương đương để điều tra.

Với các bài kiểm thử tích hợp, pipeline có thể tạo một môi trường tạm thời, triển khai ứng dụng, chạy kiểm thử rồi thu hồi tài nguyên sau khi hoàn tất. Cách làm này hữu ích khi nhiều nhánh phát triển cần môi trường độc lập, nhưng cần giới hạn thời gian tồn tại và chi phí để tránh tài nguyên tạm thời bị bỏ quên.

### 2.3. Triển khai và thay đổi hạ tầng

Trong quy trình CI/CD, mã IaC có thể được kiểm tra cùng mã ứng dụng. Khi có pull request thay đổi hạ tầng, pipeline định dạng và xác thực cấu hình, chạy các kiểm tra bảo mật hoặc chính sách, rồi tạo kế hoạch để người review hiểu tài nguyên nào sẽ được thêm, sửa, thay thế hoặc xóa.

Sau khi kế hoạch được chấp thuận, một pipeline có quyền phù hợp sẽ áp dụng thay đổi. Cơ chế này giúp thay đổi hạ tầng có cùng dấu vết review và lịch sử như thay đổi mã nguồn khác. Nhóm cũng có thể liên kết một lần triển khai với commit, người phê duyệt và kết quả pipeline tương ứng.

### 2.4. Vận hành, mở rộng và bảo trì

Sau khi ứng dụng chạy, nhu cầu về hạ tầng vẫn thay đổi. Lưu lượng tăng có thể đòi hỏi thêm bản sao dịch vụ; yêu cầu bảo mật có thể cần thay đổi chính sách mạng; một dịch vụ có thể cần nâng cấp loại máy chủ hoặc cấu hình lưu trữ.

IaC giúp ghi những điều chỉnh đó vào mã và áp dụng theo cùng quy trình kiểm soát. Nhóm có thể xem lại lịch sử để hiểu vì sao một cấu hình được chọn và có thể so sánh cấu hình hiện tại với cấu hình mong muốn.

### 2.5. Khôi phục và kết thúc dịch vụ

Nếu một môi trường bị mất hoặc cần tạo lại ở khu vực khác, mã IaC giúp tái tạo các tài nguyên hạ tầng đã khai báo. Đây là nền tảng hữu ích cho kế hoạch khôi phục sau sự cố và cho việc tạo môi trường thay thế.

Tuy nhiên, tái tạo hạ tầng không đồng nghĩa với khôi phục dữ liệu. Cơ sở dữ liệu, tệp tải lên, khóa mã hóa và các dữ liệu bền vững vẫn cần chiến lược sao lưu, phục hồi và kiểm tra riêng. Khi dịch vụ kết thúc, IaC cũng giúp xác định và thu hồi tài nguyên, nhưng nhóm phải kiểm tra kỹ tác động đến dữ liệu, hệ thống dùng chung và các phụ thuộc trước khi xóa.

## 3. IaC biến hạ tầng thành một phần của quy trình quản lý mã nguồn

Một lợi ích quan trọng của IaC là đưa thay đổi hạ tầng vào quy trình quản lý mã nguồn. Mỗi thay đổi có thể được lưu trong Git, so sánh với phiên bản trước, gắn với một yêu cầu công việc và được review trước khi áp dụng.

Ví dụ dưới đây dùng cú pháp Terraform để minh họa việc khai báo một máy chủ ứng dụng. Giả sử nhà cung cấp và các biến đầu vào đã được cấu hình riêng:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "${var.environment}-app"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Đoạn mã mô tả một tài nguyên máy chủ và một số thuộc tính cần thiết. Khi nhóm muốn đổi loại máy chủ hoặc chuyển sang mạng con khác, thay đổi được ghi vào mã. Người review có thể xem nội dung thay đổi và kế hoạch mà công cụ tạo ra trước khi nhóm áp dụng.

Cách tổ chức này tạo ra một số khả năng:

- **Lịch sử thay đổi:** nhóm biết cấu hình đã thay đổi qua những commit nào và có thể truy lại lý do thay đổi.
- **Review trước khi thực thi:** thay đổi về quyền, mạng, lưu trữ hoặc tài nguyên có thể được xem xét trước khi tác động đến môi trường.
- **Tái sử dụng:** các thành phần chung có thể được đóng gói thành module hoặc mẫu cấu hình để nhiều dịch vụ dùng lại.
- **Khôi phục phiên bản cấu hình:** nhóm có thể quay lại phiên bản mã trước đó và lập kế hoạch điều chỉnh nếu một thay đổi gây sự cố. Việc quay lại mã không tự động khôi phục dữ liệu hoặc bảo đảm mọi thay đổi hạ tầng có thể đảo ngược.
- **Truy vết:** mã, kế hoạch, lần áp dụng và kết quả vận hành có thể được liên kết với nhau.

IaC thường được triển khai theo mô hình khai báo (declarative): người viết mô tả trạng thái mong muốn, còn công cụ xác định các thao tác cần thực hiện để đạt trạng thái đó. Một số công cụ hoặc bước tự động hóa có thể dùng mô hình mệnh lệnh (imperative), trong đó người viết chỉ rõ chuỗi thao tác. Hai cách tiếp cận có thể cùng xuất hiện trong một hệ thống; nhóm cần xác định rõ phần nào là nguồn mô tả trạng thái và phần nào là hành động hỗ trợ.

## 4. Quản lý phụ thuộc, state và sai lệch cấu hình

Mã IaC mô tả tài nguyên, nhưng công cụ cần biết tài nguyên được quản lý tương ứng với đối tượng nào trong môi trường thực tế. Nhiều công cụ dùng một cơ chế state để lưu ánh xạ giữa định danh tài nguyên trong mã với định danh do nền tảng hạ tầng cấp, cùng một số thuộc tính cần thiết để xác định trạng thái.

State có vai trò quan trọng trong việc lập kế hoạch thay đổi. Nếu state bị mất, cũ hoặc bị nhiều tiến trình cập nhật đồng thời, công cụ có thể không hiểu đúng tài nguyên đang tồn tại. Vì vậy, nhóm cần lưu state ở nơi có kiểm soát truy cập, có cơ chế mã hóa và khóa khi cập nhật đồng thời. State cũng có thể chứa dữ liệu nhạy cảm tùy theo tài nguyên và công cụ, nên cần được bảo vệ như một dữ liệu quan trọng.

Các tài nguyên thường phụ thuộc lẫn nhau. Chẳng hạn, máy chủ ứng dụng cần mạng con; bộ cân bằng tải cần nhóm đích; ứng dụng cần thông tin kết nối đến cơ sở dữ liệu. Công cụ IaC có thể xây dựng đồ thị phụ thuộc từ các tham chiếu trong mã để xác định thứ tự tạo, cập nhật và xóa. Việc khai báo phụ thuộc rõ ràng giúp tránh dựa vào thứ tự thủ công hoặc giả định không được ghi lại.

**Sai lệch cấu hình (configuration drift)** xảy ra khi hạ tầng thực tế khác với trạng thái được mô tả hoặc quản lý trong IaC. Sai lệch có thể xuất hiện khi một người thay đổi tài nguyên trực tiếp trên giao diện quản trị, khi một hệ thống khác tự điều chỉnh tài nguyên, hoặc khi mã IaC không được cập nhật sau một quyết định vận hành.

Khi phát hiện sai lệch, nhóm cần xác định trạng thái thực tế nào là có chủ đích:

1. Nếu thay đổi ngoài IaC là hợp lệ, cập nhật mã để phản ánh trạng thái mong muốn rồi tạo kế hoạch mới.
2. Nếu thay đổi ngoài IaC là không được phép, xem xét kế hoạch đưa môi trường trở lại trạng thái đã khai báo.
3. Nếu chưa rõ nguồn gốc hoặc tác động, điều tra trước khi áp dụng bất kỳ thao tác sửa đổi nào.

Không nên tự động chấp nhận mọi thay đổi thực tế hoặc tự động ghi đè mọi khác biệt. Một kế hoạch có thể đề xuất thay thế hoặc xóa tài nguyên, và thao tác đó có thể ảnh hưởng đến dịch vụ hoặc dữ liệu. Người phụ trách cần đọc kỹ kế hoạch, đặc biệt với cơ sở dữ liệu, lưu trữ bền vững, mạng dùng chung và tài nguyên production.

## 5. Kết hợp IaC với CI/CD để thay đổi có kiểm soát

Pipeline CI/CD giúp chuẩn hóa cách kiểm tra và áp dụng mã IaC. Một quy trình thường có các bước sau:

```mermaid
flowchart TD
    A["Thay đổi mã IaC"] --> B["Pull request và review"]
    B --> C["Định dạng, lint và xác thực"]
    C --> D["Kiểm tra bảo mật và chính sách"]
    D --> E["Tạo kế hoạch thay đổi"]
    E --> F["Đánh giá tác động và phê duyệt"]
    F --> G["Áp dụng vào môi trường"]
    G --> H["Kiểm tra sau triển khai"]
    H --> I["Quan sát và phát hiện sai lệch"]
    I --> A
```

Các bước cụ thể phụ thuộc vào công cụ và mức độ quan trọng của môi trường, nhưng pipeline nên giúp trả lời được ba câu hỏi: mã có hợp lệ không, thay đổi sẽ tác động đến những gì, và ai hoặc quy trình nào được phép áp dụng thay đổi.

Một quy trình có thể bao gồm:

- Kiểm tra định dạng và cú pháp để phát hiện lỗi sớm.
- Xác thực cấu hình, phiên bản module và nhà cung cấp.
- Quét cấu hình để tìm quyền quá rộng, cổng mạng không cần thiết, mã hóa bị thiếu hoặc mẫu cấu hình không an toàn.
- Kiểm tra chính sách, chẳng hạn chỉ cho phép loại tài nguyên, khu vực hoặc cấu hình đáp ứng tiêu chuẩn của tổ chức.
- Tạo kế hoạch thay đổi và lưu kết quả ở nơi có kiểm soát truy cập.
- Yêu cầu review hoặc phê duyệt bổ sung với môi trường production và thao tác có tác động lớn.
- Áp dụng đúng kế hoạch đã được xem xét, sau đó chạy kiểm tra sức khỏe hoặc kiểm thử smoke test.

Trong Terraform, một chuỗi lệnh minh họa cho phần kiểm tra và triển khai có thể là:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

Các lệnh này giả định thư mục làm việc, backend, biến đầu vào và thông tin xác thực đã được cấu hình. Pipeline thực tế cần bảo vệ tệp kế hoạch vì nó có thể chứa thông tin nhạy cảm, đồng thời bảo đảm lệnh apply sử dụng đúng kế hoạch đã được review. Nếu mã hoặc đầu vào thay đổi sau khi tạo kế hoạch, nhóm cần tạo và xem xét kế hoạch mới.

Quyền thực thi pipeline cũng cần được giới hạn. Nên cấp quyền tối thiểu cần thiết cho từng môi trường, dùng thông tin xác thực ngắn hạn nếu nền tảng hỗ trợ, và yêu cầu phê duyệt phù hợp trước khi thay đổi tài nguyên quan trọng. Khóa state và cơ chế tuần tự hóa giúp tránh nhiều pipeline cùng cập nhật một phạm vi state gây xung đột.

## 6. Bảo mật và quản lý bí mật trong IaC

Vì IaC có thể tạo tài nguyên và cấp quyền truy cập, mã IaC là một phần của bề mặt bảo mật hệ thống. Một cấu hình sai có thể mở dịch vụ ra Internet, cấp quyền quá rộng hoặc tạo tài nguyên không đáp ứng yêu cầu mã hóa.

Nhóm nên đưa yêu cầu bảo mật vào cả thiết kế và pipeline:

- Áp dụng nguyên tắc quyền tối thiểu cho tài khoản và vai trò mà công cụ IaC sử dụng.
- Khai báo rõ quy tắc mạng, mã hóa, ghi log và chính sách truy cập cần thiết.
- Dùng công cụ quét cấu hình và chính sách tự động để phát hiện mẫu nguy hiểm trước khi áp dụng.
- Tách quyền và dữ liệu cấu hình giữa môi trường phát triển, kiểm thử và production.
- Kiểm soát quyền đọc, ghi và khôi phục state; mã hóa state khi lưu trữ và khi truyền nếu backend hỗ trợ.
- Ghi nhận ai đã tạo kế hoạch, ai phê duyệt và pipeline nào đã áp dụng thay đổi.

Mật khẩu, token, khóa riêng và các bí mật khác không nên được ghi trực tiếp vào mã nguồn hoặc commit vào hệ thống quản lý phiên bản. Nhóm nên lấy bí mật từ secret manager hoặc cơ chế cấp phát bí mật của pipeline tại thời điểm thực thi. Cần lưu ý rằng đánh dấu một biến là nhạy cảm hoặc ẩn giá trị trong đầu ra không có nghĩa giá trị đó chắc chắn không xuất hiện trong state, log hoặc tệp kế hoạch. Các nơi lưu trữ này đều cần được bảo vệ và có chính sách lưu giữ phù hợp.

## 7. IaC tạo vòng phản hồi giữa vận hành và phát triển

IaC phát huy tác dụng khi thông tin từ vận hành quay trở lại quá trình phát triển. Số liệu sử dụng tài nguyên, cảnh báo hiệu năng, sự cố và yêu cầu bảo mật có thể dẫn đến thay đổi trong mô tả hạ tầng.

Ví dụ, quan sát cho thấy dịch vụ thường xuyên thiếu CPU vào giờ cao điểm. Nhóm có thể đánh giá lại kích thước máy chủ, số bản sao hoặc chính sách tự động mở rộng, cập nhật mã IaC, kiểm tra kế hoạch rồi triển khai. Sau đó, nhóm quan sát lại hệ thống để xác định thay đổi có cải thiện tình hình hay không.

Vòng phản hồi này tạo thành chu trình liên tục:

1. **Mô tả:** ghi trạng thái hạ tầng mong muốn trong mã.
2. **Kiểm tra:** xác thực cấu hình, chính sách, phụ thuộc và kế hoạch thay đổi.
3. **Áp dụng:** triển khai thay đổi qua quy trình có quyền hạn phù hợp.
4. **Quan sát:** theo dõi tính sẵn sàng, hiệu năng, chi phí và cảnh báo bảo mật.
5. **Điều chỉnh:** chuyển các quyết định vận hành thành thay đổi mã có thể review và lặp lại.

Nhờ vậy, nhóm phát triển và vận hành có chung cơ sở để trao đổi về hạ tầng. Các quyết định quan trọng được thể hiện trong mã và lịch sử thay đổi, giúp việc bàn giao, kiểm toán và cải tiến hệ thống rõ ràng hơn.

## 8. Giới hạn và điều kiện để IaC phát huy hiệu quả

IaC không thay thế mọi hoạt động quản trị hạ tầng. Một số hệ thống cũ, tài nguyên do nhà cung cấp quản lý hoặc thành phần có vòng đời đặc biệt có thể chưa được hỗ trợ đầy đủ bởi công cụ. Có trường hợp cần thao tác thủ công hoặc dùng API riêng; khi đó nhóm phải ghi nhận thay đổi, người chịu trách nhiệm và cách đồng bộ lại mô tả IaC.

Việc quản lý hạ tầng bằng mã cũng tạo ra yêu cầu mới. Mã có thể sai, module dùng chung có thể lan truyền lỗi đến nhiều môi trường, và một kế hoạch hợp lệ về cú pháp vẫn có thể gây gián đoạn dịch vụ. State bị lộ có thể làm lộ thông tin nhạy cảm; pipeline có quyền quá rộng có thể trở thành đường dẫn tấn công. Vì vậy, IaC cần đi cùng review, kiểm thử, phân quyền, quản lý state, sao lưu dữ liệu và giám sát sau triển khai.

Một số nguyên tắc thực hành giúp IaC có hiệu quả lâu dài:

- Dùng cấu trúc thư mục và module nhất quán để người khác có thể tìm, hiểu và bảo trì cấu hình.
- Tách tham số theo môi trường, nhưng giữ các quy tắc nền tảng chung để giảm khác biệt không cần thiết.
- Đưa mọi thay đổi có chủ đích vào mã và quy trình review; xác định cách xử lý các thao tác khẩn cấp ngoài quy trình.
- Đọc kỹ kế hoạch trước khi áp dụng, đặc biệt với thay đổi có thể thay thế hoặc xóa tài nguyên.
- Quản lý state tập trung, có kiểm soát truy cập, mã hóa, khóa cập nhật và phương án phục hồi.
- Kiểm thử module và cấu hình ở phạm vi phù hợp; dùng môi trường tạm thời khi cần kiểm tra tích hợp.
- Theo dõi sai lệch định kỳ và xử lý nguyên nhân gốc để tránh sai lệch lặp lại.
- Xác định rõ tài nguyên nào có thể tái tạo và dữ liệu nào cần sao lưu, phục hồi riêng.

## 9. Ví dụ xuyên suốt: triển khai một dịch vụ web

Giả sử nhóm phát triển một dịch vụ web gồm bộ cân bằng tải, hai máy chủ ứng dụng, cơ sở dữ liệu và một mạng riêng. Nếu tạo thủ công, mỗi môi trường có thể được cấu hình qua nhiều bước khác nhau. Một máy chủ có thể thiếu nhãn quản lý, cơ sở dữ liệu có thể dùng quy tắc truy cập khác, hoặc nhóm có thể quên cập nhật cấu hình khi tạo môi trường staging mới.

Với IaC, nhóm mô tả các tài nguyên và phụ thuộc trong mã. Các tham số như kích thước máy chủ, số bản sao và tên môi trường được cung cấp riêng cho từng môi trường. Khi một pull request tăng số bản sao từ hai lên ba, pipeline kiểm tra cấu hình và tạo kế hoạch. Người review xác nhận thay đổi chỉ bổ sung máy chủ và các thành phần liên quan, không thay thế cơ sở dữ liệu hay mở rộng quyền truy cập ngoài dự kiến.

Sau khi được phê duyệt, pipeline áp dụng kế hoạch vào staging và chạy kiểm tra dịch vụ. Khi kết quả đạt yêu cầu, thay đổi được đưa vào quy trình production với quyền và phê duyệt tương ứng. Trong quá trình vận hành, nếu một người sửa trực tiếp quy tắc tường lửa trên nền tảng đám mây, lần kiểm tra sai lệch tiếp theo sẽ cho thấy khác biệt. Nhóm điều tra lý do, quyết định cấu hình đúng, cập nhật mã nếu thay đổi được chấp nhận và đưa cấu hình trở lại quy trình review.

Khi dịch vụ ngừng hoạt động, nhóm có thể dùng mã để xác định tài nguyên cần thu hồi. Trước khi thực hiện, họ kiểm tra phụ thuộc và xác nhận dữ liệu cần giữ đã được sao lưu hoặc chuyển giao. Ví dụ này cho thấy IaC kết nối thiết kế, phát triển, triển khai và vận hành bằng một mô tả hạ tầng có thể kiểm soát xuyên suốt vòng đời dịch vụ.

## Kết luận

IaC đóng vai trò như cầu nối giữa yêu cầu phần mềm và hạ tầng thực thi. Nó giúp nhóm mô tả trạng thái mong muốn, tái tạo môi trường, review thay đổi, quản lý phụ thuộc và state, phát hiện sai lệch, cũng như đưa việc thay đổi hạ tầng vào pipeline CI/CD. Khi được kết hợp với kiểm thử, bảo mật, quản lý bí mật và quan sát vận hành, IaC giúp môi trường phát triển và production nhất quán hơn, đồng thời làm cho thay đổi hạ tầng dễ hiểu, có thể truy vết và kiểm soát trong suốt vòng đời phần mềm.
