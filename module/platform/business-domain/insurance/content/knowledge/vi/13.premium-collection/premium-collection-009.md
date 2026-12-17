# Xử lý giao dịch thanh toán đang chờ hoặc bị từ chối

> Một lần thanh toán chưa có kết quả không đồng nghĩa với chưa thu được tiền; một lần bị từ chối cũng không đồng nghĩa với hợp đồng mất hiệu lực. Phân tích nghiệp vụ phải xác định điều gì đã biết, bằng chứng nào còn thiếu và hành động nào không làm khách hàng bị thu tiền hai lần.
>
> Bài học tập trung vào luồng ngoại lệ thu phí bảo hiểm: nhận diện trạng thái, tra cứu, thử lại an toàn, phân bổ phí, trao đổi với đúng chủ thể và chuyển giao việc đánh giá ảnh hưởng đến hợp đồng. Các tình huống, mã, số tiền và thời hạn vận hành dưới đây là dữ liệu giả lập, không phải quy tắc chung của doanh nghiệp bảo hiểm hay tổ chức thanh toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giao dịch đang xử lý, cần khách hàng thực hiện tiếp, chưa xác định kết quả và bị từ chối có bằng chứng.
- Tách yêu cầu thu phí, lần thử thanh toán, giao dịch đối tác, khoản tiền nhận và phân bổ vào nghĩa vụ phí.
- Thiết kế điều kiện tra cứu, thử lại, đổi phương thức và dừng thu để tránh thu trùng.
- Xử lý thông báo đến muộn, thông báo trùng, kết quả mâu thuẫn và giao dịch thành công nhưng chưa ghi nhận phí.
- Xác định dữ liệu cần chuyển sang quản lý hợp đồng mà không tự kết luận hiệu lực hoặc quyền lợi bảo hiểm.
- Viết quy tắc quyết định, hồ sơ ngoại lệ và tiêu chí nghiệm thu có thể đối chiếu bằng chứng.

## 1. Vì sao lỗi thanh toán trở thành vấn đề nghiệp vụ bảo hiểm?

Một màn hình báo lỗi có thể dẫn tới nhiều hành động khác nhau. Nếu hướng dẫn khách hàng thanh toán lại ngay trong khi lần trước đã được xử lý, doanh nghiệp có thể thu hai lần. Nếu cứ giữ trạng thái chờ dù đối tác đã xác nhận từ chối, khách hàng mất cơ hội hoàn tất nghĩa vụ phí bằng phương thức khác. Nếu tự chuyển hợp đồng sang mất hiệu lực vì một lần thanh toán lỗi, hệ thống đã dùng sự kiện của kênh thu thay cho quy tắc hợp đồng.

Cần trả lời ba câu hỏi riêng:

1. **Tiền đang ở đâu?** Chưa gửi lệnh, đang xử lý, đã thu được, chỉ giữ chỗ, đã hoàn hay chưa biết?
2. **Nghĩa vụ phí đã được thực hiện đến đâu?** Khoản tiền đã được nhận diện, phân bổ đúng hợp đồng và đúng kỳ chưa?
3. **Hợp đồng và quyền lợi chịu ảnh hưởng gì?** Sản phẩm, phiên bản điều khoản và các mốc được công nhận có dẫn đến thay đổi nào không?

Bài này giải quyết câu hỏi thứ nhất và cầu nối có kiểm soát sang hai câu hỏi sau. Không thay thế nghiệp vụ đối soát chi tiết, phê duyệt hoàn tiền, khôi phục hợp đồng hoặc giải quyết quyền lợi bảo hiểm.

### 1.1. Bốn lớp kết quả không được gộp

| Lớp | Câu hỏi nghiệp vụ | Ví dụ kết quả | Không được suy ra ngay |
| --- | --- | --- | --- |
| Kênh thanh toán | Đối tác xử lý yêu cầu thế nào? | Chờ xác thực, đang xử lý, từ chối, thành công | Hợp đồng đã được duy trì hiệu lực |
| Tiền nhận | Doanh nghiệp có khoản tiền đủ bằng chứng để ghi nhận chưa? | Chưa nhận diện, đã nhận diện, chờ xác minh | Đã phân bổ đúng kỳ phí |
| Phân bổ phí | Khoản tiền nào thực hiện nghĩa vụ nào? | Đã phân bổ 6 triệu cho kỳ tháng 12 | Mọi quyền lợi đều được chi trả |
| Hợp đồng | Quy tắc sản phẩm đánh giá kết quả ra sao? | Chờ đánh giá, duy trì, cần xử lý tiếp | Không cần xem ngày sự kiện khi có yêu cầu quyền lợi |

Một tổ chức có thể chọn thời điểm ghi nhận nghĩa vụ phí khác thời điểm tiền về tài khoản ngân hàng, theo quy tắc sản phẩm và thỏa thuận kênh đã được phê duyệt. Vì thế BA phải ghi rõ căn cứ được sử dụng, không tự đặt nguyên tắc “chỉ khi đối soát xong mới được đóng phí” cho mọi kênh.

### 1.2. Cách đọc nguồn thực tế

