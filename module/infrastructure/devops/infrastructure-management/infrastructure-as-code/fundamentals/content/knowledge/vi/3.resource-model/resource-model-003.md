# Nhóm tài nguyên, phạm vi quản lý và ranh giới sở hữu

Một hệ thống hạ tầng có thể gồm hàng trăm tài nguyên: mạng, máy chủ, cơ sở dữ liệu, lưu trữ, tài khoản dịch vụ, bộ cân bằng tải, quy tắc bảo mật và các dịch vụ dùng chung. Khi mô tả hạ tầng bằng Infrastructure as Code (IaC), nhóm cần quyết định tài nguyên nào thuộc cùng một nhóm, ai có quyền quản lý chúng và thay đổi được phép tác động đến phạm vi nào.

Ba quyết định này liên quan chặt chẽ nhưng không đồng nghĩa. **Nhóm tài nguyên** giúp tổ chức các tài nguyên có liên quan. **Phạm vi quản lý** xác định nơi chính sách, quyền, hạn mức và cấu hình được áp dụng. **Ranh giới sở hữu** xác định nhóm hoặc cá nhân chịu trách nhiệm đối với tài nguyên và các thay đổi của nó. Mô hình tốt làm rõ cả ba điều này để hạ tầng dễ tìm, dễ kiểm soát và có thể thay đổi độc lập.

## Phân biệt nhóm tài nguyên, phạm vi quản lý và quyền sở hữu

### Nhóm tài nguyên

Nhóm tài nguyên là cách tập hợp các tài nguyên theo một mục đích hoặc mối quan hệ chung. Nhóm có thể được hình thành dựa trên ứng dụng, môi trường, vòng đời, chức năng hoặc đơn vị vận hành. Ví dụ, các thành phần phục vụ ứng dụng đặt hàng trong môi trường kiểm thử có thể được tổ chức thành một nhóm để dễ triển khai, theo dõi chi phí và dọn dẹp cùng nhau.

Một số nền tảng đám mây cung cấp đối tượng có tên cụ thể như resource group, project hoặc stack. Ở những nền tảng khác, nhóm có thể chỉ là quy ước đặt tên, nhãn (tag), thư mục mã IaC hoặc cách tổ chức state. Vì vậy, không nên giả định rằng mọi nhà cung cấp đều có cùng một loại đối tượng nhóm hoặc cùng hành vi khi xóa, di chuyển và cấp quyền.

### Phạm vi quản lý

Phạm vi quản lý (management scope) là cấp mà một cấu hình hoặc quy tắc có hiệu lực. Tùy nền tảng, phạm vi có thể là toàn tổ chức, tài khoản, thư mục, project, subscription, vùng, nhóm tài nguyên hoặc một tài nguyên cụ thể.

Các cấu hình thường được gắn với phạm vi gồm:

- **Quyền truy cập:** ai được xem, tạo, thay đổi hoặc xóa tài nguyên.
- **Chính sách:** loại tài nguyên được phép tạo, vùng được phép sử dụng, yêu cầu mã hóa hoặc cấu hình bảo mật bắt buộc.
- **Hạn mức và ngân sách:** giới hạn sử dụng, cảnh báo chi phí và phân bổ chi phí.
- **Quan sát và kiểm toán:** nơi gửi log, cấu hình giám sát và phạm vi ghi nhận hoạt động.

Một quy tắc ở phạm vi cấp cao có thể được kế thừa xuống các phạm vi con. Quy tắc cụ thể ở cấp thấp hơn có thể bổ sung hoặc điều chỉnh hành vi nếu nền tảng cho phép. Cần kiểm tra cơ chế kế thừa và ngoại lệ của công cụ đang dùng; không nên suy luận rằng hai tài nguyên cùng nằm trong một nhóm thì chắc chắn nhận cùng quyền hoặc chính sách.

### Ranh giới sở hữu

