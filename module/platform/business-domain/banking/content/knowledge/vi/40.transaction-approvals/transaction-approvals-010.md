# Thực hành xác định lệnh đủ quyền thực hiện trong hồ sơ doanh nghiệp

Một lệnh thanh toán của doanh nghiệp chỉ được thực hiện khi người lập, người phê duyệt và người ký đáp ứng đúng quyền đã đăng ký cho pháp nhân, tài khoản, loại giao dịch, đồng tiền, số tiền và thời điểm thực hiện. Việc một người có quyền đăng nhập ngân hàng điện tử hoặc nhìn thấy tài khoản không có nghĩa người đó có quyền tự phê duyệt và phát hành lệnh.

**Đủ quyền là kết quả của việc đối chiếu đồng thời hồ sơ pháp lý/ủy quyền, mandate ngân hàng, quyền người dùng, ma trận phê duyệt, hạn mức giao dịch và trạng thái tài khoản tại thời điểm kiểm tra.** Một lệnh có đủ chữ ký nhưng vượt hạn mức ngày, dùng tài khoản ngoài phạm vi ủy quyền hoặc được duyệt sau khi quyền đã hết hiệu lực vẫn không đủ điều kiện thực hiện.

Bài này hướng dẫn cách xác định lệnh doanh nghiệp có đủ quyền thực hiện hay không, từ hồ sơ người đại diện và người được ủy quyền đến ma trận ký đơn/ký đôi, hạn mức theo giao dịch và tổng ngày, quyền lập/duyệt, thay đổi người duyệt, thu hồi quyền, giao dịch chờ, sửa lệnh sau duyệt, số dư, retry và đối soát. Trọng tâm là nghiệp vụ tài khoản và thanh toán doanh nghiệp; các ngưỡng và hồ sơ minh họa không thay thế mandate, hợp đồng dịch vụ và quy định thực tế của ngân hàng.

## 1. Phân biệt quyền pháp lý, quyền theo mandate và quyền trên kênh

Trong giao dịch doanh nghiệp, quyền thực hiện có thể xuất phát từ nhiều lớp tài liệu và thiết lập. Không được lấy một lớp làm đại diện cho tất cả.

| Lớp quyền | Nguồn căn cứ | Câu hỏi cần trả lời |
|---|---|---|
| Quyền đại diện pháp nhân | Đăng ký doanh nghiệp, điều lệ, quyết định bổ nhiệm, nghị quyết/hội đồng có thẩm quyền. | Ai có quyền đại diện hoặc quyết định giao dịch cho pháp nhân? |
| Quyền được ủy quyền | Giấy ủy quyền, quyết định phân công, văn bản ủy quyền còn hiệu lực. | Người được ủy quyền được làm việc gì, trong phạm vi nào, đến khi nào? |
| Mandate đăng ký tại ngân hàng | Hồ sơ mở tài khoản, mẫu chữ ký, danh sách người ký, điều kiện ký đơn/ký chung, giới hạn đã đăng ký. | Ngân hàng được phép chấp nhận chỉ thị của ai và theo tổ hợp chữ ký nào? |
| Quyền người dùng ngân hàng điện tử | Hồ sơ quản trị dịch vụ, vai trò maker/checker/releaser, tài khoản được truy cập. | Người dùng được tạo, xem, duyệt hay phát hành lệnh nào trên kênh? |
| Hạn mức giao dịch | Hợp đồng, phụ lục, thiết lập hạn mức và phê duyệt ngoại lệ. | Số tiền/lũy kế giao dịch có nằm trong giới hạn không? |
| Quyền kiểm soát nội bộ | Quy chế tài chính, ma trận phân quyền, quy trình doanh nghiệp. | Doanh nghiệp yêu cầu thêm bước kiểm soát nào trước khi gửi lệnh? |

Ngân hàng kiểm tra mandate và quyền đã đăng ký theo hợp đồng dịch vụ; doanh nghiệp đồng thời phải tuân thủ quy chế nội bộ của mình. Hai phạm vi có thể khác nhau. Nếu nội bộ doanh nghiệp yêu cầu hai người duyệt nhưng mandate ngân hàng cho phép một người ký, doanh nghiệp vẫn phải thực hiện kiểm soát nội bộ. Ngược lại, nếu mandate ngân hàng yêu cầu hai người ký thì một phê duyệt nội bộ đơn lẻ không đủ để ngân hàng thực hiện.

### 1.1. Đăng nhập, xác thực và quyền phê duyệt là ba việc khác nhau

- Đăng nhập xác định người dùng đang truy cập kênh.
- Xác thực (mật khẩu, OTP, token, sinh trắc học hoặc phương thức khác) xác nhận người dùng kiểm soát phương tiện xác thực.
- Quyền phê duyệt xác định người dùng có được chấp thuận giao dịch theo mandate/hạn mức hay không.

Một OTP hợp lệ không tự cấp quyền ký. Một người dùng có vai trò xem số dư không được mặc nhiên duyệt lệnh. Một người được quyền lập lệnh không nhất thiết được quyền phát hành lệnh ra ngân hàng.

### 1.2. Phân biệt maker, checker và releaser

| Vai trò | Nhiệm vụ | Quyền cần kiểm soát |
|---|---|---|
| Maker/người lập | Nhập tài khoản, người thụ hưởng, số tiền, đồng tiền, ngày giá trị và nội dung. | Được tạo lệnh trong phạm vi được cấp; không tự duyệt nếu nguyên tắc maker-checker yêu cầu tách biệt. |
| Checker/người duyệt | Kiểm tra hồ sơ và chấp thuận lệnh. | Được duyệt theo tài khoản, loại giao dịch, hạn mức và tổ hợp người duyệt. |
| Releaser/người phát hành | Xác nhận gửi lệnh ra ngân hàng hoặc chuyển lệnh sang trạng thái thực hiện. | Được phát hành sau khi đủ điều kiện duyệt và xác thực. |
| Administrator/quản trị | Quản lý người dùng, vai trò, hạn mức và cấu hình theo phạm vi. | Không tự động có quyền ký thanh toán; thay đổi quyền cần phê duyệt riêng. |
| Viewer/người xem | Xem số dư, trạng thái và báo cáo. | Không có quyền tạo, duyệt hoặc phát hành nếu chưa được cấp riêng. |

Một ngân hàng có thể cho phép một người vừa checker vừa releaser trong một số sản phẩm, nhưng phải theo đúng cấu hình và mandate. Nếu nguyên tắc yêu cầu maker khác checker, không được dùng một tài khoản người dùng chung để hợp thức hóa hai vai trò.

## 2. Hồ sơ doanh nghiệp làm căn cứ xác định người có quyền

Trước khi đối chiếu lệnh, cần xác định pháp nhân và bộ hồ sơ ủy quyền có hiệu lực tại thời điểm giao dịch.

| Hồ sơ | Nội dung cần kiểm tra |
|---|---|
| Hồ sơ pháp lý doanh nghiệp | Tên pháp nhân, mã định danh, địa chỉ, tình trạng hoạt động và người đại diện. |
| Điều lệ/quy chế có liên quan | Cơ chế ra quyết định, thẩm quyền của người đại diện, hội đồng hoặc cấp quản lý. |
| Quyết định bổ nhiệm | Chức danh, ngày hiệu lực, phạm vi quyền và ngày kết thúc nếu có. |
| Nghị quyết/quyết định của cấp có thẩm quyền | Giao dịch hoặc nhóm giao dịch được thông qua, người được phép ký và giới hạn. |
| Giấy ủy quyền | Người ủy quyền, người được ủy quyền, phạm vi, thời hạn, quyền ủy quyền lại và điều kiện chấm dứt. |
| Hồ sơ mở tài khoản/đăng ký dịch vụ | Người ký, mẫu chữ ký, điều kiện ký đơn/ký chung, tài khoản và dịch vụ được sử dụng. |
| Phụ lục mandate | Hạn mức, nhóm người ký, số lượng chữ ký, đồng tiền, loại giao dịch và ngoại lệ. |
| Hồ sơ thay đổi/thu hồi | Ngày ngân hàng nhận, ngày hiệu lực, người duyệt thay đổi và trạng thái cập nhật. |

### 2.1. Xác định đúng pháp nhân sở hữu tài khoản

Một tập đoàn có công ty mẹ và nhiều công ty con. Người đại diện của công ty mẹ không tự động có quyền ký trên tài khoản của công ty con. Cần kiểm tra:

- Chủ tài khoản trong hồ sơ ngân hàng.
- Pháp nhân đứng tên hợp đồng dịch vụ.
- Pháp nhân có nghĩa vụ thanh toán.
- Người ký được đăng ký cho chính pháp nhân đó.
- Văn bản ủy quyền có bao gồm tài khoản/đơn vị liên quan hay không.

