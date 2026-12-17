# Quản lý ủy quyền trích nợ và kết quả thu tự động

> **Trọng tâm nghiệp vụ:** Ủy quyền trích nợ là căn cứ cho phép thực hiện những lệnh thu nằm trong một phạm vi đã được chấp thuận, không phải bằng chứng phí bảo hiểm đã được thanh toán. Phân tích đúng phải nối được quyền trích nợ, khoản phí đến hạn, từng lần yêu cầu thu, dòng tiền thực tế và kết quả phân bổ, đồng thời giữ riêng quyết định về hiệu lực bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người trả phí khi đăng ký thu tự động.
- Mô tả vòng đời ủy quyền, lệnh thu, kết quả thanh toán và nghĩa vụ phí mà không gộp chúng vào một trạng thái.
- Xác định dữ liệu và bằng chứng cần có trước khi kích hoạt hoặc thay đổi một ủy quyền.
- Đặc tả điều kiện chọn kỳ phí, hạn mức, thời điểm gửi lệnh và nguyên tắc thử lại.
- Xử lý mất phản hồi, thông báo lặp, thu trùng qua hai kênh và hủy ủy quyền khi lệnh đang xử lý.
- Đối chiếu tiền thu, tiền phân bổ, tiền chưa phân bổ và tiền hoàn để chứng minh kết quả nghiệp vụ.
- Chuyển giao lịch sử đóng phí và phiên bản hợp đồng phù hợp cho bộ phận quản lý hợp đồng hoặc giải quyết quyền lợi.

## 1. Phạm vi của thu phí tự động trong bảo hiểm

Một khách hàng có thể đăng ký cho ngân hàng tự động chuyển tiền theo lịch; doanh nghiệp bảo hiểm cũng có thể gửi yêu cầu thu qua đối tác thanh toán theo cơ chế được thỏa thuận. Hai cơ chế có thể có bề ngoài giống nhau nhưng khác bên khởi tạo, khả năng tra soát, mốc chặn hủy và cách trả kết quả. BA phải xác định cơ chế thực tế trước khi mô hình hóa.

