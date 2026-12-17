# Phân biệt số tiền hoàn dự kiến với số tiền hoàn đã thanh toán

> **Trọng tâm:** Một con số trên bảng tính hoàn phí cho biết kết quả tính ở một thời điểm, không chứng minh khách hàng đã nhận được tiền. BA bảo hiểm phải nối được căn cứ hoàn, quyết định được duyệt, từng lệnh chi và bằng chứng thanh toán để giải thích phần nào còn phải xử lý, đồng thời không làm thay đổi hiệu lực hay hạn mức bảo hiểm chỉ vì trạng thái tiền thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số hoàn dự kiến, số được phê duyệt, số đang chuyển và số đã thanh toán có đối soát.
2. Xác định đúng chủ thể có quyền yêu cầu, người được nhận khoản hoàn và tài khoản nhận tiền đã xác minh.
3. Mô tả các vòng đời độc lập của quyết định hoàn, lệnh chi và kết quả tiền thực tế.
4. Tính số còn được phép tạo lệnh khi có thanh toán từng phần, phản hồi chưa rõ, tiền quay lại hoặc điều chỉnh quyết định.
5. Thiết kế kiểm soát hồ sơ bổ sung, yêu cầu trùng và nhiều kênh cùng xử lý một nghĩa vụ hoàn.
6. Bàn giao đúng dữ liệu sang quản lý hợp đồng, giải quyết quyền lợi và đối soát kế toán mà không suy diễn thay quyết định chuyên môn.
7. Viết tiêu chí nghiệm thu và thông báo khách hàng phản ánh đúng bằng chứng tại thời điểm báo cáo.

## 1. Phạm vi: theo dõi việc hoàn tiền, không tính lại mọi loại hoàn phí

Một khách hàng hỏi: “Hệ thống báo hoàn 8 triệu, sao tài khoản tôi mới nhận 5 triệu?”. Trước khi trả lời, cần biết 8 triệu là kết quả ước tính, quyết định đã duyệt hay tổng những lệnh chi từng được tạo. Cũng cần xác minh 5 triệu là số ngân hàng đã ghi nợ doanh nghiệp, số đã chuyển thành công tới đúng người nhận hay chỉ là thông báo khách cung cấp. Nếu bỏ qua nghĩa của từng con số, nhân viên có thể vừa thông báo sai vừa lập thêm một khoản chi trùng.

Bài này tập trung vào quản lý nghĩa vụ hoàn và bằng chứng thực hiện khoản hoàn trong nghiệp vụ bảo hiểm. Căn cứ có thể đến từ hủy bỏ hợp đồng, chấm dứt trước hạn, điều chỉnh làm giảm phí phải thu, tiền đóng thừa hoặc khoản nộp nhầm. Cách tính quyền được hoàn phải theo đúng căn cứ, sản phẩm, điều khoản và thẩm quyền; không coi tất cả các trường hợp là cùng một công thức.

Ví dụ, Điều 35 nằm trong mục hợp đồng bảo hiểm nhân thọ và bảo hiểm sức khỏe. Với hợp đồng thời hạn trên một năm thuộc phạm vi này, bên mua có 21 ngày từ khi nhận hợp đồng để từ chối tiếp tục tham gia; khoản hoàn là phí đã đóng trừ chi phí hợp lý nếu có theo thỏa thuận, không phải một công thức hoàn giữa kỳ áp dụng chung. Quyền được hoàn và điều kiện liên quan được xác định từ căn cứ pháp lý và hợp đồng, không từ việc nhân viên đã bấm nút tạo lệnh. Không lấy quy tắc này áp cho mọi lần hủy hay mọi sản phẩm. [Luật Kinh doanh bảo hiểm, Điều 35](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20).

Trong bài, các mã, người, ngày, tỷ lệ và số tiền của ca thực hành đều là dữ liệu giả lập. Mô hình trạng thái và công thức theo dõi là đề xuất phân tích nghiệp vụ, không phải tên trạng thái bắt buộc của ngân hàng hay bút toán kế toán dùng chung cho mọi doanh nghiệp. Khi triển khai phải thống nhất lại với sản phẩm, pháp chế, tài chính và đối tác thanh toán.

## 2. Sáu con số thường bị gọi chung là “tiền hoàn”

### 2.1. Gắn ý nghĩa với từng đại lượng

| Đại lượng | Câu hỏi nó trả lời | Căn cứ tối thiểu | Điều nó không chứng minh |
|---|---|---|---|
| Số hoàn dự kiến | Với đầu vào và quy tắc hiện có, có thể hoàn bao nhiêu? | Bản tính, thời điểm tính, giả định và dữ kiện còn thiếu | Đã có quyết định hoặc đã chi tiền |
| Số hoàn được duyệt | Phiên bản quyết định hiện hành cho phép thực hiện bao nhiêu? | Quyết định có thẩm quyền, phạm vi và phiên bản | Khách đã nhận tiền |
| Số đã lập lệnh | Tổng giá trị các lệnh đã tạo là bao nhiêu? | Danh sách lệnh và trạng thái từng lệnh | Tất cả các lệnh còn hiệu lực hoặc đã thành công |
| Số đang chuyển/chưa rõ | Bao nhiêu tiền đang được dành cho lệnh chưa có kết quả cuối đáng tin cậy? | Lệnh hợp lệ còn hiệu lực, khóa giữ quyền chi, bằng chứng trạng thái | Tiền chắc chắn thất bại vì chưa có phản hồi |
| Số thanh toán thành công lũy kế | Bao nhiêu tiền đã được xác nhận trả đúng đích qua các giao dịch thành công? | Bằng chứng kết quả cuối theo kênh và đối soát | Số tiền còn nằm ở người nhận sau các lần trả lại |
| Số đã thanh toán ròng còn hiệu lực | Sau các khoản quay lại đã xác minh, nghĩa vụ đã được thực hiện còn bao nhiêu? | Giao dịch thành công và giao dịch quay lại liên kết được | Không còn việc phải xử lý nếu quyết định sau đó tăng thêm |

“Số đã lập lệnh” đặc biệt dễ gây hiểu nhầm. Nếu một lệnh 2 triệu bị từ chối rồi được lập lại hợp lệ thành một lệnh 2 triệu khác, tổng mệnh giá lệnh từng tạo là 4 triệu. Nghĩa vụ không vì thế tăng lên 4 triệu, và số thực trả cũng không phải 4 triệu. Báo cáo phải loại được ảnh hưởng của lịch sử thử lại mà vẫn giữ nguyên dấu vết.

### 2.2. Tách số được duyệt khỏi các khoản khấu trừ

Một quyết định có thể trình bày số tính ban đầu, các điều chỉnh được phép và số thực hiện thanh toán. Chẳng hạn, bản tính hoàn gộp là 8.400.000 đồng; một khoản điều chỉnh hợp lệ giả lập 600.000 đồng làm số được duyệt trả là 7.800.000 đồng. Bài dùng **7.800.000 đồng làm nghĩa vụ phải thực hiện**, không tiếp tục trừ 600.000 ở khâu thanh toán.

Phải lưu riêng loại điều chỉnh, cơ sở, người duyệt và số tiền. Không gom phí ngân hàng, nghĩa vụ nợ, quyền lợi đã trả và chi phí theo hợp đồng vào một cột “phí khác”. Từng khoản có thể có điều kiện áp dụng khác nhau. Nếu chưa có căn cứ được phép cấn trừ, khoản đó không được tự động làm giảm số tiền khách được nhận.

Đối với phí chuyển tiền, cần thống nhất rõ ai chịu và số nào phải tới đúng người nhận. Trong các ví dụ dưới đây, doanh nghiệp chịu riêng phí ngân hàng nếu phát sinh; số ghi là “đã thanh toán” là tiền hoàn được xác nhận tới đúng người nhận, không bao gồm phí dịch vụ ngân hàng. Đây là giả định của ca, không phải kết luận áp cho mọi hợp đồng.

### 2.3. Không dùng một trường số tiền cho cả vòng đời

Nếu màn hình chỉ có `refund_amount` và nhân viên sửa nó từ 8,4 xuống 7,8 rồi xuống 5, không còn biết đó là thay đổi quyền được hoàn hay tiến độ chi. Cần ít nhất tách bản tính, quyết định và các giao dịch. Mỗi màn hình có thể tóm tắt gọn, nhưng thông tin gốc phải đủ để khôi phục diễn biến.

Một nhãn tốt là “Được duyệt: 7.800.000; đã thanh toán đối soát: 5.000.000; đang xử lý: 2.800.000; thời điểm dữ liệu: 12/12/2026 16:00 (giả lập)”. Một nhãn tệ là “Hoàn phí: 7.800.000 – thành công” ngay sau khi hệ thống nhận yêu cầu gửi lệnh.

## 3. Người có quyền nhận hoàn không mặc nhiên là người được bảo hiểm

Trong cùng hợp đồng có thể có bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng quyền lợi và người thực tế chuyển tiền. Bốn vai trò này có thể là một người hoặc khác nhau. Nhận diện đúng vai trò không chỉ phục vụ hiển thị tên, mà quyết định ai được yêu cầu hoàn, ai được nhận và ai chỉ được xem thông tin.