Nếu lệnh được tạo từ tài khoản công ty con nhưng người duyệt chỉ có quyền ở công ty mẹ, lệnh chỉ hợp lệ khi có ủy quyền/mandate bao phủ rõ phạm vi đó.

### 2.2. Kiểm tra thời hạn và điều kiện ủy quyền

Giấy ủy quyền có thể chỉ có hiệu lực trong một khoảng thời gian, cho một giao dịch, một loại giao dịch hoặc một tài khoản cụ thể. Cần xác định:

- Ngày bắt đầu và ngày hết hiệu lực.
- Có điều kiện chấm dứt khi người ủy quyền/người được ủy quyền thay đổi chức vụ không.
- Có cho phép ủy quyền lại không.
- Có giới hạn số tiền hoặc loại giao dịch không.
- Có yêu cầu đồng ký với người khác không.
- Văn bản đã được ngân hàng chấp nhận/cập nhật theo quy trình chưa.

Không dùng ngày ký văn bản làm ngày hiệu lực nếu văn bản quy định ngày khác. Không giả định một văn bản nội bộ đã được gửi ngân hàng thì mandate đã thay đổi ngay; cần xác định thời điểm ngân hàng ghi nhận và thời điểm thay đổi có hiệu lực theo hợp đồng.

### 2.3. Mẫu chữ ký và xác thực điện tử

Với giao dịch tại quầy hoặc chứng từ giấy, đối chiếu chữ ký với mẫu đã đăng ký và điều kiện ký chung. Với giao dịch điện tử, đối chiếu người dùng, chứng thư/phương tiện xác thực và quyền được cấp. Chữ ký điện tử hợp lệ về kỹ thuật vẫn cần nằm trong phạm vi thẩm quyền.

Nếu mẫu chữ ký không rõ, hết hiệu lực hoặc không khớp, chuyển xác minh theo quy trình. Không tự bỏ qua sai khác chỉ vì người ký có chức danh cao.

## 3. Xác định mandate áp dụng cho lệnh

Mandate là tập hợp điều kiện mà ngân hàng đã chấp nhận để xử lý chỉ thị của khách hàng. Một mandate có thể giới hạn theo tài khoản, dịch vụ, loại giao dịch, đồng tiền, số tiền, người ký và thời gian.

| Thuộc tính mandate | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| Pháp nhân | Công ty ABC | Chủ thể được quyền sử dụng dịch vụ. |
| Tài khoản | 001-ABC-VND | Chỉ áp dụng cho tài khoản được liệt kê. |
| Loại giao dịch | Chuyển khoản trong nước | Không tự mở rộng sang chuyển tiền quốc tế, tiền mặt hoặc giao dịch khác. |
| Đồng tiền | VND | Giao dịch ngoại tệ cần quyền/hạn mức tương ứng. |
| Ngưỡng số tiền | Tối đa 500 triệu/lệnh | Xác định số lượng/chức danh người ký cần thiết. |
| Cơ chế chữ ký | Một người nhóm A; hai người A+B; hoặc CFO+Director | Xác định tổ hợp người ký hợp lệ. |
| Hạn mức ngày | 5 tỷ/ngày | Giới hạn tổng giao dịch trong ngày theo quy tắc tính. |
| Kênh | Quầy, Internet Banking, host-to-host | Quyền có thể khác theo kênh. |
| Thời hạn | Từ ngày hiệu lực đến ngày hết hạn | Xác định mandate còn áp dụng hay không. |
| Người thụ hưởng | Bất kỳ/whitelist/nhóm nhà cung cấp | Có thể giới hạn đối tượng nhận tiền. |

### 3.1. Một người có thể có nhiều vai trò nhưng không tự cộng hạn mức

Nếu một cá nhân có hai chức danh hoặc được đăng ký trong hai nhóm người ký, phải áp dụng cách tính theo mandate. Không tính một người thành hai chữ ký chỉ vì người đó có hai vai trò. Nếu mandate yêu cầu hai cá nhân khác nhau, cùng một cá nhân không đáp ứng điều kiện.

### 3.2. Tổ hợp chữ ký phải được diễn giải chính xác

Các cách ghi như “A và B”, “A hoặc B”, “bất kỳ hai người trong A/B/C” hoặc “một người nhóm A cùng một người nhóm B” có kết quả khác nhau.

- “A và B”: cần đủ cả hai người/nhóm theo định nghĩa.
- “A hoặc B”: một trong hai người/nhóm có thể ký.
- “Bất kỳ hai người”: cần hai cá nhân riêng biệt thuộc tập hợp được chỉ định.
- “Một A cùng một B”: phải có ít nhất một người từ mỗi nhóm.
- “CFO và một Director”: chức danh và người được đăng ký phải khớp; không thay bằng hai người cùng nhóm.

Không suy luận từ dấu gạch chéo hoặc dấu phẩy trong bản scan nếu điều khoản chưa rõ. Cần xác nhận mandate chính thức trước khi xử lý.

## 4. Ma trận thẩm quyền và hạn mức giao dịch

Ma trận cần kết hợp ngưỡng theo từng lệnh với hạn mức tổng hợp theo ngày/kỳ. Một lệnh có thể nằm trong ngưỡng cá nhân nhưng làm vượt hạn mức tổng ngày của tài khoản hoặc pháp nhân.

### 4.1. Ví dụ ma trận minh họa

Giả sử công ty ABC đăng ký mandate cho tài khoản VND như sau:

| Giá trị một lệnh | Tổ hợp phê duyệt bắt buộc | Điều kiện |
|---|---|---|
| Đến 500 triệu VND | Một người được đăng ký nhóm A hoặc B. | Maker khác checker trên kênh điện tử. |
| Trên 500 triệu đến 3 tỷ VND | Hai người riêng biệt, gồm ít nhất một người nhóm B. | Cả hai có quyền trên tài khoản và loại giao dịch. |
| Trên 3 tỷ đến 10 tỷ VND | CFO và một Director đã đăng ký. | Có đủ hai phê duyệt và hạn mức ngày. |
| Trên 10 tỷ VND | Nghị quyết cấp có thẩm quyền và người ký theo mandate. | Kiểm tra thêm điều kiện giao dịch đặc biệt. |

Ma trận trên chỉ là ví dụ. Không áp dụng cho khách hàng khác nếu mandate của họ không có cùng điều khoản.

### 4.2. Ví dụ xác định lệnh 2,4 tỷ VND

Lệnh chuyển 2,4 tỷ thuộc ngưỡng trên 500 triệu đến 3 tỷ. Cần hai người riêng biệt, trong đó ít nhất một người nhóm B.

- Người duyệt 1: Nguyễn An, nhóm A.
- Người duyệt 2: Trần Bình, nhóm B.
- Maker: Lê Chi, không tham gia phê duyệt.

Nếu cả An và Bình có quyền trên tài khoản, loại giao dịch, đồng tiền và thời hạn, tổ hợp đạt điều kiện chữ ký. Nếu hai người đều nhóm A, lệnh chưa đủ quyền dù tổng số chữ ký là hai.

### 4.3. Ví dụ lệnh 4,2 tỷ VND

Lệnh 4,2 tỷ thuộc ngưỡng trên 3 tỷ đến 10 tỷ. Mandate yêu cầu CFO và một Director. Hai người nhóm B không thay thế tổ hợp này nếu không có chức danh tương ứng và không được đăng ký thay thế.

Nếu CFO đang nghỉ và người được ủy quyền thay thế chưa được cập nhật trong mandate, không tự chấp nhận người thay chỉ vì có quyết định nội bộ. Cần kiểm tra quyền thay thế đã có hiệu lực theo hồ sơ ngân hàng chưa.

### 4.4. Hạn mức theo lệnh và hạn mức cộng dồn

Giả sử tài khoản có hạn mức chuyển trong ngày 5 tỷ VND. Trong ngày đã có:

- Lệnh 1: 1,2 tỷ, đã ghi Nợ.
- Lệnh 2: 1,0 tỷ, đã được ngân hàng chấp nhận và đang giữ tiền.
- Lệnh 3: 2,5 tỷ, đang chờ phê duyệt.

Nếu quy tắc hạn mức ngày tính cả giao dịch đã ghi Nợ và lệnh đang giữ/đã chấp nhận, phần đã sử dụng hoặc đặt giữ là 2,2 tỷ. Lệnh 3 sẽ làm tổng thành 4,7 tỷ, còn trong giới hạn 5 tỷ. Nếu có thêm lệnh 400 triệu cùng được duyệt trước khi lệnh 3 hoàn tất, phải tính lại tổng đã sử dụng/giữ theo quy tắc và có thể chặn lệnh vượt.

