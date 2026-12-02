# Hạ tầng dưới dạng mã (Infrastructure as Code) là gì

Khi một nhóm phát triển cần tạo môi trường mới, họ thường phải chuẩn bị máy chủ, mạng, lưu trữ, quyền truy cập và nhiều dịch vụ liên quan. Nếu mỗi lần đều cấu hình thủ công trên giao diện quản trị, kết quả dễ khác nhau: môi trường thử nghiệm thiếu một quy tắc mạng, môi trường sản xuất dùng phiên bản khác, hoặc một thay đổi nhỏ không được ghi lại. Khi cần tái tạo môi trường sau sự cố, nhóm phải lần tìm lại những thao tác đã thực hiện.

**Infrastructure as Code (IaC), hay hạ tầng dưới dạng mã, là cách mô tả và quản lý hạ tầng bằng các tệp có cấu trúc, có thể lưu trữ, kiểm tra và thực thi như mã nguồn.** Thay vì ghi nhớ một chuỗi thao tác thủ công, nhóm định nghĩa trạng thái hạ tầng mong muốn trong mã. Công cụ IaC đọc mô tả đó, đối chiếu với hạ tầng hiện có và thực hiện các thay đổi cần thiết để đưa hệ thống đến trạng thái mục tiêu.

IaC áp dụng cho nhiều loại tài nguyên: mạng ảo, máy ảo, cụm máy tính, cân bằng tải, cơ sở dữ liệu, lưu trữ, DNS, tài khoản dịch vụ, vai trò và chính sách truy cập. Phạm vi cụ thể phụ thuộc vào công cụ và nhà cung cấp hạ tầng. Một số công cụ tập trung vào việc tạo tài nguyên; một số công cụ còn quản lý cấu hình bên trong máy chủ hoặc triển khai ứng dụng.

## Vì sao cần Infrastructure as Code?

Hạ tầng là một phần của hệ thống phần mềm. Nếu mã ứng dụng được quản lý bằng Git, được review và có thể xây dựng lại, thì cấu hình hạ tầng cũng cần cách quản lý tương tự. IaC giúp biến những quyết định vận hành thành nội dung có thể đọc, thảo luận và kiểm chứng.

Các lợi ích chính gồm:

- **Nhất quán giữa các môi trường:** cùng một định nghĩa có thể tạo môi trường phát triển, kiểm thử và sản xuất với những tham số khác nhau nhưng cùng cấu trúc cơ bản. Điều này giảm lỗi do thao tác hoặc ghi nhớ không đồng nhất.
- **Có lịch sử và khả năng truy vết:** mã hạ tầng được lưu trong hệ thống quản lý phiên bản. Nhóm có thể biết ai thay đổi điều gì, thay đổi vào lúc nào, lý do được ghi trong pull request và phiên bản nào đang được triển khai.
- **Tái tạo và phục hồi nhanh hơn:** có thể tạo lại tài nguyên từ định nghĩa đã kiểm soát khi cần mở rộng, dựng môi trường mới hoặc phục hồi sau sự cố. Thời gian phục hồi vẫn phụ thuộc vào dữ liệu, dịch vụ bên ngoài và quy trình vận hành.
- **Review trước khi thay đổi:** kế hoạch thay đổi có thể được tạo và kiểm tra trước khi thực thi. Người review có cơ hội phát hiện việc mở cổng mạng quá rộng, thay đổi kích thước tài nguyên hoặc xóa nhầm thành phần quan trọng.
- **Tự động hóa quy trình:** IaC có thể tích hợp vào CI/CD để kiểm tra mã, tạo kế hoạch, yêu cầu phê duyệt và triển khai theo quy trình nhất quán.
- **Mở rộng có kiểm soát:** các mẫu cấu hình và module dùng chung giúp nhiều nhóm áp dụng cùng tiêu chuẩn về mạng, phân quyền, gắn nhãn và giám sát.