| Chủ thể | Vai trò cần xác minh trong khoản hoàn | Lỗi suy diễn cần tránh |
|---|---|---|
| Bên mua bảo hiểm | Quyền yêu cầu theo căn cứ hoàn, người ký, chỉ dẫn nhận tiền | Mọi tài khoản mang tên gần giống đều hợp lệ |
| Người được bảo hiểm | Đối tượng được bảo vệ và dữ kiện liên quan đến hiệu lực/quyền lợi | Luôn là người nhận hoàn phí |
| Người thụ hưởng bảo hiểm | Quyền nhận quyền lợi khi điều kiện thụ hưởng phát sinh | Tự động được nhận mọi khoản hoàn |
| Người chuyển tiền ban đầu | Nguồn giao dịch, đối tượng cần xác minh khi hoàn khoản nộp nhầm | Chỉ cần trùng số tiền là đủ quyền nhận |
| Người được ủy quyền | Phạm vi, thời hạn và hiệu lực ủy quyền | Được đổi tài khoản nhận hay nhận thay dù ủy quyền không bao gồm |
| Doanh nghiệp/ngân hàng chi hộ | Thực hiện và cung cấp bằng chứng theo đúng vai trò | Có thể tự thay người được nhận do lệnh cũ bị lỗi |

Một yêu cầu sửa tài khoản nhận tiền không phải là thay đổi nhỏ vô hại. Nếu lệnh trước còn chưa rõ kết quả, đổi tài khoản rồi trả lại ngay có thể làm cả hai tài khoản nhận tiền. Hồ sơ cần xác minh chủ thể, quyền yêu cầu, tài khoản đích và trạng thái của lệnh đang tồn tại trước khi phát hành lệnh mới.