Không chỉ cộng giao dịch đã ghi Nợ. Cần xác định mandate tính hạn mức ngày theo giao dịch tạo, duyệt, phát hành, ngân hàng chấp nhận hay ghi Nợ; phải tránh bỏ sót các lệnh đã được cam kết thực hiện nhưng chưa hạch toán.

### 4.5. Hạn mức theo nhiều chiều

Một giao dịch có thể đồng thời chịu:

- Hạn mức mỗi lệnh.
- Hạn mức tổng ngày theo tài khoản.
- Hạn mức tổng ngày theo pháp nhân.
- Hạn mức theo người lập/người duyệt.
- Hạn mức theo kênh.
- Hạn mức theo người thụ hưởng.
- Hạn mức theo loại giao dịch.
- Hạn mức thấu chi hoặc hạn mức tín dụng liên quan.

Lệnh chỉ đủ điều kiện khi không vượt bất kỳ giới hạn bắt buộc nào, trừ trường hợp ngoại lệ được phê duyệt hợp lệ.

## 5. Quy trình kiểm tra quyền của một lệnh

Việc kiểm tra cần thực hiện theo thứ tự để xác định rõ lệnh thiếu điều kiện ở đâu.

~~~mermaid
flowchart TD
    A[Nhận lệnh thanh toán] --> B[Xác định pháp nhân và tài khoản nguồn]
    B --> C[Đọc mandate có hiệu lực tại thời điểm kiểm tra]
    C --> D[Kiểm tra người lập và người duyệt]
    D --> E[Đối chiếu tổ hợp chữ ký và maker-checker]
    E --> F[Kiểm tra hạn mức mỗi lệnh và hạn mức cộng dồn]
    F --> G[Kiểm tra loại giao dịch, đồng tiền và beneficiary]
    G --> H[Kiểm tra số dư khả dụng, hold và trạng thái tài khoản]
    H --> I{Tất cả điều kiện đạt?}
    I -->|Không| J[Từ chối hoặc yêu cầu bổ sung đúng điều kiện]
    I -->|Có| K[Chấp thuận theo quyền và phát hành lệnh]
    K --> L[Theo dõi ngân hàng tiếp nhận, ghi Nợ và quyết toán]
    L --> M[Đối soát số dư và trạng thái cuối]
~~~

### 5.1. Bước 1: xác định chủ tài khoản và tài khoản nguồn

Đối chiếu pháp nhân, mã khách hàng, số tài khoản, đồng tiền và trạng thái tài khoản. Nếu lệnh được lập trên tài khoản chung hoặc tài khoản chuyên biệt, áp dụng đúng mandate của tài khoản đó.

### 5.2. Bước 2: xác định mandate tại thời điểm giao dịch

Chọn phiên bản mandate có hiệu lực tại thời điểm mà hợp đồng/quy trình quy định để kiểm tra quyền. Không dùng phiên bản mới nhất nếu nó chưa có hiệu lực hoặc không áp dụng cho giao dịch đã được tiếp nhận trước đó.

### 5.3. Bước 3: xác minh người lập và người duyệt

Kiểm tra mã người dùng, cá nhân đứng sau tài khoản, vai trò và trạng thái hoạt động. Không dùng tên hiển thị hoặc email chung để kết luận danh tính nếu hồ sơ định danh không khớp.

### 5.4. Bước 4: kiểm tra tổ hợp phê duyệt

Xác định số lượng người duyệt, nhóm/chức danh, điều kiện khác nhau và quy tắc maker-checker. Một người không được tính hai lần khi mandate yêu cầu hai cá nhân.

### 5.5. Bước 5: kiểm tra hạn mức

Tính số tiền theo đồng tiền và quy tắc quy đổi. Kiểm tra hạn mức mỗi lệnh, tổng ngày, hạn mức theo người dùng, tài khoản, pháp nhân và kênh. Lệnh được duyệt trước đó nhưng đang pending có thể vẫn chiếm hạn mức theo quy tắc.

### 5.6. Bước 6: kiểm tra phạm vi giao dịch

Xác nhận mandate bao phủ chuyển nội bộ/liên ngân hàng/quốc tế, chuyển VND/ngoại tệ, tài khoản thụ hưởng và loại thanh toán. Nếu có whitelist người thụ hưởng, kiểm tra tài khoản nhận đã được đăng ký và còn hiệu lực.

### 5.7. Bước 7: kiểm tra số dư và hạn mức tài khoản

Quyền phê duyệt không tạo ra tiền. Kiểm tra số dư khả dụng, hold, phong tỏa, lệnh pending, hạn mức thấu chi và trạng thái tài khoản. Không dùng số dư sổ cái thay cho khả dụng nếu đã có khoản giữ.

### 5.8. Bước 8: phát hành và theo dõi trạng thái

Sau khi đủ quyền, lệnh mới được chuyển sang bước phát hành theo kênh. Tiếp tục theo dõi ngân hàng đã nhận, đã chấp nhận, đã ghi Nợ, đã quyết toán hay bị từ chối. Được phê duyệt không đồng nghĩa đã chuyển tiền thành công.

## 6. Kiểm tra quyền theo tài khoản và loại giao dịch

Một người có thể được quyền ký trên một tài khoản nhưng không được quyền ký trên tài khoản khác hoặc loại giao dịch khác.

| Tài khoản/loại giao dịch | Ví dụ quyền | Điều cần xác minh |
|---|---|---|
| Tài khoản thanh toán VND | Chuyển khoản nội địa | Người ký và hạn mức VND. |
| Tài khoản ngoại tệ USD | Chuyển tiền quốc tế | Quyền ngoại tệ, mục đích, chứng từ và hạn mức quy đổi. |
| Tài khoản chuyên thu | Nhận tiền, không cho chuyển ra | Không cho dùng quyền xem/chuyên thu để tạo lệnh chi. |
| Tài khoản ký quỹ | Phong tỏa/giải tỏa theo cam kết | Người có quyền giải tỏa và căn cứ cam kết. |
| Tài khoản vay | Thanh toán nghĩa vụ khoản vay | Quyền trích nợ và phạm vi nghĩa vụ. |
| Tài khoản tiền gửi có kỳ hạn | Tất toán trước hạn/gia hạn | Quyền tất toán và điều kiện sản phẩm. |
| Tài khoản payroll | Thanh toán lương theo file | Quyền tải file, duyệt tổng, kiểm soát người nhận và ngày trả. |

### 6.1. Tài khoản thụ hưởng mới

Nếu người thụ hưởng chưa nằm trong danh sách đã đăng ký, có thể cần quy trình tạo mới và xác minh độc lập. Việc người lập lệnh tự thêm beneficiary rồi tự duyệt thanh toán có thể vi phạm kiểm soát nội bộ. Phải kiểm tra ai có quyền thêm, ai có quyền xác nhận và thời gian chờ áp dụng nếu có.

### 6.2. Chuyển tiền quốc tế và ngoại tệ

Quyền chuyển VND trong nước không tự bao gồm quyền chuyển ngoại tệ hoặc chuyển ra nước ngoài. Kiểm tra thêm:

- Đồng tiền và tài khoản nguồn.
- Quốc gia/ngân hàng thụ hưởng.
- Mục đích chuyển tiền và hồ sơ chứng minh theo quy định.
- Hạn mức ngoại tệ và tỷ giá quy đổi.
- Phí OUR/SHA/BEN nếu kênh hỗ trợ.
- Người có quyền ký hồ sơ ngoại hối và lệnh thanh toán.
- Các kiểm tra tuân thủ và hạn chế giao dịch.

Nếu lệnh được duyệt bằng VND tương đương nhưng tỷ giá thay đổi khiến số tiền quy đổi vượt hạn mức, phải áp dụng quy tắc khóa tỷ giá/hạn mức của sản phẩm. Không tự giữ phê duyệt cũ nếu số tiền hoặc rủi ro đã thay đổi ngoài ngưỡng được duyệt.

## 7. Quyền theo kênh: quầy, ngân hàng điện tử và host-to-host

Cùng một mandate có thể được triển khai qua nhiều kênh nhưng cách xác thực và bằng chứng khác nhau.

