# Thiết lập tài khoản Alibaba Cloud và bảo vệ thông tin khôi phục

## 1. Mục tiêu và phạm vi

Tài khoản Alibaba Cloud là điểm bắt đầu để một tổ chức sử dụng dịch vụ điện toán đám mây: tạo VPC, ECS, OSS, cơ sở dữ liệu, triển khai container hoặc serverless, theo dõi vận hành và thanh toán. Nếu tài khoản bị chiếm quyền hoặc không thể khôi phục, tổ chức có thể mất khả năng quản trị toàn bộ hạ tầng, ngay cả khi các ứng dụng vẫn đang chạy. Vì vậy, việc đăng ký tài khoản phải đi cùng thiết kế quyền sở hữu và bảo vệ các phương thức khôi phục.

Bài học thuộc chương **Tài khoản và quản trị tài nguyên** của module **CLOUD_PROVIDERS_ALIBABA**. Sau khi thực hành, người học có thể:

- Phân biệt tài khoản Alibaba Cloud có quyền sở hữu cao nhất với danh tính vận hành được cấp qua Resource Access Management (RAM).
- Chuẩn bị thông tin tổ chức, đăng ký và kiểm tra khả năng truy cập tài khoản một cách có kiểm soát.
- Bảo vệ mật khẩu, xác thực đa yếu tố (MFA), email, số điện thoại và các đầu mối phục vụ khôi phục tài khoản.
- Xây dựng quy trình ứng phó khi mất mật khẩu, mất thiết bị MFA, không còn truy cập email/số điện thoại hoặc nghi ngờ bị chiếm quyền.
- Lập hồ sơ bàn giao và kiểm tra định kỳ để tài khoản vẫn có thể được quản lý khi người phụ trách thay đổi.

Phạm vi của bài là **thiết lập và duy trì quyền kiểm soát tài khoản**, chưa đi sâu cấu hình chính sách RAM phức tạp, mạng VPC hay tài nguyên tính phí. Tên mục và trình tự thao tác trong giao diện Alibaba Cloud có thể thay đổi theo cổng đăng nhập, khu vực và loại tài khoản; khi thao tác thực tế, hãy làm theo nhãn hiện có trong **Account Center**, trang **Security Settings** hoặc tài liệu chính thức tương ứng.

## 2. Hiểu đúng các loại danh tính

### 2.1. Tài khoản Alibaba Cloud và tài khoản RAM

**Tài khoản Alibaba Cloud** (thường gọi là *root account* trong ngữ cảnh quản trị đám mây) đại diện cho chủ sở hữu dịch vụ và quan hệ thanh toán. Danh tính này có quyền rất rộng đối với tài nguyên thuộc tài khoản. Việc dùng danh tính chủ tài khoản mỗi ngày làm tăng tác động nếu mật khẩu hoặc phiên đăng nhập bị lộ.

**RAM user** là danh tính được tạo và cấp quyền trong tài khoản thông qua dịch vụ RAM. **RAM role** là vai trò có thể được một chủ thể đủ điều kiện đảm nhận để nhận các quyền được cấp. Tài khoản RAM phù hợp cho nhiệm vụ vận hành thường ngày, trong khi tài khoản chủ chỉ nên được dùng cho những việc thực sự yêu cầu quyền sở hữu cao nhất hoặc xử lý tình huống khẩn cấp.

| Đối tượng | Dùng khi nào | Nguyên tắc bảo vệ |
| --- | --- | --- |
| Tài khoản Alibaba Cloud (chủ) | Khởi tạo, quản lý thông tin chủ sở hữu, xử lý thao tác chỉ chủ tài khoản mới thực hiện được | MFA; mật khẩu mạnh; hạn chế đăng nhập; có quy trình khôi phục riêng |
| RAM user của nhân sự | Công việc phù hợp với quyền đã được cấp | Quyền tối thiểu; MFA cho truy cập tương tác; thu hồi khi nhân sự đổi vai trò |
| RAM role / thông tin xác thực tạm thời | Ứng dụng, tự động hóa hoặc truy cập được ủy quyền khi dịch vụ hỗ trợ | Ưu tiên thông tin xác thực ngắn hạn; giới hạn phạm vi và thời gian |
| AccessKey | Gọi API khi thực sự cần | Không tạo hoặc nhúng AccessKey dài hạn của tài khoản chủ; lưu bí mật an toàn và luân chuyển theo quy trình |

MFA và mật khẩu bảo vệ **bước đăng nhập**; RAM bảo vệ **quyền thực hiện hành động**. Hai lớp kiểm soát này bổ sung cho nhau, nhưng RAM không làm giảm đặc quyền vốn có của danh tính chủ tài khoản.