IaC không tự động làm cho hạ tầng an toàn hoặc đáng tin cậy. Một cấu hình sai được tự động triển khai có thể gây ảnh hưởng trên diện rộng. Lợi ích chỉ xuất hiện khi mã được review, kiểm thử, quản lý quyền và vận hành cùng các biện pháp kiểm soát phù hợp.

## Mô hình hoạt động cốt lõi

IaC xoay quanh ba khái niệm: **trạng thái mong muốn**, **trạng thái thực tế** và **quá trình đối chiếu**.

- Trạng thái mong muốn là cấu hình mà nhóm định nghĩa trong mã: cần những tài nguyên nào, thuộc tính của chúng ra sao và chúng liên kết với nhau như thế nào.
- Trạng thái thực tế là những gì đang tồn tại tại nhà cung cấp hoặc nền tảng hạ tầng.
- Công cụ IaC đọc định nghĩa, thu thập thông tin cần thiết về hạ tầng và xác định phần chênh lệch. Tùy công cụ, phần chênh lệch này được thể hiện thành một kế hoạch để người vận hành xem xét trước khi áp dụng.

Quy trình khái quát có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Định nghĩa hạ tầng trong mã] --> B[Kiểm tra cú pháp và quy tắc]
    B --> C[Tạo kế hoạch thay đổi]
    C --> D{Kế hoạch được chấp thuận?}
    D -- Không --> E[Điều chỉnh mã hoặc dừng]
    E --> A
    D -- Có --> F[Áp dụng thay đổi]
    F --> G[Hạ tầng thực tế]
    G --> H[Kiểm tra và giám sát]
    H --> I[Đối chiếu sai lệch khi có thay đổi]
    I --> A
```

Vòng lặp này làm cho việc thay đổi hạ tầng trở nên có chủ đích. Người vận hành có thể xem trước hành động dự kiến, hiểu tác động và quyết định có tiếp tục hay không. Với những thay đổi có rủi ro cao, bước phê duyệt cần được thực hiện bởi người có thẩm quyền phù hợp.

## Khai báo trạng thái mong muốn và mô tả từng bước

Có hai cách tiếp cận phổ biến khi mô tả hạ tầng:

| Cách tiếp cận | Nội dung mô tả | Cách công cụ xử lý |
|---|---|---|
| Khai báo (declarative) | Mô tả kết quả cần có, chẳng hạn một mạng có dải địa chỉ xác định và một máy chủ thuộc mạng đó | Công cụ xác định các thao tác cần thiết để đạt trạng thái mong muốn |
| Mệnh lệnh (imperative) | Mô tả chuỗi hành động, chẳng hạn tạo mạng, sau đó tạo máy chủ và gắn máy chủ vào mạng | Hệ thống thực hiện các lệnh theo trình tự được mô tả |

Với cách khai báo, người viết tập trung vào **hệ thống cần ở trạng thái nào**. Công cụ quyết định cách chuyển từ trạng thái hiện tại sang trạng thái đó. Cách này phù hợp khi cần quản lý vòng đời tài nguyên và đối chiếu sai lệch.

Với cách mệnh lệnh, người viết chỉ rõ **cần thực hiện những bước nào**. Cách này hữu ích cho các tác vụ tuần tự hoặc những thao tác mà công cụ khai báo không mô tả thuận tiện. Tuy nhiên, người viết thường phải tự xử lý nhiều trường hợp như chạy lại lệnh, kiểm tra trạng thái trước khi thao tác và phục hồi khi một bước thất bại.

Ranh giới giữa hai cách tiếp cận không phải lúc nào cũng tuyệt đối. Một nền tảng có thể cung cấp mô hình khai báo ở cấp tài nguyên nhưng vẫn cho phép gọi mã lập trình hoặc lệnh tùy chỉnh. Điều quan trọng là hiểu rõ công cụ đang quản lý trạng thái theo cách nào và trách nhiệm xử lý lỗi thuộc về ai.

## Ví dụ: mô tả một mạng và mạng con

Ví dụ dưới đây dùng cú pháp HCL quen thuộc trong Terraform để minh họa cách mô tả tài nguyên và quan hệ phụ thuộc. Đây là đoạn cấu hình rút gọn; cấu hình provider, xác thực và các quy tắc mạng khác được lược bỏ để tập trung vào ý tưởng.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.20.1.0/24"

  tags = {
    Name = "application-subnet"
  }
}
```