| Kênh | Bằng chứng quyền | Kiểm soát chính |
|---|---|---|
| Quầy giao dịch | Chứng từ giấy, mẫu chữ ký, giấy tờ định danh và dấu nếu áp dụng. | Đúng người ký, số lượng chữ ký, mẫu chữ ký và phạm vi tài khoản. |
| Internet Banking doanh nghiệp | Người dùng, vai trò, token/OTP, ma trận maker-checker. | Quyền theo tài khoản, hạn mức, tổ hợp duyệt và nhật ký. |
| Mobile Banking doanh nghiệp | Người dùng và quyền được cấp trên thiết bị/kênh. | Kiểm tra thiết bị, xác thực, quyền giao dịch và hạn mức kênh. |
| Host-to-host/API | Chứng thư, khóa/kênh kết nối, mã khách hàng, file/lệnh và phê duyệt theo hợp đồng. | Xác định ai lập file, ai ký số, ai duyệt và quyền của hệ thống gửi. |
| SWIFT hoặc kênh chuyên biệt | Người ký/ủy quyền, khóa/chữ ký và thỏa thuận dịch vụ. | Phạm vi thông điệp, hạn mức và quyền phát hành. |

Không giả định quyền đã cấp trên Internet Banking tự động áp dụng tại quầy hoặc API. Cần đối chiếu từng kênh với mandate và hợp đồng dịch vụ.

### 7.1. File thanh toán lương

File payroll có thể chứa hàng trăm hoặc hàng nghìn người nhận. Cần phân biệt quyền duyệt tổng file với quyền sửa từng dòng. Nếu file bị thay đổi sau khi duyệt, phải xác định thay đổi nào làm mất hiệu lực phê duyệt.

Các trường cần kiểm soát gồm:

- Mã file và phiên bản.
- Tổng số dòng, tổng số tiền và đồng tiền.
- Tài khoản nguồn.
- Ngày thanh toán.
- Danh sách người nhận.
- Tổng tiền theo nhóm/pháp nhân.
- Người tạo, người duyệt và chữ ký số.
- Hash/checksum hoặc bằng chứng toàn vẹn nếu kênh hỗ trợ.
- Trạng thái từng dòng và trạng thái tổng file.

Nếu một dòng bị sửa sau khi duyệt, không giữ trạng thái approved của phiên bản cũ cho phiên bản mới. Nếu ngân hàng hỗ trợ xử lý từng dòng, phải theo dõi trạng thái từng dòng và tổng file riêng.

## 8. Hiệu lực, thay đổi và thu hồi quyền

Quyền của người ký có thể thay đổi khi nhân sự nghỉ việc, đổi chức vụ, hết ủy quyền, doanh nghiệp thay người đại diện hoặc thay đổi mandate. Phải xác định thời điểm hiệu lực và phạm vi ảnh hưởng đến lệnh đang chờ.

| Sự kiện | Kiểm soát cần thực hiện |
|---|---|
| Bổ nhiệm người ký mới | Xác minh hồ sơ, đăng ký mẫu chữ ký/quyền kênh và ngày hiệu lực. |
| Thay đổi chức danh | Kiểm tra chức danh có gắn với quyền ký không; cập nhật mandate nếu cần. |
| Ủy quyền tạm thời | Giới hạn giao dịch, tài khoản, thời hạn và quyền ủy quyền lại. |
| Hết hạn ủy quyền | Ngừng chấp nhận phê duyệt mới từ thời điểm hết hiệu lực. |
| Thu hồi ủy quyền | Xác định thời điểm ngân hàng nhận/ghi nhận và xử lý lệnh chưa phát hành. |
| Người dùng nghỉ việc | Khóa truy cập, thu hồi token/chứng thư và kiểm tra lệnh pending. |
| Thay đổi mandate | Lưu phiên bản cũ/mới và thời điểm hiệu lực; đánh giá lệnh đang chờ. |
| Thay đổi hạn mức | Áp dụng đúng ngày hiệu lực; không hồi tố tùy tiện. |

### 8.1. Lệnh đã duyệt trước khi quyền bị thu hồi

Phải phân biệt lệnh mới, lệnh đã duyệt nhưng chưa phát hành và lệnh ngân hàng đã tiếp nhận. Cách xử lý phụ thuộc mandate, hợp đồng dịch vụ và thời điểm thu hồi có hiệu lực.

- Nếu quyền đã hết hiệu lực trước khi người dùng duyệt, không chấp nhận phê duyệt đó.
- Nếu lệnh đã duyệt nhưng chưa phát hành, áp dụng quy tắc thu hồi và trạng thái lệnh; có thể cần duyệt lại bởi người còn quyền.
- Nếu ngân hàng đã tiếp nhận chỉ thị hợp lệ trước thời điểm thu hồi có hiệu lực, việc dừng/hủy phụ thuộc khả năng hủy và điều khoản dịch vụ.
- Nếu lệnh đã ghi Nợ/quyết toán, không thể xóa giao dịch bằng cách thu hồi quyền sau đó.

Không mặc định quyết định nội bộ của doanh nghiệp tự động hủy giao dịch ngân hàng đã nhận hợp lệ. Cũng không tiếp tục dùng phê duyệt của người đã bị thu hồi quyền khi ngân hàng đã có hiệu lực thay đổi.

### 8.2. Quyền tạm thời và quyền ủy quyền lại

Nếu người được ủy quyền có quyền ủy quyền lại, hồ sơ phải nêu rõ phạm vi đó. Nếu không có, người được ủy quyền không thể tự thêm người duyệt khác. Quyền tạm thời cần có ngày hết hạn và tự ngừng theo điều khoản; không để cấu hình người dùng còn hoạt động vô thời hạn.

### 8.3. Lưu lịch sử mandate

Mỗi phiên bản cần lưu:

- Mã mandate và phiên bản.
- Pháp nhân, tài khoản và dịch vụ.
- Danh sách người ký/nhóm người ký.
- Tổ hợp chữ ký và hạn mức.
- Ngày hiệu lực và ngày kết thúc.
- Ngày ngân hàng nhận và xác nhận thay đổi.
- Người lập, người duyệt và chứng từ.
- Lệnh đang chờ bị ảnh hưởng.
- Lý do thay đổi/thu hồi.

Không ghi đè mandate cũ. Khi tra cứu một giao dịch lịch sử, phải tái lập được phiên bản quyền đã áp dụng tại thời điểm giao dịch được kiểm tra.

## 9. Sửa lệnh sau khi đã được phê duyệt

Một lệnh đã được duyệt gắn với nội dung cụ thể. Nếu sửa trường trọng yếu, phê duyệt cũ có thể không còn áp dụng.

| Trường thay đổi | Tác động đến phê duyệt | Cách xử lý |
|---|---|---|
| Tài khoản nguồn | Thay đổi tài sản và mandate áp dụng. | Kiểm tra lại toàn bộ quyền, số dư và hạn mức; yêu cầu duyệt lại. |
| Người thụ hưởng/tài khoản nhận | Thay đổi đối tượng nhận tiền và rủi ro gian lận. | Xác minh beneficiary và duyệt lại. |
| Số tiền tăng | Có thể vượt ngưỡng chữ ký/hạn mức. | Tính lại tổ hợp người duyệt và hạn mức; duyệt lại. |
| Số tiền giảm | Thay đổi nội dung nghĩa vụ; có thể giữ phê duyệt nếu quy tắc cho phép. | Áp dụng chính sách; lưu phiên bản và xác nhận phạm vi duyệt. |
| Đồng tiền | Thay đổi rủi ro tỷ giá và quyền ngoại tệ. | Kiểm tra lại mandate, tỷ giá, hạn mức và duyệt lại. |
| Ngày giá trị | Có thể thay đổi cut-off, số dư và ngày quyết toán. | Kiểm tra lại điều kiện và quyền nếu vượt phạm vi được duyệt. |
| Phí OUR/SHA/BEN | Thay đổi số tiền bị trích hoặc bên chịu phí. | Kiểm tra lại nội dung và số dư; duyệt lại nếu là trường trọng yếu theo chính sách. |
| Nội dung thanh toán | Có thể thay đổi mục đích/chứng từ. | Kiểm tra quy định sản phẩm và duyệt lại nếu ảnh hưởng nghĩa vụ/tuân thủ. |

### 9.1. Phân biệt thay đổi nội dung với bổ sung thông tin

Sửa lỗi chính tả ở ghi chú nội bộ có thể không làm thay đổi quyền. Thay tài khoản nhận, số tiền, đồng tiền hoặc tài khoản nguồn là thay đổi trọng yếu. Ngân hàng/doanh nghiệp phải định nghĩa rõ trường nào buộc hủy phê duyệt cũ.

### 9.2. Không kế thừa phê duyệt qua phiên bản lệnh

Ví dụ lệnh PAY-101 được duyệt 480 triệu VND theo ngưỡng một người. Maker sửa số tiền thành 650 triệu sau duyệt. Phiên bản mới vượt ngưỡng 500 triệu và cần hai người duyệt theo ví dụ mandate. Không được giữ phê duyệt đơn lẻ của phiên bản 480 triệu cho lệnh 650 triệu.

### 9.3. Lệnh bị trả về để sửa