### 2.2. Tại sao thông tin khôi phục là tài sản bảo mật

Một mật khẩu mạnh sẽ ít giá trị nếu kẻ tấn công kiểm soát hộp thư nhận liên kết đặt lại mật khẩu, số điện thoại nhận mã xác minh hoặc người có quyền yêu cầu thay đổi thông tin tài khoản. Ngược lại, tổ chức cũng có thể bị khóa truy cập khi người duy nhất giữ thiết bị MFA nghỉ việc.

```mermaid
flowchart TD
    A["Tài khoản Alibaba Cloud"] --> B["Đăng nhập: mật khẩu và MFA"]
    A --> C["Kênh xác minh: email, số điện thoại"]
    A --> D["Hồ sơ chủ sở hữu và hỗ trợ"]
    A --> E["RAM: người dùng và vai trò vận hành"]
    B --> F["Bảo vệ truy cập"]
    C --> G["Quy trình khôi phục"]
    D --> G
    E --> H["Giới hạn đặc quyền hằng ngày"]
    F --> I["Duy trì quyền kiểm soát hạ tầng"]
    G --> I
    H --> I
```

Một thiết kế tốt phải trả lời đồng thời hai câu hỏi: **Ai được quyền sử dụng tài khoản hôm nay?** và **Ai có thể chứng minh quyền sở hữu để khôi phục tài khoản ngày mai?**

## 3. Chuẩn bị trước khi đăng ký

### 3.1. Xác định bên sở hữu và cổng đăng ký

Trước khi tạo tài khoản, ghi nhận tổ chức hoặc cá nhân chịu trách nhiệm pháp lý, vận hành và thanh toán. Với môi trường doanh nghiệp, nên dùng thông tin thuộc quyền quản lý của tổ chức; tránh để tài khoản sản xuất gắn với email cá nhân hoặc số điện thoại của một người không có kế hoạch bàn giao.

Alibaba Cloud có các cổng và quy trình tài khoản phục vụ thị trường khác nhau. Cần xác nhận cổng chính thức, quốc gia/khu vực đăng ký, yêu cầu xác minh danh tính, tiền tệ và phương thức thanh toán phù hợp **trước khi** cung cấp thông tin. Không suy ra rằng một tài khoản tại mọi cổng đều có cùng quy trình xác minh hoặc quyền truy cập sản phẩm. Việc chọn **region** để triển khai ECS/OSS/VPC là bước thiết kế tài nguyên sau này, khác với việc chọn thị trường/cổng đăng ký tài khoản.

Danh mục cần chuẩn bị:

1. **Chủ sở hữu:** tên pháp nhân hoặc người đứng tên, đầu mối kỹ thuật và đầu mối tài chính.
2. **Email kiểm soát được:** hộp thư của tổ chức với MFA riêng; quản trị tên miền, gia hạn tên miền và quyền khôi phục email phải rõ ràng.
3. **Số điện thoại phù hợp:** số còn hoạt động, có thể nhận xác minh nếu được yêu cầu, có quy trình đổi người phụ trách.
4. **Trình quản lý mật khẩu hoặc kho bí mật:** nơi được tổ chức cho phép lưu thông tin xác thực và tài liệu bàn giao có giới hạn truy cập.
5. **Phương án MFA:** ứng dụng xác thực hoặc phương thức khác được giao diện tài khoản thực tế hỗ trợ; xác định cách thay thiết bị khi thiết bị cũ không còn.
6. **Phương thức thanh toán và chính sách chi phí:** người phê duyệt, cách nhận thông báo thanh toán, giới hạn ngân sách hoặc cảnh báo chi phí khi tính năng được cung cấp.

> Không nên dùng một hộp thư dùng chung, một máy cá nhân hoặc một số điện thoại của nhân sự làm điểm khôi phục duy nhất nếu không có quản lý quyền sở hữu và bàn giao.

### 3.2. Lập hồ sơ tài khoản tối thiểu

Đặt mã tham chiếu dễ nhận diện, chẳng hạn `cloud-alibaba-prod`, để phân biệt tài khoản sản xuất với tài khoản thử nghiệm. Hồ sơ này chỉ chứa **thông tin định tuyến và trách nhiệm**, không chứa mật khẩu, mã OTP, mã khôi phục hay khóa bí mật dưới dạng văn bản thuần.