Định nghĩa thứ nhất yêu cầu một mạng ảo có dải địa chỉ `10.20.0.0/16`. Định nghĩa thứ hai yêu cầu một mạng con thuộc mạng ảo đó. Biểu thức `aws_vpc.application.id` tham chiếu đến định danh của mạng ảo, vì vậy công cụ có thể suy ra rằng mạng ảo phải tồn tại trước khi tạo mạng con.

Khi cấu hình được đưa vào quy trình Terraform, một luồng làm việc thường gặp là:

```bash
terraform init
terraform validate
terraform plan
terraform apply
```

`init` chuẩn bị thư mục làm việc và provider cần thiết; `validate` kiểm tra cấu trúc cấu hình; `plan` tạo kế hoạch thay đổi; `apply` thực thi kế hoạch. Tên lệnh và hành vi cụ thể phụ thuộc vào công cụ. Trong môi trường dùng chung hoặc sản xuất, kế hoạch cần được review và áp dụng theo quy trình kiểm soát đã thống nhất, thay vì để bất kỳ thay đổi nào tự động tác động đến hạ tầng quan trọng.

## Tổ chức mã và quản lý phụ thuộc

Một hệ thống hạ tầng thường gồm nhiều tài nguyên có quan hệ với nhau. Máy chủ cần mạng; cân bằng tải cần nhóm đích; ứng dụng cần danh tính dịch vụ và quyền truy cập; cơ sở dữ liệu có thể cần subnet, khóa mã hóa và chính sách sao lưu. IaC biểu diễn các quan hệ này để công cụ có thể xác định thứ tự tạo, cập nhật hoặc xóa tài nguyên.

Khi tổ chức mã, cần làm rõ:

- **Ranh giới trách nhiệm:** nhóm nào sở hữu mạng dùng chung, nhóm nào sở hữu nền tảng ứng dụng và nhóm nào quản lý tài nguyên của từng dịch vụ.
- **Đầu vào và đầu ra:** module cần những tham số nào, cung cấp thông tin gì cho thành phần phụ thuộc và giá trị nào không nên được xuất ra ngoài.
- **Phụ thuộc tài nguyên:** ưu tiên thể hiện quan hệ bằng tham chiếu rõ ràng. Phụ thuộc ngầm hoặc phụ thuộc vào thứ tự chạy thủ công khiến mã khó hiểu và khó tái tạo.
- **Tái sử dụng:** đóng gói cấu hình lặp lại thành module có giao diện đầu vào/đầu ra rõ ràng. Module dùng chung cần có phiên bản và hướng dẫn thay đổi để tránh cập nhật bất ngờ cho các nhóm sử dụng.
- **Khác biệt giữa môi trường:** dùng biến, tệp cấu hình hoặc cơ chế tham số phù hợp để biểu diễn những khác biệt có chủ đích. Tránh sao chép toàn bộ mã cho từng môi trường vì các bản sao dễ lệch nhau theo thời gian.
- **Quy ước:** thống nhất cách đặt tên, gắn nhãn, cấu trúc thư mục, phiên bản provider và module, định dạng mã cũng như cách ghi tài liệu.

Không nên gom mọi tài nguyên của tổ chức vào một cấu hình duy nhất nếu điều đó khiến phạm vi thay đổi, quyền truy cập và trách nhiệm sở hữu trở nên khó kiểm soát. Ngược lại, chia quá nhỏ cũng tạo ra nhiều điểm tích hợp và làm tăng chi phí vận hành. Ranh giới hợp lý thường bám theo vòng đời, quyền sở hữu và mức độ liên kết của tài nguyên.

## State: công cụ theo dõi tài nguyên đã quản lý

