# Xác định tài sản cần bảo vệ

Trong **Security by Design**, câu hỏi đầu tiên của một thiết kế an toàn không phải là “nên bật công cụ bảo mật nào?” mà là **“hệ thống đang bảo vệ điều gì, cho ai, và nếu điều đó bị xâm phạm thì hậu quả ra sao?”**. Câu trả lời xác định phạm vi kiến trúc, ranh giới tin cậy, quyền truy cập, các lớp phòng vệ và phương án xử lý sự cố ngay từ giai đoạn thiết kế.

Một tài sản (*asset*) là bất kỳ thông tin, khả năng, thành phần hoặc nguồn lực nào có giá trị với tổ chức hoặc người sử dụng và cần được bảo vệ. Cơ sở dữ liệu là một tài sản, nhưng **tính đúng đắn của số dư tài khoản**, **quyền phê duyệt giao dịch**, **khóa ký phiên đăng nhập**, **khả năng khôi phục đơn hàng** cũng là tài sản. Chỉ lập danh sách máy chủ sẽ bỏ sót nhiều thứ quan trọng nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện tài sản thông tin, tài sản nghiệp vụ, danh tính, bí mật và các thành phần hỗ trợ trong một kiến trúc.
2. Xác định chủ sở hữu, vị trí, luồng di chuyển, vòng đời và các phụ thuộc của từng tài sản.
3. Đánh giá tác động khi **bí mật (Confidentiality)**, **toàn vẹn (Integrity)** hoặc **sẵn sàng (Availability)** của tài sản bị xâm phạm.
4. Ưu tiên những tài sản cần bảo vệ trước và chuyển kết quả thành yêu cầu thiết kế bảo mật có thể kiểm chứng.
5. Duy trì danh mục tài sản khi hệ thống, nhà cung cấp hoặc quy trình nghiệp vụ thay đổi.

## 2. “Tài sản” rộng hơn “thành phần kỹ thuật”

Để tìm đủ tài sản, cần nhìn từ **kết quả nghiệp vụ** xuống **dữ liệu, quyền hạn và hệ thống** hỗ trợ kết quả đó.

| Nhóm tài sản | Ví dụ | Điều gì có thể xảy ra nếu bị xâm phạm? |
|---|---|---|
| Dữ liệu cá nhân và dữ liệu khách hàng | Hồ sơ người dùng, địa chỉ, lịch sử đơn hàng | Lộ thông tin, mất quyền riêng tư, khiếu nại hoặc nghĩa vụ xử lý sự cố |
| Dữ liệu và trạng thái nghiệp vụ | Giá bán, số dư, trạng thái thanh toán, tồn kho | Gian lận, tính tiền sai, đơn hàng không thể đối soát |
| Bí mật và vật liệu mật mã | API key, private key, khóa mã hóa, refresh token | Giả mạo dịch vụ, truy cập trái phép, giải mã dữ liệu |
| Danh tính và đặc quyền | Tài khoản quản trị, service account, quyền triển khai | Chiếm quyền kiểm soát hoặc thay đổi quy tắc vận hành |
| Chức năng và quy trình quan trọng | Tạo đơn, hoàn tiền, phê duyệt, khôi phục dịch vụ | Lạm dụng quy trình, bỏ qua bước xác nhận, gián đoạn kinh doanh |
| Nền tảng và phụ thuộc vận hành | DNS, IdP, message broker, KMS, cơ sở dữ liệu, hạ tầng mạng | Mất khả năng xác thực, xử lý hoặc phục hồi |
| Chuỗi cung ứng phần mềm | Mã nguồn, dependency, bản build, pipeline CI/CD, registry | Đưa mã độc hoặc cấu hình sai vào môi trường sản xuất |
| Bản sao và dữ liệu dẫn xuất | Backup, log, trace, file export, cache, báo cáo phân tích | Rò rỉ gián tiếp, khôi phục sai hoặc mất bằng chứng điều tra |

**Phân biệt ba khái niệm:**