| Trường hồ sơ | Ví dụ minh họa | Người chịu trách nhiệm |
| --- | --- | --- |
| Mã tham chiếu | `cloud-alibaba-prod` | Platform owner |
| Cổng đăng nhập | URL chính thức đã được bộ phận an ninh xác minh | Platform owner |
| Chủ sở hữu | Bộ phận hoặc pháp nhân được phê duyệt | Account owner |
| Email và số điện thoại khôi phục | **Tham chiếu** đến bản ghi đã kiểm soát, không ghi bí mật ở đây | Account owner |
| Phương thức MFA | Loại phương thức, thiết bị/người bảo quản, phương án thay thế được hỗ trợ | Security owner |
| Đường dẫn tài liệu ứng cứu | Vị trí runbook và đầu mối hỗ trợ chính thức | Security owner |
| Ngày kiểm tra gần nhất | Ngày thử truy cập và đối chiếu thông tin không gây gián đoạn | Platform owner |

## 4. Quy trình thiết lập tài khoản an toàn

Các bước sau thể hiện mục đích và thứ tự kiểm soát. Tên nút trên giao diện có thể khác nhau; hãy chọn cổng thuộc tên miền Alibaba Cloud chính thức và kiểm tra HTTPS, tên miền đầy đủ trước khi nhập thông tin.

### Bước 1 — Đăng ký và xác minh thông tin sở hữu

1. Truy cập trang đăng ký tài khoản Alibaba Cloud phù hợp với thị trường đã chọn. Không mở đường dẫn đăng ký từ email hoặc tin nhắn lạ.
2. Khai báo thông tin theo yêu cầu tại cổng: email/số điện thoại, mật khẩu, quốc gia/khu vực và các dữ liệu khác nếu được yêu cầu.
3. Hoàn tất xác minh email, số điện thoại, danh tính hoặc phương thức thanh toán theo quy trình áp dụng. Một số loại tài khoản/dịch vụ có thể có bước xác minh bổ sung.
4. Đăng nhập và đối chiếu chủ sở hữu, phương thức liên hệ, cổng tài khoản và thông tin thanh toán trước khi cấp quyền cho người khác hoặc tạo tài nguyên.

Không sử dụng email kiểm soát bởi nhà thầu hoặc nhân sự sắp nghỉ việc để nhận thông báo sở hữu. Nếu tài khoản đã tồn tại, phải xác định ai là chủ sở hữu trước khi tạo tài khoản trùng lặp.

### Bước 2 — Thiết lập mật khẩu và MFA

Mật khẩu tài khoản chủ cần **dài, duy nhất**, sinh bằng trình quản lý mật khẩu và không dùng lại ở email, Git, VPN hoặc công cụ nội bộ. Nơi lưu mật khẩu cần yêu cầu xác thực mạnh, có kiểm soát truy cập và cơ chế bàn giao được phê duyệt.

Trong phần thiết lập bảo mật của tài khoản, bật **MFA** bằng phương thức đang được Alibaba Cloud hỗ trợ cho loại tài khoản đó. Với MFA dùng ứng dụng tạo mã theo thời gian (TOTP), chỉ quét mã thiết lập từ phiên đăng nhập chính thức và xác minh rằng mã thử nghiệm được chấp nhận. Không chụp hoặc gửi mã QR, khóa bí mật thiết lập MFA qua email hay nhóm chat. Khi nền tảng cung cấp phương thức sao lưu/khôi phục MFA, lưu trữ và phân quyền sử dụng theo hướng dẫn chính thức, tách biệt với thiết bị sử dụng thường ngày.

Sau khi bật MFA, thực hiện một lần **đăng xuất và đăng nhập lại có giám sát** để bảo đảm người được ủy quyền có thể hoàn tất xác minh. Không chủ động làm mất hoặc tắt thiết bị MFA để thử nghiệm.

### Bước 3 — Kiểm tra kênh xác minh và khôi phục

Trong phần cài đặt tài khoản/bảo mật, xem các địa chỉ email, số điện thoại và phương thức xác minh đang liên kết. Xác nhận rằng:

- Email còn nhận được thông báo, có MFA riêng và có quy trình lấy lại quyền truy cập nếu nhà cung cấp email bị sự cố.
- Số điện thoại thuộc quyền quản lý hợp lệ, số thuê bao còn hiệu lực, và có đầu mối xử lý khi mất SIM/đổi số.
- Người có quyền sửa thông tin này đã được xác định; thay đổi thông tin nhạy cảm cần được ghi nhận, xác minh và thông báo cho chủ sở hữu.
- Những tùy chọn khôi phục bổ sung thực sự **được nền tảng hỗ trợ** đã được thiết lập; không tự giả định lúc nào cũng có mã dự phòng hay địa chỉ email khôi phục thứ hai.