Với nhiều công cụ IaC, **state** là dữ liệu ghi nhận mối liên hệ giữa các khai báo trong mã và những tài nguyên thực tế đã được công cụ quản lý. State có thể lưu định danh tài nguyên, thuộc tính đã biết và thông tin cần thiết để xác định một lần chạy tiếp theo nên tạo, cập nhật hay xóa gì.

State có vai trò khác với mã cấu hình:

- Mã cấu hình mô tả trạng thái mà nhóm muốn đạt được.
- State giúp công cụ biết những tài nguyên nào thuộc phạm vi quản lý và ánh xạ chúng với các khai báo trong mã.
- Hạ tầng thực tế là trạng thái đang tồn tại tại nền tảng triển khai.

Ba phần này cần được giữ đồng bộ. Nếu state bị mất, công cụ có thể không còn biết một tài nguyên đã tồn tại tương ứng với khai báo nào. Nếu nhiều người cùng sửa state mà không có cơ chế phối hợp, các lần chạy có thể ghi đè hoặc làm hỏng thông tin của nhau.

Trong môi trường làm việc nhóm, state thường được lưu ở backend dùng chung có kiểm soát truy cập, mã hóa, sao lưu và khóa khi cập nhật. Khóa giúp hạn chế hai tiến trình cùng sửa một state tại một thời điểm. Mỗi môi trường hoặc phạm vi quản lý cần có ranh giới state phù hợp để giảm tác động lan truyền giữa các nhóm và vòng đời tài nguyên.

State có thể chứa thông tin nhạy cảm, kể cả những giá trị được đánh dấu là nhạy cảm trong giao diện công cụ. Vì vậy, cần xem state như dữ liệu quan trọng: giới hạn người được đọc, mã hóa khi truyền và khi lưu, bảo vệ bản sao lưu, theo dõi truy cập và không đưa state vào kho mã nguồn công khai.

## Configuration drift: sai lệch giữa mã và hạ tầng thực tế

**Configuration drift** là tình trạng cấu hình thực tế khác với trạng thái được mô tả hoặc mong đợi trong mã IaC. Sai lệch có thể xuất hiện khi một người sửa tài nguyên trực tiếp trên giao diện quản trị, một hệ thống tự động khác thay đổi thuộc tính, hoặc một bản cập nhật bên ngoài tác động đến tài nguyên.

Ví dụ, mã định nghĩa một quy tắc tường lửa chỉ cho phép truy cập từ mạng nội bộ, nhưng một thao tác thủ công đã mở cổng đó cho mọi địa chỉ. Nếu không phát hiện, nhóm có thể tin rằng hệ thống vẫn tuân thủ định nghĩa an toàn trong Git trong khi hạ tầng thực tế đã khác.

Khi phát hiện drift, không nên áp dụng ngay mọi thay đổi được đề xuất mà chưa tìm hiểu nguyên nhân. Trước tiên cần xác định:

1. Thay đổi thực tế là gì và ảnh hưởng đến dịch vụ nào?
2. Ai hoặc hệ thống nào tạo ra thay đổi, và thay đổi đó có được phê duyệt không?
3. Mã IaC đang thiếu cập nhật, hay thay đổi thủ công là ngoài ý muốn?
4. Nên cập nhật mã để chấp nhận trạng thái mới, hay khôi phục hạ tầng về trạng thái đã được phê duyệt?

Sau khi xác định quyết định đúng, cập nhật mã hoặc khôi phục tài nguyên qua quy trình IaC. Với tài nguyên được tạo từ trước nhưng chưa được công cụ quản lý, cần dùng quy trình import hoặc cơ chế tiếp nhận tương ứng nếu công cụ hỗ trợ. Không nên tạo một tài nguyên mới chỉ vì công cụ chưa biết tài nguyên cũ đang tồn tại.

Phát hiện drift có thể được thực hiện định kỳ hoặc trong pipeline. Tần suất kiểm tra nên dựa trên mức độ quan trọng của tài nguyên, tốc độ thay đổi và yêu cầu vận hành. Drift detection cũng cần quyền đọc đủ để quan sát hạ tầng, nhưng quyền ghi nên được kiểm soát riêng.