Ranh giới sở hữu (ownership boundary) xác định ai chịu trách nhiệm về vòng đời và trạng thái mong muốn của một tài nguyên hoặc một tập hợp tài nguyên. Chủ sở hữu cần có khả năng trả lời các câu hỏi: ai đề xuất thay đổi, ai xem xét, ai phê duyệt, ai vận hành, ai xử lý sự cố và ai chịu trách nhiệm về chi phí hoặc rủi ro bảo mật.

Chủ sở hữu không nhất thiết là người trực tiếp chạy pipeline. Ví dụ, nhóm nền tảng có thể vận hành pipeline tạo mạng dùng chung, trong khi các nhóm ứng dụng sử dụng mạng đó và chịu trách nhiệm về tài nguyên riêng của ứng dụng. Điều cần tránh là có một tài nguyên được nhiều nhóm cùng sửa mà không có quy tắc quyết định rõ ràng, hoặc có tài nguyên không có nhóm nào nhận trách nhiệm.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Nhóm tài nguyên | Những tài nguyên nào nên được tổ chức cùng nhau? | Các thành phần của ứng dụng đơn hàng trong môi trường dev |
| Phạm vi quản lý | Quyền hoặc chính sách có hiệu lực ở cấp nào? | Chính sách bắt buộc mã hóa áp dụng cho toàn project |
| Ranh giới sở hữu | Ai chịu trách nhiệm với tài nguyên và thay đổi? | Nhóm nền tảng sở hữu mạng dùng chung; nhóm đơn hàng sở hữu dịch vụ ứng dụng |

Ba khái niệm có thể trùng nhau trong một hệ thống nhỏ, nhưng khi tổ chức phát triển chúng thường tách biệt. Một project có thể chứa tài nguyên của nhiều nhóm; một nhóm sở hữu có thể quản lý tài nguyên ở nhiều vùng; một chính sách ở cấp tổ chức có thể áp dụng cho nhiều nhóm tài nguyên.

## Tổ chức tài nguyên theo cấp và phạm vi

Một mô hình khái niệm thường gặp có thể biểu diễn như sau:

```text
Tổ chức
└── Tài khoản / Project / Subscription
    ├── Môi trường (dev, staging, prod)
    │   ├── Vùng hoặc khu vực triển khai
    │   │   ├── Nhóm tài nguyên / Stack
    │   │   │   ├── Mạng
    │   │   │   ├── Máy tính
    │   │   │   ├── Lưu trữ
    │   │   │   └── Dịch vụ ứng dụng
    │   └── Tài nguyên dùng chung trong môi trường
    └── Chính sách và cấu hình ở cấp tài khoản
```

Đây là sơ đồ tư duy, không phải cấu trúc bắt buộc của một nhà cung cấp. Có nền tảng đặt môi trường ở các tài khoản riêng; có nền tảng dùng chung một project nhưng phân tách bằng nhóm, mạng hoặc nhãn. Tài nguyên toàn cục cũng có thể không thuộc một vùng cụ thể. Khi thiết kế, cần chuyển mô hình khái niệm thành cấu trúc thực tế phù hợp với khả năng của nền tảng.

Phạm vi càng cao thường có tác động càng rộng. Một thay đổi quyền ở cấp tổ chức có thể ảnh hưởng nhiều project; thay đổi một nhóm tài nguyên thường giới hạn hơn; thay đổi một máy chủ chỉ tác động đến một phần nhỏ của hệ thống. Vì vậy, quyền thay đổi ở phạm vi rộng cần được cấp hạn chế, rà soát kỹ và có cơ chế phê duyệt phù hợp.

## Chọn tiêu chí để nhóm tài nguyên

Không có một tiêu chí duy nhất phù hợp với mọi hệ thống. Khi quyết định tài nguyên nào nên thuộc cùng nhóm, hãy xem xét các yếu tố sau:

### Vòng đời và nhịp thay đổi