- **Tài sản:** thứ cần giữ an toàn, ví dụ “tính chính xác của trạng thái thanh toán”.
- **Nơi chứa hoặc xử lý tài sản:** bảng `payments`, API thanh toán, hàng đợi sự kiện và bản sao lưu.
- **Biện pháp bảo vệ:** phân quyền, xác thực chữ ký webhook, giao dịch cơ sở dữ liệu, giám sát và kiểm thử khôi phục.

Một tài sản có thể xuất hiện ở nhiều nơi; một thành phần kỹ thuật có thể chứa nhiều tài sản với yêu cầu bảo vệ khác nhau.

## 3. Xác định giá trị bảo vệ bằng CIA và tác động nghiệp vụ

Tam giác **CIA** là điểm xuất phát để mô tả điều cần bảo vệ:

| Thuộc tính | Câu hỏi thiết kế | Ví dụ vi phạm |
|---|---|---|
| **Confidentiality – Bí mật** | Ai được phép đọc hoặc suy ra thông tin này? | Người dùng A đọc được địa chỉ của người dùng B |
| **Integrity – Toàn vẹn** | Ai được phép tạo, sửa, xóa; thay đổi nào phải kiểm chứng và truy vết? | Đơn hàng được đánh dấu “đã thanh toán” khi chưa có xác nhận hợp lệ |
| **Availability – Sẵn sàng** | Dịch vụ hoặc dữ liệu cần sẵn sàng đến mức nào để duy trì nghiệp vụ? | Hệ thống đặt hàng không hoạt động trong giờ cao điểm |

Tùy tài sản, cần xét thêm **tính xác thực** (nguồn gửi có thật hay không), **khả năng truy vết** (ai đã làm gì) và **quyền riêng tư** (thu thập, sử dụng, lưu giữ dữ liệu đúng mục đích). Chẳng hạn, một webhook thanh toán phải bảo đảm **nguồn gửi xác thực** và **nội dung toàn vẹn**, không chỉ sử dụng HTTPS.

### Đánh giá tác động trước khi đánh giá khả năng bị tấn công

Khi chưa có dữ liệu rủi ro chi tiết, có thể dùng thang tác động sơ bộ:

- **Cao:** có thể gây mất tiền, tiết lộ dữ liệu nhạy cảm trên diện rộng, chiếm quyền đặc quyền hoặc ngừng quy trình thiết yếu.
- **Trung bình:** làm gián đoạn một phần dịch vụ, yêu cầu can thiệp thủ công hoặc ảnh hưởng đến một tập người dùng giới hạn.
- **Thấp:** tác động nhỏ, dễ đảo ngược, không làm lộ thông tin nhạy cảm hoặc ảnh hưởng quy trình trọng yếu.

Đánh giá riêng cho từng thuộc tính CIA. Một bảng giá sản phẩm công khai có thể có **bí mật thấp** nhưng **toàn vẹn cao**. Khóa ký truy cập có thể có **bí mật rất quan trọng**, dù chỉ là một tệp vài kilobyte. Mức phân loại dữ liệu (“Công khai”, “Nội bộ”, “Hạn chế”...) cũng **không tự động bằng** mức độ ưu tiên rủi ro: cần xét cả hậu quả nghiệp vụ và phụ thuộc hệ thống.

Đây là **đánh giá tác động**, chưa phải điểm rủi ro cuối cùng. Phân tích rủi ro tiếp theo phải xem thêm tác nhân đe dọa, đường tấn công, khả năng xảy ra và biện pháp hiện có.

## 4. Quy trình nhận diện tài sản trong một thiết kế

### Bước 1: Bắt đầu từ nghiệp vụ và các hành động có giá trị

Liệt kê các luồng mà người dùng hoặc tổ chức cần thực hiện: đăng nhập, tìm kiếm, đặt hàng, thanh toán, hoàn tiền, xuất báo cáo, triển khai phiên bản mới. Với mỗi luồng, hỏi:

- Kết quả đúng là gì? Trạng thái nào không được bị thay đổi trái phép?
- Thông tin nào được thu thập, sinh ra, chia sẻ hoặc xóa?
- Ai được phép thực hiện hành động, ai được phép phê duyệt?
- Nếu luồng bị ngừng, bị giả mạo hoặc bị thay đổi, ai bị ảnh hưởng?