Tài liệu Stripe cho thấy một hệ thống thanh toán có thể phân biệt trạng thái cần hành động, đang xử lý và thành công; việc giữ chỗ cũng khác thu tiền. Đây chỉ là ví dụ về từ vựng của một nhà cung cấp, không phải bộ trạng thái bắt buộc cho bảo hiểm Việt Nam. Khi phân tích kênh thực tế phải đọc đặc tả đúng phiên bản và ánh xạ ý nghĩa, thay vì sao chép tên trạng thái. [Nguồn: Stripe, vòng đời PaymentIntent](https://docs.stripe.com/payments/paymentintents/lifecycle).

Prudential công bố cách nhận xác nhận đóng phí và hướng dẫn liên hệ nếu chưa nhận xác nhận sau khoảng thời gian nêu trên trang kênh thanh toán. Điều này minh họa rằng chứng từ của kênh và xác nhận của doanh nghiệp có thể là những đầu ra khác nhau. Không lấy thời gian hướng dẫn của riêng Prudential làm thời hạn giải quyết chung cho thị trường. [Nguồn: Prudential Việt Nam, kênh thanh toán phí](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).

## 2. Xác định đúng người, đúng nghĩa vụ, đúng lần thử

### 2.1. Vai trò trong giao dịch

| Chủ thể | Vai trò trong tình huống thu phí | Ranh giới cần giữ |
| --- | --- | --- |
| Bên mua bảo hiểm | Chủ thể có nghĩa vụ đóng phí theo hợp đồng | Không mặc nhiên là người trực tiếp sử dụng tài khoản thanh toán |
| Người nộp tiền | Thực hiện giao dịch bằng phương tiện được chấp nhận | Không tự có quyền xem toàn bộ hợp đồng, lịch sử sức khỏe hoặc sửa quyền lợi |
| Người được bảo hiểm | Người gắn với rủi ro được bảo hiểm | Không mặc nhiên là người có quyền yêu cầu hoàn khoản tiền nộp hộ |
| Người thụ hưởng | Chủ thể nhận quyền lợi theo căn cứ áp dụng | Không mặc nhiên nhận thông tin thẻ, sao kê hoặc tiền nộp dư |
| Nhân viên thu phí/chăm sóc khách hàng | Tiếp nhận và điều phối ngoại lệ theo quyền | Không được tự sửa kết quả đối tác thành thành công để đóng vụ việc |
| Đối tác thanh toán | Cung cấp trạng thái và bằng chứng theo thỏa thuận kênh | Không quyết định phạm vi bảo hiểm của hợp đồng |
| Quản lý hợp đồng | Đánh giá việc thực hiện nghĩa vụ và tác động đến hợp đồng | Không thay dữ liệu tiền nhận bằng phỏng đoán của nhân viên |

Ví dụ: chị Mai là bên mua, con chị là người được bảo hiểm, anh Nam là người nộp phí hộ và một người thân là người thụ hưởng. Có thể gửi cho anh Nam kết quả giao dịch do anh thực hiện sau khi xác thực phù hợp; không vì thế gửi anh toàn bộ lịch sử quyền lợi của người được bảo hiểm. Yêu cầu nhận lại tiền phải qua quy tắc xác minh nguồn tiền, tư cách và người nhận hợp lệ của doanh nghiệp.

### 2.2. Các đối tượng cần tách

Dùng một mã duy nhất cho mọi thứ sẽ khiến không thể biết lần nào bị từ chối và khoản nào đã thu được. Mô hình nghiệp vụ tối thiểu nên phân biệt:

- **Nghĩa vụ phí:** hợp đồng, kỳ phí, loại phí, số phải đóng, số đã được ghi nhận và số còn thiếu.
- **Yêu cầu thu:** ý định thanh toán một khoản cho một hoặc nhiều nghĩa vụ được phép, với số tiền và đồng tiền đã chốt.
- **Lần thử:** một lần gửi thực hiện yêu cầu qua kênh; có thể thất bại hoặc cần xác thực.
- **Giao dịch đối tác:** bản ghi phía nhà cung cấp, có mã trong phạm vi tài khoản đối tác và môi trường tương ứng.
- **Sự kiện:** thông báo về giao dịch; nhiều sự kiện không đồng nghĩa với nhiều khoản tiền.
- **Khoản tiền nhận:** một lần tiền thực sự được ghi nhận theo căn cứ kênh đã phê duyệt.
- **Phân bổ:** quan hệ sử dụng khoản tiền nhận cho nghĩa vụ phí.
- **Hồ sơ ngoại lệ:** tập hợp diễn biến, bằng chứng, quyết định và trách nhiệm xử lý.

Ví dụ mã giả lập: nghĩa vụ `DUE-1209`, yêu cầu `COL-009`, lần thử `ATT-01`, giao dịch `PX-7001`, sự kiện `EV-18`, khoản nhận `RCV-22`, phân bổ `AL-33`, ngoại lệ `EX-09`. Đối tác khác có thể dùng cấu trúc khác; các mã này phục vụ giảng dạy.

Một yêu cầu thu có thể có nhiều lần thử. Một lần thử có thể phát sinh nhiều sự kiện. Chỉ tạo khoản tiền nhận mới khi có căn cứ rằng đó là một khoản tiền khác, không phải vì vừa nhận thêm thông báo.

## 3. Phân loại “đang chờ” trước khi xử lý

“Đang chờ” là nhãn hiển thị quá rộng. Phân tích yêu cầu phải chỉ ra hệ thống đang chờ ai, chờ bằng chứng gì và khi nào cần chuyển người xử lý.

| Nhóm nghiệp vụ giả lập | Điều đã biết | Điều chưa biết/còn thiếu | Hành động phù hợp |
| --- | --- | --- | --- |
| Chưa gửi | Lệnh chưa rời hệ thống; có bằng chứng kiểm soát gửi | Khách còn muốn thanh toán không | Có thể tiếp tục gửi theo quy tắc yêu cầu còn hiệu lực |
| Cần khách hành động | Đối tác yêu cầu xác thực hoặc hoàn thành thao tác | Khách có hoàn thành đúng phiên không | Hướng dẫn tiếp tục đúng phiên, không tạo giao dịch song song |
| Đang xử lý tại đối tác | Đối tác đã nhận và chưa có kết quả cuối | Khi nào có kết quả cuối theo kênh | Theo dõi/tra cứu, chưa hướng dẫn thu lại vô điều kiện |
| Chưa rõ kết quả | Mất phản hồi sau khi có thể đã gửi lệnh | Lệnh đã được nhận hoặc thực hiện chưa | Tra cứu bằng định danh cũ, giữ chống trùng |
| Thành công, chờ xử lý nội bộ | Đã đủ căn cứ về giao dịch thành công | Nhận diện/phân bổ có hoàn tất chưa | Sửa luồng nội bộ, không thu lại tiền |
| Từ chối xác nhận | Có kết quả từ chối hợp lệ cho lần thử cụ thể | Có điều kiện thử lại hay phải đổi phương thức | Cung cấp bước tiếp theo theo nhóm lý do |
| Mâu thuẫn bằng chứng | Có hai nguồn không thống nhất | Nguồn nào phản ánh kết quả hiện tại đúng thẩm quyền | Giữ ngoại lệ, tra soát, không tự chọn kết quả thuận tiện |

### 3.1. Đang chờ không phải là thất bại chậm

Có những kênh vốn xử lý bất đồng bộ. Hết thời gian chờ của màn hình không phải hết thời gian xử lý của đối tác. Một nhãn “hết phiên” chỉ có thể nghĩa là khách không còn thao tác được trên phiên đó; nó không chứng minh tiền chưa được thu.

Tương tự, nhân viên không thấy giao dịch trên màn hình nội bộ có thể do hệ thống cập nhật chậm hoặc tìm sai tài khoản đối tác. Cần phân biệt “không tìm thấy trong phạm vi đã kiểm tra” với “đã xác nhận không phát sinh giao dịch”. Kết luận thứ hai cần căn cứ có thẩm quyền trong phạm vi kênh, tài khoản, thời gian và mã tham chiếu đúng.

### 3.2. Từ chối là kết quả của lần thử, không nhất thiết của toàn bộ yêu cầu

Lần thử `ATT-01` bị từ chối không có nghĩa `COL-009` vĩnh viễn thất bại. Khách có thể sửa điều kiện hoặc chọn phương thức khác nếu được phép. Tuy nhiên, không được đổi `ATT-01` thành lần thử mới rồi mất lịch sử từ chối. Lần thử mới phải liên kết yêu cầu ban đầu, giữ được lý do và căn cứ cho phép thử lại.

Cũng không chuyển ngược một khoản tiền đã xác nhận thành công về từ chối chỉ vì sau đó xuất hiện sự kiện cũ. Hoàn tiền, đảo giao dịch hoặc tranh chấp là sự kiện nghiệp vụ riêng, cần bằng chứng và bút toán liên quan, không phải xóa lịch sử thu tiền thành công.

## 4. Bằng chứng và đồng hồ nghiệp vụ

### 4.1. Hồ sơ bằng chứng tối thiểu

| Nhóm dữ liệu | Nội dung nên có | Giá trị khi xử lý |
| --- | --- | --- |
| Ngữ cảnh thu | Mã hợp đồng đã kiểm tra quyền, kỳ phí, loại phí, phiên bản nghĩa vụ, số tiền, đồng tiền | Tránh xử lý đúng giao dịch nhưng sai kỳ hoặc sai hợp đồng |
| Định danh | Yêu cầu thu, lần thử, đối tác, tài khoản nhận, mã giao dịch đối tác, mã sự kiện | Tra cứu và phát hiện trùng đúng phạm vi |
| Kết quả | Mã gốc, trạng thái chuẩn hóa, mã lý do, nguồn, thời điểm nhận, độ chắc chắn | Phân biệt kết luận của đối tác với suy đoán nội bộ |
| Dòng thời gian | Tạo yêu cầu, gửi lệnh, đối tác xử lý, hệ thống nhận, ghi nhận phí, tra soát | Không lấy thời điểm nhận thông báo thay cho thời điểm giao dịch |
| Bằng chứng | Tham chiếu dữ liệu đối tác đã xác thực, kết quả tra cứu, chứng từ được lưu có kiểm soát | Người duyệt có thể tái kiểm tra quyết định |
| Xử lý | Quyết định, căn cứ, người thực hiện, người duyệt nếu cần, hẹn kiểm tra tiếp | Không để “đang chờ” không có chủ sở hữu |

Không yêu cầu khách gửi mã xác thực, mật khẩu, toàn bộ số thẻ hoặc bí mật truy cập để chứng minh giao dịch. Nếu cần chứng từ, hướng dẫn kênh tiếp nhận an toàn và che dữ liệu không cần thiết. Bản ghi nghiệp vụ tham chiếu tài liệu được kiểm soát quyền thay vì sao chép dữ liệu nhạy cảm vào ghi chú tự do.

### 4.2. Bằng chứng phải trả lời đúng câu hỏi

Ảnh báo trừ tiền giúp mở tra soát nhưng chưa nhất thiết chứng minh doanh nghiệp đã nhận tiền: đó có thể là khoản giữ chỗ, một giao dịch khác hoặc tiền đã được hoàn sau đó. Ngược lại, chưa có tin nhắn của doanh nghiệp không đủ kết luận thanh toán thất bại.

Không xếp mọi nguồn thành một thứ tự tuyệt đối. Đối tác có thẩm quyền xác nhận giao dịch phía họ; sổ phân bổ có thẩm quyền thể hiện tiền đã được gắn vào kỳ phí nào; hệ thống hợp đồng quản lý kết quả đánh giá nghĩa vụ. Khi các nguồn khác nhau về nội dung, phải đối chiếu cùng mã và cùng thời điểm nghiệp vụ, không lấy nguồn này trả lời thay nguồn kia.

### 4.3. Những thời điểm cần lưu riêng

- `requested_at`: khách/yêu cầu được tạo.
- `submitted_at`: hệ thống gửi thực hiện.
- `provider_effective_at`: thời điểm nghiệp vụ mà đối tác xác nhận, nếu có và được hiểu rõ.
- `received_at`: doanh nghiệp nhận thông tin.
- `recorded_at`: ghi nhận tiền hoặc nghĩa vụ phí theo căn cứ được phê duyệt.
- `due_at`: hạn nghĩa vụ phí theo phiên bản hợp đồng áp dụng.
- `next_review_at`: thời điểm chủ hồ sơ phải kiểm tra tiếp.

Các nhãn trên là đề xuất mô hình nghiệp vụ, không phải yêu cầu cài đặt API. Mỗi thời điểm cần múi giờ, nguồn và ý nghĩa. Với dữ liệu chỉ có ngày, không tự bịa giờ rồi dùng để phân xử giao dịch sát hạn. Nếu thiếu mức chính xác cần thiết phải đưa vào ngoại lệ có thẩm quyền quyết định.

### 4.4. Thời hạn vận hành khác thời hạn hợp đồng

Giả sử doanh nghiệp giả lập đặt mốc sau 15 phút chưa rõ kết quả thì tự tra cứu, sau 2 giờ thì chuyển vận hành và mỗi ngày có lượt rà hồ sơ cũ. Đó là mục tiêu phục vụ, không phải bằng chứng từ chối, thời hạn hoàn tiền hoặc thời gian gia hạn đóng phí.

Hạn đóng phí, cơ chế gia hạn nếu có, điều kiện khôi phục và tác động đến từng quyền lợi phải lấy từ điều khoản đúng sản phẩm và quy tắc áp dụng. Không đặt một con số chung cho mọi hợp đồng chỉ vì hệ thống thu phí có cùng giao diện.

## 5. Luồng xử lý một ngoại lệ có kiểm soát

Sơ đồ mô tả quyết định nghiệp vụ, không quy định công nghệ tích hợp. Nhánh “thu lại” chỉ mở sau khi thỏa điều kiện an toàn; nhánh không rõ kết quả phải còn chủ xử lý.

```mermaid
flowchart TD
    A["Tiếp nhận giao dịch có vấn đề"] --> B["Xác thực chủ thể và liên kết yêu cầu thu"]
    B --> C["Kiểm tra bằng chứng cùng lần thử"]
    C --> D{"Đã đủ căn cứ kết quả?"}
    D -->|"Chưa"| E["Tra cứu và giữ chống trùng"]
    E --> F{"Có kết quả xác nhận?"}
    F -->|"Chưa"| G["Lập hồ sơ tra soát, hẹn kiểm tra"]
    G --> E
    F -->|"Có"| H{"Kết quả nào?"}
    D -->|"Có"| H
    H -->|"Cần hành động hoặc đang xử lý"| I["Tiếp tục đúng phiên hoặc chờ theo kênh"]
    I --> E
    H -->|"Thành công"| J["Nhận diện tiền và kiểm tra phân bổ"]
    J --> K["Gửi dữ liệu sang đánh giá nghĩa vụ hợp đồng"]
    H -->|"Từ chối"| L["Phân nhóm lý do và kiểm tra điều kiện thử lại"]
    L --> M{"An toàn và được phép?"}
    M -->|"Có"| N["Tạo lần thử phù hợp, liên kết lịch sử"]
    M -->|"Không"| G
    N --> C
    K --> O["Thông báo đúng phạm vi và đóng ngoại lệ khi đủ điều kiện"]
```

### Bước 1. Tiếp nhận nhưng không khởi tạo thu mới ngay

Tìm yêu cầu thu hiện có bằng mã tham chiếu và phạm vi được phép. Nếu khách chỉ có số tiền và giờ giao dịch, dùng chúng làm tiêu chí tìm ứng viên chứ không coi là khóa duy nhất. Kiểm tra có hồ sơ tra soát đang mở không để bổ sung vào cùng hồ sơ.

Ghi nhận khách thấy gì: đang chờ trên cổng, ngân hàng báo trừ, hay có thông báo từ chối. Giữ nguyên phát biểu dưới dạng nguồn khách cung cấp, không biến thành trạng thái đã được hệ thống xác nhận.

### Bước 2. Xác định đúng lần thử và trạng thái bằng chứng

Đối chiếu hợp đồng, số tiền, đồng tiền, mã yêu cầu, mã giao dịch, tài khoản đối tác và thời gian. Nếu thiếu mã đối tác do mất phản hồi khi tạo, dùng cơ chế tham chiếu yêu cầu mà kênh hỗ trợ. Không gửi yêu cầu mới chỉ để “xem đối tác trả gì”.

Kiểm tra xác thực nguồn sự kiện và quyền truy cập kết quả. Một thông báo có nội dung “success” nhưng chưa qua kiểm tra nguồn không đủ điều kiện ghi nhận tiền. Một bản ghi từ môi trường thử nghiệm cũng không được dùng cho nghĩa vụ thật.

### Bước 3. Chọn hành động ít tạo rủi ro nhất

- Cần xác thực: hướng dẫn khách hoàn tất đúng quy trình an toàn, không hỏi mã xác thực.
- Đang xử lý: theo dõi và tra cứu theo đặc tính kênh.
- Không rõ kết quả: điều tra lệnh cũ; giữ kiểm soát thu trùng trên nghĩa vụ.
- Từ chối xác nhận: xem nhóm lý do, giới hạn thử lại và điều kiện chuyển kênh.
- Thành công: kiểm tra tiền nhận và phân bổ; không yêu cầu thanh toán lại để chữa lỗi nội bộ.
- Mâu thuẫn: chuyển người có trách nhiệm tra soát, không ép trạng thái về kết quả dễ đóng hồ sơ.

### Bước 4. Kiểm tra nghĩa vụ phí trước hành động có tác động tiền

Trong lúc chờ, khách có thể đã thanh toán ở kênh khác hoặc nghĩa vụ đã được điều chỉnh hợp lệ. Trước lần thử mới phải đọc lại số còn thiếu, các giao dịch chưa rõ và phiên bản nghĩa vụ hiện hành. Không dùng số dư đã chụp từ khi mở màn hình.

Nếu phát hiện đã đủ phí, dừng tạo thu mới. Nếu có hai khoản thành công thật, không xóa một khoản với lý do “trùng”; ghi nhận hai dòng tiền và đưa phần chưa phân bổ vào xử lý thích hợp.

### Bước 5. Thông báo, chuyển giao và đóng hồ sơ

Thông báo cần nói trạng thái nào đã xác nhận, bước tiếp theo, việc khách có nên thử lại hay không và khi nào có cập nhật tiếp. Tách xác nhận giao dịch khỏi kết luận về hiệu lực hợp đồng. Hồ sơ chỉ đóng khi có kết quả cuối cho phạm vi đã nhận và mọi phần việc còn lại có đầu mối theo dõi; không đóng đơn thuần vì đã gửi email.

## 6. Ma trận quyết định: từ lý do đến hành động

Bảng sau là mẫu thiết kế cho doanh nghiệp giả lập. Mã từ đối tác phải được ánh xạ bằng tài liệu kênh đã thống nhất; “từ chối” không tự mang cùng ý nghĩa trên mọi nhà cung cấp.

| Tình huống đã xác minh | Có gửi lệnh thu mới ngay? | Hành động chính | Dữ liệu cần ghi |
| --- | --- | --- | --- |
| Hết thời gian phản hồi sau khi đã có thể gửi lệnh | Không | Tra cứu lệnh cũ; thử lại truyền thông chỉ khi cơ chế chống lặp của kênh bảo đảm | Định danh cũ, phạm vi tra cứu, kết quả, thời gian kiểm tra tiếp |
| Đối tác báo cần xác thực, phiên còn hợp lệ | Không tạo lần thu độc lập | Tiếp tục hành động trên phiên tương ứng | Phiên, thời hạn được kênh xác nhận, hướng dẫn an toàn |
| Từ chối do dữ liệu thanh toán không hợp lệ, chưa thu được tiền theo kết quả có thẩm quyền | Có điều kiện | Hướng dẫn sửa trên kênh an toàn rồi tạo lần thử theo quy tắc | Nhóm lý do, điều kiện đã sửa, liên kết lần thử |
| Từ chối do điều kiện tài khoản/hạn mức, kết quả đã xác nhận | Không lặp tự động không giới hạn | Khách xử lý với đơn vị thanh toán hoặc chọn cách khác được chấp nhận | Hướng dẫn phù hợp, không lưu bí mật thanh toán |
| Từ chối do kiểm soát rủi ro hoặc hạn chế không được phép vượt qua | Không | Chuyển bộ phận có thẩm quyền; không gợi ý cách né kiểm soát | Mã xử lý nội bộ, phạm vi thông tin được phép tiết lộ |
| Đối tác bảo trì, chưa rõ lệnh đã nhận | Không | Phân biệt lỗi trước gửi và lỗi sau gửi; tra cứu khi khôi phục | Cửa sổ ảnh hưởng và danh sách yêu cầu liên quan |
| Thành công, chưa có phân bổ phí | Không | Sửa nhận diện hoặc phân bổ nội bộ | Khoản nhận, mục tiêu phân bổ, lỗi đang chặn |
| Lần đầu bị từ chối, lần sau thành công, sự kiện lần đầu đến muộn | Không | Ghi lịch sử đúng lần thử; giữ kết quả thành công của lần sau | Liên kết từng sự kiện đến đúng lần thử |
| Có hai giao dịch thực sự thành công cho một nghĩa vụ | Không | Ghi nhận đủ dòng tiền; ngăn phân bổ vượt; xử lý tiền thừa theo thẩm quyền | Hai mã tiền nhận, số đã phân bổ, số chưa phân bổ |

### 6.1. Phân biệt lý do nội bộ và lời giải thích cho khách

Thông tin nội bộ có thể cần mã chi tiết để điều tra. Thông báo cho khách cần đủ để hành động mà không tiết lộ cơ chế chống gian lận hoặc đổ lỗi khi chưa có bằng chứng.

Không viết “thẻ của anh gian lận” chỉ vì mã kiểm soát rủi ro. Có thể viết theo mẫu được doanh nghiệp phê duyệt: “Giao dịch chưa được chấp nhận qua phương thức này. Vui lòng sử dụng kênh hỗ trợ chính thức để kiểm tra bước tiếp theo.” Nếu đã xác nhận không thu được tiền, có thể nói rõ phạm vi xác nhận; nếu chỉ chưa thấy tiền nhận thì chưa được nói “chắc chắn không bị trừ”.

### 6.2. Khi nào đổi phương thức là một quyết định có rủi ro?

Đổi từ cổng thanh toán sang chuyển khoản không làm giao dịch cũ biến mất. Nếu giao dịch cũ còn có khả năng thành công, doanh nghiệp phải có quy tắc điều phối, giải thích rủi ro và người chịu trách nhiệm xử lý tình huống hai khoản tiền cùng đến.

Trong mô hình đơn giản của bài này, hệ thống không tự mở thu qua kênh mới khi lần cũ chưa rõ kết quả. Ngoại lệ nghiệp vụ chỉ được thực hiện bằng cơ chế đã được phê duyệt, có xác nhận của đúng người và kiểm soát tiền về sau đó. Không coi nút “tôi đồng ý thanh toán lại” là cách thay thế việc tìm hiểu giao dịch cũ.

## 7. Thử lại an toàn: lặp việc truyền tin khác thực hiện một khoản thu mới

### 7.1. Hai loại thử lại

**Thử lại truyền thông** là gửi lại cùng một ý định trong phạm vi cơ chế chống lặp của nhà cung cấp, ví dụ do mất kết nối chưa nhận kết quả. Mục đích là hoàn tất/khôi phục kết quả của thao tác cũ, không phải thu thêm tiền.

**Thử một thanh toán mới** là lần thực hiện khác, có thể sau khi lần trước đã từ chối và khách sửa điều kiện hoặc chọn phương thức khác. Nó phải có định danh và căn cứ riêng, cùng liên kết về yêu cầu thu để chống vượt nghĩa vụ.

Tài liệu Stripe minh họa cơ chế khóa idempotency để nhận diện yêu cầu gửi lại. Phạm vi, phiên bản API và thời gian lưu khóa đều có điều kiện; không thể lấy một khóa cũ làm bảo đảm chống thu trùng vô thời hạn. Đây là ví dụ của riêng Stripe, không phải giả định sẵn có ở mọi đối tác. [Nguồn: Stripe, idempotent requests](https://docs.stripe.com/api/idempotent_requests).

### 7.2. Bộ điều kiện trước một lần thử mới

1. Xác định đúng nghĩa vụ và đọc lại số còn thiếu ở phiên bản hiện tại.
2. Chứng minh lần trước đã kết thúc không thu được tiền, hoặc được hủy có xác nhận và hiểu rõ khả năng phát sinh muộn theo kênh.
3. Không còn lần thử đang xử lý/chưa rõ nào có thể làm thu vượt theo quy tắc kiểm soát.
4. Lý do từ chối cho phép thử lại; đã giải quyết điều kiện cần thiết.
5. Có sự cho phép hoặc cơ sở thực hiện phù hợp, đặc biệt với thu tự động và phương thức lưu sẵn.
6. Số tiền, đồng tiền, mục đích và kênh mới hợp lệ.
7. Giới hạn số lần, khoảng cách và điểm dừng được xác định theo kênh và quy tắc doanh nghiệp.
8. Quyết định tạo lần thử và kiểm soát nghĩa vụ được thực hiện nhất quán, không để hai nhân viên cùng mở thu trên một số dư cũ.

Chỉ khóa giao diện người dùng không đủ. Khách có thể mở hai thiết bị, nhân viên xử lý song song hoặc kênh tự động chạy cùng lúc. Yêu cầu nghiệp vụ phải bảo đảm quyết định thu mới căn cứ trên trạng thái nghĩa vụ được kiểm soát tại thời điểm quyết định, bất kể đường vào nào.

### 7.3. Xử lý kết quả chưa biết của thao tác nội bộ

Lỗi lưu phân bổ cũng có thể xảy ra sau khi hệ thống đã ghi thành công nhưng màn hình mất phản hồi. Không lập phân bổ mới chỉ vì người thao tác chưa thấy thông báo. Tra cứu theo mã yêu cầu phân bổ cũ trước; nếu chưa đủ bằng chứng thì tiếp tục ngoại lệ nội bộ.

Có hai kiểm soát khác nhau:

- **Chống thu lặp:** không tạo hai dòng tiền vì gửi lại lệnh thu.
- **Chống ghi lặp:** không tạo hai khoản nhận hoặc hai phân bổ từ cùng một dòng tiền đã có.

Hai kiểm soát đều cần có. Có thể không thu trùng tại ngân hàng nhưng vẫn ghi đủ phí hai lần trong hệ thống bảo hiểm nếu chỉ kiểm soát lớp thứ nhất.

## 8. Thông báo đến trễ, đến trùng và đến sai thứ tự

Tài liệu webhook của Stripe nêu khả năng nhận cùng sự kiện nhiều lần, sự kiện không đến theo thứ tự phát sinh và yêu cầu xác minh nguồn trước xử lý. Đây là bằng chứng thực tế rằng không nên thiết kế theo giả định “mỗi thông báo đến đúng một lần và đúng thứ tự”. Quy tắc cụ thể phải theo kênh tích hợp được sử dụng. [Nguồn: Stripe, receive events](https://docs.stripe.com/webhooks).

### 8.1. Ba kiểu “trùng” cần phân biệt

| Kiểu trùng | Ví dụ | Cách xử lý nghiệp vụ |
| --- | --- | --- |
| Trùng giao nhận | Cùng mã sự kiện được gửi lại | Ghi nhận đã nhận lặp; không lặp hiệu ứng tiền |
| Khác sự kiện nhưng cùng kết quả một giao dịch | Hai thông báo cùng nói giao dịch `PX-7001` thành công | Liên kết cùng giao dịch; kiểm tra kết quả đã được áp dụng chưa |
| Hai giao dịch tiền thật | `PX-7001` và `PX-7002` đều thực sự thu 6 triệu | Ghi đủ hai khoản tiền; xử lý phần thừa, không gộp xóa |

Chỉ so mã sự kiện không phát hiện trường hợp thứ hai. Chỉ so số tiền và hợp đồng có thể gộp nhầm trường hợp thứ ba. Cần định danh đủ phạm vi và bằng chứng của dòng tiền, không chọn một khóa tiện lợi duy nhất để giải quyết mọi kiểu trùng.

### 8.2. Quy tắc không lùi trạng thái sai

Khi đã có bằng chứng giao dịch thành công, một thông báo “đang xử lý” cũ không được kéo lùi kết quả. Nhưng cũng không áp dụng máy móc “thành công là vĩnh viễn không thay đổi”: về sau có thể có hoàn trả, đảo giao dịch hoặc tranh chấp thật. Các sự kiện sau phải vào luồng riêng với liên kết khoản thu ban đầu, không bị bỏ chỉ vì thứ tự trạng thái.

Khi thông tin mâu thuẫn, tra cứu trạng thái hiện tại từ nguồn được kênh quy định và xem loại sự kiện. Thời điểm hệ thống nhận muộn hơn không làm nội dung tự động có giá trị cao hơn. Nếu kênh có số phiên bản hoặc thứ tự được bảo đảm trong phạm vi cụ thể, lưu đúng phạm vi đó; không tự suy từ một đồng hồ thời gian có độ chính xác thấp.

### 8.3. Hồ sơ bổ sung không tạo giao dịch mới

Khách gửi ảnh sao kê lần thứ hai, đối tác gửi thêm xác nhận hoặc bộ phận chăm sóc bổ sung số tham chiếu phải được gắn vào hồ sơ ngoại lệ đang có. Không vì mỗi lần tiếp nhận tạo một phiếu mới rồi mỗi phiếu lại tạo một khoản tiền nhận.

Nếu hai hồ sơ đã được mở riêng, liên kết/đánh dấu quan hệ theo quy trình quản trị hồ sơ và giữ lịch sử. Không xóa tài liệu để “hết trùng”. Hồ sơ đóng trước có thể được mở lại hoặc tạo việc theo dõi liên quan khi xuất hiện bằng chứng mới; quyết định này khác việc tạo thêm thanh toán.

## 9. Liên hệ với nghĩa vụ phí, phiên bản hợp đồng và quyền lợi

### 9.1. Khi nào chuyển quản lý hợp đồng?

Chuyển sang quản lý hợp đồng khi có yếu tố cần đánh giá theo sản phẩm, ví dụ:

- Kết quả đến muộn quanh hạn đóng phí hoặc mốc kết thúc khoảng thời gian được phép đóng phí theo điều khoản.
- Nghĩa vụ phí đã thay đổi trong lúc giao dịch đang chờ.
- Hợp đồng có yêu cầu khôi phục, thay đổi quyền lợi hoặc sự kiện bảo hiểm phát sinh trong khoảng chưa rõ thanh toán.
- Có tiền nhận nhưng khác kỳ, khác loại phí hoặc không đủ số phải đóng.
- Cần xác định thời điểm được công nhận hoàn thành nghĩa vụ theo kênh/sản phẩm.

Gói chuyển phải có dữ liệu, không có kết luận vượt quyền. Ví dụ: “Đối tác xác nhận giao dịch `PX-7001` thành công với thời điểm nghiệp vụ 16:58 ngày 15/12; hệ thống nhận kết quả ngày 16/12; nghĩa vụ tham chiếu `DUE-1209`; đề nghị đánh giá theo phiên bản sản phẩm áp dụng.” Không viết “đã giữ quyền lợi từ ngày 15/12” khi chưa có quyết định có thẩm quyền.

### 9.2. Không dùng trạng thái hiện tại thay cho lịch sử hiệu lực

Nếu có sự kiện bảo hiểm, bộ phận giải quyết quyền lợi phải xác định phiên bản hợp đồng có hiệu lực tại **ngày xảy ra sự kiện**, từ đó xác định phạm vi, mức khấu trừ, giới hạn và phần còn được chi trả. Việc khách đóng phí hôm nay hoặc màn hình hợp đồng hôm nay hiển thị “đang hiệu lực” không tự giải quyết câu hỏi lịch sử đó.

Ví dụ giả lập: bản quyền lợi `V1` áp dụng cho sự kiện ngày 12/12 có hạn mức năm 40 triệu và khấu trừ 1 triệu cho mỗi đợt đủ điều kiện; bản `V2` chỉ có hiệu lực từ ngày 20/12 nâng hạn mức lên 60 triệu. Hồ sơ cho sự kiện ngày 12/12 không được lấy bản `V2` chỉ vì giao dịch thanh toán được xác nhận ngày 21/12. Đây là dữ kiện sản phẩm giả lập; bài học không khẳng định điều kiện tăng quyền lợi chung cho thị trường.

### 9.3. Phân biệt tiền phí chưa phân bổ và hạn mức quyền lợi

Tiền phí chưa phân bổ không phải số tiền quyền lợi còn được chi trả. Hai sổ cần được quản lý riêng.

Tiếp tục ví dụ giả lập, một hồ sơ `CL-01` đã sử dụng 24 triệu hạn mức 40 triệu. Hồ sơ độc lập `CL-02` được xác định thuộc cùng hạn mức, có chi phí đủ điều kiện 22 triệu trước khấu trừ 1 triệu. Với quy tắc giả lập không có đồng chi trả và không có giới hạn nhỏ hơn, nhu cầu sau khấu trừ là 21 triệu nhưng hạn mức còn 16 triệu, nên mức xem xét tối đa là `min(21, 16) = 16` triệu. Kết quả thực tế còn phụ thuộc việc xác định điều kiện và phê duyệt đúng thẩm quyền.

Nếu `CL-01` chỉ gửi hồ sơ bổ sung thì đó không phải quyền sử dụng thêm một hạn mức 40 triệu mới. Nếu `CL-02` là bản nộp trùng của `CL-01`, phải xử lý quan hệ trùng trước khi giữ hạn mức hay chi trả. Nếu hai hồ sơ độc lập cùng được duyệt, kiểm soát số còn khả dụng tại thời điểm cam kết để không đồng thời sử dụng cùng 16 triệu. Bộ phận thu phí chỉ chuyển dữ kiện thanh toán; không tự cấp lại hạn mức để giải quyết ngoại lệ thu phí.

## 10. Ví dụ hoàn chỉnh: đang chờ, từ chối và phát hiện thu hai lần

### 10.1. Dữ kiện ban đầu

Toàn bộ tình huống là giả lập, độc lập với các ví dụ khác trong bài.

- Hợp đồng `INS-009` có bên mua chị Mai, người được bảo hiểm bé An, người thụ hưởng theo hồ sơ riêng của hợp đồng.
- Anh Nam được chấp nhận nộp tiền hộ theo quy trình giả lập; quyền truy cập của anh chỉ phục vụ giao dịch do anh thực hiện.
- Nghĩa vụ `DUE-DEC` cần 6.000.000 đồng, đã ghi nhận 0 đồng, còn thiếu 6.000.000 đồng.
- Một yêu cầu thu không được tự mở lần thu khác khi có lần đang xử lý/chưa rõ kết quả có thể thanh toán cùng nghĩa vụ.
- Nguồn thành công được kênh và doanh nghiệp chấp nhận là căn cứ nhận diện tiền; đánh giá hoàn thành nghĩa vụ tuân theo quy tắc đã phê duyệt của sản phẩm.
- Thời hạn nội bộ giả lập: sau 15 phút chưa rõ thì tra cứu; sau 2 giờ chưa giải quyết thì giao vận hành phụ trách. Đây không phải thời hạn pháp luật hoặc thời gian khách phải chờ hoàn tiền.

### 10.2. Dòng thời gian và quyết định

| Thời điểm giả lập | Sự kiện/bằng chứng | Quyết định và lý do |
| --- | --- | --- |
| Ngày 15/12, 09:00 | Tạo yêu cầu `COL-009`, lần `ATT-01` số tiền 6 triệu | Liên kết `DUE-DEC`, lưu số dư và phiên bản nghĩa vụ |
| 09:01 | Đối tác xác nhận `ATT-01` bị từ chối; không có khoản tiền nhận của lần này | Lưu từ chối; hướng dẫn bước tiếp theo, không đổi kết quả thành chờ |
| 09:04 | Điều kiện được xử lý; kiểm tra lại vẫn thiếu 6 triệu, không còn lần đang chờ; khách đồng ý thử tiếp | Tạo `ATT-02`, giữ liên kết `COL-009`; không tái sử dụng lịch sử `ATT-01` |
| 09:05 | Gửi `ATT-02`, sau đó mất phản hồi; chưa có kết quả cuối | Đặt “chưa rõ kết quả”, mở `EX-009`, chặn tự động thu mới |
| 09:08 | Khách gọi nói tài khoản có biến động 6 triệu | Bổ sung chứng từ có kiểm soát; chưa kết luận đã ghi nhận phí |
| 09:20 | Tra cứu trả lời giao dịch `PX-702` vẫn đang xử lý | Lưu bằng chứng, tiếp tục theo dõi; không coi quá 15 phút là thất bại |
| 10:00 | Thông báo đã xác thực xác nhận `PX-702` thành công | Tạo khoản nhận `RCV-702` một lần và phân bổ 6 triệu vào `DUE-DEC` |
| 10:02 | Cùng thông báo thành công được gửi lại | Ghi nhận giao nhận lặp; không tạo thêm khoản nhận/phân bổ |
| 10:05 | Thông báo từ chối của `ATT-01` đến muộn qua một kênh khác | Gắn đúng lần thử cũ; không hạ trạng thái của `ATT-02` |
| 11:10 | Phát hiện chuyển khoản ngoài luồng `BT-880` 6 triệu do khách tự thực hiện lúc 09:10 | Xác minh đây là khoản tiền thật thứ hai; không xóa vì số tiền giống nhau |
| 11:30 | Hai khoản tiền đã xác nhận, nghĩa vụ chỉ 6 triệu | Giữ phân bổ hợp lệ 6 triệu; 6 triệu còn lại vào diện tiền chưa phân bổ, chờ xử lý theo thẩm quyền |

Quy tắc chặn thu đã ngăn hệ thống tự tạo lần thứ ba, nhưng không thể ngăn mọi hành động khách thực hiện ngoài hệ thống. Vì vậy kiểm soát phát hiện khoản tiền ngoài luồng và xử lý tiền thừa vẫn cần thiết.

### 10.3. Đối chiếu tiền và nghĩa vụ

Tính theo triệu đồng:

```text
Tổng khoản tiền nhận đã xác nhận = 6 (RCV-702) + 6 (BT-880) = 12
Tổng phân bổ hợp lệ vào DUE-DEC = 6
Tiền chưa phân bổ = 12 - 6 = 6
Nghĩa vụ DUE-DEC còn thiếu = 6 - 6 = 0
ATT-01 bị từ chối: đóng góp tiền nhận = 0
Thông báo lặp của PX-702: đóng góp tiền nhận mới = 0
```

Không ghi khoản nhận 18 triệu bằng cách đếm thêm thông báo lặp. Không phân bổ 12 triệu vào một nghĩa vụ chỉ còn 6 triệu để “cân tiền”. Không đánh dấu khoản thứ hai là đã hoàn khi mới có ý định xử lý.

Giả sử quy trình tiền thừa giả lập phê duyệt hoàn đúng 6 triệu về phương tiện đủ điều kiện sau xác minh. Khi có xác nhận hoàn thành, sổ tiền có: nhận 12, hoàn 6, phân bổ ròng còn 6, tiền chưa phân bổ 0. Nếu mới gửi lệnh hoàn và chưa có kết quả, phải giữ trạng thái hoàn đang xử lý cùng kiểm soát không sử dụng tiếp khoản đã cam kết hoàn.

### 10.4. Bản ghi ngoại lệ đã điền mẫu

```text
Hồ sơ: EX-009
Phạm vi: COL-009 / DUE-DEC / INS-009
Vấn đề chính: ATT-02 chưa rõ kết quả sau mất phản hồi
Trạng thái ATT-01: từ chối xác nhận; không có khoản nhận
Trạng thái ATT-02: thành công được xác nhận, PX-702
Bằng chứng: tham chiếu kết quả tra cứu và thông báo đã xác thực
Tiền nhận: RCV-702 = 6.000.000; BT-880 = 6.000.000
Phân bổ: AL-702 = 6.000.000 vào DUE-DEC
Số còn thiếu của nghĩa vụ: 0
Tiền chưa phân bổ: 6.000.000 từ BT-880
Quyết định: dừng thu tiếp; mở việc xử lý tiền thừa liên kết
Chủ ngoại lệ thu phí: vận hành thu phí
Việc còn lại: xác minh tư cách người yêu cầu, nguồn tiền, cách xử lý hợp lệ
Đầu mối việc còn lại: vận hành tiền thừa, có mã hồ sơ liên kết
Thông báo cho người nộp: kết quả giao dịch của người nộp, không lộ dữ liệu hợp đồng ngoài quyền
Thông báo cho bên mua: kết quả nghĩa vụ phí theo quyết định ghi nhận được phê duyệt
Kết luận hiệu lực/quyền lợi: không tự kết luận trong hồ sơ thanh toán
Điều kiện đóng: thu phí và nghĩa vụ đã rõ; tiền thừa có đầu mối theo dõi được chấp nhận
```

Nếu quy trình yêu cầu xử lý xong tiền thừa mới được đóng hồ sơ chính, giữ `EX-009` mở. Nếu cho phép đóng phần thanh toán và chuyển sang hồ sơ liên kết, phải chứng minh phần việc mới có người nhận và được theo dõi. Không làm biến mất 6 triệu chưa xử lý bằng cách thay đổi trạng thái hồ sơ.

### 10.5. Ba lựa chọn thiết kế và lý do

**Giữ “chưa rõ kết quả” thay vì tự đổi sang “thất bại”.** Hệ thống mất phản hồi không đủ bằng chứng về dòng tiền. Trạng thái riêng giúp ngăn nhân viên hoặc luồng tự động thu lại dựa trên một kết luận sai.

**Tách lần thử khỏi khoản tiền nhận.** Lần bị từ chối, lần thành công và thông báo lặp có lịch sử riêng nhưng không làm tổng tiền tăng sai. Khi khách tự chuyển khoản thật, vẫn có thể nhận diện khoản thứ hai mà không phá khóa chống trùng của sự kiện.

**Chuyển tiền thừa thành công việc riêng có liên kết.** Vấn đề tra cứu lần thử đã kết thúc, còn vấn đề quyền xử lý tiền thừa cần kiểm soát khác. Tách việc nhưng giữ trách nhiệm và số dư giúp không đánh đồng “thanh toán thành công” với “toàn bộ dịch vụ đã xong”.

## 11. Các nhánh ngoại lệ thường bị bỏ sót

### 11.1. Nghĩa vụ thay đổi khi giao dịch đang chờ

Giả sử yêu cầu 6 triệu đang xử lý nhưng một điều chỉnh được phê duyệt làm nghĩa vụ hiện tại còn 5,5 triệu. Không sửa số tiền lịch sử đã gửi thành 5,5 triệu. Nếu giao dịch 6 triệu thành công, nhận diện đúng 6 triệu rồi áp dụng quy tắc phân bổ cho nghĩa vụ hiện hành; 0,5 triệu còn lại được xử lý theo sản phẩm và thẩm quyền. Nếu điều chỉnh chưa có hiệu lực tại thời điểm cần xét, chuyển quản lý hợp đồng xác định phiên bản nghĩa vụ đúng.

### 11.2. Giao dịch được phép hủy trên màn hình nhưng chưa có xác nhận

“Đã yêu cầu hủy” không đồng nghĩa “đã hủy”. Khi chưa biết đối tác có chấp nhận và giao dịch có còn khả năng hoàn tất không, tiếp tục kiểm soát thu trùng. Một hành động hủy chỉ đóng được khi có kết quả đủ căn cứ theo kênh. Nếu giao dịch đã thành công trước khi hủy có hiệu lực, chuyển sang xử lý phù hợp với khoản thu, không xóa khoản nhận.

### 11.3. Kênh phục hồi sau gián đoạn

Không phát lại toàn bộ danh sách lỗi như những lệnh thu mới. Chia danh sách thành chưa gửi có bằng chứng, đã gửi chưa rõ, đã xác nhận từ chối và đã xác nhận thành công. Với nhóm chưa rõ, phục hồi khả năng tra cứu và tiếp nhận kết quả trước. Kiểm tra các nghĩa vụ đã được thanh toán qua kênh khác trong thời gian gián đoạn.

### 11.4. Khách không thể tiếp tục xác thực

Nếu khách đã đóng trang, mất thiết bị hoặc phiên hết hiệu lực, xác định trạng thái giao dịch cũ theo kênh trước khi tạo phiên mới. Thông báo không được yêu cầu gửi mã xác thực cho nhân viên. Nếu sử dụng phương thức khác, thực hiện lại bộ kiểm tra trước lần thử mới và kiểm tra quyền của người nộp.

### 11.5. Kết quả trái chiều giữa thông báo và tra cứu

Không dùng quy tắc đơn giản “cái nào đến sau thì thắng”. Kiểm tra mã giao dịch có thực sự giống nhau, nguồn có hợp lệ, phiên bản đặc tả, thời điểm của kết quả và có sự kiện đảo/hoàn sau thành công không. Khi chưa giải thích được, duy trì hồ sơ mâu thuẫn, khóa tác động tiền có rủi ro và chuyển đối tác qua đầu mối tra soát được phép.

### 11.6. Một khoản thanh toán cho nhiều nghĩa vụ

Nếu sản phẩm/kênh cho phép nộp một lần cho nhiều kỳ hoặc nhiều hợp đồng, bản ghi phân bổ cần chỉ ra mỗi phần, không gộp thành “đủ phí tất cả”. Khi một phần chưa đủ điều kiện phân bổ, không làm mất phần đã phân bổ hợp lệ và không dùng toàn bộ khoản tiền cho một lần thử mới. Quyền truy cập từng hợp đồng và quyền nộp hộ cũng phải được kiểm tra riêng.

## 12. Gói bàn giao và thông báo cho đúng đối tượng

### 12.1. Gói gửi vận hành thanh toán

Tối thiểu gồm mã ngoại lệ, mức độ ảnh hưởng, đối tác và tài khoản nhận, yêu cầu thu, lần thử, số tiền/đồng tiền, mốc gửi, kết quả đã có, thao tác đã thực hiện, bằng chứng an toàn, điều còn thiếu, hành động đang bị chặn và lịch kiểm tra tiếp. Nêu rõ đây là “chưa rõ kết quả” hay “từ chối xác nhận”, vì hai nhóm có cách giải quyết khác nhau.

### 12.2. Gói gửi quản lý hợp đồng

Gồm nghĩa vụ/kỳ phí và phiên bản, thời hạn liên quan, khoản nhận được xác nhận, các mốc nghiệp vụ cùng nguồn, ngày ghi nhận hiện có, số đã phân bổ và số còn thiếu. Nếu có yêu cầu quyền lợi hoặc thay đổi hợp đồng liên quan, chỉ gửi tham chiếu và dữ kiện cần thiết theo quyền; không kèm toàn bộ hồ sơ y tế cho người xử lý thanh toán.

Câu hỏi bàn giao phải cụ thể, chẳng hạn: “Mốc nào được công nhận hoàn thành nghĩa vụ cho kênh này và sản phẩm này?” hoặc “Điều chỉnh nghĩa vụ phiên bản nào áp dụng khi tiền đến muộn?”. Không giao câu hỏi mơ hồ “xem giúp hợp đồng có ổn không”.

### 12.3. Ba mẫu thông báo giả lập

**Chưa rõ kết quả:** “Giao dịch mã ATT-02 chưa có kết quả cuối được xác nhận. Anh/chị chưa nên thực hiện lại cho cùng khoản phí lúc này. Hồ sơ EX-009 đang được kiểm tra; chúng tôi sẽ cập nhật theo mốc đã hẹn qua kênh đăng ký.”

**Từ chối có bằng chứng:** “Lần thanh toán ATT-01 chưa được chấp nhận theo kết quả đã xác nhận từ kênh thanh toán. Anh/chị có thể thực hiện bước được hướng dẫn trên kênh an toàn sau khi hệ thống kiểm tra lại khoản phí còn thiếu. Vui lòng không cung cấp mã xác thực hoặc mật khẩu cho nhân viên.”

**Thành công nhưng còn việc nội bộ:** “Giao dịch PX-702 đã được xác nhận thành công. Khoản tiền đang được xử lý ghi nhận cho nghĩa vụ phí liên quan; anh/chị không cần thanh toán lại khoản này. Kết quả ghi nhận sẽ được thông báo riêng.”

Các mẫu này phải được điều chỉnh theo bằng chứng thật và quy trình truyền thông được phê duyệt. Không dùng mẫu từ chối nếu chỉ là lỗi màn hình, không hứa hoàn tất ở một thời điểm chưa có căn cứ và không gộp xác nhận thanh toán với bảo đảm chi trả bảo hiểm.

## 13. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

### 13.1. Bộ quy tắc tối thiểu cho tình huống giả lập

| Mã | Quy tắc | Bằng chứng nghiệm thu |
| --- | --- | --- |
| R01 | Hết thời gian phản hồi sau khi có thể đã gửi lệnh phải vào nhóm chưa rõ kết quả | Nhật ký gửi và trạng thái yêu cầu, không có lệnh thu mới không được phép |
| R02 | Không thu lại khi cùng nghĩa vụ còn lần thử có thể thành công, trừ ngoại lệ được phê duyệt | Kiểm tra trạng thái hiện hành và quyết định có thẩm quyền |
| R03 | Mỗi kết quả phải gắn đúng lần thử, không ghi đè lần khác | Quan hệ mã đối tác, yêu cầu, lần thử và sự kiện |
| R04 | Cùng một khoản tiền không được tạo khoản nhận/phân bổ lặp | Sổ tiền và tổng phân bổ không tăng vì thông báo lặp |
| R05 | Hai khoản tiền thật không được gộp xóa vì cùng số tiền | Có đủ hai khoản nhận và số chưa phân bổ được theo dõi |
| R06 | Thử lại phải kiểm tra nghĩa vụ hiện hành và quyền thực hiện | Số dư/phiên bản tại quyết định, căn cứ thử lại |
| R07 | Chỉ đóng ngoại lệ khi có kết quả hoặc phần việc tiếp theo được tiếp nhận theo quy trình | Kết quả, chủ việc còn lại, lịch theo dõi và tham chiếu |
| R08 | Không tự kết luận hiệu lực/quyền lợi từ trạng thái thanh toán | Có đánh giá riêng đúng thẩm quyền khi cần |

### 13.2. Tiêu chí Given–When–Then

**AC1 — Mất phản hồi không tạo từ chối giả**

- Given: lệnh `ATT-A` có thể đã được đối tác nhận, hệ thống chưa có kết quả cuối.
- When: màn hình hết thời gian chờ.
- Then: trạng thái chuẩn hóa là chưa rõ kết quả; hệ thống không tự đánh dấu không thu được tiền; có cơ chế tra cứu và chủ theo dõi.

**AC2 — Sự kiện lặp không tạo thêm tiền**

- Given: khoản nhận 6 triệu của giao dịch `PX-A` đã tồn tại và được phân bổ hợp lệ.
- When: nhận lại sự kiện thành công hoặc một sự kiện khác về cùng kết quả của `PX-A`.
- Then: tổng tiền nhận và tổng phân bổ không tăng; lần nhận thông báo vẫn được truy vết.

**AC3 — Từ chối cũ không ghi đè lần thành công mới**

- Given: `ATT-A` bị từ chối, `ATT-B` cùng yêu cầu đã thành công.
- When: bằng chứng từ chối của `ATT-A` đến sau.
- Then: chỉ cập nhật lịch sử của `ATT-A`; khoản nhận và kết quả của `ATT-B` được giữ đúng.

**AC4 — Hai người cùng yêu cầu thử lại**

- Given: nghĩa vụ còn thiếu 6 triệu; lần trước đã kết thúc từ chối, chưa có lần thử mới.
- When: hai luồng cùng yêu cầu tạo lần thử mới trên cùng nghĩa vụ.
- Then: quyết định phải xét trạng thái được kiểm soát tại thời điểm thực hiện; không để cả hai tạo thu độc lập 6 triệu chỉ dựa trên cùng số dư cũ.

**AC5 — Thành công nhưng ghi phân bổ mất phản hồi**

- Given: đã có khoản tiền nhận; yêu cầu phân bổ `AL-X` mất phản hồi sau khi gửi.
- When: nhân viên mở lại màn hình.
- Then: tra cứu kết quả `AL-X` trước; không tạo phân bổ khác làm dùng tiền hai lần; không yêu cầu khách thanh toán lại khoản phí đó.

**AC6 — Thêm khoản tiền thật ngoài luồng**

- Given: nghĩa vụ 6 triệu đã được phân bổ đủ từ khoản nhận thứ nhất.
- When: nhận diện được khoản thứ hai 6 triệu là một dòng tiền độc lập.
- Then: tổng tiền nhận là 12 triệu, nghĩa vụ còn thiếu 0, phần chưa phân bổ 6 triệu có hồ sơ xử lý; không bị loại như thông báo trùng.

**AC7 — Bằng chứng đến sát mốc hợp đồng**

- Given: giao dịch và kết quả nhận ở hai ngày khác nhau, quanh thời hạn nghĩa vụ.
- When: đủ bằng chứng giao dịch thành công.
- Then: lưu riêng các mốc và nguồn, chuyển đánh giá theo quy tắc sản phẩm; không tự chọn ngày có lợi hơn để kết luận hiệu lực.

**AC8 — Người nộp hộ hỏi quyền lợi**

- Given: người nộp được xác thực cho giao dịch nhưng chưa có quyền xem quyền lợi của hợp đồng.
- When: họ hỏi lịch sử bồi thường cùng lúc tra soát thanh toán.
- Then: cung cấp kết quả giao dịch trong phạm vi quyền, không tiết lộ hồ sơ quyền lợi chỉ vì họ đã trả phí.

## 14. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mọi lỗi đều gán “thất bại” | Thu lại khi lần đầu vẫn có thể thành công | Thêm nhóm chưa rõ kết quả, tra cứu và chặn tạo thu mới theo nghĩa vụ |
| Chờ quá mốc phục vụ là tự kết luận bị từ chối | Khách thực hiện lại do một suy diễn không có căn cứ | Dùng mốc để chuyển cấp xử lý, không đổi sự thật thanh toán |
| Dùng số hợp đồng và số tiền làm khóa trùng duy nhất | Gộp mất khoản tiền thật hoặc ghi nhận nhầm kỳ | Kết hợp định danh giao dịch, phạm vi đối tác và quan hệ nghĩa vụ |
| Chỉ chống trùng mã sự kiện | Hai sự kiện khác nhau vẫn tạo hai khoản nhận cho cùng giao dịch | Kiểm soát thêm hiệu ứng nghiệp vụ theo giao dịch/khoản nhận |
| Cho sự kiện đến sau luôn thắng | Từ chối cũ kéo lùi thành công hoặc bỏ sót hoàn thật | Xét đúng lần thử, loại sự kiện, bằng chứng và quan hệ thời gian |
| Coi yêu cầu hủy là đã hủy | Mở thu mới khi lệnh cũ vẫn có thể hoàn tất | Chờ kết quả hủy đủ căn cứ, vẫn giám sát giao dịch cũ |
| Ghi nhận thành công là tự gia hạn mọi quyền lợi | Sai kết luận hiệu lực, phạm vi hoặc hạn mức | Chuyển dữ kiện sang đánh giá hợp đồng và quyền lợi đúng phiên bản |
| Dùng khoản tiền đến muộn để cấp lại hạn mức quyền lợi | Nhiều hồ sơ có thể tiêu cùng hạn mức | Tách sổ phí và sổ hạn mức, kiểm tra dùng chung theo sản phẩm |
| Xóa khoản thứ hai vì cho là nộp trùng | Sổ tiền thiếu tiền thực nhận, khó hoàn hoặc giải trình | Ghi nhận hai dòng tiền, giới hạn phân bổ, xử lý phần thừa riêng |
| Đóng hồ sơ sau khi gửi thông báo | Ngoại lệ không có người theo dõi, khách phải gọi lại | Gắn điều kiện đóng với kết quả và việc liên kết đã được nhận |
| Yêu cầu khách gửi mã xác thực để kiểm tra | Lộ bí mật thanh toán, phát sinh rủi ro chiếm đoạt | Chỉ hướng dẫn thao tác qua kênh chính thức; tiếp nhận chứng từ tối thiểu |
| Thử lại trên số dư từ đầu ngày | Thu vượt sau khi kênh khác đã đóng phí | Kiểm tra số còn thiếu và các lần chưa rõ tại thời điểm quyết định |

## 15. Bài thực hành

Các bài tập độc lập, không cộng tiền, không nối tiếp hợp đồng hoặc hạn mức giữa các bài. Toàn bộ dữ liệu là giả lập. Hãy viết quyết định, bằng chứng còn thiếu và hành động không được thực hiện trước khi mở phần đối chiếu.

### Bài 1 — Nhận diện trạng thái

Một giao dịch 4 triệu đã được gửi; ứng dụng hết thời gian phản hồi. Khách gửi ảnh có dòng giữ chỗ 4 triệu trên tài khoản. Chưa có kết quả cuối của đối tác và chưa có khoản nhận trong sổ doanh nghiệp.

Yêu cầu: chọn trạng thái chuẩn hóa; cho biết có được kết luận thất bại hoặc thành công không; nêu ba dữ liệu cần tra cứu.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

Trạng thái là chưa rõ kết quả. Chưa đủ căn cứ kết luận không thu được tiền hoặc đã hoàn thành nghĩa vụ phí. Ảnh giữ chỗ là chứng cứ khách cung cấp, không tự thay cho xác nhận kết quả.

Cần xác định mã yêu cầu/lần thử và phạm vi tài khoản đối tác; tra cứu giao dịch tương ứng cùng trạng thái hiện tại; đối chiếu mốc gửi, số tiền/đồng tiền và mã tham chiếu nguồn. Không hướng dẫn thanh toán lại vô điều kiện. Ghi hồ sơ, chủ theo dõi và thời điểm kiểm tra tiếp.

</details>

### Bài 2 — Phân biệt trùng sự kiện và hai dòng tiền

Nghĩa vụ là 3 triệu. Giao dịch `PX-B1` thành công 3 triệu và được phân bổ đủ. Hệ thống nhận thêm hai thông báo: một gửi lại cùng mã sự kiện, một có mã sự kiện khác nhưng vẫn xác nhận `PX-B1`. Sau đó xác minh có chuyển khoản `BT-B2` độc lập 3 triệu từ người nộp hộ.

Yêu cầu: tính tổng tiền nhận, tổng phân bổ vào nghĩa vụ, số còn thiếu và tiền chưa phân bổ; nêu cách xử lý `BT-B2`.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Tổng tiền nhận là `3 + 3 = 6` triệu. Hai thông báo về `PX-B1` không tạo thêm dòng tiền. Phân bổ vào nghĩa vụ là 3 triệu, còn thiếu 0, chưa phân bổ 3 triệu.

Ghi đủ `BT-B2`, mở xử lý tiền thừa có liên kết và xác minh người yêu cầu/căn cứ xử lý theo quy trình. Chưa được nói đã hoàn tiền. Không mặc nhiên hoàn cho bên mua hoặc người thụ hưởng nếu chưa xác định người nhận hợp lệ và nguồn tiền.

</details>

### Bài 3 — Thử lại sau từ chối

Lần thử `ATT-C1` cho nghĩa vụ 5 triệu đã bị đối tác xác nhận từ chối. Nhân viên chuẩn bị mở `ATT-C2`; lúc đó một kênh khác vừa ghi nhận và phân bổ 2 triệu hợp lệ vào cùng nghĩa vụ. Sản phẩm giả lập cho phép đóng phần còn thiếu; không có lần thử chưa rõ khác. Khách chỉ đồng ý thanh toán phần còn thiếu.

Yêu cầu: xác định số có thể đề xuất cho lần mới và các kiểm tra phải lặp lại tại thời điểm tạo. Có được gửi lại 5 triệu dựa trên màn hình cũ không?

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Số còn thiếu hiện tại là `5 - 2 = 3` triệu, nên có thể đề xuất lần mới 3 triệu nếu mọi điều kiện khác hợp lệ. Không gửi lại 5 triệu từ màn hình cũ.

Đọc lại nghĩa vụ/phiên bản, xác nhận từ chối của `ATT-C1`, kiểm tra không có lần đang chờ/chưa rõ có thể thành công, quyền thực hiện và sự đồng ý cho số tiền 3 triệu, điều kiện kênh, lý do từ chối đã được xử lý và kiểm soát đồng thời. Lần mới giữ liên kết lịch sử nhưng không sửa số tiền đã gửi của lần cũ.

</details>

### Bài 4 — Đến muộn và hợp đồng

Nghĩa vụ của một hợp đồng có mốc cần đánh giá cuối ngày 15/12 theo dữ kiện giả lập. Đối tác xác nhận giao dịch thành công có thời điểm nghiệp vụ ngày 15/12, nhưng doanh nghiệp chỉ nhận kết quả ngày 16/12. Điều khoản/kênh công nhận thời điểm hoàn thành nghĩa vụ chưa được cung cấp trong đề. Có một sự kiện bảo hiểm ngày 15/12 đang chờ xem xét.

Yêu cầu: nêu điều có thể khẳng định, điều chưa được kết luận và gói chuyển quản lý hợp đồng. Có thể tự dùng ngày nhận thông báo để bác quyền lợi không?

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

Có thể khẳng định nội dung và nguồn của kết quả thành công, thời điểm nghiệp vụ được đối tác xác nhận và thời điểm doanh nghiệp nhận khác nhau. Chưa được kết luận nghĩa vụ có đúng hạn hay hợp đồng/quyền lợi có hiệu lực vì thiếu quy tắc công nhận mốc áp dụng.

Chuyển mã hợp đồng, nghĩa vụ và phiên bản, số tiền/đồng tiền, tất cả mốc cùng nguồn, khoản nhận/phân bổ, căn cứ kênh, tham chiếu sự kiện và câu hỏi cần quyết định. Không tự bác hoặc chấp nhận quyền lợi từ ngày nhận thông báo. Bộ phận quyền lợi phải xét phiên bản có hiệu lực ngày sự kiện và các điều kiện liên quan.

</details>

### Bài 5 — Hạn mức dùng chung không được tái tạo từ hồ sơ bổ sung

Một sản phẩm giả lập có hạn mức năm 50 triệu theo bản hợp đồng có hiệu lực tại ngày sự kiện. Hồ sơ `CL-E1` đã dùng 32 triệu. Có bộ chứng từ bổ sung cho `CL-E1`, không phát sinh quyền lợi tăng thêm sau xác minh. Một hồ sơ độc lập `CL-E2` thuộc cùng hạn mức có chi phí đủ điều kiện 23 triệu trước khấu trừ 2 triệu, không đồng chi trả và không có giới hạn nhỏ hơn. Đồng thời, có yêu cầu trùng `CL-E2-DUP`. Một giao dịch phí vừa chuyển từ chờ sang thành công.

Yêu cầu: tính mức còn lại và mức xem xét tối đa của `CL-E2`; nêu cách xử lý hồ sơ bổ sung, bản trùng và giao dịch phí.

<details>
<summary>Gợi ý đối chiếu bài 5</summary>

Hạn mức còn `50 - 32 = 18` triệu. Nhu cầu sau khấu trừ của `CL-E2` là `23 - 2 = 21` triệu; mức xem xét tối đa là `min(21, 18) = 18` triệu trước quyết định nghiệp vụ có thẩm quyền.

Bổ sung của `CL-E1` gắn hồ sơ cũ, không mở hạn mức 50 triệu mới. Bản `CL-E2-DUP` phải được liên kết và xử lý trùng trước khi cam kết/chi trả để tránh sử dụng hai lần 18 triệu. Giao dịch phí thành công được xử lý ở sổ thu và chuyển dữ liệu cần thiết, không tự khôi phục hạn mức. Kiểm soát khả dụng ở thời điểm cam kết nếu có hồ sơ độc lập khác cùng dùng hạn mức.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao màn hình hết thời gian chờ không đủ kết luận giao dịch bị từ chối?
2. Khác biệt giữa thử lại truyền thông và một lần thanh toán mới là gì?
3. Vì sao cùng số tiền và hợp đồng chưa đủ để gộp hai giao dịch?
4. Khi thông báo thành công đến lặp, lớp kiểm soát nào phải bảo vệ số dư nghĩa vụ?
5. Vì sao “đã yêu cầu hủy” chưa đủ mở thu qua kênh khác?
6. Một lần thanh toán thành công có tự quyết định hiệu lực của mọi quyền lợi không?
7. Người nộp hộ có mặc nhiên xem được lịch sử giải quyết quyền lợi không?
8. Điều kiện nào giúp đóng hồ sơ ngoại lệ mà không bỏ rơi việc còn lại?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Hết thời gian chờ chỉ mô tả việc chưa nhận phản hồi; lệnh có thể đã được xử lý ở phía đối tác.
2. Thử lại truyền thông khôi phục cùng thao tác trong cơ chế chống lặp được bảo đảm; lần mới là một hành động có thể thu tiền khác, cần căn cứ, định danh và kiểm tra nghĩa vụ hiện hành.
3. Có thể là hai khoản tiền thật độc lập. Cần mã, phạm vi đối tác, quan hệ dòng tiền và bằng chứng để phân biệt với thông báo lặp.
4. Phải chống tạo khoản nhận lặp và chống phân bổ lặp ngoài kiểm soát thu lặp; chỉ chặn webhook cùng mã là chưa đủ.
5. Đối tác có thể chưa chấp nhận hoặc giao dịch đã hoàn tất trước khi hủy có hiệu lực; vẫn có rủi ro thu hai lần.
6. Không. Cần quy tắc sản phẩm, các mốc được công nhận và đánh giá riêng; khi có sự kiện phải xét bản hợp đồng tại ngày sự kiện.
7. Không. Quyền cung cấp thông tin giao dịch không tự mở quyền truy cập hợp đồng, sức khỏe hoặc quyền lợi.
8. Phạm vi thanh toán đã có kết quả và được xử lý theo điều kiện đóng; phần còn lại được tiếp nhận bằng công việc liên kết có chủ và lịch theo dõi, nếu quy trình cho phép chuyển đóng như vậy.

</details>

## 17. Checklist nghiệm thu

- [ ] Đã tách trạng thái chưa rõ kết quả khỏi từ chối xác nhận.
- [ ] Đã chỉ ra nhóm “đang chờ” đang chờ ai và bằng chứng nào.
- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng và người nộp tiền.
- [ ] Đã có định danh riêng cho yêu cầu, lần thử, giao dịch, sự kiện, khoản nhận và phân bổ.
- [ ] Đã lưu mã gốc, nguồn xác thực và căn cứ ánh xạ trạng thái.
- [ ] Đã phân biệt thời điểm đối tác xử lý với thời điểm doanh nghiệp nhận thông tin.
- [ ] Đã tách thời hạn phục vụ nội bộ khỏi thời hạn nghĩa vụ theo hợp đồng.
- [ ] Đã có điều kiện trước khi thử lại và điểm dừng khi chưa đủ bằng chứng.
- [ ] Đã kiểm tra nghĩa vụ hiện hành và các giao dịch chưa rõ ở mọi đường vào thu phí.
- [ ] Đã nêu kiểm soát hai luồng tạo thu cùng lúc.
- [ ] Đã chống lặp dòng tiền và chống lặp ghi nhận/phân bổ.
- [ ] Đã kiểm thử thông báo trùng, đến trễ, sai thứ tự và kết quả mâu thuẫn.
- [ ] Đã giữ hai khoản tiền thật, đồng thời ngăn phân bổ vượt nghĩa vụ.
- [ ] Đã có luồng cho tiền thừa, hủy chưa rõ kết quả và gián đoạn đối tác.
- [ ] Đã có chủ xử lý, mốc kiểm tra tiếp và điều kiện đóng ngoại lệ.
- [ ] Đã giới hạn dữ liệu thông báo theo người nhận và không thu thập bí mật thanh toán.
- [ ] Đã chuyển dữ kiện cần thiết sang đánh giá hợp đồng mà không tự quyết định quyền lợi.
- [ ] Đã lưu yêu cầu kiểm tra phiên bản hợp đồng tại ngày sự kiện nếu có liên quan.
- [ ] Đã phân biệt hồ sơ bổ sung, yêu cầu trùng và các hồ sơ độc lập dùng chung hạn mức.
- [ ] Đã đánh dấu các thời hạn, con số và quy tắc sản phẩm giả lập trong tài liệu học.

## Kết luận

Xử lý thanh toán đang chờ hoặc bị từ chối là quản lý sự không chắc chắn bằng bằng chứng, không phải đổi nhãn trên màn hình. Thiết kế tốt bảo vệ đồng thời dòng tiền, nghĩa vụ phí và khách hàng: không thu lại khi kết quả chưa rõ, không dùng thông báo lặp để ghi tiền hai lần, không xóa khoản tiền thật và không dùng kết quả thanh toán thay cho quyết định bảo hiểm.

Điểm kết thúc đúng không phải luôn là “thành công”. Nó có thể là một lần từ chối đã được xác nhận, một lựa chọn tiếp theo an toàn hoặc một hồ sơ tra soát có chủ theo dõi rõ ràng. Khi cần đánh giá hợp đồng và quyền lợi, hãy chuyển đúng dữ kiện, đúng mốc và đúng phiên bản thay vì chuyển một kết luận chưa có căn cứ.

## Tài liệu tham khảo

Các nguồn sau được đọc để đối chiếu ví dụ thực tế. Nguồn nhà cung cấp thanh toán mô tả chính hệ thống của họ; không xác lập quy tắc bảo hiểm. Nội dung bài học và các mô hình/đề bài giả lập là khung phân tích, phải được thay bằng điều khoản, thỏa thuận kênh và quy trình được phê duyệt khi áp dụng thực tế.

1. [Stripe — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle). Tham chiếu phân biệt các nhóm trạng thái ở mục 1; không khẳng định doanh nghiệp bảo hiểm sử dụng Stripe.
2. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks). Tham chiếu khả năng thông báo lặp, sai thứ tự và việc xác minh nguồn ở mục 8.
3. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tham chiếu phạm vi chống thực hiện lặp của yêu cầu và việc không coi khóa chống lặp là bảo đảm vô thời hạn ở mục 7.
4. [Prudential Việt Nam — Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/). Minh họa xác nhận đóng phí và hướng dẫn khách hàng của một doanh nghiệp cụ thể ở mục 1; cần kiểm tra lại phiên bản công bố tại thời điểm vận hành.