Khi ngân hàng từ chối do sai thông tin, lệnh cần có trạng thái returned/rejected và lý do. Nếu doanh nghiệp sửa nội dung rồi gửi lại, xác định đó là phiên bản mới của cùng chỉ thị hay một chỉ thị mới theo quy tắc kênh. Phê duyệt phải áp dụng cho nội dung cuối cùng được gửi.

## 10. Kiểm tra số dư, hold và hạn mức trước khi phát hành

Đủ chữ ký không có nghĩa tài khoản có đủ tiền. Trước khi phát hành lệnh cần kiểm tra số dư khả dụng và các giới hạn liên quan.

Một cách tính minh họa:

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

Trong đó:

- Ledger: số dư đã ghi sổ.
- Holds: số tiền đã giữ cho lệnh/ủy quyền giao dịch.
- Restrictions: phong tỏa hoặc hạn chế khác chưa nằm trong Holds.
- EligibleOD: phần thấu chi còn khả dụng và được phép dùng cho giao dịch.

Số tiền cần kiểm tra có thể gồm tiền chuyển, phí ngân hàng và khoản thuế/phí liên quan. Nếu phí thu riêng, xác định tài khoản chịu phí và số dư khả dụng của tài khoản đó.

### 10.1. Ví dụ lệnh đủ quyền nhưng thiếu tiền

Tài khoản có:

- Số dư sổ cái: 900 triệu VND.
- Hold cho lệnh khác: 250 triệu.
- Phong tỏa khác: 100 triệu.
- Thấu chi còn khả dụng: 0.

Số dư khả dụng:

\[
900-250-100=550\ \text{triệu VND}
\]

Lệnh 600 triệu có đủ hai chữ ký theo mandate nhưng không đủ số dư khả dụng. Lệnh không được phát hành/ghi Nợ nếu không có nguồn tiền hoặc hạn mức được phép bổ sung.

### 10.2. Ví dụ lệnh đủ tiền nhưng thiếu quyền

Tài khoản có 10 tỷ VND khả dụng. Lệnh chuyển 4,2 tỷ nhưng chỉ có hai checker nhóm A. Theo mandate ví dụ yêu cầu CFO và một Director, lệnh chưa đủ quyền dù tài khoản có đủ tiền.

### 10.3. Hạn mức ngày phải tính cả giao dịch đồng thời

Nếu hai lệnh 3 tỷ và 3 tỷ được duyệt gần như cùng lúc, trong khi hạn mức ngày còn 5 tỷ, không được để cả hai cùng đọc số dư hạn mức cũ 5 tỷ rồi cùng được chấp nhận. Phải giữ phần hạn mức cho từng lệnh theo trạng thái được quy định và tính lũy kế sau mỗi lần chấp nhận.

### 10.4. Phí và số tiền thực trích

Nếu lệnh chuyển 500 triệu và phí 20.000 VND thu từ cùng tài khoản, số tiền khả dụng cần đáp ứng 500.020.000 VND (nếu không có khoản phí khác). Nếu phí OUR do người gửi chịu hoặc ngân hàng đại lý thu thêm, cần xác định phần dự phòng theo điều khoản. Không kiểm tra quyền chỉ trên số tiền chuyển mà bỏ qua khoản phí làm tổng trích vượt số dư/hạn mức.

## 11. Trạng thái lệnh và thời điểm quyền được kiểm tra

Một lệnh thanh toán trải qua nhiều trạng thái. Quyền cần được kiểm tra tại các mốc phù hợp, đặc biệt khi có thay đổi mandate hoặc giao dịch chờ.

| Trạng thái | Ý nghĩa | Kiểm soát quyền |
|---|---|---|
| Draft | Lệnh đang được lập. | Kiểm tra người tạo có quyền tạo lệnh/tài khoản không. |
| Pending approval | Chờ phê duyệt. | Kiểm tra người duyệt có quyền tại thời điểm duyệt. |
| Approved | Đã đủ phê duyệt nội bộ/kênh. | Gắn phiên bản nội dung và mandate đã dùng. |
| Pending release | Đủ duyệt, chờ phát hành. | Kiểm tra quyền releaser và trạng thái thu hồi/expiry nếu quy trình yêu cầu. |
| Submitted | Đã gửi tới ngân hàng. | Lưu message/payment reference; không khẳng định đã ghi Nợ. |
| Accepted/Processing | Ngân hàng đã tiếp nhận hoặc đang xử lý. | Theo dõi trạng thái và khả năng hủy. |
| Booked/Posted | Đã ghi Nợ/Ghi Có vào sổ. | Đối chiếu bút toán và số dư. |
| Settled | Đã quyết toán theo trạng thái/kênh. | Xác nhận kết quả cuối theo dịch vụ. |
| Rejected/Returned | Bị từ chối hoặc trả lại. | Giải phóng hold theo kết quả; giữ lịch sử và lý do. |
| Cancelled | Đã hủy trước khi thực hiện hoặc theo xác nhận. | Xác nhận không còn tác động tài chính/hold. |

### 11.1. Quyền tại thời điểm lập, duyệt và phát hành

Không chỉ kiểm tra quyền lúc tạo lệnh. Một người có thể được quyền khi tạo nhưng bị thu hồi trước khi duyệt. Một lệnh có thể đã đủ duyệt nhưng releaser không còn quyền khi phát hành. Quy trình phải xác định mốc kiểm tra lại và lưu phiên bản mandate được dùng.

### 11.2. Phê duyệt hết hạn

Nếu phê duyệt chỉ có hiệu lực trong một khoảng thời gian, lệnh không được phát hành sau thời điểm hết hạn mà không kiểm tra lại. Điều này đặc biệt quan trọng khi tỷ giá, số dư, beneficiary hoặc điều kiện thanh toán thay đổi trong thời gian chờ.

### 11.3. Lệnh chờ và giữ hạn mức

Lệnh đã được duyệt hoặc đã gửi có thể giữ hạn mức ngày hoặc giữ tiền. Khi lệnh bị hủy/từ chối, phần giữ chỉ được giải phóng sau khi có xác nhận cuối. Không giải phóng hold chỉ vì người dùng nhấn hủy nếu ngân hàng đã tiếp nhận và chưa xác nhận hủy thành công.

## 12. Phân biệt retry một lệnh với hai lệnh hợp lệ cùng trừ tiền

Đây là kiểm soát quan trọng để tránh vừa thu trùng vừa loại nhầm giao dịch hợp lệ.

**Retry cùng một lệnh** là cùng chỉ thị thanh toán được gửi lại do timeout, mất phản hồi hoặc kênh truyền lại thông điệp. Các lần gửi liên kết cùng mã lệnh gốc; chỉ một tác động tài chính được ghi nhận.

**Hai lệnh hợp lệ** là hai chỉ thị độc lập, mỗi lệnh có mã riêng, nội dung và phê duyệt riêng, được ngân hàng chấp nhận thực hiện. Cùng tài khoản nguồn, cùng người nhận, cùng số tiền và cùng ngày không làm hai lệnh trở thành một.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Payment/Instruction ID | Cùng mã lệnh gốc. | Hai mã lệnh riêng. |
| Phiên bản nội dung | Cùng nội dung đã duyệt hoặc cùng phiên bản được gửi. | Có thể giống hệt nội dung nhưng là hai chỉ thị riêng. |
| Phê duyệt | Kế thừa trạng thái của cùng lệnh gốc; không tạo phê duyệt mới để tạo giao dịch thứ hai. | Mỗi lệnh phải đáp ứng quyền và phê duyệt riêng. |
| Mã ngân hàng | Cùng booking/End-to-End reference nếu là truyền lại. | Hai booking reference hoặc hai giao dịch được ngân hàng xác nhận. |
| Hold | Chỉ một hold cho cùng lệnh. | Có thể có hai hold riêng, mỗi lệnh một hold. |
| Tác động số dư | Chỉ một lần Ghi Nợ. | Hai lần Ghi Nợ nếu cả hai thực hiện. |
| Hạn mức ngày | Tính một lần cho giao dịch kinh tế gốc. | Cộng cả hai lệnh theo quy tắc hạn mức. |

### 12.1. Ví dụ retry cùng một lệnh

Tài khoản có số dư sổ cái 8 tỷ VND. Doanh nghiệp lập lệnh PAY-202 với số tiền 1,2 tỷ, đã được phê duyệt đủ quyền. Ngân hàng tiếp nhận và tạo hold nhưng phản hồi bị timeout. Kênh gửi lại cùng PAY-202.

Kết quả đúng:

- Một chỉ thị kinh tế 1,2 tỷ.
- Một hold 1,2 tỷ.
- Một lần Ghi Nợ 1,2 tỷ khi giao dịch được hạch toán.
- Lần gửi lại trả trạng thái của PAY-202.
- Hạn mức ngày chỉ tính 1,2 tỷ một lần.
- Báo cáo lưu lịch sử các lần truyền nhưng không tạo hai giao dịch thanh toán.