Ví dụ, với chức năng “hoàn tiền”, tài sản không chỉ là bản ghi giao dịch mà còn là **quyền phê duyệt**, **số tiền hoàn**, **tính duy nhất của yêu cầu hoàn** và **bằng chứng đối soát**.

### Bước 2: Theo vết dữ liệu trong toàn bộ vòng đời

Với mỗi loại dữ liệu quan trọng, xác định nơi dữ liệu được **tạo/thu thập → truyền → xử lý → lưu → sao chép/chia sẻ → sao lưu → lưu giữ hoặc xóa**.

Không bỏ qua dữ liệu xuất hiện ngoài cơ sở dữ liệu chính: payload gửi qua hàng đợi, log lỗi, trace, bộ nhớ đệm, file tạm, file CSV xuất thủ công, dữ liệu ở máy nhà phát triển và dữ liệu trong hệ thống của nhà cung cấp. Dữ liệu có thể thay đổi mức nhạy cảm khi kết hợp với dữ liệu khác.

### Bước 3: Tìm danh tính, quyền hạn và ranh giới tin cậy

Ghi nhận người dùng, quản trị viên, dịch vụ nội bộ, tác vụ nền, hệ thống tự động và nhà cung cấp bên ngoài. Chỉ ra nơi dữ liệu hoặc lệnh **vượt qua một ranh giới tin cậy**: trình duyệt → API, dịch vụ → dịch vụ, hệ thống nội bộ → bên thứ ba, tài khoản CI/CD → môi trường sản xuất.

Một “vùng nội bộ” không làm mọi yêu cầu trở nên đáng tin. Mỗi điểm vượt ranh giới cần có cơ chế xác thực, phân quyền và kiểm tra dữ liệu phù hợp. Đặc biệt, **khả năng ra lệnh hoặc thay đổi cấu hình** thường là tài sản có tác động lớn hơn bản thân máy chủ thực thi lệnh.

### Bước 4: Ghi chủ sở hữu và các phụ thuộc

Mỗi tài sản quan trọng cần một **owner có trách nhiệm nghiệp vụ hoặc hệ thống**; đồng thời có thể có người vận hành và người quản lý dữ liệu riêng. Ghi nơi lưu trữ, luồng vào/ra, nhà cung cấp, môi trường, phiên bản hoặc nguồn tạo tài sản và các phụ thuộc quan trọng.

Hỏi theo cả hai chiều: “Tài sản này phụ thuộc vào gì?” và “Nếu tài sản này hỏng thì những luồng nào bị ảnh hưởng?”. Ví dụ, IdP, DNS hoặc hệ thống quản lý khóa có thể là **điểm phụ thuộc chung** của nhiều dịch vụ dù không trực tiếp chứa dữ liệu khách hàng.

### Bước 5: Xếp ưu tiên và đề xuất yêu cầu bảo vệ

Đối chiếu tác động CIA với số người, khối lượng dữ liệu, tính không thể đảo ngược, khả năng phục hồi, phạm vi ảnh hưởng và mức đặc quyền. Ưu tiên xác định **tài sản trọng yếu** (*crown jewels*): tài sản mà nếu bị xâm phạm sẽ gây thiệt hại nghiêm trọng hoặc tạo quyền truy cập dây chuyền đến nhiều tài sản khác.

Chuyển từng yêu cầu thành quyết định có thể kiểm chứng: “Chỉ dịch vụ thanh toán được cập nhật trạng thái thanh toán sau khi xác minh sự kiện từ nhà cung cấp”; “khóa ký chỉ được đọc bởi dịch vụ cần dùng, không xuất hiện trong log”; “backup phải có khả năng khôi phục theo mục tiêu phục hồi đã thống nhất”.

### Bước 6: Kiểm tra danh mục và duy trì khi kiến trúc đổi

Đối chiếu phỏng vấn owner với sơ đồ kiến trúc, hợp đồng API, schema dữ liệu, danh sách cloud resource, IAM, kho bí mật, pipeline triển khai, luồng log và phụ thuộc bên thứ ba. Không suy ra “không có tài sản” chỉ vì công cụ kiểm kê chưa nhìn thấy nó.