## Kiểm thử và rà soát thay đổi

Mã IaC có thể tạo ra tác động thực tế như mở rộng quyền, thay đổi định tuyến, thay thế máy chủ hoặc xóa dữ liệu. Do đó, cần kiểm tra ở nhiều lớp trước và sau khi áp dụng:

| Lớp kiểm tra | Mục đích | Ví dụ |
|---|---|---|
| Định dạng và phân tích tĩnh | Giữ mã dễ đọc, phát hiện lỗi cơ bản | Format, lint, kiểm tra cú pháp và kiểu dữ liệu |
| Kiểm tra cấu hình | Xác nhận cấu hình hợp lệ theo công cụ | Validate provider, tài nguyên và tham số |
| Kiểm tra module | Kiểm tra đầu vào, đầu ra và hành vi của module | Kiểm tra giá trị mặc định, tên tài nguyên, nhãn bắt buộc |
| Kiểm tra chính sách | Phát hiện cấu hình vi phạm tiêu chuẩn tổ chức | Không cho phép lưu trữ công khai hoặc quyền truy cập quá rộng |
| Kiểm tra kế hoạch | Đánh giá tác động trước khi thực thi | Phát hiện thao tác xóa, thay thế hoặc thay đổi mạng quan trọng |
| Kiểm tra sau triển khai | Xác nhận dịch vụ hoạt động đúng | Kiểm tra kết nối, health check, log và metric |

Kế hoạch thay đổi cần được đọc như một phần của review mã. Đặc biệt chú ý các hành động phá hủy hoặc thay thế tài nguyên, thay đổi quyền truy cập, mở cổng mạng, thay đổi định tuyến, thay đổi vùng triển khai và tác động đến dữ liệu. Một kế hoạch hợp lệ về cú pháp vẫn có thể gây ra thay đổi không mong muốn về mặt vận hành.

Với thay đổi lớn, nên chia thành các bước nhỏ có thể kiểm soát và xác minh. Cần chuẩn bị phương án khôi phục hoặc chuyển tiếp dữ liệu khi thao tác có nguy cơ gây gián đoạn. Không phải mọi thay đổi đều có thể rollback bằng cách chạy lại phiên bản mã cũ; một số thao tác xóa dữ liệu hoặc thay thế tài nguyên có thể không đảo ngược được.

## Quản lý bí mật và quyền truy cập

Mã IaC thường cần thông tin xác thực để tạo hoặc thay đổi tài nguyên. Những thông tin như mật khẩu, access key, token, private key và chuỗi kết nối phải được coi là bí mật.

Các nguyên tắc cần tuân thủ:

- Không ghi bí mật trực tiếp vào mã nguồn, ví dụ minh họa, tệp biến được commit hoặc lịch sử Git.
- Lấy bí mật từ secret manager hoặc cơ chế cấp phát bí mật của nền tảng CI/CD tại thời điểm chạy.
- Ưu tiên danh tính workload, vai trò hoặc xác thực ngắn hạn thay cho khóa dài hạn khi nền tảng hỗ trợ.
- Cấp quyền tối thiểu cần thiết cho từng pipeline và từng môi trường; tách quyền đọc kế hoạch khỏi quyền áp dụng thay đổi nếu phù hợp.
- Hạn chế nội dung đầu ra và log có thể làm lộ bí mật. Đánh dấu giá trị nhạy cảm trong công cụ chỉ là một lớp bảo vệ, không thay thế việc kiểm soát state và log.
- Xoay vòng và thu hồi thông tin xác thực khi có thay đổi nhân sự, nghi ngờ rò rỉ hoặc theo chính sách của tổ chức.

Quyền áp dụng IaC thường có khả năng thay đổi hoặc xóa nhiều tài nguyên. Vì vậy, cần quản lý danh tính pipeline, phê duyệt production, phân quyền backend state và ghi nhật ký thao tác như những phần của thiết kế bảo mật.