### 12.2. Ví dụ hai lệnh hợp lệ cùng trích một tài khoản

Tài khoản có số dư sổ cái 8 tỷ VND. Doanh nghiệp tạo:

- PAY-301: chuyển 1,2 tỷ VND cho nhà cung cấp X.
- PAY-302: chuyển 1,2 tỷ VND cho nhà cung cấp X.

Hai lệnh có ID khác nhau, được lập và duyệt riêng, đúng mandate. Ngân hàng chấp nhận cả hai.

Kết quả:

- Tổng số tiền chuyển: 2,4 tỷ VND.
- Nếu cả hai đã ghi Nợ, số dư sổ cái còn 5,6 tỷ VND trước các giao dịch khác.
- Nếu cả hai đang hold, số dư khả dụng giảm 2,4 tỷ trong khi ledger chưa giảm.
- Hạn mức ngày cộng 2,4 tỷ.
- Không loại PAY-302 chỉ vì nội dung giống PAY-301.

### 12.3. Hai lệnh cùng số tiền nhưng một lệnh không đủ quyền

Nếu PAY-301 có đủ chữ ký nhưng PAY-302 chỉ có một người duyệt trong khi mandate yêu cầu hai người, chỉ PAY-301 đủ quyền. Không lấy chữ ký của PAY-301 để bù cho PAY-302. Mỗi lệnh có ID, nội dung và tập phê duyệt riêng.

### 12.4. Một lệnh sửa số tiền sau timeout

Nếu lệnh PAY-202 đã gửi 1,2 tỷ và timeout, người dùng không được tạo PAY-203 với số tiền khác chỉ để “thử lại” khi chưa biết PAY-202 đã thực hiện chưa. Tra cứu trạng thái PAY-202 trước. Nếu cần thay số tiền, xác định lệnh gốc đã hủy/thất bại hay chưa; tạo phiên bản/lệnh mới theo quy tắc và phê duyệt lại.

### 12.5. Đối chiếu theo mã, không chỉ theo nội dung

Cần đối chiếu:

- Payment/Instruction ID.
- End-to-End ID hoặc mã tham chiếu nguồn.
- Phiên bản lệnh.
- Tài khoản nguồn, tài khoản nhận.
- Số tiền và đồng tiền.
- Thời điểm tạo, duyệt, gửi và ngân hàng nhận.
- Booking reference/transaction ID.
- Hold ID và bút toán Ghi Nợ.
- Trạng thái cuối và mã lệnh gốc nếu là retry.

## 13. Timeout và giao dịch chưa rõ kết quả

Timeout có thể xảy ra sau khi lệnh đã được ngân hàng tiếp nhận, hold hoặc ghi Nợ. Không được kết luận thất bại chỉ vì kênh chưa nhận phản hồi.

| Điểm timeout | Bằng chứng cần tra cứu | Xử lý |
|---|---|---|
| Sau khi maker tạo lệnh | Instruction ID và trạng thái draft. | Tiếp tục cùng lệnh; không tạo bản sao. |
| Sau khi checker duyệt | Approval ID, phiên bản lệnh và trạng thái duyệt. | Tra cứu lệnh gốc; không duyệt lại thành giao dịch mới. |
| Sau khi releaser gửi | Message ID, End-to-End ID, log kênh và xác nhận ngân hàng. | Giữ pending/unknown; truy vấn trạng thái trước khi gửi lại. |
| Sau khi ngân hàng tiếp nhận và giữ tiền | Hold ID, available balance và trạng thái lệnh. | Không tạo hold/lệnh mới; chờ kết quả hoặc tra soát. |
| Sau khi ghi Nợ | Sao kê, booking reference và bút toán. | Xác nhận đã ghi Nợ; không gửi lại lệnh. |
| Sau khi ngân hàng trả lệnh | Mã reject/return và bút toán hoàn nếu có. | Chỉ tạo lệnh mới sau khi xác nhận trạng thái và xử lý hold/tiền. |
| Sau khi hủy | Cancellation reference và xác nhận ngân hàng. | Chỉ giải phóng hold khi hủy có hiệu lực. |
| Sau khi thu hồi quyền người dùng | Thời điểm thu hồi, trạng thái phê duyệt và gửi lệnh. | Đánh giá theo thời điểm hiệu lực và trạng thái ngân hàng; không xóa giao dịch đã ghi sổ. |

### 13.1. Lệnh đã ghi Nợ nhưng kênh báo timeout

Tra cứu booking reference và sao kê tài khoản. Nếu đã Ghi Nợ, cập nhật lệnh gốc thành kết quả đã ghi sổ theo trạng thái ngân hàng; không gửi lại. Nếu ngân hàng chưa có kết quả cuối, giữ unknown và theo dõi.

### 13.2. Lệnh đã được duyệt nhưng chưa phát hành

Nếu timeout xảy ra ở bước chuyển trạng thái nội bộ, tra cứu Approval ID và phiên bản nội dung. Không tạo lệnh mới rồi sử dụng lại cùng phê duyệt cho nội dung khác. Nếu nội dung thay đổi, yêu cầu phê duyệt lại theo quy tắc.

### 13.3. Lệnh bị từ chối và được tạo lại

Lệnh mới phải có mã riêng hoặc phiên bản theo quy tắc, có căn cứ từ chối lệnh cũ, kiểm tra lại số dư/hạn mức và có đủ phê duyệt. Không dùng trạng thái rejected để bỏ qua kiểm tra quyền cho lệnh mới.

## 14. Tải cao, độ trễ và tính đúng của số dư/hạn mức

Cuối ngày, kỳ trả lương hoặc thời điểm thanh toán nhà cung cấp, nhiều lệnh có thể được lập và duyệt đồng thời. Hệ thống phải bảo đảm quyền, hạn mức và số dư được kiểm tra trên trạng thái cập nhật nhất.

### 14.1. Không để vượt hạn mức do phê duyệt đồng thời

Nếu hạn mức ngày còn 5 tỷ và hai lệnh 3 tỷ cùng được duyệt đồng thời, không được để cả hai cùng đọc hạn mức cũ rồi cùng được chấp nhận. Cần giữ phần hạn mức cho lệnh theo trạng thái quy định và cập nhật tổng đã sử dụng/đang giữ trước khi chấp nhận lệnh tiếp theo.

### 14.2. Không để chi vượt số dư khả dụng

Nếu hai lệnh độc lập mỗi lệnh 4 tỷ cùng trích tài khoản có 6 tỷ khả dụng, cả hai không thể cùng được phát hành nếu không có nguồn thấu chi được phép. Phải tính hold của lệnh đầu trước khi quyết định lệnh thứ hai. Nếu mandate cho phép cả hai lệnh nhưng số dư không đủ, quyền ký không được bỏ qua kiểm tra nguồn tiền.

### 14.3. Không cộng phê duyệt trùng cho cùng một lệnh

Nếu cùng checker gửi lại thao tác duyệt sau timeout, hệ thống phải tra cứu Approval ID và ghi nhận một quyết định. Không tính một người thành hai người duyệt hoặc tạo hai lần phê duyệt làm vượt điều kiện.

### 14.4. Không mất hai lệnh độc lập

Nếu hai lệnh có ID riêng, cả hai đủ quyền và đủ nguồn tiền, hệ thống phải xử lý cả hai dù nội dung giống nhau. Không dùng so khớp số tiền/người nhận/ngày để tự động loại một lệnh.

### 14.5. SLA và chỉ số theo dõi

Cần xác định SLA theo kênh và loại giao dịch cho:

- Tra cứu mandate và phiên bản quyền có hiệu lực.
- Xác minh vai trò và tổ hợp người duyệt.
- Kiểm tra hạn mức mỗi lệnh và hạn mức cộng dồn.
- Kiểm tra số dư khả dụng/hold.
- Ghi nhận quyết định duyệt.
- Phát hành lệnh và nhận xác nhận ngân hàng.
- Tra cứu timeout/unknown.
- Cập nhật trạng thái và đối soát cuối ngày.

Theo dõi P95/P99 thời gian kiểm tra quyền, thời gian duyệt, thời gian phát hành, độ mới số dư, số lệnh pending, số lần vượt hạn mức, số lần hold trùng, số giao dịch retry chưa rõ và số lệnh bị từ chối sai. Ngưỡng SLA phải do ngân hàng/doanh nghiệp thống nhất; không dùng phản hồi kỹ thuật nhanh để thay thế xác nhận số dư hoặc kết quả ngân hàng.