Rà soát lại khi thêm tính năng, endpoint, quyền truy cập, loại dữ liệu, nhà cung cấp, luồng tích hợp hoặc cơ chế lưu trữ; đồng thời cập nhật sau sự cố và các lần xem xét kiến trúc định kỳ. Danh mục là **tài liệu sống**, có người chịu trách nhiệm cập nhật.

## 5. Ví dụ xuyên suốt: hệ thống đặt hàng trực tuyến

Giả sử hệ thống có trình duyệt khách hàng, API, dịch vụ đơn hàng, cơ sở dữ liệu, nhà cung cấp thanh toán và hệ thống quản trị. Để giảm phạm vi dữ liệu nhạy cảm, hệ thống chỉ lưu **mã tham chiếu hoặc token do nhà cung cấp thanh toán cấp**, không chủ động lưu thông tin thẻ đầy đủ.

```mermaid
flowchart LR
    U["Khách hàng / trình duyệt"] -->|"Đăng nhập, tạo đơn"| API["API"]
    API --> ORD["Dịch vụ đơn hàng"]
    ORD <--> DB[("CSDL đơn hàng")]
    ORD -->|"Tạo yêu cầu thanh toán"| PAY["Nhà cung cấp thanh toán"]
    PAY -->|"Webhook trạng thái"| API
    ADM["Nhân viên vận hành"] -->|"Quyền quản trị"| API
    ORD --> LOG["Log / giám sát"]
    DB --> BAK["Bản sao lưu"]
```

Sơ đồ giúp phát hiện ít nhất ba ranh giới: **thiết bị người dùng ↔ API**, **nhân viên quản trị ↔ chức năng đặc quyền**, và **hệ thống của mình ↔ nhà cung cấp thanh toán**. Các luồng log và backup cũng cần được kiểm kê vì chúng có thể chứa bản sao dữ liệu.

### Mẫu danh mục tài sản

Đây là ví dụ minh họa; tên owner và mức tác động cần xác nhận với nghiệp vụ thực tế.

| ID | Tài sản cần bảo vệ | Owner | C / I / A | Mối lo nổi bật | Yêu cầu thiết kế ban đầu |
|---|---|---|---|---|---|
| A-01 | Thông tin liên hệ và lịch sử đơn hàng | Nhóm sản phẩm/dữ liệu | Cao / Cao / Trung bình | Lộ dữ liệu giữa các khách hàng | Kiểm tra quyền trên từng đối tượng, hạn chế dữ liệu trả về và trong log |
| A-02 | Trạng thái “đã thanh toán” và số tiền | Nhóm thanh toán | Trung bình / Cao / Cao | Giả webhook, xử lý trùng, sửa số tiền | Xác minh nguồn sự kiện, kiểm soát chuyển trạng thái, xử lý idempotent |
| A-03 | Khóa ký phiên và thông tin xác thực dịch vụ | Nhóm nền tảng bảo mật | Cao / Cao / Cao | Giả mạo phiên hoặc dịch vụ | Kho bí mật, quyền tối thiểu, xoay vòng, không ghi log |
| A-04 | Quyền hoàn tiền/quản trị | Nhóm vận hành nghiệp vụ | Trung bình / Cao / Trung bình | Lạm dụng quyền, phê duyệt sai | Phân vai, xác thực mạnh, giới hạn hành động và ghi nhật ký kiểm toán |
| A-05 | Dịch vụ đặt hàng trong giờ cao điểm | Nhóm đơn hàng | Thấp / Cao / Cao | Ngừng nhận đơn, đơn lặp | Giới hạn tải, cơ chế phục hồi, giám sát và xử lý lỗi an toàn |
| A-06 | Backup cơ sở dữ liệu đơn hàng | Nhóm vận hành dữ liệu | Cao / Cao / Cao | Rò rỉ bản sao, không thể khôi phục | Mã hóa, tách quyền, chính sách lưu giữ, diễn tập khôi phục |