Các tài nguyên thường được tạo, cập nhật và hủy cùng nhau có thể được đặt trong cùng một đơn vị quản lý. Chẳng hạn, môi trường kiểm thử tạm thời của một nhánh phát triển có thể gồm máy chạy ứng dụng, cơ sở dữ liệu thử nghiệm và quy tắc truy cập riêng. Khi kết thúc thử nghiệm, nhóm có thể thu hồi cả môi trường theo một quy trình đã kiểm soát.

Ngược lại, cơ sở dữ liệu lưu dữ liệu lâu dài không nên mặc nhiên được ghép vào cùng đơn vị có vòng đời ngắn với máy ứng dụng. Nếu một thao tác dọn dẹp ứng dụng có thể xóa nhầm dữ liệu quan trọng, ranh giới nhóm đang quá rộng hoặc chưa phản ánh đúng vòng đời.

### Mục đích và quan hệ phụ thuộc

Nhóm tài nguyên nên phản ánh một mục đích có thể giải thích được, ví dụ một workload, một dịch vụ nền tảng hoặc một môi trường. Những thành phần thường xuyên thay đổi cùng nhau có thể được quản lý trong cùng một stack. Các thành phần có vòng đời độc lập hoặc được nhiều workload sử dụng nên có đơn vị quản lý riêng và giao tiếp qua giao diện rõ ràng.

### Môi trường và mức độ quan trọng

Phân tách dev, staging và prod giúp giới hạn lỗi cấu hình và quyền truy cập. Môi trường sản xuất thường cần quyền chặt hơn, quy trình phê duyệt rõ hơn, chính sách sao lưu và giám sát nghiêm ngặt hơn. Có thể dùng tài khoản hoặc project riêng để tạo ranh giới mạnh; nếu dùng chung phạm vi, cần có quy ước phân tách và kiểm soát tương ứng.

### Bảo mật và phạm vi truy cập

Các tài nguyên có yêu cầu bảo mật khác nhau có thể cần được phân tách để áp dụng quyền, chính sách mạng, mã hóa và kiểm toán riêng. Ví dụ, dữ liệu nhạy cảm có thể cần một project hoặc tài khoản riêng với nhóm người được cấp quyền hẹp hơn. Chỉ gắn nhãn “sensitive” sẽ không tự tạo ra ranh giới bảo mật nếu quyền và chính sách không thực sự dựa trên nhãn đó.

### Trách nhiệm và chi phí

Nhóm tài nguyên nên giúp xác định nhóm chịu trách nhiệm và phân bổ chi phí. Nhãn như `owner`, `system`, `environment` hoặc `cost-center` có thể hỗ trợ báo cáo và tự động hóa. Nhãn chỉ có giá trị khi được quy định thống nhất, được kiểm tra và có quy trình xử lý khi thiếu hoặc sai.

## Xác định ranh giới sở hữu giữa các nhóm

Trong môi trường nhiều nhóm, ranh giới sở hữu nên được thiết kế dựa trên trách nhiệm thực tế và quyền kiểm soát. Một cách tổ chức minh họa:

| Nhóm | Phần hạ tầng chịu trách nhiệm | Trách nhiệm chính |
| --- | --- | --- |
| Nhóm nền tảng | Tài khoản nền tảng, mạng dùng chung, DNS nội bộ, dịch vụ định danh | Duy trì nền tảng, tiêu chuẩn kết nối, quyền và chính sách dùng chung |
| Nhóm ứng dụng đơn hàng | Dịch vụ ứng dụng, cân bằng tải riêng, cấu hình triển khai | Vòng đời ứng dụng, khả năng sẵn sàng và cấu hình runtime |
| Nhóm dữ liệu | Cơ sở dữ liệu, sao lưu, chính sách lưu giữ dữ liệu | Bảo vệ dữ liệu, khôi phục, hiệu năng và quyền truy cập dữ liệu |
| Nhóm an toàn thông tin | Chính sách bảo mật và yêu cầu kiểm soát ở phạm vi được giao | Định nghĩa tiêu chuẩn, rà soát ngoại lệ và theo dõi tuân thủ |