## 15. Đối soát quyền, lệnh và biến động tài khoản

Đối soát phải chứng minh mỗi giao dịch có mandate hợp lệ, đủ phê duyệt, không vượt hạn mức và có tác động số dư đúng một lần.

| Nguồn | Dữ liệu cần đối chiếu | Mục tiêu |
|---|---|---|
| Hồ sơ pháp lý/ủy quyền | Pháp nhân, người đại diện, người được ủy quyền, thời hạn. | Xác định người có quyền. |
| Mandate ngân hàng | Tài khoản, nhóm ký, tổ hợp, hạn mức và hiệu lực. | Xác định điều kiện ngân hàng chấp nhận. |
| Quản trị người dùng | User ID, vai trò, kênh, trạng thái và thời điểm thu hồi. | Xác định người thực hiện trên kênh. |
| Lệnh thanh toán | Instruction ID, phiên bản, tài khoản, beneficiary, số tiền và đồng tiền. | Xác định nội dung được duyệt. |
| Nhật ký phê duyệt | Approval ID, người duyệt, thời gian và quyết định. | Chứng minh tổ hợp chữ ký. |
| Hạn mức | Hạn mức mỗi lệnh, tổng ngày, đã dùng, đang giữ và còn lại. | Phát hiện vượt hoặc trừ hai lần. |
| Sổ hold | Hold ID, số tiền, trạng thái và lệnh gốc. | Đối chiếu khả dụng. |
| Sao kê ngân hàng | Booking reference, debit/credit, ngày giá trị và trạng thái. | Xác nhận tiền đã ghi sổ. |
| Sổ kế toán | Bút toán tiền gửi, phí, hoàn/return. | Xác nhận biến động tài khoản. |

### 15.1. Đối chiếu một lệnh cụ thể

Với mỗi lệnh, tái lập chuỗi:

1. Pháp nhân và tài khoản nguồn.
2. Mandate có hiệu lực tại thời điểm duyệt/phát hành.
3. Người lập và từng người duyệt.
4. Tổ hợp chữ ký đáp ứng ngưỡng nào.
5. Hạn mức trước và sau khi giữ lệnh.
6. Số dư khả dụng trước và sau hold.
7. Nội dung lệnh/phiên bản được duyệt.
8. Mã gửi ngân hàng và trạng thái tiếp nhận.
9. Bút toán Ghi Nợ/Ghi Có hoặc release hold.
10. Kết quả cuối và người xử lý ngoại lệ.

### 15.2. Đối chiếu hạn mức cộng dồn

Với hạn mức ngày, đối chiếu tổng giao dịch theo đúng cách tính đã thỏa thuận. Nếu tính cả pending/accepted, phải cộng các lệnh đó; nếu chỉ tính lệnh đã ghi Nợ, phải nêu rõ và vẫn kiểm soát phần đã được giữ để tránh chấp nhận đồng thời vượt khả năng thanh toán.

Không cộng retry cùng một lệnh nhiều lần. Không loại hai lệnh độc lập chỉ vì giống nội dung. Mỗi giao dịch kinh tế phải được nhận diện theo mã lệnh gốc và trạng thái cuối.

### 15.3. Đối soát hold và số dư khả dụng

Với từng tài khoản:

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

Đối chiếu danh sách hold với lệnh đang chờ. Hold của lệnh đã ghi Nợ cần được tất toán/giải phóng tương ứng; hold của lệnh bị từ chối/hủy chỉ được giải phóng khi có xác nhận. Không vừa giữ hold vừa trừ lại cùng khoản trong phép tính khả dụng.

### 15.4. Danh sách giao dịch chưa rõ kết quả

Cuối ngày, danh sách pending/unknown cần có:

- Instruction ID và phiên bản.
- Approval ID và danh sách người duyệt.
- Mandate version.
- Tài khoản nguồn, beneficiary, số tiền và đồng tiền.
- Message ID/End-to-End ID/booking reference.
- Hold ID và số dư khả dụng liên quan.
- Thời điểm gửi/nhận gần nhất.
- Trạng thái ngân hàng.
- Người phụ trách và thời hạn tra soát.

Không đóng đối soát bằng giả định timeout là thất bại. Cần truy vấn ngân hàng và sổ tài khoản; chỉ kết luận sau khi có bằng chứng.