Trong bảng, **C / I / A** tương ứng tác động về bí mật, toàn vẹn và sẵn sàng nếu bị vi phạm; các mức chỉ có ý nghĩa tham khảo trong bối cảnh ví dụ. Khi triển khai thực tế nên có thêm cột **vị trí/luồng dữ liệu, môi trường, phân loại thông tin, phụ thuộc, liên hệ owner, thời điểm rà soát và trạng thái kiểm soát**.

### Từ danh mục đến tình huống tấn công

Xét sự kiện “nhà cung cấp thanh toán báo thành công”:

1. **Tài sản:** tính đúng đắn của trạng thái thanh toán A-02.
2. **Ranh giới:** webhook đi từ mạng bên ngoài vào API.
3. **Mối đe dọa:** kẻ tấn công gửi yêu cầu giả hoặc phát lại sự kiện hợp lệ.
4. **Yêu cầu bảo vệ:** kiểm tra chữ ký/nguồn gửi theo hướng dẫn của nhà cung cấp, đối chiếu mã giao dịch và số tiền, xác minh trạng thái cho phép, xử lý idempotent để sự kiện lặp không tạo tác dụng phụ.
5. **Bằng chứng kiểm chứng:** các kiểm thử gửi sai chữ ký, sai số tiền, sai giao dịch và gửi lặp đều không thể biến một đơn chưa thanh toán thành “đã thanh toán” trái phép.

Điểm quan trọng là quyết định bảo mật xuất phát từ **giá trị của tài sản A-02**, sau đó mới chọn biện pháp phù hợp với ranh giới và đường tấn công.

## 6. Kết nối tài sản với các nguyên tắc thiết kế an toàn

Việc nhận diện tài sản là đầu vào cho các nguyên tắc cốt lõi của module:

| Nguyên tắc | Câu hỏi xuất phát từ tài sản | Ứng dụng |
|---|---|---|
| **Đặc quyền tối thiểu** (*least privilege*) | Ai thực sự cần đọc, sửa hoặc dùng tài sản? | Service account của báo cáo chỉ được đọc các trường cần thiết, không có quyền hoàn tiền |
| **Mặc định an toàn** (*secure by default*) | Khi chưa cấu hình quyền hoặc chưa xác minh điều kiện thì xử lý thế nào? | Mặc định từ chối thao tác nhạy cảm; không công khai dữ liệu mới thêm |
| **Phòng vệ chiều sâu** (*defense in depth*) | Nếu một lớp bị vượt qua, lớp khác có giữ được tài sản? | Bảo vệ đơn hàng ở gateway, ở tầng dịch vụ và ở kiểm tra quyền theo bản ghi |
| **Lỗi theo hướng bảo vệ** (*fail securely*) | Nếu dịch vụ phụ trợ hỏng, hệ thống có vô tình cấp quyền hay xác nhận sai? | Không tự đánh dấu thanh toán thành công khi xác minh webhook thất bại |
| **Giảm bề mặt tấn công** | Tài sản đang bị phơi bày qua những giao diện không cần thiết nào? | Loại bỏ endpoint quản trị dư thừa, giới hạn quyền truy cập log và backup |
| **Ranh giới tin cậy rõ ràng** | Dữ liệu và lệnh nào đi từ vùng ít tin cậy vào vùng nhiều đặc quyền? | Kiểm tra toàn bộ đầu vào, xác thực service-to-service, tách kênh quản trị |

Một biện pháp có thể bảo vệ nhiều tài sản nhưng cũng có thể tạo **phụ thuộc quan trọng mới**. Ví dụ, khi nhiều dịch vụ dùng chung KMS hoặc IdP, bản thân KMS/IdP trở thành tài sản cần bảo vệ và cần có kế hoạch phục hồi phù hợp.

## 7. Những sai sót thường gặp