## Tích hợp IaC vào CI/CD

CI/CD giúp thực hiện các bước kiểm tra và triển khai theo cùng một quy trình mỗi khi mã thay đổi. Một pipeline IaC thường có thể gồm:

1. **Khi tạo pull request:** kiểm tra định dạng, cú pháp, cấu hình, chính sách và tạo kế hoạch thay đổi.
2. **Khi review:** hiển thị kế hoạch cùng với phần thay đổi mã để người review đánh giá tác động và yêu cầu chỉnh sửa nếu cần.
3. **Khi được phê duyệt:** áp dụng đúng phiên bản mã và kế hoạch đã được kiểm tra, với danh tính có quyền phù hợp.
4. **Sau khi áp dụng:** kiểm tra trạng thái dịch vụ, ghi lại kết quả và phát cảnh báo nếu xác minh thất bại.
5. **Theo lịch:** kiểm tra drift và báo cáo những khác biệt cần điều tra.

Pipeline cần bảo vệ các điểm sau:

- **Nguồn mã đáng tin cậy:** chỉ chạy quyền ghi trên nhánh và workflow đã được bảo vệ; không để mã từ pull request không đáng tin cậy tiếp cận bí mật production.
- **Phê duyệt có ý nghĩa:** người phê duyệt phải nhìn thấy kế hoạch cụ thể, môi trường đích và phạm vi tài nguyên bị ảnh hưởng.
- **Khóa và phối hợp:** tránh nhiều pipeline cùng áp dụng vào một state hoặc một phạm vi tài nguyên trong cùng thời điểm.
- **Tách môi trường:** phân biệt thông tin xác thực, state và quyền của môi trường phát triển, kiểm thử và sản xuất.
- **Tính nhất quán của kế hoạch:** bảo đảm kế hoạch được review gắn với đúng phiên bản mã và đúng state dự kiến khi áp dụng; nếu điều kiện đã thay đổi, cần tạo và review kế hoạch mới.
- **Khả năng kiểm toán:** lưu lại phiên bản mã, người phê duyệt, kế hoạch, kết quả triển khai và thông tin liên quan đến sự cố.

Không nên tự động áp dụng mọi thay đổi lên production chỉ vì pipeline chạy thành công. Mức độ tự động hóa cần phù hợp với rủi ro, khả năng kiểm thử, mức độ quan trọng của dịch vụ và quy định phê duyệt của tổ chức.

## Công cụ IaC thường gặp

Các công cụ có mô hình, ngôn ngữ và phạm vi khác nhau. Một số ví dụ:

| Công cụ | Đặc điểm khái quát |
|---|---|
| Terraform và OpenTofu | Dùng cấu hình khai báo để quản lý tài nguyên qua provider; hỗ trợ nhiều nền tảng và sử dụng state để theo dõi tài nguyên |
| AWS CloudFormation | Mô tả và quản lý tài nguyên trong hệ sinh thái AWS bằng template |
| Azure Bicep | Ngôn ngữ khai báo để triển khai tài nguyên Azure, biên dịch thành ARM template |
| Pulumi | Cho phép mô tả hạ tầng bằng các ngôn ngữ lập trình phổ biến, kết hợp cấu trúc mã và thư viện lập trình |
| Ansible | Tự động hóa cấu hình và tác vụ trên hệ thống; có thể tham gia quy trình IaC, đặc biệt ở lớp cấu hình máy chủ |
| Chef và Puppet | Tập trung vào quản lý cấu hình và duy trì trạng thái mong muốn của hệ thống |

Việc lựa chọn công cụ phụ thuộc vào nền tảng hạ tầng, kỹ năng của nhóm, yêu cầu quản lý state, khả năng kiểm soát chính sách, hệ sinh thái provider và chi phí vận hành. Không có một công cụ phù hợp cho mọi tổ chức. Cần đánh giá cả vòng đời: phát triển module, review, kiểm thử, triển khai, xử lý drift, nâng cấp phiên bản và phục hồi khi có lỗi.