Mỗi tài nguyên nên có một chủ sở hữu chịu trách nhiệm cuối cùng. Các nhóm khác có thể là bên sử dụng, bên vận hành hoặc bên phê duyệt. Với tài nguyên dùng chung, cần ghi rõ nhóm sở hữu, cách nhóm tiêu thụ yêu cầu dịch vụ và quy trình thay đổi có thể ảnh hưởng đến người dùng khác.

Ranh giới sở hữu cũng cần được phản ánh trong quyền truy cập. Nhóm ứng dụng có thể được phép triển khai dịch vụ của mình nhưng không được tự ý thay đổi chính sách mạng cấp tổ chức. Quyền nên cấp theo nhiệm vụ tối thiểu cần thiết; quyền khẩn cấp hoặc quyền tạm thời cần có thời hạn và được ghi nhận.

## Biểu diễn mô hình trong mã IaC

IaC giúp biến mô hình nhóm và quyền sở hữu thành cấu trúc có thể xem xét trong hệ thống quản lý phiên bản. Có thể tổ chức mã theo đơn vị sở hữu, workload và môi trường, ví dụ:

```text
infrastructure/
├── modules/
│   ├── network/
│   ├── application-service/
│   └── database/
└── live/
    ├── platform/
    │   └── dev/
    ├── orders/
    │   ├── dev/
    │   └── prod/
    └── billing/
        ├── dev/
        └── prod/
```

Trong ví dụ này, `modules/` chứa mẫu cấu hình có thể tái sử dụng; `live/` chứa cấu hình gốc để triển khai các môi trường cụ thể. Tên thư mục là quy ước của nhóm, không tự tạo quyền truy cập hoặc ranh giới state. Các quyền đối với repository, pipeline, backend state và tài khoản hạ tầng vẫn phải được cấu hình tương ứng.

Thông tin sở hữu và phân loại có thể được biểu diễn bằng biến hoặc nhãn. Ví dụ HCL sau minh họa cách chuẩn hóa metadata dùng chung:

```hcl
variable "environment" {
  type = string
}

locals {
  common_tags = {
    system      = "orders"
    environment = var.environment
    owner       = "team-orders"
    managed_by  = "terraform"
  }
}
```

Các tài nguyên hỗ trợ nhãn có thể sử dụng `local.common_tags`; tên thuộc tính và khả năng gắn nhãn phụ thuộc vào provider và loại tài nguyên. Nhóm cần quy định danh sách nhãn bắt buộc, cách viết giá trị và kiểm tra tự động để metadata không bị thiếu hoặc không nhất quán.

### Phân chia stack và state theo ranh giới

Với công cụ IaC có state như Terraform, mỗi đơn vị triển khai gốc thường quản lý một tập tài nguyên và lưu trạng thái của tập đó trong một state. Ranh giới state là quyết định quan trọng vì nó ảnh hưởng đến quyền truy cập, khóa đồng thời, phạm vi kế hoạch thay đổi và hậu quả khi áp dụng hoặc khôi phục.

Một state duy nhất cho toàn bộ tổ chức khiến thay đổi nhỏ có thể kéo theo kế hoạch lớn, tăng phạm vi quyền cần cấp và làm nhiều nhóm phải phối hợp. Ngược lại, tạo state riêng cho từng tài nguyên khiến quan hệ phụ thuộc và vận hành trở nên phân mảnh. Hãy chọn đơn vị state theo các yếu tố:

- Tập tài nguyên có cùng chủ sở hữu và quy trình phê duyệt hay không.
- Tài nguyên có cùng vòng đời và nhịp thay đổi hay không.
- Có cần giới hạn quyền đọc hoặc ghi state theo nhóm hay môi trường không.
- Một lỗi khi áp dụng có thể ảnh hưởng đến bao nhiêu workload.
- Các phụ thuộc giữa các đơn vị có thể được biểu diễn qua giao diện ổn định hay không.