Chỉ sử dụng quy trình cập nhật do Alibaba Cloud hiển thị. Thay email, số điện thoại hoặc thiết bị MFA thường yêu cầu xác minh bổ sung; không cắt bỏ phương thức cũ khi phương thức mới chưa được xác nhận hoạt động.

### Bước 4 — Hoàn thiện hồ sơ và thông báo

Đối chiếu tên chủ sở hữu, đầu mối nhận thông báo bảo mật, hóa đơn và thanh toán. Nếu tài khoản sử dụng cho doanh nghiệp, hoàn tất xác minh danh tính hoặc doanh nghiệp khi cổng/dịch vụ yêu cầu. Xác nhận kênh nào sẽ nhận thông báo về thay đổi tài khoản, sự kiện an ninh và chi phí.

Nếu bật cảnh báo hoặc nhật ký truy cập, kiểm tra nơi nhận và người theo dõi thực tế. Alibaba Cloud có các dịch vụ như **ActionTrail** phục vụ theo dõi sự kiện thao tác/API và các dịch vụ giám sát, nhưng phạm vi sự kiện ghi nhận, lưu trữ và chi phí phụ thuộc cấu hình. Không coi việc bật một dịch vụ ghi log là bằng chứng rằng mọi sự kiện đăng nhập hoặc mọi hành vi đều đã được lưu đầy đủ.

### Bước 5 — Thiết lập mô hình vận hành qua RAM

Sau khi bảo vệ tài khoản chủ, cấp cho nhân sự vận hành danh tính RAM hoặc cơ chế liên kết danh tính tổ chức được hỗ trợ. Chỉ cấp quyền cần thiết cho công việc, áp dụng MFA cho truy cập tương tác khi có thể, và định kỳ rà soát quyền. Tự động hóa nên ưu tiên RAM role hoặc thông tin xác thực tạm thời phù hợp thay cho khóa truy cập dài hạn. Không tạo AccessKey của tài khoản chủ cho script, CI/CD hoặc ứng dụng.

Đối với tổ chức, phân biệt rõ **người giữ quyền sở hữu tài khoản**, **người quản trị hệ thống** và **người phụ trách thanh toán**. Việc một người có thể tạo ECS hoặc đọc OSS không có nghĩa họ cần quyền thay đổi thông tin khôi phục.

### Bước 6 — Ghi nhận và bàn giao

Cập nhật hồ sơ tài khoản, vị trí runbook, đầu mối hỗ trợ, người phê duyệt thay đổi và lịch rà soát. Phân quyền tài liệu đủ để người có trách nhiệm khôi phục tài khoản truy cập được trong sự cố, nhưng không công khai thông tin có thể bị lợi dụng để mạo danh chủ sở hữu.

## 5. Mô hình đe dọa đối với thông tin khôi phục

| Rủi ro | Tình huống điển hình | Biện pháp phòng ngừa và phát hiện |
| --- | --- | --- |
| Chiếm hộp thư khôi phục | Kẻ tấn công đọc liên kết đặt lại mật khẩu | MFA của email, kiểm soát chuyển tiếp email, cảnh báo đăng nhập lạ, quản trị tên miền |
| Chiếm số điện thoại | Đổi SIM trái phép, chuyển quyền quản lý số | Bảo vệ hợp đồng thuê bao, thông báo thay SIM/đổi số, kênh xác minh bổ sung khi được hỗ trợ |
| Mất thiết bị MFA | Thiết bị hỏng, thất lạc, nhân viên nghỉ việc | Quy trình bàn giao/thay thế thiết bị và hỗ trợ khôi phục đã được kiểm tra từ trước |
| Phishing | Trang đăng nhập hoặc email hỗ trợ giả mạo | Kiểm tra URL chính thức, dùng trình quản lý mật khẩu nhận diện đúng tên miền, không cung cấp OTP cho người gọi |
| Rò rỉ mật khẩu, AccessKey hoặc phiên truy cập | Secret nằm trong Git, log, ticket hoặc chat | Kho bí mật, RAM với quyền tối thiểu, thu hồi/luân chuyển thông tin xác thực, rà soát hoạt động |
| Mất quyền sở hữu tổ chức | Email/số điện thoại thuộc cá nhân đã nghỉ | Chủ sở hữu tổ chức, hồ sơ bàn giao, rà soát định kỳ, ít nhất hai người tham gia quy trình ứng cứu theo phân quyền |
| Thay đổi thông tin trái phép | Email/MFA liên kết bị thay khi tài khoản đã bị chiếm | Thông báo thay đổi bảo mật, kiểm tra lịch sử phù hợp, quy trình phản ứng khẩn cấp |