Thông báo của MVI Life về phương thức giao dịch là một ví dụ thực tế: doanh nghiệp hướng dẫn khách hàng cập nhật thông tin tài khoản trên đơn yêu cầu thanh toán để nhận hoàn phí hoặc khoản chi trả, đồng thời mô tả một kênh nhận qua ngân hàng. Điều này minh họa rằng chỉ dẫn nhận tiền là dữ liệu nghiệp vụ cần quản lý; không chứng minh đăng ký tài khoản xong là tiền đã được trả. Không áp chính sách kênh của doanh nghiệp này cho toàn thị trường. [Thông báo chính thức của MVI Life](https://www.mvilife.com.vn/vi/Ve-chung-toi/Tin-tuc/ngung-giao-dich-tien-mat.html).

## 4. Ba vòng đời cần giữ độc lập

### 4.1. Vòng đời quyết định hoàn

Một yêu cầu có thể đi qua tiếp nhận, bổ sung, tính dự kiến, thẩm định, duyệt, điều chỉnh hoặc hủy phần chưa thực hiện. Đây là tiến trình xác định quyền và số được hoàn. Phiên bản đã duyệt phải giữ được bản tính và dữ kiện dùng lúc duyệt, thay vì trỏ tới một bảng tính luôn bị ghi đè.

Một hồ sơ bổ sung có thể làm số dự kiến thay đổi. Nó chỉ làm thay đổi số được phép chi khi đã có quyết định điều chỉnh hợp lệ. Nếu đang có lệnh chi, việc đổi quyết định phải đồng thời kiểm tra phần đã trả và phần đang bị cam kết; không hạ con số rồi giả sử lệnh cũ tự biến mất.

### 4.2. Vòng đời một lệnh chi

Lệnh có thể được tạo, kiểm soát, gửi, tiếp nhận, xử lý, thành công, từ chối hoặc xác nhận hủy. “Được tiếp nhận” nghĩa là đối tác đã nhận thông tin theo quy ước, không nhất thiết nghĩa là đã hoàn tất trả tiền. “Yêu cầu hủy đã gửi” cũng không phải “lệnh đã hủy”.

Thời gian chờ vượt ngưỡng vận hành chỉ mở một ngoại lệ cần tra soát; nó không tự tạo bằng chứng thất bại. Chỉ khi có kết quả đủ tin cậy xác nhận không còn khả năng thực hiện lệnh cũ mới giải phóng quyền chi cho lần khác. Định nghĩa này phải phù hợp với khả năng và cam kết của từng kênh, không chỉ dựa vào thời gian hết chờ của phần mềm nội bộ.

### 4.3. Vòng đời tiền thực tế

Các sự kiện tiền bao gồm kết quả trả thành công, khoản trả lại sau đó, điều chỉnh đối soát và khoản thu hồi thực nhận. Mỗi sự kiện có danh tính riêng, liên kết tới giao dịch trước và bằng chứng. Một lần trả thành công có thể vẫn là sự kiện lịch sử thật dù sau đó một phần tiền quay lại.

Không xóa giao dịch thành công để làm báo cáo ròng “đẹp”. Phải thể hiện thanh toán thành công gộp, tiền quay lại và kết quả ròng. Cũng không ghi tiền quay lại chỉ vì khách báo “chưa nhận”; đó là đầu vào mở tra soát, cần được xác minh ở lớp thanh toán.

### 4.4. Sơ đồ quyết định theo bằng chứng

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu hoàn"] --> B["Định danh căn cứ và người có quyền nhận"]
    B --> C["Tính số hoàn dự kiến có phiên bản"]
    C --> D{"Đủ điều kiện duyệt?"}
    D -- Chưa --> E["Bổ sung hoặc từ chối có lý do"]
    D -- Có --> F["Chốt quyết định được duyệt"]
    F --> G["Kiểm tra phần đã trả và quyền chi còn lại"]
    G --> H["Giữ quyền cho lệnh chi cụ thể"]
    H --> I["Gửi lệnh theo đúng chỉ dẫn"]
    I --> J{"Kết quả đáng tin cậy?"}
    J -- Chưa rõ --> K["Tra soát và giữ quyền chi"]
    K --> J
    J -- Thành công --> L["Đối soát đúng tiền đúng đích"]
    J -- Từ chối hoặc hủy cuối --> M["Giải phóng quyền khi đủ bằng chứng"]
    M --> G
    L --> N["Cập nhật số đã thanh toán và phần còn lại"]
    N --> O{"Có tiền quay lại sau chi?"}
    O -- Có --> P["Ghi sự kiện quay lại và mở lại phần cần xử lý"]
    P --> G
    O -- Không --> Q["Đóng phần nghĩa vụ đã hoàn tất"]
```

Sơ đồ không buộc mọi kênh có cùng tên trạng thái. Điểm cần đặc tả là **sự kiện nào đủ sức làm thay đổi số tiền nào**. Ví dụ, trạng thái nội bộ “đã gửi” chỉ tăng phần đang xử lý, chưa tăng số thực trả; khoản quay lại có đối soát làm giảm số thực trả ròng nhưng không tự hủy quyết định hoàn.

## 5. Bộ dữ liệu tối thiểu để truy vết từng đồng tiền

Một thiết kế chỉ lưu mã hợp đồng và số tiền sẽ không giải thích được nhiều đợt chi, thay đổi quyết định hoặc nhiều kênh cùng nhận hồ sơ. BA cần chỉ ra khóa liên kết ở cấp nghĩa vụ, quyết định, dòng được hoàn, lệnh chi và sự kiện thanh toán.

| Nhóm thông tin | Nội dung cần có | Câu hỏi kiểm soát |
|---|---|---|
| Nghĩa vụ hoàn | Mã nghĩa vụ, căn cứ, phạm vi hợp đồng/sản phẩm, tiền tệ | Hai yêu cầu có cùng một quyền được hoàn không? |
| Người nhận | Danh tính, vai trò, căn cứ nhận, chỉ dẫn tài khoản đã kiểm tra | Tiền đi đúng người có quyền nhận chưa? |
| Phiên bản tính | Đầu vào, ngày chốt, điều khoản, số gộp và điều chỉnh | Vì sao dự kiến khác quyết định? |
| Quyết định | Phiên bản, người/thời điểm duyệt, số được trả, hiệu lực, giới hạn thực hiện | Lệnh nào đang dùng quyết định nào? |
| Dòng hoàn | Khoản phí/nguồn tiền được hoàn, phần đã xử lý, phân bổ liên quan | Có dùng cùng một nguồn cho hai khoản hoàn? |
| Lệnh chi | Mã duy nhất, số tiền, đích nhận, phiên bản duyệt, người kiểm soát, quan hệ thay thế | Có lệnh khác còn hiệu lực cho cùng phần tiền không? |
| Sự kiện đối tác | Mã sự kiện, mã giao dịch, nội dung gốc, thời điểm nhận và hiệu lực | Là tin trùng hay giao dịch tiền độc lập? |
| Bằng chứng tiền | Tham chiếu ngân hàng, kết quả theo kênh, ghi nợ/ghi có liên quan, kết quả tra soát | Mức chứng minh đã đủ để kết luận thanh toán chưa? |
| Khoản quay lại | Mã riêng, giao dịch gốc, số tiền, lý do, bằng chứng đã nhận lại | Có đang trừ hai lần cùng một khoản quay lại? |
| Đối soát và thông báo | Mốc dữ liệu, trạng thái khớp, ngoại lệ, nội dung đã gửi khách | Thông báo có vượt quá bằng chứng không? |

Số tài khoản đầy đủ và chứng từ có thông tin cá nhân cần được phân quyền, che bớt khi hiển thị và chỉ chuyển cho bộ phận cần dùng. Nhật ký phải đủ truy vết nhưng không có nghĩa mọi nhân viên đều được xem toàn bộ chứng từ hoặc dữ liệu của người thụ hưởng. Thông tin người nhận dùng cho việc xác minh không nên bị sao chép vào mọi báo cáo vận hành.

Đối với bằng chứng điện tử, ghi nhận người cung cấp, nguồn, thời điểm và khả năng đối chiếu lại. Một ảnh chụp màn hình có thể hữu ích để mở tra soát nhưng không thay toàn bộ chuỗi chứng minh. Quy định thanh toán có yêu cầu về quản lý, tính toàn vẹn chứng từ và xử lý sai sót; mô hình phân loại bằng chứng trong bài là cách áp dụng phân tích, không phải một danh mục pháp lý tự tạo. [Quy định thanh toán không dùng tiền mặt, Điều 4–6](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf#page=5).

## 6. Công thức theo dõi: vừa không trả thiếu, vừa không cam kết trùng

### 6.1. Định nghĩa thống nhất trong cùng tiền tệ và phạm vi

Xét một nghĩa vụ hoàn với một phiên bản quyết định hiện hành:

- `A`: tổng số được duyệt phải thanh toán cho người nhận sau những điều chỉnh đã có căn cứ, không gồm phí ngân hàng doanh nghiệp chịu riêng.
- `G`: tổng tiền của những giao dịch trả thành công đã được xác minh, tính theo từng giao dịch tiền duy nhất; không cộng lại bản tin lặp.
- `R`: tổng phần tiền đã quay lại doanh nghiệp và được xác minh, liên kết tới các giao dịch thuộc `G`.
- `N = G - R`: số đã thanh toán ròng còn hiệu lực cho nghĩa vụ này.
- `F`: số tiền đang dành cho các lệnh còn hiệu lực nhưng chưa có kết quả cuối đáng tin cậy; mỗi phần quyền chi chỉ tính một lần.
- `B = A - N - F`: số dư quyền chi có dấu, dùng phát hiện việc cam kết vượt quyết định.

Khi `B >= 0`, số tối đa có thể xét tạo lệnh mới là `B`, còn phải vượt các điều kiện hồ sơ, người nhận và nguồn tiền. Khi `B < 0`, không tạo thêm lệnh; phần vượt cam kết là `-B` và cần xử lý ngoại lệ. Không ép `B` về 0 rồi giấu mất dấu hiệu trả vượt hoặc lệnh đang vượt số được duyệt.

Một đại lượng khác là `U = A - N`, nghĩa vụ chưa được thực hiện ròng. Nếu `U > 0` và `F > 0`, chưa thể gọi toàn bộ `U` là tiền sẵn sàng chi lần nữa. Ví dụ, được duyệt 7,8 triệu, đã trả 5 triệu, đang chuyển 2,8 triệu thì `U=2,8 triệu` nhưng `B=0`: có phần chưa hoàn tất, không có quyền tạo thêm 2,8 triệu.

### 6.2. Bảng kiểm tra các trạng thái đơn giản

Các dòng dưới đây độc lập, cùng giả định `A = 7.800.000 đồng`:

| Tình trạng | G | R | N | F | B | Cách đọc |
|---|---:|---:|---:|---:|---:|---|
| Chưa tạo lệnh | 0 | 0 | 0 | 0 | 7.800.000 | Chưa trả, còn quyền xét chi |
| Một lệnh đang xử lý | 0 | 0 | 0 | 7.800.000 | 0 | Chưa chứng minh đã trả; không lập lại |
| Đã trả một phần | 5.000.000 | 0 | 5.000.000 | 0 | 2.800.000 | Còn 2,8 triệu có thể xét chi |
| Đã trả một phần, còn một lệnh chờ | 5.000.000 | 0 | 5.000.000 | 2.800.000 | 0 | Đang hoàn tất phần còn lại |
| Đã trả đủ, chưa có quay lại | 7.800.000 | 0 | 7.800.000 | 0 | 0 | Hết phần còn phải trả theo quyết định này |
| Đã trả đủ rồi quay lại 1 triệu | 7.800.000 | 1.000.000 | 6.800.000 | 0 | 1.000.000 | Mở lại 1 triệu cần xử lý |
| Lỡ thêm lệnh 500 nghìn sau khi trả đủ | 7.800.000 | 0 | 7.800.000 | 500.000 | -500.000 | Vượt cam kết, phải chặn và xử lý |

Tổng mệnh giá mọi lệnh trong lịch sử không xuất hiện trong công thức `N`. Cũng không cộng phần giữ quyền `F` vào `G`; một phần tiền không được đồng thời là “đang chuyển” và “đã thanh toán” trong cùng ảnh chụp số liệu. Khi giao dịch thành công được chấp nhận, hệ thống chuyển quyền từ phần đang xử lý sang phần đã trả bằng một thay đổi nhất quán.

### 6.3. Tiền quay lại và tiền thu hồi không được gán tùy ý

Nếu ngân hàng ghi có 1 triệu cho doanh nghiệp nhưng chưa xác định từ khoản chi nào, đó là tiền đến chờ nhận diện; chưa được tự giảm `N` của một khách bất kỳ. Cần đối chiếu tham chiếu, số tiền, thời gian và kết quả tra soát. Khi xác minh đúng giao dịch hoàn gốc, mới ghi sự kiện quay lại cho nghĩa vụ tương ứng.

Nếu nhận lại tiền do doanh nghiệp đã trả thừa, việc giảm `N` chỉ phản ánh thực tế tiền quay lại. Có được chi lại hay không phụ thuộc `A` và quyết định đang hiệu lực. Không cứ có tiền quay lại là hệ thống phải phát hành lại. Khoản phải thu hồi do trả thừa và nghĩa vụ hoàn còn lại cần được trình bày riêng, đúng căn cứ xử lý.

### 6.4. Điều chỉnh giảm quyết định sau khi đã thanh toán

Giả sử `A` ban đầu 7,8 triệu và đã thực trả đủ. Quyết định mới hợp lệ xác định số phải trả chỉ là 7,2 triệu. Lúc này `N=7,8 triệu`, `F=0`, `B=-0,6 triệu`; không sửa lịch sử thành “đã trả 7,2 triệu”. Cần xử lý phần trả vượt 600.000 theo thẩm quyền, căn cứ và quy trình thu hồi phù hợp; chưa được giả định khách đã trả lại.

Ngược lại, nếu số duyệt được tăng lên 8,1 triệu thì phần còn phải thực hiện là 300.000 khi không còn lệnh chờ. Không tính lại từ 0 và trả đủ 8,1 triệu lần nữa. Quyết định điều chỉnh phải liên kết bản trước, chỉ rõ tác động đến phần chưa thực hiện và giữ nguyên mọi sự kiện tiền có thật.

## 7. Sự kiện nào đủ để gọi là “đã thanh toán”?

### 7.1. Chốt quy tắc theo kênh trước khi xây màn hình

Một số kênh có thông báo tách rời giữa tiếp nhận, ghi nợ tài khoản nguồn, hoàn tất chuyển và tiền trả lại. BA phải hỏi đối tác cụ thể: trường nào là mã giao dịch tiền duy nhất; trạng thái nào có nghĩa cuối; xác nhận cuối chứng minh tới mức nào; nguồn nào giải quyết xung đột; kênh có thông báo điều chỉnh hoặc trả lại đến sau không.

Trong ca của bài, “đã thanh toán” đòi hỏi có kết quả đối tác được chấp nhận là hoàn tất tới đúng người nhận và đối soát khớp giao dịch, số tiền, tiền tệ, tài khoản đích. Một dòng ghi nợ nguồn nhưng kết quả đích chưa rõ vẫn là ngoại lệ đang chuyển/tra soát. Với kênh trả tiền mặt qua ngân hàng, cần bằng chứng chi thực tế theo cơ chế kênh, không chỉ giấy đăng ký nhận.

Không buộc mọi kênh phải có một loại chứng từ không thể cung cấp. Điều cần thống nhất là tiêu chuẩn bằng chứng đủ tin cậy, ai quyết định khi nguồn xung đột và cách thể hiện giới hạn xác minh. Nếu chỉ biết “đã chuyển theo xác nhận đối tác” nhưng khách phản ánh chưa nhận, tiếp tục mở tra soát; không kết luận khiếu nại sai chỉ vì một trạng thái màu xanh.

### 7.2. Ma trận hành động theo bằng chứng

| Bằng chứng mới | Cập nhật được phép | Việc chưa được làm |
|---|---|---|
| Yêu cầu gửi lệnh được hệ thống nội bộ chấp nhận | Ghi lệnh và giữ phần quyền chi | Tăng `G`, báo khách đã nhận |
| Đối tác xác nhận tiếp nhận | Cập nhật tiến độ lệnh, giữ `F` | Coi là kết quả cuối nếu quy ước không nói vậy |
| Hết thời gian chờ phản hồi | Mở ngoại lệ và tra soát | Giải phóng `F` chỉ vì hết giờ chờ |
| Thành công cuối, khớp đúng giao dịch/đích/số tiền | Chuyển số tương ứng từ `F` sang `G` | Cộng thêm lần nữa khi nhập sao kê |
| Từ chối cuối, xác nhận không còn thực hiện lệnh | Giải phóng phần `F` tương ứng | Xóa dấu vết lần thử hoặc đổi `A` |
| Khách gửi ảnh tài khoản chưa có tiền | Bổ sung bằng chứng khiếu nại và yêu cầu kiểm tra | Tự giảm `G` hoặc trả ngay lần hai |
| Có khoản quay lại đã xác minh | Tăng `R`, tính lại `N`, mở việc xử lý số dư | Xóa giao dịch trả ban đầu |
| Hai nguồn đưa kết quả trái nhau | Gắn cờ, giữ dữ liệu gốc và giao chủ trì tra soát | Chọn nguồn đến sau làm đúng mặc định |

Nguồn giao dịch và nguồn kế toán có thể xác nhận ở các thời điểm khác nhau. Khi báo cáo, phân biệt kết quả nghiệp vụ có căn cứ với trạng thái hạch toán/khớp sổ. “Đã trả nhưng chờ khớp sổ” không giống “chưa rõ trả được hay chưa”. Nếu chưa đủ tiêu chuẩn công nhận, không đưa số tiền vào `G` chỉ để cho hai báo cáo bằng nhau.

## 8. Ví dụ hoàn chỉnh: duyệt 7,8 triệu nhưng từng lúc khách chỉ nhận một phần

### 8.1. Dữ kiện và giả định đã chốt

Tất cả dữ kiện sau là giả lập, dùng riêng cho ca chính:

| Nội dung | Giá trị |
|---|---|
| Hợp đồng | HD-790; sản phẩm minh họa S-29; tiền tệ VND |
| Bên mua | Bà Linh; quyền yêu cầu và quyền nhận khoản hoàn đã được xác minh |
| Người được bảo hiểm | Ông Minh; không phải người nhận khoản hoàn trong ca |
| Người thụ hưởng quyền lợi | Chị Mai; không vì vai trò này mà được nhận khoản hoàn |
| Nghĩa vụ hoàn | HP-790, một nghĩa vụ duy nhất cho căn cứ đã được chấp thuận |
| Bản tính dự kiến T1 | 8.400.000 đồng, còn chờ kiểm tra một điều chỉnh |
| Quyết định D1 | Duyệt 7.800.000 đồng sau điều chỉnh hợp lệ giả lập 600.000 đồng |
| Ngày quyết định | 12/12/2026, lưu riêng với ngày hiệu lực chấm dứt đã duyệt |
| Tài khoản nhận | Tài khoản đã xác minh thuộc bà Linh, hiển thị đuôi 7901 |
| Kênh | Chuyển khoản qua đối tác, có mã giao dịch duy nhất và kết quả cuối để đối soát |
| Phí ngân hàng | Doanh nghiệp chịu riêng, không trừ vào 7.800.000 đồng |
| Điều kiện chi từng phần | Được phép theo quyết định/quy trình giả lập và đã thông báo phù hợp |

Ca không dùng công thức hoàn theo ngày và không khẳng định khoản điều chỉnh 600.000 là loại chi phí được mọi sản phẩm cho phép. Nó chỉ minh họa cách truy vết sau khi bộ phận có thẩm quyền đã xác lập căn cứ, thành phần và số phải thực hiện. Bộ hồ sơ lưu được cách tính 8,4 triệu, lý do chuyển thành 7,8 triệu và người duyệt D1.

### 8.2. Diễn biến có đối chiếu số dư

Đơn vị bảng sau là triệu đồng; mọi dòng thể hiện ảnh chụp sau sự kiện tương ứng, cùng `A=7,8`:

| Mốc | Sự kiện vừa được xác minh | G | R | N | F | B |
|---|---|---:|---:|---:|---:|---:|
| 1 | D1 được duyệt, chưa tạo lệnh | 0 | 0 | 0 | 0 | 7,8 |
| 2 | Tạo và giữ quyền cho lệnh L1=5,0 và L2=2,8 | 0 | 0 | 0 | 7,8 | 0 |
| 3 | L1 hoàn tất, đối soát đúng; L2 chưa rõ | 5,0 | 0 | 5,0 | 2,8 | 0 |
| 4 | Nhận lặp thông báo thành công L1 | 5,0 | 0 | 5,0 | 2,8 | 0 |
| 5 | Tra soát xác nhận L2 từ chối cuối, không còn thực hiện | 5,0 | 0 | 5,0 | 0 | 2,8 |
| 6 | Tạo L3=2,8 thay L2, có liên kết và giữ quyền | 5,0 | 0 | 5,0 | 2,8 | 0 |
| 7 | L3 hoàn tất, khớp đúng tiền và đích | 7,8 | 0 | 7,8 | 0 | 0 |
| 8 | Xác minh 1,0 từ L3 đã quay lại doanh nghiệp | 7,8 | 1,0 | 6,8 | 0 | 1,0 |
| 9 | Đủ điều kiện chi lại phần quay lại, tạo L4=1,0 | 7,8 | 1,0 | 6,8 | 1,0 | 0 |
| 10 | L4 thành công, đối soát hoàn tất | 8,8 | 1,0 | 7,8 | 0 | 0 |

Ở mốc 3, khách đúng khi nói mới nhận 5 triệu. Doanh nghiệp cũng chưa trả thiếu một cách đã xác định cho phần 2,8 triệu vì phần đó đang tra soát, nhưng không được trả lời “đã hoàn đủ 7,8 triệu”. Câu đúng là đã xác nhận thanh toán 5 triệu, một giao dịch 2,8 triệu đang chờ kết quả cuối, chưa có lệnh thay thế.

Ở mốc 4, số tiền không đổi vì đó là bản tin lặp về cùng giao dịch L1. Ở mốc 5, giải phóng quyền sau bằng chứng từ chối cuối; không giải phóng từ mốc 3 chỉ vì khách chưa nhận. Ở mốc 6, L3 không phải nghĩa vụ hoàn mới mà là lệnh thay thế phần chưa trả của HP-790.

Ở mốc 8, giao dịch thành công ban đầu vẫn tồn tại, đồng thời có giao dịch quay lại 1 triệu. Tùy kênh, việc quay lại một phần phải có bằng chứng phù hợp; ca giả định đối tác và ngân hàng đã xác minh được đúng 1 triệu thuộc L3. Không suy ra từ một tin báo chưa đối soát. Sau mốc 10, tổng trả thành công gộp là 8,8 triệu nhưng ròng là 7,8 triệu, đúng D1.

### 8.3. Ba quyết định thiết kế và lý do

**Quyết định 1: Chốt số duyệt theo phiên bản D1 thay vì dùng bản tính T1 đang thay đổi.** Nhờ vậy, người kiểm soát biết lệnh được phép chi 7,8 chứ không phải 8,4 triệu. Mọi điều chỉnh sau cần phiên bản quyết định mới, tránh việc hồ sơ bổ sung vô tình đổi số tiền của lệnh đang xử lý.

**Quyết định 2: Giữ quyền chi theo từng phần và từng lệnh còn hiệu lực.** Khi L2 chưa rõ, phần 2,8 triệu không được cấp cho lệnh khác. Cách này giải quyết rủi ro hai nhân viên hoặc hai kênh cùng trả một phần nghĩa vụ, thay vì trông chờ họ nhìn thấy màn hình của nhau.

**Quyết định 3: Lưu riêng tiền trả thành công và tiền quay lại.** Nếu chỉ ghi đè số đã trả còn 6,8 triệu, không giải thích được sao kê có lần trả 7,8 triệu. Nếu chỉ cộng mọi thành công thành 8,8 triệu, lại kết luận nhầm đã trả thừa sau L4. Hai luồng sự kiện cho phép giải thích cả lịch sử và nghĩa vụ ròng.

### 8.4. Ba nhánh ngoại lệ độc lập

Các nhánh sau thay thế dữ kiện ở điểm được nêu, không cộng thêm vào ca chính hoặc cộng lẫn với nhau:

1. **L2 chưa có kết quả cuối nhưng bà Linh yêu cầu đổi tài khoản:** tại mốc 3, giữ `F=2,8`; xác minh yêu cầu đổi và mở xử lý lệnh cũ. Chưa tạo L3 cho tài khoản mới. Nếu sau đó lệnh cũ được xác nhận thành công thì phần đó đã được thực hiện; nếu xác nhận hủy/từ chối cuối mới xét lệnh thay thế.
2. **Sau mốc 7 phát hiện phải tăng quyết định lên 8,1 triệu:** khi D2 hợp lệ đã được duyệt và không có tiền quay lại hay lệnh chờ, `N=7,8`, `F=0`, `B=0,3`. Chỉ xem xét trả bổ sung 300.000, không trả 8,1 triệu lần nữa và không quay về bản tính T1.
3. **Sau mốc 7 quyết định hợp lệ mới giảm số phải trả còn 7,2 triệu:** không có tiền quay lại trong nhánh này; `B=-0,6`. Chặn chi mới, mở xử lý trả vượt 600.000 theo thẩm quyền. Không tự tạo dòng thu hồi thành công hoặc cấn sang hợp đồng khác chưa có căn cứ.

### 8.5. Bản ghi bàn giao kết quả

```text
Nghia_vu: HP-790
Quyet_dinh_hien_hanh: D1
Duoc_duyet_VND: 7.800.000
Thanh_toan_thanh_cong_gop_VND: 8.800.000
Tien_quay_lai_da_xac_minh_VND: 1.000.000
Da_thanh_toan_rong_VND: 7.800.000
Lenh_con_hieu_luc_chua_ro_ket_qua_VND: 0
So_du_quyen_chi_VND: 0
Ket_luan: Hoan_tat_nghia_vu_theo_D1
Dau_vet: L1 thanh_cong; L2 tu_choi_cuoi; L3 thanh_cong;
         su_kien_quay_lai lien_ket_L3; L4 thanh_cong
Nguoi_nhan: Da_xac_minh_theo_ho_so; hien_thi_tai_khoan_da_che
Moc_du_lieu: Moc_10_cua_ca_chinh
Ngoai_le_con_mo: Khong
```

Bản ghi trên là cấu trúc nghiệp vụ minh họa, không phải định dạng tích hợp phải dùng. Người bàn giao cần kèm mã tham chiếu tới chứng từ được phân quyền, không đính kèm hàng loạt dữ liệu tài khoản trong báo cáo phổ thông.

## 9. Hồ sơ bổ sung, yêu cầu trùng và xử lý đồng thời

### 9.1. Bổ sung thông tin không tự sinh quyền được hoàn thứ hai

Một khách gửi cùng yêu cầu qua ứng dụng và chi nhánh. Mã tiếp nhận có thể khác nhau, nhưng nếu cùng căn cứ, cùng phạm vi phí và cùng lần quyết định thì cần liên kết về một nghĩa vụ hoàn. Không chỉ so trùng mã hồ sơ, vì mã được tạo ở mỗi kênh có thể khác; cũng không chỉ so số tiền, vì hai nghĩa vụ độc lập có thể tình cờ bằng nhau.

Khóa nhận diện nghiệp vụ nên xét hợp đồng, căn cứ hoàn, kỳ/phần phí, đối tượng nhận và sự kiện phát sinh. Kết quả nghi trùng cần kiểm tra chứ không tự xóa hồ sơ. Một yêu cầu thứ hai có thể là sửa tài khoản, bổ sung chứng từ hoặc khiếu nại khoản trước chưa nhận, không phải lệnh trả thêm.

Nếu tài liệu bổ sung chứng minh có thêm 300.000 được hoàn, giữ hồ sơ bổ sung liên kết nghĩa vụ cũ và tạo quyết định điều chỉnh có thẩm quyền. Phần đã thanh toán theo quyết định trước được kế thừa đúng phạm vi. Không lập nghĩa vụ mới toàn bộ 8,1 triệu chỉ vì người xử lý chọn nút “tạo hồ sơ mới”.

### 9.2. Hai nhân viên cùng bấm “thanh toán phần còn lại”

Giả sử `B=2,8 triệu`. Nhân viên A và B cùng đọc màn hình ở thời điểm trước khi ai giữ quyền. Cả hai đều thấy 2,8 triệu không có nghĩa cả hai được tạo lệnh. Điều kiện cấp quyền chi và tạo lệnh phải được kiểm tra nhất quán tại điểm ghi nhận quyết định thực hiện; chỉ một lệnh hợp lệ giữ được phần đó.

Yêu cầu nghiệp vụ không nhất thiết chỉ định cơ sở dữ liệu hay khóa kỹ thuật cụ thể. Nó phải khẳng định bất biến: tổng phần đã trả ròng và phần đang cam kết không vượt số được duyệt, trừ ngoại lệ trả vượt phải được phát hiện và xử lý rõ. Khi lần gửi mất phản hồi, tra cứu theo danh tính lệnh trước; không tự tạo danh tính giao dịch khác rồi gọi là thử lại an toàn.

### 9.3. Gửi lại thông tin khác tạo thêm lệnh mới

Nếu hệ thống gửi lại cùng một yêu cầu vì lỗi đường truyền, cần cơ chế để đối tác nhận biết đó là cùng ý định thanh toán. Nếu lệnh trước đã bị từ chối cuối và phát hành lệnh thay thế, lệnh mới có danh tính riêng và quan hệ thay thế. BA phải phân biệt hai trường hợp, không dùng một cờ “retry” cho cả hai.

Khi nhập kết quả, phải phân biệt danh tính bản tin với danh tính giao dịch tiền. Một ngân hàng có thể gửi nhiều thông báo cho cùng một giao dịch; ngược lại, hai giao dịch tiền thật có thể có số tiền giống nhau. Quy tắc chống trùng phải được kiểm chứng bằng các tình huống này trước khi đưa vào vận hành.

## 10. Không suy diễn hiệu lực hợp đồng và hạn mức từ trạng thái hoàn tiền

### 10.1. Ba thời điểm không thay thế nhau

Cần lưu ngày hiệu lực của thay đổi/chấm dứt hợp đồng theo căn cứ đã duyệt, ngày quyết định hoàn và ngày thanh toán. Ba ngày có thể khác nhau. Chưa chuyển được tiền hoàn không tự làm hợp đồng tiếp tục bảo vệ; đã chuyển tiền hoàn cũng không tự tạo một ngày chấm dứt khác với quyết định và căn cứ áp dụng.

Đối với hồ sơ quyền lợi, bắt đầu từ ngày sự kiện và phiên bản hợp đồng có hiệu lực khi sự kiện xảy ra. Sau đó xét phạm vi bảo hiểm, loại trừ, mức khấu trừ, giới hạn, số đã dùng và dữ kiện của hồ sơ. Tác động của hủy bỏ hoặc chấm dứt có thể khác nhau theo căn cứ; không dùng một quy tắc “sự kiện trước ngày chuyển tiền thì luôn được trả”.

Nếu việc giải quyết quyền lợi ảnh hưởng đến số được hoàn theo điều khoản, cần một đường phối hợp kiểm soát trước khi chi hoặc trước khi điều chỉnh quyết định. Ngược lại, sự kiện thanh toán hoàn phí chỉ cung cấp dữ liệu tiền; nó không được tự động bác hồ sơ quyền lợi do bộ phận khác đang xác minh.

### 10.2. Ví dụ hạn mức độc lập với tiền hoàn

Xét riêng một ví dụ giả lập, không cộng tiền vào HP-790: sự kiện bảo hiểm xảy ra ngày 10/12; quyết định chấm dứt có hiệu lực từ 00:00 ngày 12/12, theo căn cứ cụ thể không làm mất việc xem xét sự kiện trước đó. Phiên bản V2 có hiệu lực tại ngày 10/12 quy định hạn mức chung năm 100 triệu. Đã chi 30 triệu và đang giữ 20 triệu hợp lệ cho một hồ sơ độc lập khác, nên phần còn có thể xét cho hồ sơ mới là 50 triệu.

Giả sử chi phí đủ điều kiện của hồ sơ mới là 60 triệu, khấu trừ áp dụng đúng một lần là 5 triệu, không có đồng chi trả hay giới hạn con khác. Số xét sau khấu trừ là 55 triệu, nhưng phần có thể cấp trong điều kiện hạn mức đang quản lý chỉ là `min(55, 50)=50 triệu`. Phần giữ 20 triệu của hồ sơ kia phải được phân biệt với tiền đã chi, không báo tổng đã trả là 50 triệu.

Hồ sơ bổ sung hóa đơn cho cùng sự kiện không được cấp lại 50 triệu như một hồ sơ hoàn toàn mới. Hồ sơ nghi trùng phải được liên kết, xác minh phạm vi chi phí và kiểm soát số đã dùng/đang giữ theo đúng sản phẩm. Việc doanh nghiệp đã trả xong một khoản hoàn phí không tự giải phóng 30 triệu đã chi hoặc 20 triệu đang giữ của hạn mức chung. Muốn đổi các khoản đó phải có quyết định và sự kiện nghiệp vụ tương ứng.

### 10.3. Bàn giao đúng nhưng không lộ quá mức dữ liệu

Nhóm hoàn phí cung cấp mã quyết định, ngày hiệu lực liên quan, phạm vi khoản hoàn, số đã trả và ngoại lệ mở. Nhóm quyền lợi cung cấp kết quả có thẩm quyền về ảnh hưởng đến căn cứ/số hoàn nếu sản phẩm quy định. Không gửi toàn bộ hồ sơ sức khỏe cho kế toán chỉ để họ đối soát chuyển khoản. Liên kết tới hồ sơ được phân quyền thường phù hợp hơn sao chép nội dung nhạy cảm vào bảng hoàn tiền.

## 11. Báo cáo và thông báo khách hàng theo đúng nghĩa của số liệu

### 11.1. Báo cáo tại một mốc dữ liệu rõ ràng

Báo cáo cần ghi thời điểm chốt dữ liệu và thời điểm sự kiện có hiệu lực. Một giao dịch thành công cuối ngày nhưng tệp đối soát đến sáng hôm sau không được xử lý bằng cách sửa im lặng báo cáo đã phát hành. Cần có cách cập nhật, phiên bản hoặc điều chỉnh để người sử dụng hiểu vì sao hai mốc cho số khác nhau.

Bốn chỉ tiêu thường cần tách là tổng số được duyệt hiện hành, số đã thực hiện ròng, số đang xử lý và số dư quyền chi. Khi cộng toàn danh mục, tách tiền tệ và đối tượng; không cộng VND với ngoại tệ hoặc bù âm của khách A vào số còn phải trả khách B để làm nhỏ danh sách ngoại lệ.

Đối với danh sách vận hành, nên bổ sung tuổi hồ sơ theo mốc phù hợp, ngày dự kiến hành động tiếp theo, chủ trì và lý do chờ. Hồ sơ “đủ số nhưng sai người nhận” không được đóng chỉ vì số dư bằng 0. Hồ sơ `B<0` phải hiện rõ trả vượt/cam kết vượt, không bị hòa trong chỉ tiêu tổng phần còn phải chi.

### 11.2. Ba thông báo minh họa cho cùng ca

- **Sau duyệt, chưa chi:** “Khoản hoàn của hồ sơ HP-790 được duyệt 7.800.000 đồng theo quyết định D1. Việc thanh toán chưa hoàn tất. Thông tin tài khoản nhận đã được xác minh theo hồ sơ.”
- **Tại mốc 3:** “Đã xác nhận thanh toán 5.000.000 đồng. Giao dịch 2.800.000 đồng còn lại đang được tra soát kết quả; chưa có giao dịch thanh toán thay thế. Bộ phận phụ trách sẽ cập nhật theo mốc xử lý đã thông báo.”
- **Sau mốc 10:** “Khoản hoàn 7.800.000 đồng theo D1 đã hoàn tất đối soát. Lịch sử có một phần tiền quay lại 1.000.000 đồng và đã được thanh toán lại; đây không phải khoản hoàn bổ sung ngoài D1.”

Không hứa một thời hạn nhận tiền không được căn cứ bởi quy trình, điều khoản và khả năng kênh. Cũng không dùng mẫu “giao dịch thành công” nếu bằng chứng chỉ mới chứng minh gửi thành công yêu cầu. Khi thông báo đến khách, dùng mã hồ sơ và tài khoản đã che; không đưa thông tin của người khác hoặc toàn bộ đường đi chứng từ nội bộ.

## 12. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây mô tả kết quả nghiệp vụ cần kiểm thử, không yêu cầu một thiết kế phần mềm cụ thể:

1. **Dự tính chưa phải quyền chi.** Given chỉ có bản tính T1=8,4 triệu; when người dùng tạo lệnh; then từ chối do chưa có quyết định hợp lệ, không chuyển tiền và không tăng số đã trả.
2. **Lệnh dùng đúng phiên bản.** Given D1=7,8 triệu đang hiệu lực; when lập lệnh từ màn hình cũ còn hiển thị T1; then kiểm tra lại D1, không cho dùng 8,4 triệu và lưu căn cứ từ chối/cập nhật.
3. **Hai người cùng thao tác.** Given `B=2,8 triệu`; when hai nhân viên đồng thời yêu cầu giữ toàn bộ phần còn lại; then không hình thành hai quyền chi độc lập cùng 2,8 triệu.
4. **Chưa rõ kết quả.** Given một lệnh 2,8 triệu mất phản hồi; when vượt ngưỡng chờ; then mở tra soát, giữ phần quyền chi, không phát hành lệnh thay thế tự động.
5. **Thành công đúng một lần.** Given L1=5 triệu đã được công nhận; when nhận lại thông báo hoặc nhập sao kê chứa cùng giao dịch; then `G` vẫn 5 triệu, chỉ bổ sung bằng chứng nếu cần.
6. **Thành công phải đúng đích.** Given có ghi nợ 5 triệu nhưng thông tin người nhận hoặc kết quả đích không khớp; when đối soát; then mở ngoại lệ, không đóng nghĩa vụ với kết luận đúng người nhận.
7. **Từ chối cuối.** Given bằng chứng có thẩm quyền xác nhận L2 không còn thực hiện; when chấp nhận kết quả; then giải phóng đúng 2,8 triệu, lưu lịch sử và cho phép xét lệnh thay thế theo điều kiện còn lại.
8. **Tiền quay lại.** Given đã trả đủ 7,8 triệu; when xác minh khoản quay lại 1 triệu thuộc L3; then giữ `G=7,8`, ghi `R=1`, tính `N=6,8`, không xóa L3.
9. **Đổi tài khoản khi lệnh còn sống.** Given L2 còn chưa rõ; when nhận yêu cầu tài khoản mới; then xác minh chỉ dẫn nhưng chưa trả lại cùng phần tiền cho đến khi giải quyết được lệnh cũ.
10. **Điều chỉnh quyết định.** Given `N=7,8`, `F=0`; when D2 hợp lệ tăng `A` lên 8,1; then phần xét chi mới tối đa 0,3, không đặt lại lịch sử trả về 0.
11. **Yêu cầu bổ sung và nghi trùng.** Given hai kênh tiếp nhận cùng căn cứ/phần phí; when nhận diện hồ sơ; then liên kết hoặc đưa kiểm tra nghi trùng, không tự tạo hai nghĩa vụ được trả độc lập.
12. **Đóng và mở lại có dấu vết.** Given nghĩa vụ đã đóng đúng D1; when có tiền quay lại được xác minh; then mở việc xử lý phần ảnh hưởng, giữ bản kết luận cũ và cho thấy lý do thay đổi, không sửa im lặng.
13. **Không đồng nhất với hiệu lực.** Given ngày hiệu lực chấm dứt khác ngày thanh toán; when cập nhật kết quả tiền; then không ghi đè ngày hiệu lực hoặc tự bác hồ sơ sự kiện trước đó.
14. **Chỉ tiêu phản ánh giới hạn.** Given `B<0` hoặc chưa xác minh đúng người nhận; when lập báo cáo; then hiển thị ngoại lệ và chủ trì, không dùng tổng số bằng 0 để đóng sạch hồ sơ.

## 13. Lỗi thường gặp và cách sửa

| Lỗi phân tích/vận hành | Hậu quả cụ thể | Cách sửa |
|---|---|---|
| Hiển thị kết quả dự tính là số chắc chắn khách sẽ nhận | Khách được thông báo số chưa qua kiểm tra căn cứ/điều chỉnh | Gắn nhãn dự tính, giả định, thời điểm; chỉ quyết định hợp lệ mở quyền chi |
| Dùng một trường tiền và ghi đè theo tiến độ | Mất dấu số được duyệt, không giải thích được trả thiếu hay tăng giảm | Tách bản tính, quyết định, lệnh và sự kiện tiền |
| Coi gửi lệnh thành công là đã trả | Đóng hồ sơ khi tiền chưa đến đúng đích | Xác định tiêu chuẩn bằng chứng cuối theo kênh và đối soát |
| Hết thời gian chờ là coi thất bại | Lệnh cũ vẫn có thể hoàn tất trong khi lệnh mới đã gửi | Giữ quyền chi và tra soát trước khi thay thế |
| Cộng tất cả lệnh từng tạo vào số đã thanh toán | Lần thử bị từ chối làm tăng giả tổng đã trả | Tính từ giao dịch tiền duy nhất đủ điều kiện, không từ tổng mệnh giá lệnh |
| Nhận bản tin trùng hoặc sao kê là cộng thêm tiền lần nữa | Báo trả vượt và khóa sai phần còn được nhận | Phân biệt mã bản tin, mã giao dịch tiền và các nguồn bằng chứng |
| Trừ tiền quay lại nhưng xóa giao dịch thành công cũ | Báo cáo không khớp lịch sử ngân hàng và không truy được lý do | Lưu riêng gộp/quay lại/ròng, liên kết sự kiện đảo chiều |
| Nhận tiền đến chưa xác định là giảm ngay số đã trả khách A | Chi lại sai người hoặc sai khoản | Để chờ nhận diện và xác minh liên kết trước |
| Duyệt giảm số tiền rồi sửa lịch sử trả cho bằng số mới | Giấu khoản trả vượt, làm mất căn cứ thu hồi | Giữ thực tế đã trả, mở ngoại lệ và xử lý phần vượt theo thẩm quyền |
| Yêu cầu đổi tài khoản được coi là yêu cầu hoàn mới | Hai tài khoản có thể cùng nhận một phần nghĩa vụ | Quản lý phiên bản chỉ dẫn và chặn song song khi lệnh trước chưa rõ |
| Nhầm người được bảo hiểm/người thụ hưởng với người có quyền nhận hoàn | Tiết lộ dữ liệu hoặc chuyển tiền sai người | Xác minh vai trò, căn cứ nhận và ủy quyền cho đúng khoản tiền |
| Hoàn tiền xong thì giải phóng mọi hạn mức hoặc bác mọi hồ sơ quyền lợi | Xử lý sai sự kiện trước ngày thay đổi và nhiều hồ sơ dùng hạn mức chung | Bàn giao dữ liệu; đánh giá riêng theo căn cứ, phiên bản và ngày sự kiện |

## 14. Bài thực hành

Mỗi bài là một tình huống độc lập. Không cộng tiền hoặc mang trạng thái từ bài trước sang bài sau. Tất cả số liệu và quy tắc nêu trong đề là giả lập để luyện phân tích; khi gặp tình huống thực tế phải đối chiếu hồ sơ và điều khoản tương ứng.

### Bài 1. Khách hỏi “còn bao nhiêu chưa trả?”

Một nghĩa vụ có bản tính dự kiến 10.200.000 đồng, quyết định hiện hành duyệt 9.600.000 đồng. Đã thanh toán thành công, đối soát đúng người nhận 6.000.000 đồng; không có tiền quay lại. Một lệnh 2.000.000 đồng còn đang xử lý và được giữ quyền hợp lệ; chưa có lệnh khác. Phí ngân hàng do doanh nghiệp chịu riêng.

Hãy tính `N`, `U`, `F`, `B`; xác định số tối đa có thể xét tạo lệnh mới; viết một câu trả lời không đồng nhất phần đang xử lý với phần đã trả. Có được dùng 10.200.000 làm cơ sở trả tiếp không?

<details>
<summary>Đáp án gợi ý bài 1</summary>

`N=6.000.000`; `U=9.600.000-6.000.000=3.600.000`; `F=2.000.000`; `B=9.600.000-6.000.000-2.000.000=1.600.000 đồng`. Tối đa có thể xét giữ quyền cho lệnh mới 1.600.000 khi các điều kiện còn lại đều đạt. Không phát hành 3.600.000 thêm vì đã có 2.000.000 đang cam kết, và không dùng bản tính dự kiến 10.200.000 thay quyết định.

Có thể trả lời: “Theo quyết định 9.600.000 đồng, đã xác nhận thanh toán 6.000.000 đồng; 2.000.000 đang xử lý và 1.600.000 chưa lập lệnh. Phần 3.600.000 chưa hoàn tất không đồng nghĩa toàn bộ đang sẵn sàng chi lại.”

</details>

### Bài 2. Mất phản hồi rồi khách gửi thông tin tài khoản mới

Quyết định hoàn 4.500.000 đồng cho đúng bên mua đã được duyệt; lệnh L20 giữ toàn bộ 4.500.000 đã gửi. Hệ thống hết thời gian chờ; chưa có kết quả cuối từ đối tác. Khách báo tài khoản cũ không dùng và cung cấp tài khoản khác, yêu cầu chuyển ngay. Chưa có bằng chứng L20 thất bại, chưa có khoản quay lại.

Hãy xác định `G`, `N`, `F`, `B` theo bằng chứng hiện có; nêu việc được làm và việc phải chặn. Nếu hôm sau xác nhận L20 đã thành công tới đúng người nhận thì xử lý thế nào? Nếu xác nhận từ chối cuối thì điều kiện lập lệnh mới khác ở đâu?

<details>
<summary>Đáp án gợi ý bài 2</summary>

Chưa đủ bằng chứng thanh toán nên `G=N=0`; `F=4.500.000`; `B=0`. Được tiếp nhận/xác minh yêu cầu đổi tài khoản, mở tra soát và thông báo trung thực tiến độ. Phải chặn lệnh mới cho cùng phần 4.500.000; ảnh tài khoản mới không chứng minh lệnh cũ không còn thực hiện.

Nếu L20 được xác nhận thành công và đối soát đúng, chuyển 4.500.000 từ `F` sang `G`, `N=4.500.000`, `B=0`; không trả lần hai chỉ vì có chỉ dẫn mới. Nếu từ chối cuối và xác nhận không còn thực hiện, giải phóng `F`; sau khi tài khoản mới và quyền nhận được xác minh, có thể xét lệnh thay thế có danh tính riêng, liên kết L20 và quyết định cũ. Cả hai nhánh đều giữ lịch sử.

</details>

### Bài 3. Phân biệt lịch sử gộp và thực hiện ròng

Một nghĩa vụ được duyệt 6.000.000 đồng. L30=6.000.000 đã trả thành công. Sau đó có 1.500.000 quay lại doanh nghiệp, đã xác minh đúng là một phần của L30; bản tin này được gửi hai lần. Doanh nghiệp thực hiện L31=1.500.000, đã thành công và khớp đúng. Không có lệnh chờ, không có quyết định điều chỉnh.

Hãy tính `G`, `R`, `N`, `B` trước và sau L31; giải thích vì sao tổng giao dịch thành công lớn hơn số được duyệt mà không nhất thiết là trả thừa. Nếu khoản tiền đến 1.500.000 chưa nhận diện được thì có thể làm tương tự không?

<details>
<summary>Đáp án gợi ý bài 3</summary>

Sau khi xác minh tiền quay lại, trước L31: `G=6.000.000`, `R=1.500.000`, `N=4.500.000`, `F=0`, `B=1.500.000`. Tin quay lại lặp không làm `R` tăng thành 3.000.000. Trong lúc L31 đang xử lý, `F=1.500.000` và `B=0`.

Sau L31 thành công: `G=7.500.000`, `R=1.500.000`, `N=6.000.000`, `F=0`, `B=0`. Do đã có tiền quay lại thật nên tổng gộp 7,5 triệu không phải số thực hiện ròng. Nếu tiền đến chưa nhận diện, chưa được gán vào `R` của nghĩa vụ này và chưa có quyền chi lại từ dữ kiện đó; phải nhận diện/tra soát trước.

</details>

### Bài 4. Hồ sơ bổ sung sau khi đã trả đủ

Hồ sơ HP-40 được duyệt D1=5.000.000 đồng và đã trả đủ đúng người nhận. Không có lệnh chờ hay tiền quay lại. Khách gửi tài liệu bổ sung qua hai kênh cho cùng căn cứ hoàn; sau kiểm tra, quyết định D2 hợp lệ tăng tổng số phải trả lên 5.700.000 đồng. Hai mã tiếp nhận bổ sung khác nhau nhưng dữ kiện nghiệp vụ giống nhau.

Hãy nêu cách liên kết hồ sơ, tính phần được xét chi thêm và xác định điều cần kiểm soát nếu hai nhân viên cùng thao tác. Xét riêng một nhánh thay thế: D2 giảm tổng số phải trả xuống 4.600.000 đồng; hệ thống phải thể hiện gì, có được ghi khách đã hoàn lại 400.000 không?

<details>
<summary>Đáp án gợi ý bài 4</summary>

Hai tiếp nhận cần liên kết về cùng nghĩa vụ HP-40 hoặc đưa kiểm tra nghi trùng; không tạo hai quyền được nhận bổ sung. Giữ nguyên `N=5.000.000`. Khi D2=5.700.000 có hiệu lực, `B=700.000`; chỉ một phần quyền chi 700.000 được cấp nhất quán, không mỗi nhân viên lập thêm 700.000. Lệnh mới tham chiếu D2 và lịch sử D1.

Trong nhánh thay thế độc lập, `A=4.600.000`, `N=5.000.000`, `F=0`, `B=-400.000`. Hệ thống hiện trả vượt và mở xử lý theo thẩm quyền, không sửa lịch sử hoặc tự tạo bằng chứng khách đã trả lại. Chỉ khi tiền quay lại có thật và được xác minh mới ghi sự kiện tương ứng; khả năng thu hồi cần căn cứ riêng.

</details>

### Bài 5. Hoàn phí không làm mất dấu hạn mức chung

Một hợp đồng có bên mua là công ty A, người được bảo hiểm là nhân viên B và người thụ hưởng quyền lợi tử vong được chỉ định là C. Căn cứ hoàn trong bài xác định công ty A là người có quyền nhận khoản hoàn, tài khoản nhận của A đã xác minh. Một lệnh hoàn 3.000.000 đồng mới được ngân hàng xác nhận tiếp nhận, chưa có kết quả cuối.

Xét riêng hồ sơ sức khỏe: sự kiện xảy ra ngày 08/12 khi phiên bản V3 còn hiệu lực; thay đổi phạm vi có hiệu lực ngày 10/12 theo căn cứ giả lập không làm mất quyền xem xét sự kiện ngày 08/12. V3 có hạn mức chung 80 triệu, đã chi 25 triệu và đang giữ hợp lệ 15 triệu cho hồ sơ độc lập khác. Hồ sơ hiện tại có chi phí đủ điều kiện 48 triệu, khấu trừ đúng một lần 3 triệu, không đồng chi trả hay giới hạn con khác. Khách còn gửi bản bổ sung cho cùng sự kiện qua chi nhánh.

Xác định ai được nhận hoàn trong dữ kiện đề, có được báo đã trả 3 triệu không, phiên bản nào dùng cho hồ sơ quyền lợi và số tối đa có thể xét trong điều kiện hạn mức trên. Có được cấp thêm cùng số tiền chỉ vì bản bổ sung có mã mới không?

<details>
<summary>Đáp án gợi ý bài 5</summary>

Khoản hoàn thuộc quyền nhận của công ty A theo căn cứ đề bài, không tự chuyển cho B hoặc C. Thông báo tiếp nhận lệnh chưa đủ kết luận đã thanh toán; giữ phần đang xử lý theo quy ước bằng chứng của kênh.

Hồ sơ sự kiện ngày 08/12 xem xét theo V3 và đúng căn cứ ảnh hưởng của thay đổi, không theo ngày gửi lệnh hoàn. Phần hạn mức còn có thể xét là `80-25-15=40 triệu`. Sau khấu trừ, giá trị xét là `48-3=45 triệu`; số tối đa có thể cấp trong điều kiện này là `min(45,40)=40 triệu`. Giữ riêng số đã trả và số đang giữ của hồ sơ khác. Hồ sơ bổ sung cùng sự kiện phải liên kết và kiểm tra trùng, không cấp lại 40 triệu như một quyền độc lập; tiền hoàn phí cũng không tự giải phóng hạn mức.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao “được duyệt 8 triệu” và “đã thanh toán 8 triệu” không phải cùng một thông tin?
2. Khi nào phần chưa trả ròng `U` lớn hơn phần còn được xét tạo lệnh `B`?
3. Hết thời gian chờ phản hồi có đủ giải phóng quyền chi không? Bằng chứng cần thêm là gì?
4. Một giao dịch thành công và một bản tin thành công khác nhau thế nào trong việc tính số tiền?
5. Tại sao phải giữ riêng tổng trả gộp `G` và tiền quay lại `R`?
6. Nếu quyết định bị giảm sau khi đã trả nhiều hơn số mới, hệ thống phải thể hiện điều gì?
7. Người được bảo hiểm hoặc người thụ hưởng có đương nhiên là người nhận hoàn không?
8. Vì sao ngày thanh toán hoàn phí không thay thế ngày sự kiện và phiên bản hợp đồng khi xét hạn mức chung?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. Số duyệt xác định nghĩa vụ/quyền thực hiện theo phiên bản quyết định; số đã thanh toán cần sự kiện tiền và bằng chứng đủ tin cậy. Có thể duyệt xong nhưng chưa tạo lệnh hoặc lệnh bị từ chối.
2. Khi có phần đang cam kết cho lệnh chưa có kết quả cuối: `U=A-N`, còn `B=A-N-F`. Ví dụ `U=3 triệu`, `F=2 triệu` thì `B=1 triệu`; không lập lại 3 triệu.
3. Không. Phải tra soát/xác minh kết quả đủ để biết lệnh cũ không còn khả năng thực hiện theo cơ chế kênh trước khi giải phóng. Hết chờ chỉ là tín hiệu vận hành, không phải kết quả tiền.
4. Nhiều bản tin có thể phản ánh một giao dịch tiền duy nhất. Tính tiền dựa trên danh tính giao dịch và kết quả hợp lệ, không cộng theo số lần nhận thông báo; hai giao dịch thật bằng số tiền vẫn là hai giao dịch cần đối chiếu.
5. Vì trả thành công rồi quay lại là hai sự kiện thật. `N=G-R` giải thích nghĩa vụ ròng, trong khi lịch sử gộp cho phép khớp dòng tiền và lần chi lại. Không ghi đè để làm mất dấu.
6. Giữ nguyên tiền đã trả, phiên bản quyết định cũ và mới; hiện số vượt/cam kết vượt, chặn chi thêm, giao xử lý theo thẩm quyền. Không giả định đã thu hồi hoặc tự cấn sang nghĩa vụ khác.
7. Không. Phải xét căn cứ hoàn, quyền nhận và chỉ dẫn hợp lệ. Vai trò nhận quyền lợi bảo hiểm, người đóng tiền và người có quyền nhận hoàn có thể khác nhau; tài khoản nhận cũng phải được xác minh.
8. Vì quyền lợi xét theo căn cứ áp dụng, thời điểm sự kiện, phiên bản và số hạn mức đã dùng/đang giữ. Dòng tiền hoàn chỉ phản ánh việc thực hiện nghĩa vụ tiền, không tự thay đổi phạm vi hoặc giải phóng hạn mức của các hồ sơ khác.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Đã ghi rõ căn cứ hoàn, loại sản phẩm và phạm vi phần phí/nguồn tiền.
- [ ] Bản tính dự kiến có thời điểm, phiên bản, giả định và dữ kiện còn thiếu.
- [ ] Số được duyệt được tách khỏi số tính ban đầu và từng điều chỉnh hợp lệ.
- [ ] Phí ngân hàng và trách nhiệm chịu phí được quy định, không trừ ngầm vào tiền khách nhận.
- [ ] Người yêu cầu, người có quyền nhận và tài khoản nhận được xác minh riêng.
- [ ] Vai trò bên mua, người được bảo hiểm, người thụ hưởng và người chuyển tiền không bị nhập làm một.
- [ ] Mỗi nghĩa vụ hoàn có danh tính và quy tắc phát hiện yêu cầu trùng qua nhiều kênh.
- [ ] Hồ sơ bổ sung liên kết được với nghĩa vụ/quyết định trước, không trả lại toàn bộ từ đầu.
- [ ] Mỗi lệnh chi gắn phiên bản quyết định và phần quyền chi cụ thể.
- [ ] Điều kiện tạo lệnh và giữ quyền được kiểm tra nhất quán khi nhiều người thao tác.
- [ ] Hết thời gian chờ không tự đồng nghĩa thất bại hoặc tự cho phép trả lần nữa.
- [ ] Đã thống nhất tiêu chuẩn kết quả cuối và nguồn bằng chứng theo từng kênh.
- [ ] Tin lặp, sao kê và kết quả tra soát không làm cộng lại cùng giao dịch tiền.
- [ ] Có cách phân biệt ghi nợ nguồn, kết quả tới đích và trạng thái khớp sổ.
- [ ] Tiền quay lại được liên kết và xác minh trước khi thay đổi số đã thanh toán ròng.
- [ ] Các đại lượng gộp/quay lại/ròng/đang xử lý và số dư có dấu được trình bày rõ.
- [ ] Điều chỉnh tăng giảm quyết định sau chi giữ nguyên lịch sử và làm lộ trả vượt.
- [ ] Ngày hiệu lực hợp đồng, ngày sự kiện, ngày duyệt và ngày thanh toán không bị thay thế lẫn nhau.
- [ ] Hồ sơ quyền lợi bổ sung/trùng và hạn mức dùng chung được kiểm soát độc lập với tiền hoàn.
- [ ] Báo cáo, thông báo và chứng từ có mốc dữ liệu, chủ trì ngoại lệ và phân quyền phù hợp.

## 17. Kết luận

Để trả lời khách đã được hoàn bao nhiêu, phải đi hết chuỗi từ quyền được hoàn đến bằng chứng thực hiện; không thể lấy một con số dự kiến hoặc một lệnh đã gửi làm câu trả lời. Mô hình tốt giữ riêng quyết định, cam kết đang xử lý và tiền thực tế, nhờ đó trả từng phần, tra soát, đổi tài khoản, tiền quay lại và điều chỉnh sau chi vẫn giải thích được.

Nguyên tắc quan trọng nhất là mỗi sự kiện chỉ làm thay đổi đúng lớp dữ liệu mà nó chứng minh. Hồ sơ bổ sung không tự sinh nghĩa vụ mới, tin thành công lặp không sinh tiền mới, tiền quay lại không xóa lịch sử và kết quả hoàn phí không thay thế đánh giá hiệu lực hay hạn mức bảo hiểm. Khi các ranh giới này rõ, đặc tả mới bảo vệ đồng thời quyền lợi khách hàng, tính đúng đắn của dòng tiền và khả năng đối soát của doanh nghiệp.

## 18. Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra ngày 17/12/2026. Pháp luật và chính sách kênh có thể thay đổi; khi triển khai phải kiểm tra văn bản hiệu lực tại thời điểm liên quan và đúng bộ điều khoản của hợp đồng. Những mã trạng thái, công thức theo dõi và số liệu bài tập trong bài là mô hình phân tích giả lập, không phải nội dung được trích nguyên văn từ các nguồn.

1. [Văn bản hợp nhất 31/VBHN-VPQH năm 2026 – Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): tham chiếu vai trò các bên và căn cứ hoàn theo từng trường hợp, đặc biệt Điều 35; không suy rộng quy tắc thời gian cân nhắc cho mọi loại hoàn.
2. [Văn bản hợp nhất 75/VBHN-NHNN năm 2026 – Quy định cung ứng dịch vụ thanh toán không dùng tiền mặt](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf): Điều 4–6 về chứng từ, yêu cầu giao dịch điện tử và xử lý sai sót/tra soát; tham khảo cho kiểm soát bằng chứng và phối hợp đối tác, không dùng làm công thức tính hoàn phí.
3. [MVI Life – Thông báo ngừng giao dịch tiền mặt từ 16/6/2025](https://www.mvilife.com.vn/vi/Ve-chung-toi/Tin-tuc/ngung-giao-dich-tien-mat.html): ví dụ chính thức về chỉ dẫn tài khoản và kênh nhận khoản hoàn/chi trả tại một doanh nghiệp; không phải chính sách chung cho mọi doanh nghiệp hay bằng chứng một giao dịch cụ thể đã hoàn tất.