## Những sai lầm thường gặp

- **Coi mã là đủ:** mã có thể đúng nhưng hạ tầng thực tế đã drift, state bị lỗi hoặc quyền pipeline quá rộng. Cần kiểm tra cả mã, state, quyền và kết quả triển khai.
- **Chạy apply mà không đọc plan:** kế hoạch có thể chứa thao tác thay thế hoặc xóa tài nguyên. Cần hiểu tác động trước khi chấp thuận.
- **Chia sẻ state thiếu kiểm soát:** nhiều người hoặc pipeline sửa cùng state có thể gây xung đột. Cần backend dùng chung an toàn, khóa và phân chia phạm vi hợp lý.
- **Đưa bí mật vào Git:** xóa bí mật khỏi tệp hiện tại không xóa chúng khỏi lịch sử commit. Khi bị lộ, cần thu hồi hoặc xoay vòng bí mật và xử lý lịch sử theo quy trình bảo mật.
- **Sao chép cấu hình giữa các môi trường:** các bản sao dễ phát triển khác nhau và khó áp dụng sửa lỗi đồng bộ. Nên tái sử dụng module có tham số rõ ràng.
- **Tự động hóa quá sớm:** tự động áp dụng thay đổi chưa được kiểm tra có thể nhân rộng lỗi. Hãy xây dựng kiểm tra, quan sát và cơ chế phê duyệt trước khi mở rộng tự động hóa.
- **Không xác định chủ sở hữu:** khi nhiều nhóm cùng sửa một tài nguyên, thay đổi có thể bị ghi đè hoặc drift lặp lại. Mỗi phạm vi hạ tầng cần có người hoặc nhóm chịu trách nhiệm.

## Khi nào nên áp dụng IaC?

IaC đặc biệt hữu ích khi hạ tầng cần được tạo lặp lại, có nhiều môi trường, được quản lý bởi nhiều người hoặc cần kiểm toán thay đổi. Những tình huống phù hợp gồm xây dựng môi trường phát triển theo yêu cầu, chuẩn hóa mạng và quyền truy cập, triển khai nền tảng dùng chung, tạo môi trường kiểm thử tạm thời và phục hồi hạ tầng sau sự cố.

Với một hệ thống nhỏ, ít thay đổi, việc đưa mọi thao tác vào một nền tảng IaC phức tạp có thể tạo thêm chi phí. Có thể bắt đầu từ phần hạ tầng thường xuyên thay đổi hoặc có rủi ro cao, sau đó mở rộng khi nhóm đã có quy ước mã, quản lý state, kiểm tra và quy trình phê duyệt ổn định.

IaC cũng không thay thế hoàn toàn việc vận hành. Nhóm vẫn cần theo dõi hiệu năng, chi phí, tính sẵn sàng, bảo mật, sao lưu và khả năng phục hồi. IaC cung cấp cách quản lý cấu hình hạ tầng có thể lặp lại và kiểm soát; chất lượng vận hành còn phụ thuộc vào cách thiết kế, kiểm thử và giám sát hệ thống.

## Kết luận

Infrastructure as Code đưa cấu hình hạ tầng vào quy trình phát triển phần mềm: mô tả trạng thái mong muốn bằng mã, quản lý mã qua phiên bản, xem xét kế hoạch thay đổi, áp dụng có kiểm soát và liên tục đối chiếu với hạ tầng thực tế. Để IaC phát huy hiệu quả, nhóm cần tổ chức mã và phụ thuộc rõ ràng, bảo vệ state và bí mật, kiểm thử cấu hình, giới hạn quyền triển khai và tích hợp quy trình CI/CD có phê duyệt phù hợp.

Khi những nguyên tắc này được áp dụng nhất quán, hạ tầng có thể được tái tạo và thay đổi một cách minh bạch hơn, giảm sai lệch giữa các môi trường và hỗ trợ nhóm vận hành hệ thống an toàn, tin cậy hơn.