### 5.1. Chuỗi phụ thuộc phải được bảo vệ

Khả năng khôi phục Alibaba Cloud có thể phụ thuộc vào nhiều hệ thống nằm **ngoài** Alibaba Cloud:

- Email doanh nghiệp phụ thuộc vào nhà cung cấp email, quyền quản trị hệ thống thư và tên miền.
- Tên miền phụ thuộc vào tài khoản registrar, DNS, thời hạn gia hạn và kênh thanh toán.
- Số điện thoại phụ thuộc vào nhà mạng, quyền quản lý thuê bao và tình trạng SIM.
- Kho mật khẩu phụ thuộc vào cơ chế đăng nhập, MFA và quy trình truy cập khẩn cấp của chính kho đó.
- Thiết bị MFA phụ thuộc vào việc bảo quản, thay thiết bị và phương án khôi phục được hỗ trợ.

Ví dụ: `ops@example.invalid` là hộp thư khôi phục, nhưng tên miền đã hết hạn và không ai còn quyền quản trị registrar. Khi đó, dù tài khoản Alibaba Cloud chưa bị xâm nhập, tổ chức có thể không nhận được email xác minh để đổi mật khẩu. Vì thế, lịch kiểm tra khôi phục phải bao gồm cả các phụ thuộc bên ngoài.

### 5.2. Bảo vệ dữ liệu nhưng vẫn có thể ứng cứu

Áp dụng nguyên tắc **hai người kiểm soát** cho các hành động đặc biệt nhạy cảm theo chính sách tổ chức: một người đề xuất, một người độc lập xác minh/phê duyệt. Đối với thông tin như mật khẩu, seed MFA, mã xác minh hay giấy tờ định danh, sử dụng kho đã phê duyệt và phân quyền truy cập; không chép vào ticket hoặc tài liệu nhóm. Quy trình khôi phục nên ghi rõ *ai được yêu cầu*, *ai phê duyệt*, *điều kiện kích hoạt* và *cách ghi nhận sau thao tác*.

Không đồng nhất việc phân chia trách nhiệm với việc chia sẻ cùng một tài khoản chủ cho nhiều người đăng nhập hằng ngày. Tài khoản chủ nên hiếm khi được sử dụng; mỗi quản trị viên có danh tính vận hành riêng để truy vết được hành động.

## 6. Quy trình khôi phục theo tình huống

Trước khi xử lý, nhân sự phụ trách cần xác nhận đang truy cập **cổng Alibaba Cloud chính thức**, phân biệt sự cố mất thông tin xác thực với dấu hiệu tài khoản bị chiếm. Những bước như đặt lại mật khẩu, thay kênh liên lạc hoặc gỡ MFA có thể bị kiểm tra danh tính bổ sung. Không có một quy trình tự phục hồi bảo đảm thành công cho mọi trường hợp; nếu không còn phương thức xác minh hợp lệ, cần liên hệ kênh hỗ trợ chính thức.

### Tình huống A — Quên mật khẩu, vẫn kiểm soát các kênh xác minh

1. Mở trực tiếp trang đăng nhập chính thức và chọn chức năng **quên/đặt lại mật khẩu** nếu được cung cấp.
2. Hoàn tất bước xác minh bằng các kênh mà hệ thống yêu cầu; không chuyển tiếp liên kết hoặc mã xác minh cho người khác.
3. Đặt mật khẩu mới duy nhất; cập nhật bản ghi trong kho mật khẩu được phép sử dụng.
4. Xác minh đăng nhập, trạng thái MFA, email/số điện thoại liên kết và các thay đổi bảo mật gần đây.
5. Nếu có dấu hiệu lộ thông tin xác thực, thu hồi phiên/khóa bị ảnh hưởng bằng khả năng được nền tảng hỗ trợ, kiểm tra quyền RAM và hoạt động tài khoản.

### Tình huống B — Mất điện thoại hoặc ứng dụng MFA

1. Báo sự cố cho đầu mối an ninh/chủ tài khoản; đánh giá thiết bị bị **mất cắp** hay chỉ **hỏng** để quyết định mức độ khẩn cấp.
2. Kiểm tra phương thức thay thế/khôi phục MFA mà tài khoản thực sự đã cấu hình và tài liệu Alibaba Cloud hướng dẫn cho loại tài khoản đó.
3. Nếu còn đăng nhập hợp lệ và giao diện cho phép chuyển phương thức MFA, thực hiện thay đổi có phê duyệt, xác minh phương thức mới trước khi loại bỏ phương thức cũ.
4. Nếu không còn yếu tố xác minh bắt buộc, dùng quy trình xác minh danh tính và hỗ trợ chính thức; tuyệt đối không yêu cầu nhân viên hỗ trợ hoặc người khác bỏ qua xác minh.
5. Sau khi phục hồi, rà soát lịch sử đăng nhập/thao tác sẵn có và cập nhật hồ sơ quản lý thiết bị MFA.