Ví dụ, nhóm nền tảng có thể quản lý mạng dùng chung trong một state; nhóm ứng dụng đơn hàng quản lý dịch vụ ứng dụng trong state riêng cho dev và prod; nhóm dữ liệu quản lý cơ sở dữ liệu và sao lưu theo ranh giới truy cập riêng. Cách chia cụ thể phụ thuộc quy mô, công cụ và yêu cầu vận hành.

Không để hai state hoặc hai hệ thống quản lý cùng nhận quyền sở hữu đối với một tài nguyên. Nếu hai nơi cùng khai báo và cùng áp dụng thay đổi lên một tài nguyên, trạng thái có thể lệch nhau và một lần apply có thể ghi đè công việc của bên kia. Khi cần chuyển quyền quản lý, phải có quy trình bàn giao state và xác minh quyền sở hữu trước khi tiếp tục triển khai.

### Quản lý phụ thuộc giữa các ranh giới

Tách nhóm và state không có nghĩa là các nhóm hoàn toàn độc lập. Ứng dụng có thể cần thông tin mạng do nhóm nền tảng quản lý; dịch vụ cần endpoint cơ sở dữ liệu do nhóm dữ liệu cung cấp. Các phụ thuộc này nên đi qua giao diện rõ ràng, chẳng hạn output được công bố có kiểm soát, data source, API nội bộ hoặc hợp đồng dịch vụ.

Chỉ công bố dữ liệu cần thiết cho bên tiêu thụ. Tránh để một stack đọc hoặc sửa trực tiếp cấu trúc nội bộ của state khác. Thay đổi giao diện dùng chung cần được thông báo và có cách tương thích để tránh làm hỏng các workload phụ thuộc.

## Ví dụ thiết kế: nền tảng và ứng dụng đơn hàng

Giả sử một tổ chức vận hành hai môi trường cho ứng dụng đơn hàng. Nhóm nền tảng quản lý mạng dùng chung; nhóm ứng dụng quản lý dịch vụ web; nhóm dữ liệu quản lý cơ sở dữ liệu. Có thể thiết kế ranh giới như sau:

```text
Tổ chức
├── Chính sách bảo mật chung (nhóm an toàn thông tin)
├── Nền tảng mạng (nhóm nền tảng)
│   ├── Mạng dev
│   └── Mạng prod
├── Ứng dụng orders (nhóm ứng dụng)
│   ├── Stack dev ───── tham chiếu mạng dev
│   └── Stack prod ──── tham chiếu mạng prod
└── Dữ liệu orders (nhóm dữ liệu)
    ├── Cơ sở dữ liệu dev
    └── Cơ sở dữ liệu prod
```

Khi nhóm ứng dụng cần thêm một dịch vụ web, nhóm thay đổi stack ứng dụng và tham chiếu thông tin mạng đã được nhóm nền tảng công bố. Nhóm ứng dụng không cần sở hữu hoặc khai báo lại toàn bộ mạng. Khi nhóm dữ liệu điều chỉnh chính sách sao lưu, thay đổi được thực hiện trong phạm vi dữ liệu và theo quy trình phê duyệt tương ứng.

Nếu một thay đổi yêu cầu cập nhật đồng thời nhiều ranh giới, các nhóm cần thống nhất thứ tự và hợp đồng giữa chúng. Chẳng hạn, thay đổi dải địa chỉ mạng có thể ảnh hưởng đến quy tắc truy cập của ứng dụng và cơ sở dữ liệu. Kế hoạch thay đổi cần nêu rõ các bên bị ảnh hưởng, thời điểm triển khai và cách kiểm tra sau thay đổi.

## Những cách tổ chức dễ gây vấn đề