1. **Chỉ kiểm kê máy chủ và cơ sở dữ liệu:** bỏ qua tính đúng đắn của giao dịch, quyền hạn, khóa bí mật, tác vụ nền và quy trình phê duyệt.
2. **Chỉ xem dữ liệu ở nơi lưu chính:** không đánh giá log, cache, bản export, backup, hệ thống phân tích và dữ liệu đi qua nhà cung cấp.
3. **Nhầm “công khai” với “không quan trọng”:** bảng giá công khai vẫn có yêu cầu toàn vẹn rất cao.
4. **Không có owner chịu trách nhiệm:** không ai quyết định phân loại, thời gian lưu giữ, mức gián đoạn chấp nhận được hoặc xử lý ngoại lệ.
5. **Tin cậy nội bộ theo mặc định:** một tài khoản dịch vụ hoặc pipeline bị xâm phạm có thể trở thành đường đi đến tài sản trọng yếu.
6. **Xếp ưu tiên chỉ theo kích thước dữ liệu:** một khóa ký nhỏ hoặc quyền triển khai có thể gây ảnh hưởng lớn hơn một tập dữ liệu lớn.
7. **Danh mục chỉ lập một lần:** luồng mới, SaaS mới, quyền mới và bản sao dữ liệu mới sẽ nhanh chóng làm mô hình cũ thiếu chính xác.

## 8. Bài thực hành: tìm tài sản trước khi chọn biện pháp

Một hệ thống đặt lịch khám cho phép bệnh nhân đặt/hủy lịch, nhân viên điều chỉnh lịch và dịch vụ gửi thông báo cho bệnh nhân. Dữ liệu đi qua ứng dụng di động, API, cơ sở dữ liệu và một nhà cung cấp gửi thông báo.

**Nhiệm vụ:**

1. Nêu ít nhất **sáu tài sản** gồm cả thông tin, trạng thái nghiệp vụ, danh tính và khả năng vận hành.
2. Với ba tài sản quan trọng nhất, chỉ rõ owner, điểm lưu/chuyển, một ranh giới tin cậy và tác động theo C/I/A.
3. Chọn một tình huống, ví dụ “người dùng sửa lịch của người khác”, và đề xuất ít nhất hai yêu cầu bảo vệ có thể kiểm thử.
4. Xác định một tài sản dễ bị bỏ sót trong log, backup hoặc hệ thống bên thứ ba.

**Gợi ý đối chiếu:** các tài sản có thể gồm hồ sơ bệnh nhân, nội dung/thời gian cuộc hẹn, quyền đổi lịch của nhân viên, phiên đăng nhập, dữ liệu gửi qua kênh thông báo, khóa truy cập nhà cung cấp, tính sẵn sàng của lịch và bản sao lưu. Với thao tác sửa lịch, cần xác thực người gọi, kiểm tra quyền trên **chính lịch hẹn mục tiêu**, ghi dấu thay đổi và bảo đảm thao tác từ chối không làm thay đổi dữ liệu. Đây chỉ là ví dụ; yêu cầu bảo vệ cụ thể phải bám vào loại dữ liệu và quy trình thực tế.

## 9. Tiêu chí hoàn thành khi rà soát thiết kế

Một nhóm có thể coi bước xác định tài sản là đủ để tiếp tục phân tích đe dọa khi:

- Các luồng nghiệp vụ chính và trạng thái cần bảo toàn đã được nêu rõ.
- Tài sản quan trọng không bị giới hạn ở danh sách máy chủ; đã xét dữ liệu, danh tính, bí mật, quyền hạn, log, backup và chuỗi triển khai.
- Mỗi tài sản trọng yếu có owner, vị trí/luồng dữ liệu, vòng đời hoặc chính sách lưu giữ liên quan và các phụ thuộc chính.
- Tác động **C/I/A** được ghi riêng và mức ưu tiên có lý do nghiệp vụ.
- Các điểm vượt ranh giới tin cậy và các tích hợp bên thứ ba đã được nhận diện.
- Mỗi tài sản trọng yếu có ít nhất một yêu cầu bảo vệ có thể kiểm chứng.
- Có cách cập nhật danh mục khi thay đổi kiến trúc hoặc sau sự cố.

**Kết luận:** xác định tài sản cần bảo vệ là bước nối **giá trị nghiệp vụ** với **quyết định kiến trúc an toàn**. Khi biết chính xác dữ liệu, trạng thái, quyền hạn và khả năng nào là trọng yếu, nhóm thiết kế mới có thể đặt ranh giới tin cậy đúng chỗ, áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng không làm mất an toàn cho hệ thống.