### Tình huống C — Không còn truy cập email hoặc số điện thoại

1. Xác định kênh bị mất và nguyên nhân: hộp thư khóa, hết hạn tên miền, ngừng số thuê bao, đổi SIM hoặc nghi ngờ bị chiếm.
2. Ưu tiên khôi phục quyền kiểm soát kênh đó thông qua nhà cung cấp email, tên miền hoặc nhà mạng theo đúng quyền sở hữu tổ chức.
3. Nếu còn phương thức xác minh khác, dùng luồng cập nhật thông tin trong Account Center theo yêu cầu hiện hành.
4. Nếu tất cả kênh cần thiết đều không sử dụng được, liên hệ hỗ trợ Alibaba Cloud qua cổng chính thức. Chuẩn bị thông tin chứng minh quyền sở hữu mà bộ phận hỗ trợ yêu cầu, chẳng hạn hồ sơ tổ chức, giao dịch thanh toán và dữ liệu đăng ký phù hợp; chỉ gửi tài liệu qua kênh được xác minh.
5. Sau khi cập nhật kênh khôi phục, kiểm tra thử nhận thông báo không nhạy cảm và hoàn tất bàn giao thông tin mới.

### Tình huống D — Nghi ngờ tài khoản đã bị chiếm quyền

Đây là sự cố an ninh, không đơn thuần là yêu cầu đặt lại mật khẩu. Kích hoạt quy trình ứng cứu của tổ chức: ghi lại thời điểm và dấu hiệu, dùng thiết bị/kênh tin cậy, bảo vệ email và số điện thoại, liên hệ hỗ trợ chính thức nếu mất kiểm soát. Khi có đủ quyền hợp lệ, thay thông tin xác thực bị lộ, vô hiệu hóa hoặc luân chuyển AccessKey liên quan, rà soát RAM và các thay đổi tài nguyên, đối chiếu hoạt động/chi phí bất thường.

Ưu tiên lưu chứng cứ theo chính sách an ninh của tổ chức trước những thay đổi có thể xóa dấu vết. Không khẳng định đã an toàn chỉ vì đăng nhập trở lại được; cần kiểm tra phạm vi truy cập trái phép, tài nguyên được tạo/sửa, ảnh hưởng dữ liệu và hóa đơn phát sinh.

### Tình huống E — Người quản trị nghỉ việc hoặc chuyển bộ phận

1. Xác minh tài khoản chủ vẫn thuộc quyền quản lý tổ chức và kênh khôi phục không còn phụ thuộc vào người rời vị trí.
2. Thu hồi hoặc điều chỉnh quyền RAM, phiên truy cập và thông tin xác thực thuộc phạm vi bàn giao theo quy trình nhân sự.
3. Chuyển trách nhiệm quản lý thiết bị MFA, email/số điện thoại liên kết nếu cần qua luồng thay đổi được hỗ trợ; yêu cầu người phê duyệt độc lập xác nhận.
4. Cập nhật runbook, đầu mối thanh toán và lịch kiểm tra; lưu biên bản bàn giao theo chính sách.

## 7. Runbook khôi phục và quản trị thay đổi

Một runbook giúp đội vận hành hành động thống nhất khi khẩn cấp. Tài liệu này phải truy cập được ngay cả khi hệ thống nội bộ hoặc SSO bị gián đoạn. Không lưu bí mật vào runbook; chỉ tham chiếu đến kho bí mật hoặc quy trình kiểm soát bí mật của tổ chức.

Ví dụ cấu trúc hồ sơ **minh họa**, cần điền bằng thông tin đã phê duyệt khi triển khai thực tế:

```yaml
account_reference: cloud-alibaba-prod
provider: Alibaba Cloud
portal_reference: "URL chính thức đã được xác minh"
owner_role: "Người chịu trách nhiệm sở hữu tài khoản"
security_approver_role: "Người phê duyệt độc lập"
recovery_channels_reference: "Mã bản ghi trong kho quản trị tài khoản"
mfa_custody_reference: "Mã quy trình quản lý thiết bị MFA"
support_reference: "Đường dẫn hỗ trợ chính thức đã xác minh"
incident_runbook_reference: "SEC-CLOUD-ACCOUNT-RECOVERY"
last_review_date: "YYYY-MM-DD"
```