## 16. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Người ký có tên trong giấy ủy quyền nhưng chưa đăng ký mandate | Hồ sơ nội bộ có nhưng ngân hàng chưa cập nhật. | Xác minh hiệu lực và hoàn tất đăng ký trước khi chấp nhận theo quy trình. |
| Mandate hết hạn | Ngày duyệt nằm sau ngày kết thúc quyền. | Từ chối phê duyệt; yêu cầu hồ sơ gia hạn/thay thế. |
| Người ký bị thu hồi quyền | Có thông báo thu hồi và thời điểm hiệu lực. | Kiểm tra thời điểm ngân hàng ghi nhận; chặn phê duyệt mới sau mốc hiệu lực. |
| Một người có hai vai trò | Cùng cá nhân xuất hiện ở hai nhóm. | Không tính thành hai chữ ký nếu yêu cầu hai cá nhân. |
| Hai checker cùng nhóm nhưng mandate yêu cầu A+B | Có đủ hai người nhưng sai tổ hợp. | Từ chối hoặc yêu cầu người đúng nhóm. |
| Lệnh vượt ngưỡng sau sửa số tiền | Nội dung sau duyệt khác nội dung được duyệt. | Hủy phê duyệt cũ và duyệt lại theo ngưỡng mới. |
| Tài khoản nguồn khác tài khoản trong mandate | Người ký có quyền ở tài khoản khác. | Không dùng mandate sai tài khoản; yêu cầu đúng người ký. |
| Giao dịch ngoại tệ không thuộc phạm vi | Mandate chỉ cho VND. | Chặn hoặc yêu cầu bổ sung quyền ngoại tệ. |
| Người thụ hưởng ngoài whitelist | Tài khoản nhận chưa đăng ký hoặc bị hạn chế. | Xác minh beneficiary và phê duyệt thêm theo quy trình. |
| Hạn mức ngày đã bị dùng bởi lệnh pending | Lệnh mới nhìn thấy số dư cũ. | Tính lại hạn mức đã dùng/giữ; chặn nếu vượt. |
| Lệnh có đủ chữ ký nhưng thiếu tiền | Available thấp hơn tổng tiền và phí. | Không phát hành; yêu cầu bổ sung nguồn tiền/hạn mức. |
| Lệnh đủ tiền nhưng thiếu quyền | Available đủ nhưng sai tổ hợp phê duyệt. | Từ chối; không bỏ qua mandate. |
| Maker tự duyệt lệnh | Cùng User ID ở hai vai trò bị cấm. | Chặn theo nguyên tắc maker-checker. |
| Quyền releaser đã bị thu hồi | Lệnh đủ checker nhưng người phát hành không còn quyền. | Chặn phát hành và yêu cầu người có quyền. |
| Phê duyệt hết thời hạn | Lệnh chờ quá lâu. | Xác minh lại mandate, số dư, hạn mức và yêu cầu duyệt lại. |
| Timeout sau khi ngân hàng đã nhận | Không có phản hồi cuối trên kênh. | Tra cứu message/payment reference; không gửi lệnh mới. |
| Retry bị ghi Nợ hai lần | Cùng Instruction ID có hai bút toán. | Khoanh vùng, đối chiếu và xử lý đảo/hoàn theo thẩm quyền. |
| Hai lệnh độc lập bị coi là trùng | Hai ID riêng nhưng cùng số tiền/người nhận. | Xác minh hai chỉ thị và ghi nhận cả hai nếu hợp lệ. |
| Thu hồi quyền khi lệnh đang pending | Người duyệt không còn quyền sau khi lệnh được duyệt. | Áp dụng mốc hiệu lực và trạng thái lệnh theo mandate/hợp đồng; xác định có cần chặn/hủy. |
| Hai nguồn mandate khác nhau | Hồ sơ mới và cấu hình kênh không khớp. | Tạm dừng lệnh liên quan, xác minh phiên bản có hiệu lực. |
| Tài khoản bị phong tỏa sau khi duyệt | Lệnh đủ quyền nhưng nguồn tiền không còn khả dụng. | Kiểm tra trạng thái ngân hàng trước phát hành/ghi Nợ; không dùng số dư cũ. |

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra xác định lệnh đủ quyền thực hiện trong hồ sơ doanh nghiệp. Tổ hợp chữ ký, hạn mức và thời điểm hiệu lực phải lấy từ mandate/hợp đồng cụ thể.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Người ký thuộc đúng pháp nhân và tài khoản nguồn. | Chỉ chấp nhận quyền gắn với pháp nhân/tài khoản được đăng ký. |
| AC-02 | Giấy ủy quyền còn hiệu lực và bao phủ loại giao dịch. | Cho phép kiểm tra tiếp các điều kiện khác; lưu phiên bản và thời hạn. |
| AC-03 | Giấy ủy quyền hết hạn trước thời điểm duyệt. | Không chấp nhận phê duyệt từ người đó. |
| AC-04 | Người ký có quyền trên tài khoản A nhưng lệnh dùng tài khoản B. | Từ chối nếu mandate không bao phủ tài khoản B. |
| AC-05 | Mandate yêu cầu một người nhóm A hoặc B cho lệnh đến 500 triệu. | Một người đúng nhóm, đúng tài khoản và còn hiệu lực đáp ứng điều kiện chữ ký. |
| AC-06 | Lệnh 2,4 tỷ cần hai người riêng biệt, ít nhất một người nhóm B. | Một A + một B hợp lệ; hai A không hợp lệ theo ví dụ. |
| AC-07 | Lệnh 4,2 tỷ cần CFO và một Director. | Chỉ đúng tổ hợp chức danh/người đăng ký mới đạt; hai checker bất kỳ không thay thế. |
| AC-08 | Cùng cá nhân xuất hiện ở hai nhóm ký. | Không tính thành hai chữ ký khi mandate yêu cầu hai cá nhân. |
| AC-09 | Maker đồng thời là checker trong luồng bắt buộc tách biệt. | Chặn phê duyệt hoặc yêu cầu checker khác. |
| AC-10 | Người dùng chỉ có quyền xem tài khoản. | Không cho tạo, duyệt hoặc phát hành lệnh. |
| AC-11 | Người dùng có quyền lập nhưng không có quyền duyệt. | Cho tạo lệnh; không cho tự phê duyệt. |
| AC-12 | Lệnh 480 triệu được duyệt một người rồi sửa thành 650 triệu. | Phê duyệt cũ mất hiệu lực; yêu cầu tổ hợp hai người theo ngưỡng ví dụ. |
| AC-13 | Lệnh chuyển ngoại tệ nhưng mandate chỉ bao phủ VND. | Từ chối hoặc yêu cầu quyền ngoại tệ hợp lệ. |
| AC-14 | Beneficiary ngoài danh sách được phép. | Chặn hoặc yêu cầu quy trình xác minh/phê duyệt beneficiary. |
| AC-15 | Hạn mức mỗi lệnh đủ nhưng hạn mức tổng ngày không đủ. | Chặn lệnh vượt hạn mức cộng dồn. |
| AC-16 | Hai lệnh được duyệt đồng thời khi hạn mức ngày còn 5 tỷ, mỗi lệnh 3 tỷ. | Không chấp nhận cả hai nếu tổng 6 tỷ vượt giới hạn; giữ hạn mức nhất quán. |
| AC-17 | Lệnh đủ chữ ký nhưng số dư khả dụng thiếu. | Không phát hành/ghi Nợ; nêu thiếu nguồn tiền hoặc hạn mức được phép. |
| AC-18 | Lệnh đủ tiền nhưng thiếu tổ hợp người ký. | Từ chối; số dư không thay thế quyền. |
| AC-19 | Phí được thu từ cùng tài khoản nguồn. | Kiểm tra số dư/hạn mức trên tổng tiền chuyển cộng phí hợp lệ. |
| AC-20 | Người releaser không còn quyền tại thời điểm phát hành. | Chặn phát hành dù lệnh đã có checker phê duyệt. |
| AC-21 | Mandate bị thay đổi và có ngày hiệu lực trong tương lai. | Dùng phiên bản có hiệu lực tại thời điểm kiểm tra; không áp dụng sớm. |
| AC-22 | Người dùng bị thu hồi quyền trước khi duyệt. | Không chấp nhận phê duyệt sau thời điểm thu hồi có hiệu lực. |
| AC-23 | Lệnh đã duyệt trước khi quyền bị thu hồi nhưng chưa phát hành. | Xử lý theo mốc hiệu lực/điều khoản; nếu phải duyệt lại thì không dùng phê duyệt cũ. |
| AC-24 | Cùng một lệnh gửi lại sau timeout. | Một Instruction ID, một hold và tối đa một lần Ghi Nợ; trả trạng thái lệnh gốc. |
| AC-25 | Hai lệnh độc lập cùng tài khoản, người nhận và số tiền. | Hai ID riêng đủ quyền được ghi nhận cả hai; hạn mức cộng dồn hai lần. |
| AC-26 | Cùng thao tác checker gửi lại sau timeout. | Một Approval ID/quyết định; không tính thành hai người duyệt. |
| AC-27 | Lệnh bị ngân hàng từ chối rồi được tạo lại. | Lệnh mới được kiểm tra quyền, hạn mức và số dư riêng; không kế thừa phê duyệt sai phiên bản. |
| AC-28 | Lệnh đã Ghi Nợ rồi bị return. | Ghi nhận giao dịch hoàn/return riêng, khôi phục vị thế theo bút toán và mã tham chiếu. |
| AC-29 | Tải cao với nhiều lệnh cùng trích một tài khoản. | Không chi vượt số dư/hạn mức, không mất lệnh độc lập, không ghi trùng retry; P95/P99 đạt SLA. |
| AC-30 | Đối soát cuối ngày quyền, phê duyệt, hold và sao kê. | Mỗi lệnh có mandate version, người duyệt, ID, booking reference và tác động số dư truy nguyên được. |

Một ca nghiệm thu phải lưu pháp nhân, tài khoản nguồn, mandate version, người lập, người duyệt, vai trò/nhóm, thời điểm hiệu lực, số tiền, đồng tiền, hạn mức trước/sau, số dư khả dụng, Instruction ID, Approval ID, Message ID, Hold ID, booking reference và trạng thái cuối. Với retry, phải chứng minh cùng lệnh chỉ có một tác động tài chính. Với hai lệnh hợp lệ, phải chứng minh mỗi lệnh có ID và phê duyệt riêng, được cộng vào hạn mức ngày và làm biến động số dư đúng theo kết quả ngân hàng.

## 18. Checklist xác định lệnh đủ quyền

- Pháp nhân nào sở hữu tài khoản nguồn?
- Mandate nào áp dụng cho tài khoản và dịch vụ?
- Phiên bản mandate có hiệu lực tại thời điểm nào?
- Người lập có quyền tạo lệnh trên tài khoản này không?
- Người duyệt có nằm trong danh sách người ký hợp lệ không?
- Giấy ủy quyền có còn hiệu lực và bao phủ loại giao dịch không?
- Tổ hợp ký đơn/ký đôi có đúng nhóm và số lượng cá nhân không?
- Maker có bị tách khỏi checker theo quy tắc không?
- Người releaser có quyền phát hành tại thời điểm gửi không?
- Lệnh thuộc ngưỡng số tiền nào?
- Hạn mức mỗi lệnh, tổng ngày, pháp nhân và người dùng còn đủ không?
- Đồng tiền, kênh và loại giao dịch có nằm trong phạm vi mandate không?
- Beneficiary có được phép và đã xác minh không?
- Nội dung lệnh sau cùng có đúng phiên bản được duyệt không?
- Có sửa số tiền/tài khoản/beneficiary sau phê duyệt không?
- Số dư khả dụng sau hold và phí có đủ không?
- Có hạn mức thấu chi hợp lệ được phép sử dụng không?
- Tài khoản có bị phong tỏa/hạn chế không?
- Lệnh đã được gửi/nhận/ghi Nợ hay đang pending?
- Timeout đã được tra cứu theo mã lệnh gốc chưa?
- Đây là retry cùng lệnh hay hai lệnh độc lập?
- Lệnh pending có còn chiếm hạn mức/hold không?
- Có giao dịch return/reversal cần đối chiếu không?
- Nhật ký phê duyệt và sao kê có khớp không?

Một lệnh doanh nghiệp đủ quyền khi người lập, người duyệt và người phát hành đúng vai trò; mandate đúng pháp nhân, tài khoản, loại giao dịch, đồng tiền và thời điểm; tổ hợp chữ ký đáp ứng ngưỡng; hạn mức và số dư khả dụng đủ; nội dung được gửi đúng phiên bản đã duyệt. Quyền đăng nhập hoặc OTP không thay thế quyền ký. Một lệnh gửi lại sau timeout chỉ tạo một tác động tài chính, trong khi hai lệnh độc lập cùng trích một tài khoản phải được kiểm tra và ghi nhận riêng. Đối soát theo mandate version, Instruction ID, Approval ID, Hold ID, booking reference và sao kê giúp chứng minh giao dịch được thực hiện đúng thẩm quyền và số dư thay đổi chính xác.