| Cách tổ chức | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Đưa mọi tài nguyên vào một nhóm lớn | Khó phân quyền, khó phân bổ chi phí và dễ mở rộng phạm vi ảnh hưởng của thay đổi | Chia theo workload, môi trường, vòng đời hoặc trách nhiệm thực tế |
| Nhóm chỉ theo loại tài nguyên, ví dụ mọi máy chủ ở một nơi | Các thành phần của cùng ứng dụng bị phân tán; thay đổi một workload cần phối hợp nhiều đơn vị | Kết hợp tiêu chí chức năng, sở hữu và vòng đời |
| Mỗi tài nguyên có một state riêng | Tăng số lượng giao diện phụ thuộc và gánh nặng vận hành | Chọn state theo đơn vị có thể triển khai, phê duyệt và quản lý độc lập |
| Nhiều nhóm cùng sửa một tài nguyên | Dễ xung đột và không rõ ai chịu trách nhiệm khi xảy ra sự cố | Chỉ định một chủ sở hữu, quy định bên tiêu thụ và quy trình thay đổi |
| Trộn dev và prod trong cùng ranh giới quyền rộng | Thao tác thử nghiệm có thể ảnh hưởng đến sản xuất | Phân tách môi trường và giới hạn quyền theo mức độ quan trọng |
| Dùng nhãn nhưng không kiểm tra | Metadata thiếu hoặc sai, báo cáo và chính sách dựa trên nhãn không đáng tin cậy | Chuẩn hóa giá trị và kiểm tra trong CI/CD hoặc policy engine |
| Phụ thuộc ngầm vào state nội bộ của nhóm khác | Thay đổi cấu trúc bên cung cấp có thể làm hỏng bên tiêu thụ | Công bố output hoặc hợp đồng ổn định, giới hạn dữ liệu được chia sẻ |

## Quy trình rà soát mô hình tài nguyên

Trước khi đưa một cấu trúc IaC vào sử dụng, nhóm có thể rà soát lần lượt:

1. **Liệt kê tài nguyên và mục đích:** xác định workload, môi trường, vùng, tài nguyên dùng chung và quan hệ phụ thuộc.
2. **Xác định phạm vi nền tảng:** chọn account, project, subscription, resource group hoặc cấu trúc tương đương; kiểm tra chính sách và quyền được kế thừa.
3. **Chỉ định chủ sở hữu:** ghi rõ nhóm chịu trách nhiệm, bên sử dụng, bên phê duyệt và đầu mối xử lý sự cố.
4. **Chọn đơn vị mã và state:** nhóm các tài nguyên có vòng đời, quyền truy cập và quy trình thay đổi phù hợp; tránh để nhiều state cùng quản lý một tài nguyên.
5. **Định nghĩa giao diện phụ thuộc:** xác định thông tin nào được công bố giữa các nhóm và cách thay đổi giao diện.
6. **Kiểm tra tác động:** xem kế hoạch thay đổi có vượt qua ranh giới dự kiến hay ảnh hưởng đến môi trường khác không.
7. **Rà soát định kỳ:** kiểm tra tài nguyên mồ côi, nhãn thiếu, quyền không còn cần thiết, drift và chủ sở hữu đã thay đổi.

Một mô hình tài nguyên tốt cần được duy trì cùng với tổ chức và hệ thống. Khi workload chuyển nhóm, dịch vụ dùng chung thay đổi hoặc yêu cầu bảo mật mới xuất hiện, nhóm phải cập nhật cả cấu trúc IaC, quyền truy cập, state và thông tin sở hữu. Việc rà soát định kỳ giúp phát hiện sớm tài nguyên không còn chủ sở hữu hoặc ranh giới đã không còn phù hợp.

## Kết luận

Nhóm tài nguyên giúp tổ chức hạ tầng; phạm vi quản lý quyết định chính sách và quyền có hiệu lực ở đâu; ranh giới sở hữu xác định ai chịu trách nhiệm với vòng đời và thay đổi. Khi thiết kế IaC, cần phối hợp ba yếu tố này với cấu trúc mã, state và các giao diện phụ thuộc. Nhờ đó, mỗi nhóm có thể quản lý phần việc của mình với quyền phù hợp, thay đổi được giới hạn trong phạm vi dự kiến và hạ tầng vẫn kết nối được thành một hệ thống thống nhất.