Quy trình xử lý yêu cầu thay đổi thông tin khôi phục nên có các điểm kiểm soát:

| Giai đoạn | Bằng chứng tối thiểu | Điều kiện hoàn tất |
| --- | --- | --- |
| Mở yêu cầu | Lý do, tài khoản tham chiếu, người yêu cầu, thời điểm | Có mã yêu cầu và người chịu trách nhiệm |
| Xác minh | Đối chiếu qua kênh tin cậy đã đăng ký trước; đánh giá rủi ro | Người yêu cầu có thẩm quyền |
| Phê duyệt | Phê duyệt độc lập theo chính sách | Được phép tiếp tục thao tác nhạy cảm |
| Thực hiện | Thay đổi trên cổng chính thức; không ghi bí mật vào biên bản | Phương thức mới được xác minh thành công |
| Kiểm tra | Đăng nhập/xác minh theo cách an toàn; theo dõi thông báo thay đổi | Không gây mất quyền truy cập của tổ chức |
| Hoàn tất | Cập nhật runbook, nhật ký thay đổi, chủ sở hữu và ngày rà soát tiếp theo | Có thể truy vết người, lý do và kết quả |

Việc giữ tài liệu và quyền phê duyệt ở nhiều vai trò không có nghĩa người được phê duyệt đều cần biết mật khẩu chủ. Họ cần chứng minh yêu cầu là hợp lệ, còn thao tác được thực hiện thông qua phương thức an toàn được tổ chức quy định.

## 8. Thực hành: thiết lập và tự đánh giá khả năng khôi phục

**Bối cảnh:** Một nhóm phát triển chuẩn bị vận hành ứng dụng trên Alibaba Cloud với ECS, OSS và cơ sở dữ liệu. Nhóm có một tài khoản do công ty sở hữu và ba người vận hành. Mục tiêu của bài thực hành là bảo đảm không mất quyền quản trị khi một người nghỉ việc hoặc mất điện thoại. Không cần tạo tài nguyên tính phí để hoàn thành bài.

**Điều kiện:** Người thực hành được chủ tài khoản cho phép xem và thay đổi cấu hình bảo mật liên quan. Chỉ thực hiện đổi mật khẩu, email, số điện thoại hoặc MFA trên tài khoản thật khi có phê duyệt và kế hoạch khôi phục thích hợp; các bước xem thông tin và mô phỏng trên giấy có thể làm trước.

### Phần A — Kiểm kê trạng thái

1. Xác định cổng đăng nhập, tên/mã tham chiếu tài khoản và đầu mối sở hữu chính thức.
2. Kiểm tra tài khoản chủ đã bật MFA chưa; ghi lại **trạng thái bật/tắt** và người quản lý thiết bị, không chép mã OTP/seed.
3. Kiểm tra email, số điện thoại và kênh thông báo bảo mật; ghi nhận người quản lý mỗi kênh, không công bố dữ liệu cá nhân ra nhóm học tập.
4. Kiểm tra quyền sử dụng tài khoản chủ trong công việc hằng ngày; liệt kê các nhiệm vụ có thể chuyển cho RAM user/role được cấp quyền tương ứng.
5. Đánh giá hộp thư khôi phục và tên miền: nếu không thể truy cập Alibaba Cloud, ai có thể khôi phục email và ai duy trì tên miền?

### Phần B — Củng cố cấu hình

1. Tạo hoặc cập nhật mật khẩu mạnh, duy nhất trong kho bí mật được phép sử dụng **nếu** người học được ủy quyền thay đổi.
2. Bật MFA được hỗ trợ nếu đang thiếu, với người sở hữu và người phê duyệt được xác định; kiểm tra đăng nhập lại an toàn.
3. Khắc phục các kênh khôi phục lỗi thời qua quy trình chính thức; không bỏ phương thức cũ trước khi phương thức mới được xác minh.
4. Kiểm tra người vận hành dùng RAM thay vì chia sẻ mật khẩu chủ; đề xuất phạm vi quyền cụ thể cho công việc.
5. Tạo hồ sơ runbook theo mẫu ở phần 7 trong hệ thống quản lý tài liệu được phê duyệt.

### Phần C — Diễn tập trên giấy (*tabletop*)

Giả định lúc 09:00, người giữ thiết bị MFA của tài khoản chủ báo mất điện thoại và người đó sẽ nghỉ việc vào cuối ngày. Hãy mô tả người tiếp nhận sự cố, người xác minh quyền sở hữu, kênh khôi phục nào vẫn hoạt động, lúc nào liên hệ hỗ trợ Alibaba Cloud và bằng chứng nào cần lưu. Sau đó xét thêm tình huống email khôi phục bị khóa cùng lúc.