Trong hướng dẫn công khai, AIA Việt Nam mô tả dịch vụ thanh toán tự động cho phí định kỳ và yêu cầu cung cấp số hợp đồng khi đăng ký. Đây là ví dụ cho thấy phạm vi loại phí cần được quy định rõ, không thể mặc định mọi khoản thu của hợp đồng đều được phép trích tự động. [Nguồn: AIA Việt Nam](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

Prudential Việt Nam trình bày cả đăng ký thanh toán tự động bằng thẻ quốc tế và dịch vụ ủy nhiệm thu từ tài khoản. BA không nên lấy một bộ quy tắc tích hợp tài khoản ngân hàng áp dụng nguyên xi cho giao dịch thẻ. [Nguồn: Prudential Việt Nam](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).

Bài học tập trung vào **ủy quyền trích nợ tài khoản để thu phí bảo hiểm định kỳ**. Các trạng thái, hạn mức, lịch, mã lỗi và tình huống bên dưới là thiết kế minh họa, không phải quy trình bắt buộc của một ngân hàng hoặc doanh nghiệp bảo hiểm có thật. Khi triển khai, phải xác nhận lại với hợp đồng dịch vụ thanh toán, điều khoản sản phẩm và quy định áp dụng.

### 1.1. Không đồng nhất các chủ thể

| Chủ thể | Vai trò trong nghiệp vụ | Không được suy diễn |
|---|---|---|
| Bên mua bảo hiểm | Giao kết hợp đồng, thực hiện quyền và nghĩa vụ theo hợp đồng | Luôn là chủ tài khoản bị trích nợ |
| Người được bảo hiểm | Người có tính mạng, sức khỏe hoặc lợi ích được bảo hiểm theo sản phẩm | Có quyền sử dụng tài khoản của bên mua |
| Người thụ hưởng | Người nhận quyền lợi trong trường hợp và theo căn cứ áp dụng | Tự động được phép đăng ký hoặc hủy trích nợ |
| Người trả phí/chủ tài khoản | Cung cấp nguồn tiền và chấp thuận trích nợ trong phạm vi hợp lệ | Nhờ trả phí mà trở thành bên mua hoặc người thụ hưởng |
| Doanh nghiệp bảo hiểm | Xác định khoản phải thu, tiếp nhận và phân bổ phí | Có thể tự mở rộng số tiền ngoài phạm vi ủy quyền |
| Ngân hàng/đối tác | Xác nhận, thực hiện hoặc từ chối theo dịch vụ đã thỏa thuận | Mọi mã “đã nhận” đều có nghĩa đã chuyển tiền |

Nếu người trả phí không phải bên mua, cần kiểm tra điều kiện chấp nhận người đóng thay, quan hệ cần khai báo và thẩm quyền đồng ý của từng bên theo quy trình áp dụng. Việc một nhân viên nhập được số hợp đồng không chứng minh người đó có quyền trích tiền từ tài khoản.

### 1.2. Phân biệt với hai nghiệp vụ gần tên

- **Lệnh chuyển tiền định kỳ do khách hàng tự đặt:** ngân hàng có thể chủ động gửi tiền theo lịch đã đặt. Doanh nghiệp bảo hiểm không nhất thiết kiểm soát được lần chạy hoặc ngăn ngay khi phí đã được đóng qua kênh khác.
- **Tạm ứng để đóng phí tự động từ giá trị hợp đồng:** có thể sử dụng giá trị hợp đồng theo điều khoản của một số sản phẩm, không phải quyền trích tiền từ tài khoản ngân hàng.

Một yêu cầu thay tài khoản không làm thay đổi người được bảo hiểm. Một yêu cầu hủy thu tự động cũng không tự chấm dứt hợp đồng bảo hiểm.

## 2. Bốn vòng đời cần quản lý độc lập

### 2.1. Vòng đời ủy quyền

Ủy quyền, thường gọi là mandate, mô tả ai cho phép bên nào thu tiền, từ nguồn nào, cho mục đích nào và trong khoảng thời gian nào. EPC mô tả mandate của SEPA Direct Debit là tài liệu người trả tiền ký để cho phép thu trực tiếp từ tài khoản; tài liệu có thể ở dạng giấy hoặc điện tử. Đây chỉ là tham khảo khái niệm theo cơ chế SEPA, không phải căn cứ áp dụng thời hạn hoặc quyền hoàn trả của SEPA tại Việt Nam. [Nguồn: European Payments Council](https://www.europeanpaymentscouncil.eu/what-we-do/epc-payment-schemes/sepa-direct-debit/sdd-mandate).

Thiết kế minh họa sử dụng các trạng thái sau:

| Trạng thái | Ý nghĩa | Được tạo lệnh mới? |
|---|---|---|
| DRAFT | Mới nhập, chưa có đủ hồ sơ | Không |
| PENDING_CONFIRMATION | Đã gửi đăng ký, chờ bằng chứng chấp thuận cần thiết | Không |
| ACTIVE | Đã đủ điều kiện kích hoạt theo cơ chế tích hợp | Có, sau khi kiểm tra từng lệnh |
| SUSPENDED | Tạm ngừng sử dụng, có lý do và thời điểm bắt đầu | Không |
| CANCEL_REQUESTED | Đã nhận yêu cầu hủy hợp lệ; chặn khởi tạo mới theo quy tắc nội bộ | Không |
| REVOKED | Đã hoàn tất hủy theo xác nhận và mốc hiệu lực đã ghi nhận | Không |
| EXPIRED | Đã hết thời hạn sử dụng | Không |
| REJECTED | Đăng ký bị từ chối | Không |

ACTIVE không có nghĩa tài khoản đủ tiền, kỳ phí còn nợ hoặc hợp đồng đang được bảo vệ. Ngược lại, REVOKED không có nghĩa một giao dịch đã thực hiện trước đó bị đảo tự động.

### 2.2. Vòng đời một lần yêu cầu thu

Một kỳ phí có thể có nhiều lần thử tuần tự, nhưng không nên có nhiều lệnh đang có khả năng thu cho cùng phần nghĩa vụ mà không có kiểm soát.

```text
PLANNED -> RESERVED -> SUBMITTED -> PENDING_RESULT
                                  -> UNKNOWN
PENDING_RESULT hoặc UNKNOWN -> CONFIRMED_SUCCESS
                            -> CONFIRMED_FAILURE
                            -> NEEDS_REVIEW
PLANNED hoặc RESERVED -> CANCELLED_BEFORE_SUBMISSION
```

RESERVED ở đây là **giữ quyền xử lý nội bộ**, không phải phong tỏa tiền tại ngân hàng. Một lần thử cần mã riêng và phải giữ được quan hệ với lần trước. Không đổi mã lệnh chỉ để tránh xử lý một kết quả chưa rõ.

### 2.3. Vòng đời tiền thu và phân bổ

Tiền thu có thể được xác nhận nhưng chưa gắn đúng hợp đồng; gắn được hợp đồng nhưng còn chờ xác định khoản phải thu; hoặc đã phân bổ rồi phát sinh hoàn trả/đảo giao dịch. Vì vậy, cần các bản ghi nhận tiền, phân bổ và điều chỉnh riêng, có liên kết truy vết.

Một lệnh CONFIRMED_SUCCESS không đủ để bỏ qua đối chiếu. Nếu giao thức đối tác chỉ coi phản hồi ban đầu là xác nhận tạm thời, không được dùng nó thay chứng từ có thẩm quyền ghi nhận tiền. Tên trạng thái nội bộ phải nói rõ mức chắc chắn.

### 2.4. Vòng đời nghĩa vụ phí và hiệu lực bảo hiểm

Kỳ phí có thể chưa đóng, đóng một phần, đủ phí, bị điều chỉnh hoặc cần mở lại do khoản thu bị đảo. Hợp đồng bảo hiểm lại chịu các quy tắc sản phẩm riêng về thời điểm ghi nhận đóng phí, gia hạn đóng phí, khôi phục và thay đổi quyền lợi.

Do đó phải trả lời riêng:

1. Hiện còn nghĩa vụ phí nào?
2. Tiền nào đã được công nhận và phân bổ cho nghĩa vụ đó?
3. Theo điều khoản hợp đồng, trạng thái đóng phí tác động thế nào đến hiệu lực tại thời điểm cần xét?

Không tự động hồi tố hiệu lực chỉ vì thu được tiền sau khi hợp đồng đã chuyển trạng thái.

## 3. Hồ sơ ủy quyền và dữ liệu truy vết

### 3.1. Dữ liệu tối thiểu cần xác nhận

| Nhóm | Trường hoặc nội dung cần có | Câu hỏi nghiệp vụ cần chốt |
|---|---|---|
| Định danh | Mã ủy quyền nội bộ; mã đối tác; số phiên bản | Định danh nào dùng khi tra soát, tránh trùng? |
| Chủ thể | Bên mua, chủ tài khoản, người đăng ký, căn cứ đại diện nếu có | Ai thực sự chấp thuận quyền trích tiền? |
| Đích thanh toán | Doanh nghiệp nhận tiền, mã đơn vị thu | Có nguy cơ nhầm đơn vị hoặc môi trường thử nghiệm? |
| Phạm vi hợp đồng | Danh sách hợp đồng và sản phẩm được phép | Một ủy quyền có dùng cho nhiều hợp đồng không? |
| Phạm vi khoản thu | Phí định kỳ; loại phí được bao gồm hoặc loại trừ | Có được thu phí bổ sung hay khoản vay không? |
| Tiền tệ và hạn mức | Đồng tiền; trần mỗi lệnh; trần theo kỳ nếu có | Hạn mức là từng lệnh hay tổng cộng trong khoảng thời gian? |
| Phương thức | Đối tác, tham chiếu tài khoản hoặc token | Hệ thống nào giữ dữ liệu nguồn nhạy cảm? |
| Thời gian | Ngày bắt đầu, kết thúc, múi giờ, mốc hiệu lực thay đổi | Biên ngày được tính bao gồm hay không bao gồm? |
| Lịch thu | Nguyên tắc chọn kỳ phí, ngày nghỉ, mốc chốt lệnh | Chạy sớm/chạy muộn có nằm trong đồng ý của khách hàng? |
| Thử lại | Lý do được thử, số lần, khoảng chờ, ngày cuối | Ai phê duyệt chính sách và xử lý ngoại lệ? |
| Bằng chứng | Phiên bản nội dung đồng ý, hình thức xác thực, thời điểm, tham chiếu hồ sơ | Có chứng minh được đúng phiên bản khách hàng đã chấp thuận? |
| Trạng thái | Trạng thái hiện tại, thời điểm hiệu lực, lý do, nguồn xác nhận | Có tách thời điểm ngân hàng xử lý và lúc hệ thống nhận tin? |
| Kiểm soát | Người tạo, người duyệt nếu cần, lịch sử thay đổi | Có thể phát hiện sửa hạn mức không có căn cứ không? |

Không thu thập mật khẩu ngân hàng, OTP hoặc mã bảo mật thẻ để lưu trong hồ sơ BA. Màn hình tác nghiệp và nhật ký chỉ nên hiển thị thông tin tài khoản đã che theo phân quyền; bằng chứng cần được lưu tại kho được kiểm soát, không dán ảnh đầy đủ vào vé lỗi.

### 3.2. Tách định danh để không làm mất nghĩa

```text
Policy: HD-248
PremiumObligation: HD-248 / KY-2027-01
Mandate: UQ-71 / version 1
CollectionAttempt: TN-9001 / attempt 1
PartnerTransaction: GD-NH-7001
Receipt: PT-8101
Allocation: PB-6101
ReconciliationCase: DS-4101
Refund: HT-3101
```

Các mã trên hoàn toàn giả lập. Một mã nhận tiền có thể có nhiều dòng phân bổ, nhưng tổng phân bổ không được vượt số tiền được phép phân bổ từ khoản nhận đó. Một mã đối tác có thể xuất hiện trong nhiều thông báo trạng thái mà vẫn chỉ đại diện cho một giao dịch kinh tế.

### 3.3. Bổ sung hồ sơ không phải tạo ủy quyền mới

Ví dụ hồ sơ UQ-71 thiếu xác nhận quyền sử dụng tài khoản. Nhân viên bổ sung chứng từ vào chính hồ sơ với lịch sử phiên bản; hệ thống đánh giá lại điều kiện kích hoạt. Không tạo thêm UQ-72 chỉ để tránh trạng thái chờ, vì có thể khiến hai ủy quyền cùng hoạt động.

Ngược lại, khách hàng thực sự thay tài khoản hoặc mở rộng hợp đồng được thu có thể cần sửa đổi có xác nhận hoặc đăng ký mới tùy cơ chế. Không coi một ảnh chụp bổ sung là sự đồng ý tự động với phạm vi rộng hơn.

## 4. Điều kiện được phép khởi tạo lệnh thu

Mỗi lần chuẩn bị gửi cần kiểm tra lại dữ liệu hiện hành có thẩm quyền, không chỉ kiểm tra lúc lập lịch:

1. Ủy quyền đang có hiệu lực, chưa bị chặn hủy hoặc tạm ngừng.
2. Bằng chứng chấp thuận còn áp dụng cho chủ thể, tài khoản, loại phí và số hợp đồng này.
3. Kỳ phí tồn tại, chưa bị hủy hoặc thay thế và còn số tiền phải thu.
4. Loại sản phẩm cho phép cơ chế thu này tại trạng thái hợp đồng hiện tại.
5. Số tiền và tiền tệ nằm trong phạm vi ủy quyền và giới hạn đối tác.
6. Lịch thu nằm trong cửa sổ được phép, đã xử lý quy tắc ngày nghỉ và múi giờ.
7. Không có lệnh trước đang PENDING_RESULT hoặc UNKNOWN có khả năng thu trùng phần tiền này.
8. Số lần thử và thời gian chờ chưa vượt chính sách đã được duyệt.
9. Chưa có thanh toán qua kênh khác hoặc thay đổi nghĩa vụ làm lệnh không còn phù hợp.
10. Phiên bản ủy quyền và nghĩa vụ chưa thay đổi giữa kiểm tra và thời điểm giữ quyền xử lý/gửi lệnh.

Nếu không thể kiểm tra vì nguồn dữ liệu gián đoạn, kết quả là **chưa đủ điều kiện quyết định**, không phải mặc định cho qua.

### 4.1. Hạn mức không chỉ là một con số

Ủy quyền có trần 2.000.000 đồng mỗi lệnh không tự cho phép chia khoản phí 3.600.000 đồng thành hai lệnh. BA phải làm rõ cả giới hạn số lần, giới hạn tổng theo kỳ và phạm vi đồng ý. Thiết kế minh họa trong bài **không cho phép chia nhỏ để né trần**.

Nếu một ủy quyền được phép dùng cho nhiều hợp đồng và có tổng trần 5.000.000 đồng/ngày, hai lệnh 3.000.000 đồng và 2.500.000 đồng vẫn vi phạm tổng trần dù mỗi lệnh không vượt một trần riêng khác. Các lệnh đang có khả năng thực hiện cũng cần được tính khi giữ chỗ hạn mức; không chờ tất cả đã thành công mới kiểm tra.

### 4.2. Thay đổi phí giữa lập lịch và thực hiện

Giả sử lúc lập lịch nghĩa vụ là 1.800.000 đồng; một thay đổi hợp đồng hợp lệ làm số phải thu thành 1.950.000 đồng trước khi gửi. Hệ thống phải:

- Đọc lại phiên bản nghĩa vụ và căn cứ thay đổi.
- Kiểm tra 1.950.000 đồng có nằm trong phạm vi đồng ý và cơ chế thông báo cần thiết hay không.
- Hủy hoặc thay thế kế hoạch cũ có truy vết; không sửa số tiền của một lệnh đã được đối tác tiếp nhận.
- Nếu đã gửi, xử lý theo khả năng hủy/sửa của đối tác; không giả định cập nhật trong hệ thống bảo hiểm đã sửa lệnh tại ngân hàng.

## 5. Luồng thu tự động từ lịch đến đối chiếu

```mermaid
flowchart TD
    A["Chọn nghĩa vụ phí đến hạn"] --> B["Đọc ủy quyền và phiên bản nghĩa vụ"]
    B --> C{"Đủ điều kiện gửi?"}
    C -- "Không" --> D["Ghi lý do và chuyển xử lý phù hợp"]
    C -- "Có" --> E["Giữ quyền xử lý và tạo mã lệnh"]
    E --> F["Gửi yêu cầu cho đối tác"]
    F --> G{"Kết quả có đủ căn cứ?"}
    G -- "Chưa rõ" --> H["Giữ UNKNOWN và tra soát"]
    H --> G
    G -- "Thất bại xác định" --> I["Phân loại lỗi và xét thử lại"]
    G -- "Thành công xác định" --> J["Ghi nhận tiền một lần"]
    J --> K["Phân bổ theo nghĩa vụ còn lại"]
    K --> L["Đối chiếu và đóng hoặc mở ngoại lệ"]
```

Sơ đồ có 12 nút, tập trung vào điểm quyết định nghiệp vụ. Vòng tra soát không có nghĩa được truy vấn vô hạn: hồ sơ phải có thời hạn phản hồi, người phụ trách và mốc chuyển cấp.

### 5.1. Khi nào được nói “đã thu”?

Cần thống nhất từ vựng trên màn hình, thông báo và báo cáo:

| Bằng chứng | Cách diễn đạt thích hợp | Chưa được kết luận |
|---|---|---|
| Chỉ tạo lịch nội bộ | Đã lên lịch thu | Ngân hàng đã nhận lệnh |
| Có xác nhận tiếp nhận | Đã gửi/đối tác đã tiếp nhận | Tài khoản đã bị trích, phí đã được đóng |
| Hết thời gian chờ, chưa biết kết quả | Đang xác minh kết quả | Thu thất bại hoặc có thể gửi lệnh mới ngay |
| Có bằng chứng thành công theo giao thức | Giao dịch đã được xác nhận ở mức tương ứng | Mọi nghĩa vụ đã được phân bổ, không thể có hoàn trả |
| Đủ căn cứ ghi nhận và phân bổ | Đã ghi nhận phí cho kỳ xác định | Tự động có hiệu lực cho mọi quyền lợi |
| Đối chiếu khớp theo phạm vi | Đã đối chiếu khớp | Không còn quyền tra soát hoặc giao dịch điều chỉnh nào về sau |

AIA khuyến nghị lưu chứng từ hoặc xác nhận giao dịch để đối chiếu, đồng thời mô tả thông báo từ đối tác và xác nhận đóng phí từ doanh nghiệp bảo hiểm như những bước riêng trong luồng thanh toán hóa đơn. Điều này hữu ích để BA yêu cầu tách rõ bằng chứng của kênh thu và kết quả ghi nhận phí. [Nguồn: AIA Việt Nam](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

### 5.2. Chốt trách nhiệm tại điểm bàn giao

Đặc tả nên ghi rõ:

- Ai sở hữu khoản phải thu và xác nhận phiên bản nghĩa vụ.
- Hệ thống nào cấp mã lệnh; ai có quyền gửi lại cùng mã.
- Đối tác cung cấp tra cứu theo mã nào, bao lâu và bằng chứng nào được coi có thẩm quyền.
- Bộ phận nào xử lý giao dịch không khớp số tiền, sai hợp đồng hoặc thiếu tham chiếu.
- Ai quyết định hoàn tiền, điều chỉnh phân bổ hoặc ghi nhận ngày đóng phí theo thẩm quyền.
- Ai thông báo cho chủ tài khoản, ai thông báo cho bên mua và thông tin nào được phép chia sẻ.

## 6. Phân loại kết quả và nguyên tắc thử lại

Bảng dưới là **mã nội bộ minh họa**, không phải danh mục mã của ngân hàng thật:

| Nhóm kết quả | Tác động | Cách xử lý tiếp |
|---|---|---|
| ACCEPTED | Đối tác tiếp nhận, chưa xác định đã thu | Chờ hoặc tra cứu; giữ kiểm soát lệnh đang xử lý |
| SUCCESS_CONFIRMED | Có chứng cứ thu thành công hợp lệ | Ghi nhận đúng một lần; phân bổ và đối chiếu |
| INSUFFICIENT_FUNDS | Thất bại đã được xác nhận do thiếu số dư | Chỉ thử lại nếu chính sách cho phép và nghĩa vụ vẫn còn |
| ACCOUNT_CLOSED | Tài khoản đóng | Ngừng dùng nguồn này; yêu cầu cập nhật qua quy trình hợp lệ |
| MANDATE_INVALID | Không có/không khớp ủy quyền | Không thử mù; xác minh đăng ký và thông tin đối tác |
| LIMIT_EXCEEDED | Vượt phạm vi hoặc giới hạn | Không tự chia nhỏ; xác định hạn mức nào bị vượt |
| TIMEOUT_UNKNOWN | Chưa biết có phát sinh trích tiền hay không | Tra soát lệnh gốc, không xem là thất bại |
| FILE_REJECTED | Tệp/lệnh bị bác theo bằng chứng cụ thể | Xác định mức bác: cả tệp hay từng dòng trước khi lập lại |
| REVERSAL_CONFIRMED | Có căn cứ đảo giao dịch gốc | Ghi điều chỉnh liên kết; đánh giá lại phân bổ và nghĩa vụ |
| RESULT_CONFLICT | Hai nguồn kết quả mâu thuẫn | Khóa quyết định có rủi ro, mở hồ sơ xử lý theo thứ bậc bằng chứng |

**Thử lại là quyết định thu tiền mới**, khác với gửi lại cùng thông điệp theo giao thức chống trùng. Cần biết đối tác có bảo đảm cùng mã không tạo giao dịch mới hay không. Nếu chưa có bảo đảm đó, không mặc định thao tác kỹ thuật “retry” là vô hại.

Chính sách minh họa: một kỳ phí tối đa hai lần thử thu; chỉ lần thất bại đã xác nhận do thiếu tiền mới được lên lịch thử tiếp sau một ngày làm việc, trong cửa sổ thu được phép. Trước lần thử tiếp phải chạy lại toàn bộ điều kiện ở mục 4. UNKNOWN không tiêu biến chỉ vì đã qua một ngày.

Nếu khách hàng đã đóng đủ bằng kênh khác, dừng lần thử tiếp dù còn số lượt. Nếu ủy quyền vừa hủy, chính sách thử lại không được ưu tiên hơn quyền chặn lệnh mới.

## 7. Chống trùng, cạnh tranh giữa kênh và thông báo đến sai thứ tự

### 7.1. Ba loại “trùng” cần phân biệt

| Hiện tượng | Bản chất | Xử lý đúng |
|---|---|---|
| Đối tác gửi một thông báo ba lần | Lặp truyền tin cho cùng giao dịch | Lưu dấu đã xử lý; không cộng tiền ba lần |
| Hai mã lệnh tạo ra hai khoản trích thật | Hai giao dịch kinh tế | Ghi đủ cả hai dòng tiền, phát hiện thu dư, xử lý hoàn hoặc giữ theo căn cứ |
| Khách gửi thêm ảnh sao kê cho cùng khoản tiền | Bổ sung bằng chứng | Gắn vào hồ sơ đối chiếu gốc, không ghi nhận thêm khoản thu |

Khóa chống lặp thông báo không thể ngăn một giao dịch kinh tế thứ hai đã phát sinh. Ngược lại, nghi ngờ thu trùng không cho phép xóa khoản nhận tiền có thật khỏi sổ.

### 7.2. Chống trùng theo nhiều lớp

1. **Lớp nghĩa vụ:** giữ quyền xử lý theo mã kỳ phí và phần tiền đang được thu; kiểm tra số dư nghĩa vụ cùng việc giữ quyền một cách nguyên tử.
2. **Lớp yêu cầu đối tác:** dùng mã lệnh ổn định và cơ chế chống thực thi lặp theo giao thức đã được xác nhận.
3. **Lớp sự kiện:** kiểm tra mã sự kiện hoặc quy tắc xác định sự kiện đã nhận.
4. **Lớp tiền:** một giao dịch kinh tế có thẩm quyền chỉ tạo một khoản nhận gốc.
5. **Lớp phân bổ:** cùng một khoản nhận không được phân bổ hai lần vào cùng phần nghĩa vụ.

“Nguyên tử” ở đây nghĩa là hai tiến trình cạnh tranh không thể cùng dựa vào số dư cũ để đều được quyền thu. BA cần nêu bất biến và kết quả quan sát được; không nhất thiết chỉ định một công nghệ khóa cụ thể.

### 7.3. Thanh toán thủ công khi lệnh tự động đang chờ

Cổng thanh toán nên hiển thị lệnh tự động đang được xác minh và khả năng phát sinh tiền thu dư. Tùy sản phẩm và quy trình được phê duyệt, có thể ngăn tiếp tục thanh toán, yêu cầu xác nhận hoặc vẫn tiếp nhận rồi quản lý tiền dư.

Trong thiết kế minh họa, kênh thủ công vẫn tiếp nhận vì không thể bảo đảm chặn mọi chuyển khoản bên ngoài. Khi nhận tiền thủ công, hệ thống cập nhật nghĩa vụ và chặn lệnh tự động mới, nhưng không tự kết luận lệnh cũ đã hủy. Nếu lệnh cũ sau đó thành công, ghi nhận khoản thu thứ hai vào tiền chưa phân bổ và mở ngoại lệ.

### 7.4. Sự kiện đến sai thứ tự

Nếu đã xác nhận thành công rồi nhận lại bản tin ACCEPTED cũ, không hạ trạng thái về “đang chờ”. Nếu nhận chứng cứ đảo giao dịch hợp lệ, phải ghi sự kiện điều chỉnh riêng chứ không coi là bản tin cũ để bỏ qua.

Cần lưu ít nhất: thời điểm sự kiện tại đối tác, thời điểm hệ thống nhận, mã tham chiếu giao dịch gốc, loại sự kiện và căn cứ xác thực. Không chỉ sắp xếp theo thời gian nhận trên máy chủ để quyết định bản tin nào có giá trị cao hơn.

## 8. Đối chiếu, phân bổ và xử lý tiền dư

### 8.1. Các phép kiểm tra tối thiểu

Đối chiếu phải bao gồm số lượng và số tiền theo ngày, đối tác, loại tiền, lô và cấp giao dịch. Bản tổng có thể khớp trong khi hai dòng bị gán nhầm hợp đồng; vì vậy tổng khớp không thay thế kiểm tra chi tiết.

Với dữ liệu minh họa không có phí ngân hàng khấu trừ và không có chênh lệch tỷ giá:

```text
Tiền thu ròng đã xác nhận
= Tổng tiền nhận gốc
- Tổng tiền hoàn đã xác nhận
- Tổng tiền đảo gốc đã xác nhận

Tiền thu ròng
= Tiền còn phân bổ hợp lệ
+ Tiền chưa phân bổ còn được giữ
```

Không trừ cùng một khoản hai lần nếu thông báo “hoàn” và “đảo” chỉ là hai mô tả của cùng một nghiệp vụ. Trong thực tế có phí dịch vụ hoặc chênh lệch khác, phải thêm tài khoản/bút toán tương ứng được kế toán phê duyệt, không ép các số chênh về 0 bằng một dòng không rõ căn cứ.

### 8.2. Khi nào mở hồ sơ ngoại lệ?

- Ngân hàng xác nhận thu nhưng hệ thống không có mã lệnh tương ứng.
- Đúng mã lệnh nhưng khác tiền tệ hoặc số tiền.
- Hai giao dịch cùng thu một kỳ phí đã đủ.
- Có tiền nhưng không nhận diện được hợp đồng hoặc người trả.
- Có xác nhận thành công nhưng thiếu trong báo cáo đối chiếu theo mốc đã thỏa thuận.
- Có đảo giao dịch sau khi phí đã phân bổ.
- Khách hàng cung cấp chứng từ bổ sung mâu thuẫn với thông tin đang có.

Hồ sơ phải có chủ sở hữu, mức ảnh hưởng, ngày cần giải quyết, bằng chứng gốc và quyết định tạm thời. Không đánh dấu “đã giải quyết” chỉ vì đã gửi email hỏi ngân hàng.

### 8.3. Tiền dư không tự trở thành phí kỳ sau

Chỉ chuyển tiền dư sang kỳ khác hoặc hoàn về một nguồn nhận khi có căn cứ và thẩm quyền thích hợp. Người trả phí có thể khác bên mua; do đó không mặc định hoàn cho người thụ hưởng hoặc tài khoản do một người khác cung cấp.

Nếu ngân hàng hoàn một phần, hệ thống cần liên kết phần hoàn với khoản nhận gốc và phần phân bổ bị tác động. Không xóa toàn bộ lịch sử nhận tiền, cũng không giữ kỳ phí “đủ” nếu số phân bổ hợp lệ thực tế đã giảm và không có khoản thay thế.

## 9. Hủy, sửa ủy quyền và lệnh đang xử lý

### 9.1. Ba thời điểm của yêu cầu hủy

1. **Thời điểm khách hàng gửi yêu cầu.**
2. **Thời điểm doanh nghiệp tiếp nhận/xác minh yêu cầu và chặn lệnh mới nội bộ.**
3. **Thời điểm việc hủy có hiệu lực tại đối tác theo cơ chế đã thỏa thuận.**

Ba mốc có thể không trùng nhau. Cần công bố rõ điều gì đã hoàn tất, điều gì còn chờ; không hứa “không phát sinh thêm khoản trích nào” khi một lệnh đã được ngân hàng xử lý.

Thiết kế minh họa chặn mọi lệnh mới ngay sau khi xác minh yêu cầu hủy hợp lệ, chuyển trạng thái CANCEL_REQUESTED và gửi yêu cầu đến đối tác. Với lệnh đang SUBMITTED, phải xác định đối tác còn nhận hủy được không; chỉ ghi CANCELLED khi có căn cứ cho chính lệnh đó.

### 9.2. Đổi tài khoản hoặc hạn mức

Không ghi đè tài khoản trong hồ sơ mà lệnh đã gửi đang tham chiếu. Lệnh cũ phải giữ bản chụp có phiên bản để tra soát đúng nguồn tiền. Ủy quyền mới chỉ được dùng từ mốc hiệu lực đã xác nhận.

Nếu giảm hạn mức từ 3.000.000 xuống 2.000.000 đồng, lệnh đang lập nhưng chưa gửi phải kiểm tra lại. Lệnh đã gửi 2.500.000 đồng cần đánh giá theo thời điểm có hiệu lực của thay đổi và khả năng hủy của đối tác; không thay số 2.500.000 thành 2.000.000 trên lịch sử để làm dữ liệu “khớp”.

### 9.3. Đóng hợp đồng và chấm dứt nhu cầu thu

Khi hợp đồng bị hủy, thay đổi định kỳ phí, chuyển phương thức đóng hoặc không còn nghĩa vụ được phép thu, phải đánh giá các lịch tương lai. Tuy nhiên, đóng lịch của một hợp đồng không nhất thiết hủy toàn bộ ủy quyền dùng chung cho các hợp đồng khác.

Người thao tác cần nhìn được tác động trước khi xác nhận: hợp đồng nào bị dừng, lệnh nào chưa gửi, lệnh nào đang chờ, phần tiền nào đã nhận và còn nghĩa vụ nào chưa xử lý.

## 10. Ví dụ hoàn chỉnh: một kỳ phí bị thu qua hai kênh

Tất cả tên, mã và số tiền sau đây là dữ liệu giả lập. Các thời điểm dùng múi giờ Việt Nam, UTC+07:00.

### 10.1. Dữ kiện ban đầu

| Thuộc tính | Giá trị minh họa |
|---|---|
| Hợp đồng | HD-248 |
| Bên mua | Chị Lan |
| Người được bảo hiểm | Anh Minh |
| Người thụ hưởng | Chị Hạnh |
| Chủ tài khoản/người trả phí | Anh An; quy trình minh họa cho phép đóng thay sau kiểm tra hợp lệ |
| Kỳ phí | KY-2027-01, đến hạn 10/01/2027 |
| Nghĩa vụ phí đã chốt | 1.800.000 đồng; phiên bản nghĩa vụ NV-3 |
| Ủy quyền | UQ-71 phiên bản 1, hiệu lực 01/01–31/12/2027 |
| Phạm vi đồng ý | Chỉ phí định kỳ HD-248; tối đa 2.000.000 đồng/lệnh và 2.000.000 đồng/kỳ; không chia nhỏ |
| Kích hoạt | Đủ bằng chứng chấp thuận và xác nhận đối tác ngày 09/01/2027 |
| Quy tắc kênh khác | Có thể nhận thanh toán thủ công; tiền thu dư phải mở ngoại lệ, không tự phân bổ sang kỳ sau |

### 10.2. Nhật ký diễn biến

| Mốc | Sự kiện | Kết quả nghiệp vụ phải lưu |
|---|---|---|
| 10/01, 08:00 | Tạo TN-9001 cho 1.800.000 đồng; gửi bằng UQ-71/v1 và NV-3 | Giữ quyền xử lý; lưu mã yêu cầu ổn định |
| 08:00:30 | Hết thời gian chờ, chưa có kết quả có thẩm quyền | TN-9001 = UNKNOWN; chưa có khoản nhận tự động |
| 08:10 | Một khoản thanh toán thủ công 1.800.000 đồng được xác nhận hợp lệ | Tạo PT-8101; phân bổ PB-6101 cho KY-2027-01; còn phải thu = 0 |
| 08:12 | Anh An yêu cầu hủy ủy quyền qua kênh được xác thực | UQ-71 = CANCEL_REQUESTED; chặn lệnh mới; TN-9001 vẫn phải tra soát |
| 08:15 | Bộ lập lịch chạy lại | Không tạo TN-9002: nghĩa vụ đã đủ, ủy quyền bị chặn và lệnh cũ chưa rõ |
| 08:20 | Nhận kết quả ngân hàng xác nhận TN-9001 đã thu thành công lúc 08:00:10, mã GD-NH-7001 | Ghi PT-8102 = 1.800.000 đồng; không phân bổ lại kỳ phí đã đủ |
| 08:25 | Nhận lặp đúng kết quả GD-NH-7001 | Không tạo khoản nhận hoặc thông báo đóng phí lần thứ hai |
| 11/01 | Đối chiếu xác nhận hai khoản nhận độc lập; ngân hàng xác nhận hủy UQ-71 có hiệu lực từ 10/01, 08:18 | Khớp dòng tiền; UQ-71 = REVOKED; việc hủy không đảo khoản đã thu lúc 08:00:10 |
| 12/01 | Sau phê duyệt và kiểm tra nguồn nhận, hoàn đủ PT-8102 về nguồn được phép, nhận xác nhận hoàn | HT-3101 = 1.800.000 đồng; đóng ngoại lệ khi đối chiếu hoàn khớp |

Giá trị 08:00:10 là thời điểm thực hiện do đối tác xác nhận, không phải thời điểm hệ thống bảo hiểm biết đã thu. Nhật ký phải giữ cả hai để giải thích vì sao lúc 08:10 hệ thống chưa thể chắc chắn tránh thu hai lần.

### 10.3. Sổ đối chiếu điền sẵn

| Mốc kiểm tra | Nhận gốc lũy kế | Hoàn đã xác nhận | Thu ròng | Phân bổ còn hợp lệ | Chưa phân bổ |
|---|---:|---:|---:|---:|---:|
| Sau thanh toán thủ công | 1.800.000 | 0 | 1.800.000 | 1.800.000 | 0 |
| Sau nhận kết quả TN-9001 | 3.600.000 | 0 | 3.600.000 | 1.800.000 | 1.800.000 |
| Sau hoàn HT-3101 | 3.600.000 | 1.800.000 | 1.800.000 | 1.800.000 | 0 |

Không gọi PT-8102 là “bản ghi trùng” để xóa: đó là dòng tiền thật. Chỉ bản tin lặp 08:25 mới là lặp truyền tin.

### 10.4. Bốn quyết định và lý do

- **Không gửi lệnh thay thế khi UNKNOWN:** chưa biết lệnh gốc có thực hiện hay không; tạo mã mới có thể trích thêm tiền.
- **Không phân bổ PT-8102 vào kỳ đã đủ:** nghĩa vụ còn lại bằng 0; ghi tiền chưa phân bổ giúp bảo toàn cả dòng tiền và số dư nghĩa vụ.
- **Không dùng kết quả thành công để kích hoạt lại UQ-71:** kết quả thu thuộc lệnh đã gửi trước yêu cầu hủy; vòng đời giao dịch không thay thế vòng đời ủy quyền.
- **Không thay đổi bên mua hoặc người thụ hưởng theo người trả:** Anh An chỉ là chủ nguồn tiền trong tình huống, không trở thành chủ thể có quyền bảo hiểm khác.

### 10.5. Phiếu bàn giao đã điền

```text
Hồ sơ ngoại lệ: DS-4101
Đối tượng: HD-248 / KY-2027-01
Nguyên nhân: hai khoản thu kinh tế độc lập cho một kỳ phí
Bằng chứng: PT-8101, PT-8102, GD-NH-7001, đối chiếu ngày 11/01
Số tiền nghĩa vụ: 1.800.000 VND
Số đã phân bổ hợp lệ: 1.800.000 VND từ PT-8101
Số thu dư: 1.800.000 VND từ PT-8102
Lệnh tự động mới: bị chặn
Ủy quyền: REVOKED; hiệu lực hủy 10/01/2027 08:18 +07:00
Xử lý được phê duyệt: hoàn PT-8102 về nguồn nhận đã được kiểm chứng
Kết quả: HT-3101 xác nhận ngày 12/01; tiền chưa phân bổ còn 0
Điều kiện đóng: đối chiếu khoản hoàn khớp; lưu quyết định và thông báo phù hợp
```

Hồ sơ vận hành thực tế còn phải lưu người phê duyệt, thời điểm quyết định, căn cứ và tham chiếu chứng từ. Không ghi số tài khoản đầy đủ vào nội dung trao đổi không cần thiết.

### 10.6. Nghiệm thu sản phẩm mẫu đã hoàn tất

Bộ đầu ra của ca này gồm nhật ký sự kiện ở mục 10.2, sổ đối chiếu ở mục 10.3 và phiếu DS-4101 ở mục 10.5. Dùng các tiêu chí sau để nghiệm thu đúng nhánh đã đi đến kết quả hoàn tiền; không chỉ kiểm tra rằng hệ thống đã gửi yêu cầu hoàn.

| Mã | Given — dữ kiện của ca | When — mốc kiểm chứng | Then — đầu ra đạt |
|---|---|---|---|
| CT01 | TN-9001 chưa rõ; PT-8101 đã phân bổ đủ; UQ-71 chờ hủy | Lịch chạy lại lúc 08:15 ngày 10/01 | Không có TN-9002; còn phải thu bằng 0; giữ hồ sơ tra soát TN-9001 |
| CT02 | PT-8102 đã ghi nhận từ GD-NH-7001 | Bản tin lặp lúc 08:25 được xử lý | Tổng nhận vẫn 3.600.000 đồng; phân bổ vẫn 1.800.000 đồng; tiền chưa phân bổ vẫn 1.800.000 đồng |
| CT03 | Ngân hàng xác nhận hủy có hiệu lực 08:18; giao dịch đã thực hiện 08:00:10 | Chốt đối chiếu ngày 11/01 | UQ-71 là REVOKED; TN-9001 thành công; không xóa tiền hoặc kích hoạt lại ủy quyền |
| CT04 | Hoàn HT-3101 có phê duyệt và nguồn nhận đã được kiểm chứng | Ngày 12/01 nhận xác nhận hoàn và đối chiếu khớp | Thu ròng = phân bổ hợp lệ = 1.800.000 đồng; tiền chưa phân bổ = 0; DS-4101 đóng kèm bằng chứng và lịch sử thông báo phù hợp |

Nếu ngày 12/01 chỉ có trạng thái tiếp nhận yêu cầu hoàn, CT04 chưa đạt: tiền hoàn đã xác nhận vẫn bằng 0, tiền chưa phân bổ vẫn là 1.800.000 đồng và DS-4101 còn mở. Nhánh này làm rõ ranh giới giữa hoàn đã yêu cầu và hoàn thực sự hoàn tất.

## 11. Ranh giới với hiệu lực hợp đồng và giải quyết quyền lợi

Bộ phận thu phí cung cấp sự kiện tài chính có bằng chứng; bộ phận có thẩm quyền áp dụng quy tắc hợp đồng để xác định tác động bảo hiểm. Việc một mandate ACTIVE hay một lệnh UNKNOWN không tự trả lời câu hỏi có được bồi thường.

Trong một nhánh minh họa độc lập của HD-248:

- Sự kiện bảo hiểm xảy ra ngày 10/01/2027; phiên bản hợp đồng V3 có hiệu lực từ 01/01, còn V4 thay đổi quyền lợi từ 15/01.
- Phải dùng V3 khi đánh giá phạm vi tại ngày sự kiện; không lấy V4 mới nhất để kết luận.
- Giả định V3 quy định quyền lợi y tế có hạn mức chung năm 20.000.000 đồng; đã chi 8.000.000 và đang giữ 3.000.000 cho một hồ sơ khác, chưa nằm trong 8.000.000 đã chi.
- Số hạn mức khả dụng tạm tính là 20.000.000 − 8.000.000 − 3.000.000 = 9.000.000 đồng, nếu đúng cùng năm, quyền lợi và đơn vị hạn mức theo sản phẩm.
- Hồ sơ mới có chi phí hợp lệ 7.000.000 đồng, mức khấu trừ riêng cho sự kiện là 1.000.000 đồng; chưa xét giới hạn nào khác, mức dự kiến là nhỏ hơn giữa 6.000.000 và 9.000.000, tức 6.000.000 đồng.

Đây chỉ là số học của bộ quy tắc giả lập, không phải cam kết chi trả. Trước khi phê duyệt, còn phải xác định hiệu lực bảo hiểm và điều kiện của sản phẩm từ đúng phiên bản, kể cả cách xử lý phí tại thời điểm sự kiện.

Nếu hồ sơ bổ sung thêm một hóa đơn của cùng yêu cầu, phải cập nhật và kiểm tra phần chưa được tính, không tạo một yêu cầu mới rồi giữ thêm toàn bộ hạn mức. Nếu hai hồ sơ hợp lệ cùng dùng một hạn mức, phải xét số đã chi và số đang giữ nhất quán, cập nhật nguyên tử để không cùng tiêu một phần hạn mức.

**Ba loại giới hạn tuyệt đối không trộn lẫn:** trần 2.000.000 đồng của ủy quyền thu tiền; nghĩa vụ phí 1.800.000 đồng; hạn mức quyền lợi y tế 20.000.000 đồng. Chúng có mục đích, chủ sở hữu và quy tắc cập nhật khác nhau.

## 12. Tiêu chí chấp nhận cho đặc tả nghiệp vụ

Các tiêu chí dưới dùng mô hình minh họa của bài, không thay hợp đồng tích hợp thực tế.

| Mã | Given — tiền điều kiện | When — hành động/sự kiện | Then — kết quả quan sát được |
|---|---|---|---|
| AC01 | Hồ sơ đủ giấy tờ nhưng chưa có xác nhận kích hoạt bắt buộc từ đối tác | Bộ lập lịch xét kỳ phí | Không gửi lệnh; ghi lý do chờ xác nhận |
| AC02 | Ủy quyền ACTIVE, kỳ phí còn 1.800.000 đồng, trần 2.000.000 đồng và mọi điều kiện khác đạt | Tạo lệnh | Một quyền xử lý được giữ; lệnh lưu đúng phiên bản và số tiền |
| AC03 | Hai tiến trình cùng đọc kỳ phí chưa đóng | Cùng yêu cầu tạo lệnh cho toàn kỳ | Chỉ một lệnh được quyền gửi; tiến trình kia nhận kết quả không đủ điều kiện cạnh tranh |
| AC04 | Lệnh đã gửi và bị hết thời gian chờ | Bộ lập lịch chạy lại | Giữ UNKNOWN, mở/chờ tra soát; không tạo mã lệnh thu mới |
| AC05 | Giao dịch đối tác đã tạo một khoản nhận | Cùng bản tin thành công đến lần hai | Không tăng tiền nhận, phân bổ hoặc số lần thông báo thành công |
| AC06 | Lần trước thất bại xác nhận do thiếu tiền, còn lượt và còn cửa sổ thu | Đến lịch thử tiếp nhưng kỳ phí đã đóng đủ ở kênh khác | Không gửi lệnh mới; ghi lý do nghĩa vụ còn lại bằng 0 |
| AC07 | Yêu cầu hủy hợp lệ đã được tiếp nhận, lệnh cũ còn UNKNOWN | Nhận kết quả thành công hợp lệ của lệnh cũ | Ghi tiền theo thực tế; ủy quyền vẫn bị chặn, không tự ACTIVE |
| AC08 | Kỳ phí đã đủ trước khi kết quả tự động thành công đến | Xử lý khoản nhận tự động | Ghi tiền chưa phân bổ, mở ngoại lệ, không ghi thêm nghĩa vụ đã hoàn tất |
| AC09 | Trần theo kỳ là 2.000.000 đồng; kỳ phí 3.600.000 đồng; không cho chia nhỏ | Chuẩn bị hai lệnh 1.800.000 đồng | Từ chối phương án vượt phạm vi; không coi từng lệnh dưới trần là đủ |
| AC10 | Đã nhận thành công rồi nhận một bản ACCEPTED cũ | Xử lý bản tin cũ | Không hạ trạng thái giao dịch; vẫn lưu dấu sự kiện |
| AC11 | Phát hiện khoản đảo hợp lệ liên quan khoản nhận đã phân bổ | Ghi nhận đảo | Tạo điều chỉnh liên kết, tính lại phân bổ/nghĩa vụ; không xóa lịch sử |
| AC12 | Bổ sung chứng từ cho một khoản thu có sẵn | Nhân viên tiếp nhận hồ sơ | Gắn bằng chứng vào hồ sơ gốc, không tạo khoản nhận kinh tế mới |

## 13. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong bảo hiểm | Cách sửa |
|---|---|---|
| Chỉ lưu cờ “đăng ký tự động = Có” | Không biết được phép thu khoản nào, đến khi nào | Lưu phạm vi, phiên bản, bằng chứng và mốc hiệu lực |
| Đồng nhất người trả với bên mua | Trao nhầm quyền thay đổi hợp đồng hoặc lộ thông tin | Lưu vai trò riêng, xác minh thẩm quyền cho từng hành động |
| Kích hoạt ngay khi nhân viên nhập hồ sơ | Trích nợ khi đăng ký chưa được chấp thuận đầy đủ | Có trạng thái chờ và điều kiện kích hoạt cụ thể |
| Xem ACCEPTED là đã đóng phí | Ghi nhận nghĩa vụ sai trước khi có tiền đủ căn cứ | Tách tiếp nhận, kết quả thu và phân bổ |
| Xem timeout là thất bại | Gửi lệnh mới trong khi lệnh cũ đã trích tiền | Dùng UNKNOWN và tra soát mã gốc |
| Thử lại mọi mã lỗi | Gây nhiều lần trích hoặc tiếp tục dùng nguồn đã đóng | Phân nhóm lỗi và điều kiện thử lại có phê duyệt |
| Chỉ chống trùng theo mã thông báo | Không ngăn hai giao dịch kinh tế cùng thu một kỳ | Kiểm soát cả nghĩa vụ, lệnh, giao dịch tiền và phân bổ |
| Xóa khoản thu thứ hai vì cho là “trùng” | Sổ tiền không khớp ngân hàng, khó hoàn trả | Ghi đủ tiền thật và quản lý số dư chưa phân bổ |
| Chia nhỏ phí để né hạn mức | Vượt phạm vi khách hàng đã chấp thuận | Kiểm tra tổng kỳ và điều kiện chia nhỏ trước khi thiết kế |
| Hủy ủy quyền bằng cách xóa hồ sơ | Mất bằng chứng cho giao dịch đang chờ hoặc tranh chấp | Chuyển trạng thái có hiệu lực, giữ lịch sử |
| Ghi đè tài khoản trên lệnh cũ | Tra soát sai nguồn, hoàn nhầm người | Giữ bản chụp nguồn và phiên bản khi gửi |
| Tự dùng tiền dư cho kỳ tiếp theo | Phân bổ ngoài ý chí hoặc căn cứ được phép | Chờ quy tắc/chấp thuận thích hợp và lưu quyết định |
| Lấy hợp đồng mới nhất cho mọi sự kiện | Xét sai quyền lợi lịch sử | Chọn phiên bản có hiệu lực tại ngày sự kiện |
| Cộng thêm hạn mức cho hồ sơ bổ sung | Giữ hoặc chi trùng quyền lợi | Liên kết hồ sơ gốc và tính phần thay đổi thực sự |
| Chỉ theo dõi tỷ lệ thành công | Che giấu nhiều giao dịch UNKNOWN hoặc thu dư | Theo dõi tuổi hồ sơ chưa rõ và tác động tiền/khách hàng |

## 14. Bài thực hành

Mỗi bài độc lập, không cần dữ liệu ngoài phần đề. Các quy tắc đều giả lập cho mục đích học tập.

### Bài 1 — Ai có quyền đăng ký?

**Đề:** Hợp đồng HD-A có bên mua là Mai, người được bảo hiểm là Nam, người thụ hưởng là Hương. Tài khoản dự kiến trích nợ đứng tên Tuấn. Quy trình giả lập cho phép người khác đóng thay nhưng yêu cầu chủ tài khoản chấp thuận và bên mua xác nhận liên kết hợp đồng. Hương gửi yêu cầu đăng ký, chỉ kèm số hợp đồng và ảnh tài khoản của Tuấn. Hãy xác định vai trò, điều còn thiếu và trạng thái hồ sơ.

<details>
<summary>Đáp án gợi ý</summary>

Mai là bên mua; Nam là người được bảo hiểm; Hương là người thụ hưởng, không mặc nhiên có quyền đăng ký; Tuấn là người trả/chủ tài khoản. Thiếu chấp thuận được xác minh của Tuấn, xác nhận liên kết của Mai và thông tin phạm vi theo biểu mẫu áp dụng. Hồ sơ chỉ ở mức nháp/chờ hoàn thiện, chưa ACTIVE và không gửi lệnh. Ảnh tài khoản không thay bằng chứng ủy quyền.

</details>

### Bài 2 — Có được chia khoản thu?

**Đề:** Kỳ phí HD-B cần 3.200.000 đồng. Ủy quyền cho đúng hợp đồng, đúng loại phí, trần 2.000.000 đồng/lệnh và 3.000.000 đồng/kỳ; không cho phép chia nhỏ. Nhân viên đề xuất gửi hai lệnh 1.600.000 đồng trong cùng kỳ. Có được thực hiện không? Đề xuất một hướng xử lý không vượt quyền.

<details>
<summary>Đáp án gợi ý</summary>

Không. Tổng 3.200.000 đồng vượt trần kỳ 3.000.000 đồng, đồng thời phương án chia nhỏ trái phạm vi cho phép. Không gửi hai lệnh. Có thể hướng dẫn khách hàng thanh toán chủ động qua kênh được chấp nhận hoặc thực hiện sửa đổi ủy quyền có chấp thuận/xác nhận đầy đủ trước khi dùng, tùy cơ chế thực tế. Không tự tăng trần.

</details>

### Bài 3 — Mất phản hồi và thanh toán qua kênh khác

**Đề:** Kỳ phí 1.500.000 đồng; lệnh tự động L1 gửi lúc 09:00 nhưng UNKNOWN. Lúc 09:10, khoản thủ công 1.500.000 đồng được xác nhận và phân bổ đủ. Lúc 09:30, đối tác xác nhận L1 thành công đúng 1.500.000 đồng; cùng kết quả được gửi thêm hai lần. Không có phí dịch vụ. Tính tổng nhận, phân bổ và chưa phân bổ; nêu việc có tạo L2 hay không.

<details>
<summary>Đáp án gợi ý</summary>

Tổng nhận kinh tế là 3.000.000 đồng, không phải 6.000.000 đồng. Phân bổ hợp lệ 1.500.000 đồng; chưa phân bổ 1.500.000 đồng. Không tạo L2 khi L1 chưa rõ, cũng không tạo khi nghĩa vụ đã đủ. Hai bản tin lặp không sinh thêm khoản nhận. Mở ngoại lệ cho khoản dư, xử lý theo căn cứ hoàn/giữ được phê duyệt.

</details>

### Bài 4 — Yêu cầu hủy và kết quả muộn

**Đề:** Lệnh L4 đã được ngân hàng tiếp nhận 07:55. Chủ tài khoản yêu cầu hủy 08:00 qua kênh hợp lệ; hệ thống chặn lệnh mới ngay. Đến 08:10 ngân hàng xác nhận việc hủy ủy quyền có hiệu lực 08:05. Đến 08:20, kết quả cho biết L4 đã thu thành công 07:58. Chưa có giao dịch khác và khoản phải thu còn đủ. Hãy xác định cách xử lý lệnh, ủy quyền và thông báo.

<details>
<summary>Đáp án gợi ý</summary>

Ghi nhận kết quả thành công có thẩm quyền của L4, phân bổ sau kiểm tra đầy đủ vì việc thực hiện 07:58 xảy ra trước mốc hủy. Ủy quyền vẫn REVOKED từ 08:05; không kích hoạt lại vì nhận tiền. Thông báo rõ việc hủy đã hoàn tất đối với lệnh mới và khoản L4 đã thực hiện trước mốc đó; nếu khách hàng tranh chấp thì mở hồ sơ theo quyền và quy trình áp dụng, không hứa tự động hoàn. Cần giữ cả giờ thực hiện và giờ nhận kết quả.

</details>

### Bài 5 — Tổng hợp kiểm soát và bàn giao

**Đề:** Hợp đồng HD-E có kỳ phí 2.000.000 đồng. Ủy quyền U5/v1 hợp lệ cho phí định kỳ, trần 2.500.000 đồng/kỳ. Hai tiến trình cùng chuẩn bị thu toàn kỳ. Tiến trình P đã giữ quyền xử lý và gửi LP; chưa rõ kết quả. Trước khi tiến trình Q gửi, khách hàng đề nghị đổi sang tài khoản mới nhưng chưa hoàn tất xác nhận. Sau đó ngân hàng xác nhận LP thành công. Sự kiện bảo hiểm ngày 12/03; phiên bản hợp đồng V2 hiệu lực 01/03, V3 hiệu lực 15/03. Hồ sơ quyền lợi HS-1 được nộp rồi bổ sung chứng từ; một HS-2 khác cùng dùng hạn mức năm. Hãy đưa ra ít nhất sáu quyết định đúng, trong đó có kiểm soát thu và ranh giới quyền lợi.

<details>
<summary>Đáp án gợi ý</summary>

1. Chặn Q tạo/gửi lệnh cạnh tranh vì P đã giữ quyền xử lý và LP chưa rõ.
2. Tra soát LP theo mã gốc, không đổi mã để thử lại.
3. Chưa dùng tài khoản mới vì chưa đủ xác nhận; lưu riêng yêu cầu thay đổi.
4. LP giữ tham chiếu U5/v1 và nguồn tiền cũ; không ghi đè lịch sử.
5. Khi có thành công hợp lệ, ghi một khoản nhận và phân bổ tối đa nghĩa vụ 2.000.000 đồng; xử lý thông báo lặp không cộng tiền.
6. Kiểm tra tổng trần kỳ bao gồm phần đang xử lý, không coi mỗi tiến trình được một hạn mức 2.500.000 đồng.
7. Bàn giao lịch sử phí và dùng V2 cho sự kiện 12/03, không chọn V3 chỉ vì mới hơn.
8. Bổ sung HS-1 vào hồ sơ gốc, kiểm tra phần chi phí thực sự mới; không tạo yêu cầu trùng.
9. Khi HS-1 và HS-2 cùng dùng hạn mức, kiểm tra số đã chi, đang giữ và số dư theo đúng quy tắc sản phẩm; không tự suy số chi trả từ trạng thái thu tự động.
10. Ghi người phụ trách và thời hạn cho yêu cầu đổi tài khoản còn chờ.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao ACTIVE không đồng nghĩa tài khoản đủ tiền?
2. Có được tạo mã lệnh mới ngay khi lệnh cũ timeout không?
3. Hai thông báo và hai khoản trích tiền thật khác nhau như thế nào?
4. Trần mỗi lệnh đã đủ để kiểm soát một ủy quyền nhiều hợp đồng chưa?
5. Hủy ủy quyền có tự hoàn lại lệnh đã thực hiện không?
6. Một khoản nhận đã thành công nhưng kỳ phí đã đủ thì ghi ở đâu?
7. Vì sao cần giữ phiên bản ủy quyền và nghĩa vụ tại lúc gửi?
8. Khi sự kiện bảo hiểm xảy ra trước ngày thay đổi quyền lợi, dùng phiên bản nào?

<details>
<summary>Đáp án ngắn</summary>

1. ACTIVE chỉ thể hiện ủy quyền đủ điều kiện sử dụng; số dư và kết quả thực hiện phải được xác định riêng.
2. Không. Timeout có thể là chưa biết kết quả; phải kiểm soát và tra soát lệnh gốc trước.
3. Thông báo lặp không tăng dòng tiền; hai khoản trích thật phải ghi nhận cả hai rồi xử lý thu dư nếu có.
4. Chưa. Cần giới hạn tổng, phạm vi hợp đồng, số lần và phần hạn mức đang được các lệnh sử dụng.
5. Không. Phải xét thời điểm thực hiện, mốc hiệu lực hủy và quy tắc điều chỉnh/hoàn áp dụng.
6. Ghi nhận tiền thật vào tiền chưa phân bổ, mở ngoại lệ; không tự tạo nghĩa vụ hoặc chuyển kỳ.
7. Để chứng minh phạm vi cho phép và số tiền được yêu cầu tại thời điểm đó, kể cả sau khi dữ liệu thay đổi.
8. Phiên bản có hiệu lực tại ngày sự kiện, cùng điều kiện chuyển tiếp nếu có; không mặc định phiên bản mới nhất.

</details>

## 16. Checklist nghiệm thu

- [ ] Đã xác định bên khởi tạo là ngân hàng theo lịch hay doanh nghiệp gửi yêu cầu thu.
- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng và chủ tài khoản.
- [ ] Đã xác định căn cứ để chấp nhận người đóng thay và đại diện hợp lệ.
- [ ] Đã nêu bằng chứng và xác nhận bắt buộc trước khi ACTIVE.
- [ ] Đã giới hạn rõ loại phí, hợp đồng, tiền tệ và thời gian hiệu lực.
- [ ] Đã phân biệt trần từng lệnh với tổng trần theo kỳ/ngày và nhiều hợp đồng.
- [ ] Đã làm rõ có được thu một phần/chia nhỏ hay không.
- [ ] Đã tách vòng đời ủy quyền, lần thử, tiền nhận và nghĩa vụ phí.
- [ ] Đã kiểm tra lại phiên bản nghĩa vụ và ủy quyền trước khi gửi.
- [ ] Đã ngăn hai tiến trình cùng được quyền thu một phần nghĩa vụ.
- [ ] Đã có mã lệnh ổn định và quy tắc chống thực thi lặp được đối tác xác nhận.
- [ ] Đã coi UNKNOWN là chưa rõ, không phải thất bại.
- [ ] Đã có giới hạn thử lại theo nguyên nhân và cửa sổ được phép.
- [ ] Đã xử lý được thanh toán kênh khác khi lệnh tự động đang chờ.
- [ ] Đã phân biệt bản tin lặp, hồ sơ bổ sung và giao dịch kinh tế thứ hai.
- [ ] Đã có đối chiếu chi tiết, quản lý tiền dư, hoàn/đảo và điều chỉnh phân bổ.
- [ ] Đã xác định mốc chặn nội bộ, mốc hủy tại đối tác và lệnh đang xử lý.
- [ ] Đã giữ lịch sử tài khoản, số tiền, căn cứ chấp thuận và phiên bản.
- [ ] Đã hạn chế dữ liệu nhạy cảm theo vai trò và nội dung thông báo.
- [ ] Đã bàn giao được lịch sử phí và phiên bản hợp đồng đúng ngày sự kiện, không suy quyền lợi từ mandate.

## 17. Tài liệu tham khảo

1. [AIA Việt Nam — Phương thức thanh toán phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo phạm vi thanh toán tự động cho phí định kỳ, thông tin hợp đồng khi đăng ký và vai trò của chứng từ/đối chiếu.
2. [Prudential Việt Nam — Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/). Tham khảo sự tồn tại của các cơ chế tự động khác nhau như thẻ và ủy nhiệm thu; không dùng bài học này làm danh sách ngân hàng hoặc hướng dẫn đăng ký đang được bảo đảm còn hiệu lực.
3. [European Payments Council — The SDD Mandate](https://www.europeanpaymentscouncil.eu/what-we-do/epc-payment-schemes/sepa-direct-debit/sdd-mandate). Tham khảo khái niệm tài liệu cho phép thu và hình thức giấy/điện tử trong hệ thống SEPA; không chuyển các quyền, thời hạn hoặc quy tắc của SEPA thành quy định của thị trường Việt Nam.

Các bảng trạng thái, mã lỗi, công thức kiểm soát và tình huống trong bài là đề xuất phân tích nghiệp vụ hoặc dữ liệu giả lập đã nêu phạm vi, không phải trích nguyên quy trình của ba nguồn trên. Trước khi triển khai phải chốt bộ quy tắc và bằng chứng có thẩm quyền với các bên chịu trách nhiệm cho sản phẩm, thanh toán, kế toán và tuân thủ.