Diễn tập chỉ kiểm tra **khả năng ra quyết định và liên hệ**; không cố tình xóa thiết bị MFA, mất SIM hoặc vô hiệu hóa tài khoản để thử nghiệm. Nếu không thể chỉ ra đầu mối có thẩm quyền hoặc phương án được nền tảng hỗ trợ, ghi nhận đó là khoảng trống cần xử lý trước khi đưa hệ thống quan trọng lên tài khoản.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng mong đợi |
| --- | --- |
| Quyền sở hữu rõ ràng | Có người/phòng ban chịu trách nhiệm và cổng đăng nhập chính thức |
| Bảo vệ đăng nhập | Mật khẩu duy nhất, MFA được cấu hình và thử đăng nhập an toàn |
| Kênh khôi phục hoạt động | Email/số điện thoại đúng, có người quản lý và phương án xử lý khi bị mất |
| Phân quyền hợp lý | Công việc thường ngày có thể dùng RAM; không dựa vào chia sẻ tài khoản chủ |
| Có khả năng bàn giao | Runbook có người phê duyệt, đầu mối hỗ trợ và ngày rà soát |
| Diễn tập có kết quả | Ghi nhận đường xử lý cho mất MFA và mất đồng thời các kênh, cùng khoảng trống cần khắc phục |

## 9. Bảo trì định kỳ và các lỗi thường gặp

Thiết lập một lần là chưa đủ. Trong quá trình vận hành, email có thể đổi nhà cung cấp, người phụ trách chuyển vị trí, số điện thoại ngừng sử dụng, còn hình thức xác minh thay đổi theo nền tảng. Lịch kiểm tra có thể dựa trên mức độ quan trọng của tài khoản; ví dụ rà soát hàng quý và ngay khi có biến động nhân sự, số điện thoại, tên miền hoặc cảnh báo bảo mật.

Mỗi kỳ rà soát nên xác nhận quyền sở hữu, MFA, khả năng truy cập hộp thư liên kết, tình trạng thuê bao số điện thoại, đầu mối dự phòng theo chính sách, quyền RAM, cảnh báo bất thường, hóa đơn và bản cập nhật runbook. Khi cần kiểm tra tính sẵn sàng, ưu tiên hoạt động **không gây gián đoạn** thay vì kích hoạt thật quy trình khóa hoặc đặt lại thông tin đăng nhập.

Các sai lầm cần tránh:

- **Dùng tài khoản chủ cho CI/CD:** Một AccessKey lộ có thể dẫn đến kiểm soát rộng. Nên phân quyền qua RAM và sử dụng thông tin xác thực tạm thời khi phù hợp.
- **Mặc định email có MFA là đủ:** Nếu tên miền hết hạn, người quản trị email mất quyền hoặc email tự chuyển tiếp đến hộp thư lạ, khôi phục vẫn có thể bị lợi dụng.
- **Lưu QR/seed MFA trong wiki nhóm:** Bất kỳ ai đọc được seed có thể tạo mã giống thiết bị xác thực. Chỉ lưu qua quy trình bí mật được phê duyệt.
- **Giữ số điện thoại của người nghỉ việc:** Xác minh có thể đến người không còn được ủy quyền. Cần thay qua quy trình có kiểm soát trước ngày bàn giao.
- **Coi hỗ trợ là cách bỏ qua xác minh:** Nhà cung cấp có thể yêu cầu chứng minh quyền sở hữu và không bảo đảm khôi phục ngay. Phải bảo vệ các kênh và thông tin đăng ký từ trước.
- **Không kiểm tra thay đổi sau sự cố:** Đổi mật khẩu không tự động thu hồi mọi khóa API, phiên truy cập hoặc hoàn tác tài nguyên đã bị chỉnh sửa.

## 10. Nguyên tắc mang sang các bài tiếp theo

Tài khoản là ranh giới quyền sở hữu bao trùm VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, giám sát và chi phí. Các bài triển khai sau phải kế thừa nền tảng đã thiết lập ở đây: tài khoản chủ được bảo vệ, người vận hành có danh tính RAM phù hợp, thông tin xác thực của ứng dụng được quản lý an toàn, và tổ chức có thể khôi phục quyền truy cập khi xảy ra sự cố.

Khi tạo tài nguyên mới, luôn gắn trách nhiệm với **ai sở hữu tài khoản**, **ai được cấp quyền thao tác** và **ai có khả năng khôi phục**. Đây là ba điều kiện nền tảng để vận hành Alibaba Cloud an toàn và bền vững.
