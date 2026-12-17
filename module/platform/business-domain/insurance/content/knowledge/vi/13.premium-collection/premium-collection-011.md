# Hoàn tiền khách hàng nộp nhầm hợp đồng hoặc nhầm sản phẩm

> **Trọng tâm:** Hoàn khoản tiền nộp nhầm không chỉ là chuyển tiền trở lại cho người yêu cầu. Người phân tích nghiệp vụ bảo hiểm phải xác định tiền thực sự đã vào đâu, ai có quyền yêu cầu và nhận tiền, khoản ghi nhận sai đã tạo tác động gì lên hợp đồng, rồi thiết kế đường xử lý không hoàn trùng và không tự ý thay đổi quyền lợi bảo hiểm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nhầm hợp đồng, nhầm sản phẩm, nhầm loại phí và các trường hợp hoàn tiền thuộc nghiệp vụ khác.
2. Lập chuỗi bằng chứng từ giao dịch gốc đến phân bổ phí, yêu cầu điều chỉnh và giao dịch hoàn trả.
3. Phân biệt người thanh toán, bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người nhận tiền hoàn.
4. Đặc tả điều kiện hoàn toàn phần, hoàn một phần hoặc chuyển phân bổ, có đánh giá tác động đến hiệu lực hợp đồng.
5. Kiểm soát số dư được hoàn trên cùng nguồn tiền khi có nhiều hồ sơ, tra soát hoặc giao dịch xử lý đồng thời.
6. Thiết kế trạng thái, dữ liệu và tiêu chí nghiệm thu để đối soát được kết quả hoàn trả thực tế.
7. Xử lý nhánh phát sinh yêu cầu bồi thường mà không dùng quyết định hoàn tiền để thay thế quyết định về phạm vi bảo hiểm.

## 1. Bối cảnh và phạm vi

Bài thuộc nghiệp vụ **thu phí bảo hiểm**. Kiến thức phân tích yêu cầu, lập mô hình quy trình và viết tiêu chí nghiệm thu được xem là đã có; ở đây chỉ dùng chúng để giải quyết các điểm đặc thù của bảo hiểm.

**Quy ước học tập:** Toàn bộ doanh nghiệp Sao Việt, tên sản phẩm, mã hợp đồng, ngày giờ, số tiền, mã trạng thái và quy tắc vận hành trong các ví dụ là **giả lập**. Chúng minh họa phương án đặc tả, không phải điều khoản của một doanh nghiệp thật, cam kết thời gian hoàn tiền hay kết luận pháp lý cho một hồ sơ cụ thể. Các nguồn chính thức ở cuối bài chỉ hỗ trợ những nhận định được dẫn trực tiếp.

## 2. Hiểu đúng yêu cầu “tôi đóng nhầm, xin hoàn lại”

### 2.1. Từ lời khách hàng đến phân loại nghiệp vụ

Khách hàng thường mô tả mục đích dự định: “Tôi định đóng cho hợp đồng của con nhưng nhập số hợp đồng khác”. Hệ thống lại lưu những gì đã thực hiện: tài khoản nhận, mã tham chiếu, loại phí, hợp đồng được phân bổ và thời điểm hạch toán. BA phải nối hai phía bằng bằng chứng, không coi lời mô tả ban đầu là kết quả xác minh.

| Tình huống phát hiện | Câu hỏi phân loại | Hướng xử lý cần đánh giá |
|---|---|---|
| Tiền tới doanh nghiệp nhưng sai số hợp đồng | Tiền còn chờ phân bổ hay đã ghi vào hợp đồng khác? | Hoàn khoản thu nhầm hoặc điều chỉnh phân bổ có căn cứ |
| Đúng hợp đồng nhưng sai loại phí | Đã ghi phí định kỳ, phí đóng thêm hay trả khoản tạm ứng? | Điều chỉnh loại phí; đánh giá tác động trước khi hoàn |
| Chọn nhầm sản phẩm trong cổng thanh toán | Đây là mã sản phẩm thanh toán hay khách đã giao kết một hợp đồng khác? | Tách lỗi định tuyến tiền khỏi yêu cầu hủy hay thay đổi hợp đồng |
| Tiền vào doanh nghiệp khác | Có bằng chứng doanh nghiệp đang xử lý đã nhận tiền không? | Tra soát đúng bên nhận, không tạo lệnh chi từ nguồn không tồn tại |
| Cùng giao dịch được phản ánh hai lần | Có một hay hai lần ghi nợ và báo có thực sự? | Tra soát trùng thông báo hoặc xử lý nộp trùng; không mặc định có hai khoản tiền |
| Đúng hợp đồng, đúng sản phẩm nhưng đổi ý | Có thực sự là sai sót thanh toán không? | Chuyển nghiệp vụ phù hợp, không gắn nhãn nộp nhầm cho mọi trường hợp |
| Chưa ghi nợ, giao dịch chỉ đang chờ | Có thể hủy giao dịch trước khi quyết toán không? | Hủy hoặc chờ kết quả theo kênh; chưa xác lập khoản hoàn đã trả |

Cùng một giao diện “hoàn tiền” có thể phục vụ nhiều lý do, nhưng mỗi lý do phải có căn cứ, cách tính và người phê duyệt riêng. Không dùng một cờ `refund = true` để thay toàn bộ quyết định nghiệp vụ.

### 2.2. Những nghiệp vụ không được nhập làm một

**Hoàn khoản nộp nhầm** xử lý một khoản thu được xác minh là sai đích hoặc sai mục đích. **Hủy hợp đồng, chấm dứt trước hạn, rút giá trị tài khoản và chi trả quyền lợi** là các quyết định khác, dù đều có thể phát sinh dòng tiền ra.

Ví dụ, khách chuyển đúng phí của hợp đồng X, sau đó muốn mua sản phẩm Y vì quyền lợi phù hợp hơn. Đây chưa đủ cơ sở để đảo phí X như một lỗi nhập số hợp đồng. Phải làm rõ yêu cầu thay đổi, tình trạng giao kết, điều khoản và thẩm quyền áp dụng. Ngược lại, một ký tự sai trong nội dung chuyển tiền cũng không tự động làm phát sinh hợp đồng mới.

Điều 17 Luật Kinh doanh bảo hiểm nêu các nội dung hợp đồng, trong đó có chủ thể, phạm vi, thời điểm hiệu lực, phí và phương thức đóng phí. Vì vậy, BA cần đối chiếu hồ sơ hợp đồng thay vì suy quyền lợi từ tên sản phẩm trên màn hình thanh toán. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf)

### 2.3. Ba kết quả xử lý khác nhau

- **Hoàn trả:** tiền đi ra qua phương thức được phép; phải có kết quả chi trả và đối soát.
- **Chuyển phân bổ:** tiền vẫn ở doanh nghiệp, nhưng chuyển từ đích ghi nhận sai sang đích đã xác minh; không ghi nhận như một khoản thu mới.
- **Giữ chờ xác minh:** chưa đủ điều kiện thực hiện một trong hai kết quả trên; phải có lý do, người phụ trách và bước tiếp theo.

Khách yêu cầu hoàn không đồng nghĩa doanh nghiệp được tự ý chuyển sang hợp đồng khác “cho tiện”. Khách đề nghị chuyển cũng không đồng nghĩa mọi khoản đã phân bổ đều có thể đảo trực tiếp. Cần xác minh quyền yêu cầu, khả năng đảo, ảnh hưởng và quy định đang áp dụng cho kênh cùng sản phẩm.

## 3. Chủ thể và thẩm quyền: đừng chỉ nhìn tên người gửi

### 3.1. Năm vai trò cần tách trong hồ sơ

| Vai trò | Điều cần biết khi xử lý nộp nhầm | Không được suy ra |
|---|---|---|
| Người thanh toán | Ai thực hiện giao dịch, dùng phương tiện nào, liên hệ xác minh bằng kênh nào | Luôn là bên mua hoặc luôn được nhận mọi khoản hoàn |
| Bên mua bảo hiểm | Ai giao kết và có quyền liên quan đến hợp đồng theo căn cứ áp dụng | Luôn là chủ tài khoản đã chuyển tiền |
| Người được bảo hiểm | Ai có đối tượng hoặc quyền lợi được bảo hiểm trong hợp đồng | Có quyền đổi tài khoản nhận tiền hoàn chỉ vì được bảo hiểm |
| Người thụ hưởng | Ai được chỉ định nhận tiền bảo hiểm theo hợp đồng | Là người nhận hoàn phí nộp nhầm trong mọi tình huống |
| Người nhận tiền hoàn | Ai được phép nhận trong chính nhánh xử lý này, bằng phương thức nào | Là bất kỳ tài khoản nào do người liên hệ mới cung cấp |

Luật phân biệt bên mua, người được bảo hiểm và người thụ hưởng tại Điều 4. Người thực hiện thanh toán cần được mô hình hóa riêng khi không trùng các chủ thể đó. [Luật Kinh doanh bảo hiểm, Điều 4](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf)

Ví dụ giả lập: bà An là bên mua hợp đồng A cho con là Bình; ông Cường được chỉ định thụ hưởng một quyền lợi; chị Dung thanh toán hộ. Nếu chị Dung báo nhập nhầm số hợp đồng, hồ sơ phải ghi nhận cả người thanh toán và quan hệ với bên mua. Không đổi người nhận hoàn thành ông Cường chỉ vì có sẵn tên ông trong hệ thống quyền lợi.

### 3.2. Không biến “hoàn về nguồn” thành luật áp dụng mọi trường hợp

Hoàn về đúng nguồn thanh toán là một phương án kiểm soát thường được thiết kế cho một số kênh. Nhưng quyền nhận hoàn liên quan hợp đồng, điều kiện kênh, trường hợp thanh toán hộ và yêu cầu xử lý khoản thu nhầm cần được xác định riêng.

Một ví dụ thực tế có giới hạn: điều khoản thanh toán trực tuyến AIA phiên bản V2025.1 có quy định riêng cho người thanh toán không phải bên mua; phần hoàn trả nêu việc hoàn phí đã đóng bằng thẻ quốc tế về đúng thẻ đã giao dịch. Không được lấy riêng một nhánh để áp dụng cho mọi người nhận, mọi khoản chuyển ngân hàng hoặc mọi doanh nghiệp. [AIA, Điều khoản thanh toán trực tuyến, mục II.6 và II.13](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html)

BA cần lập **ma trận căn cứ người nhận**, tối thiểu theo:

1. Khoản thu chưa gắn với hợp đồng hay đã được ghi nhận hợp lệ/sai vào hợp đồng.
2. Người yêu cầu là người thanh toán, bên mua hay người được ủy quyền.
3. Phương tiện gốc là thẻ, chuyển khoản, ví hay kênh thu hộ.
4. Phương tiện gốc còn dùng được không, có tra soát hay tranh chấp đang mở không.
5. Có thay đổi người nhận hoặc ngân hàng nhận so với phương án đã duyệt không.

Mỗi ô cần ghi nguồn quy định, tài liệu chứng minh, người quyết định và ngày hiệu lực. Ô chưa rõ phải chuyển kiểm tra, không điền mặc định “người gửi nhận”.

### 3.3. Xác minh và bảo mật trong tình huống sai hợp đồng

Người thanh toán có thể nhập nhầm một số hợp đồng thuộc người hoàn toàn khác. Nhân viên cần xác minh khoản thu mà không đọc cho người yêu cầu tên, số giấy tờ, sức khỏe hoặc tình trạng hợp đồng của người kia.

Thông báo ban đầu nên theo dạng: “Chúng tôi đang đối chiếu khoản tiền với mã giao dịch bạn cung cấp”, không phải “Bạn đã đóng giúp bà X, hợp đồng bệnh hiểm nghèo của bà X còn nợ phí”. Hệ thống nội bộ có thể cho nhân sự có quyền xem thông tin cần thiết; giao diện gửi khách chỉ hiển thị dữ liệu phù hợp với vai trò đã xác minh.

Không thu thập mật khẩu ngân hàng, mã xác thực giao dịch hay mã bảo mật thẻ để giải quyết hồ sơ hoàn. Bằng chứng sở hữu phương tiện và giao dịch phải đi qua hình thức xác minh được doanh nghiệp chấp thuận, không qua yêu cầu chia sẻ bí mật đăng nhập.

## 4. Chuỗi bằng chứng từ tiền vào đến quyết định hoàn

### 4.1. Bốn lớp không thay thế được nhau

```text
Giao dịch thanh toán gốc
    -> Khoản tiền doanh nghiệp thực nhận
        -> Lịch sử phân bổ vào hợp đồng / loại phí / sản phẩm
            -> Quyết định xử lý sai sót và giao dịch hoàn hoặc chuyển phân bổ
```

Ảnh chụp màn hình chuyển tiền là đầu mối để tìm giao dịch, không thay thế toàn bộ chuỗi. Thông báo thành công từ cổng cũng không tự chứng minh hợp đồng đích đã được cập nhật đúng. Ngược lại, việc chưa thấy tin nhắn của doanh nghiệp chưa chứng minh giao dịch thất bại.

AIA hướng dẫn khách lưu chứng từ khi đóng phí và mô tả các bước truy vấn thông tin, thanh toán, nhận kết quả từ đối tác rồi xác nhận từ doanh nghiệp. Đây là ví dụ thực tế cho việc phải phân biệt chứng từ giao dịch với kết quả ghi nhận phí. [AIA, Các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html)

### 4.2. Gói bằng chứng tối thiểu có mục đích rõ ràng

| Nhóm bằng chứng | Nội dung cần lấy | Câu hỏi được giải quyết |
|---|---|---|
| Giao dịch gốc | Mã tham chiếu kênh, thời gian, số tiền, tiền tệ, phương tiện đã che bớt | Đang nói tới khoản thanh toán nào? |
| Thực nhận | Mã báo có/quyết toán, số tiền thực nhận, trạng thái hoàn/thu hồi từ đối tác | Doanh nghiệp đã có tiền để xử lý chưa? |
| Ý định ban đầu | Hợp đồng dự định đóng, loại phí dự định, bằng chứng có trước hoặc lời giải trình được xác minh | Vì sao cho rằng đích hiện tại là nhầm? |
| Phân bổ thực tế | Hợp đồng/sản phẩm/loại phí, từng lần phân bổ và đảo, phiên bản sổ | Tiền hiện nằm ở đâu? |
| Chủ thể, thẩm quyền | Vai trò người yêu cầu, phương thức xác minh, tài liệu ủy quyền nếu cần | Ai được yêu cầu và quyết định gì? |
| Nhận hoàn | Người nhận hợp lệ, kênh hoàn, thông tin đã xác minh, căn cứ ngoại lệ | Tiền được đi đâu? |
| Tác động | Phí đến hạn, hiệu lực, giá trị tài khoản, yêu cầu quyền lợi, chứng từ phát hành | Điều gì thay đổi khi đảo khoản ghi sai? |
| Kiểm soát nguồn tiền | Hồ sơ liên quan, khoản giữ chỗ, hoàn trước, tra soát, lệnh chi chưa rõ kết quả | Còn bao nhiêu được phép xử lý? |

Không yêu cầu toàn bộ hồ sơ y tế chỉ để xác minh một khoản chưa từng phân bổ. Nếu phát hiện liên quan quyền lợi thì chuyển người có thẩm quyền đánh giá và chỉ thu phần thông tin cần thiết cho nhánh đó.

### 4.3. Phân biệt hồ sơ bổ sung, hồ sơ trùng và yêu cầu mới

- **Bổ sung:** cùng vụ việc, cùng khoản tiền, cung cấp chứng từ còn thiếu hoặc sửa thông tin chưa được duyệt. Thêm phiên bản chứng từ vào hồ sơ cũ; không tạo thêm hạn mức hoàn.
- **Trùng:** hai kênh cùng gửi yêu cầu xử lý một khoản và một số tiền. Liên kết hồ sơ, chọn hồ sơ chủ và đánh dấu quan hệ trùng; không chỉ xóa bản ghi để che mất lịch sử.
- **Yêu cầu mới:** có khoản thu khác thực sự, hoặc phần còn lại chưa nằm trong phạm vi yêu cầu cũ. Phải chỉ rõ phần nguồn tiền khác hoặc phần còn được xử lý.
- **Thay đổi yêu cầu:** từ hoàn sang chuyển phân bổ, hoặc đổi số tiền/người nhận sau duyệt. Cần phiên bản quyết định mới, thu hồi hiệu lực phương án cũ trước khi cấp quyền thực hiện mới.

Cùng người, cùng ngày và cùng số tiền chưa đủ kết luận trùng: có thể có hai giao dịch hợp lệ. Hai mã hồ sơ khác nhau cũng không chứng minh hai nguồn tiền độc lập.

## 5. Quyết định hoàn, chuyển hay tiếp tục xác minh

### 5.1. Bảng quyết định nghiệp vụ

Bảng dưới là khung thiết kế giả lập; doanh nghiệp phải phê duyệt quy tắc chi tiết trước khi vận hành.

| Điều kiện đã xác minh | Phương án ưu tiên xem xét | Điều kiện trước thực hiện |
|---|---|---|
| Tiền thực nhận, chưa phân bổ, sai đích rõ ràng | Hoàn theo yêu cầu hợp lệ hoặc chuyển phân bổ nếu được phép và được chấp thuận | Xác minh người nhận/đích mới, giữ chỗ nguồn tiền |
| Tiền đã phân bổ, chưa tạo tác động phụ thuộc, có thể đảo | Đảo phân bổ có liên kết rồi hoàn/chuyển | Phê duyệt tác động, không ghi đè lịch sử |
| Tiền đã ghi vào sản phẩm liên kết đầu tư hoặc phát sinh giá trị phụ thuộc | Chuyển chuyên trách định giá và nghiệp vụ sản phẩm | Xác định cách xử lý phí, đơn vị quỹ và ngày giá theo căn cứ áp dụng |
| Đã liên quan thay đổi hiệu lực hoặc yêu cầu quyền lợi | Đánh giá tác động liên bộ phận trước quyết định | Bảo toàn hồ sơ, không tự hủy quyền lợi hoặc tự khôi phục |
| Không khớp khoản thực nhận | Tra soát | Chưa tạo khoản hoàn thành công hoặc trừ số dư hợp đồng |
| Người yêu cầu, quyền nhận hoặc nguồn tiền có tranh chấp | Kiểm tra theo quy trình được phê duyệt | Có người phụ trách và căn cứ hạn chế; không tự kết luận gian lận |
| Đối tác đã/đang hoàn hoặc thu hồi cùng khoản | Đồng bộ kết quả đối tác | Tránh vừa hoàn chủ động vừa hoàn do tra soát |

### 5.2. Nhầm sản phẩm có thể là bốn lỗi khác nhau

**Sai định tuyến:** khách chọn sản phẩm A, cổng gắn mã sản phẩm B. Cần so sánh yêu cầu lúc khởi tạo, dữ liệu gửi đối tác và dữ liệu hệ thống phí nhận được. Nếu lỗi hệ thống, hồ sơ vẫn phải có bằng chứng và đường sửa, không biến thành lỗi khách bằng cách yêu cầu ký xác nhận chung chung.

**Sai loại phí trong cùng hợp đồng:** tiền định trả phí định kỳ nhưng ghi vào phần đóng thêm. Đảo có thể liên quan các phép tính sản phẩm đã chạy, không chỉ đổi một nhãn trên màn hình.

**Sai hợp đồng khác sản phẩm:** tiền của hợp đồng sức khỏe A ghi vào hợp đồng nhân thọ B. Cần hai đánh giá độc lập: sửa tác động ở B và xử lý thiếu phí tại A. Không được coi hai sản phẩm có thể thay thế chỉ vì cùng một bên mua.

**Không phải sai sót thanh toán:** khách thực sự đã giao kết sản phẩm B nhưng nay muốn sản phẩm A. Cần chuyển đúng nghiệp vụ, giải thích rõ căn cứ và hậu quả, không dùng hoàn nộp nhầm để bỏ qua thủ tục thay đổi hoặc chấm dứt.

### 5.3. Đảo phân bổ không đồng nghĩa hủy hợp đồng

Một thao tác đảo ghi nhận phí phải trả lời ít nhất:

- Số phí thiếu được tái lập cho kỳ nào, trên hợp đồng nào?
- Thời điểm hiệu lực và trạng thái hiện tại có thực sự thay đổi không; ai quyết định?
- Có phát sinh phí sản phẩm, giá trị tài khoản, đơn vị quỹ, lãi, thưởng hay hoa hồng phụ thuộc không?
- Có cần điều chỉnh chứng từ, sổ và báo cáo theo quy trình tài chính đã phê duyệt không?
- Có thông báo nào trước đây phải được đính chính, cho đúng chủ thể nào?

Trong thiết kế, nên có kết quả đánh giá `NO_DEPENDENCY`, `DEPENDENCY_RESOLVED` hoặc `REVIEW_REQUIRED`, kèm người xác nhận và nguồn dữ liệu. Đây là trạng thái vận hành giả lập, không phải kết luận pháp lý về hiệu lực.

Không để chương trình tự đổi hợp đồng sang “mất hiệu lực” chỉ vì vừa xóa khoản phí nhận nhầm. Cũng không giữ hợp đồng ở trạng thái “đã đóng đủ” khi sổ phí đã đảo mà chưa có quyết định xử lý. Phải mô hình hóa và đối soát cả hai phía.

### 5.4. Nếu phương án không đủ căn cứ

Kết quả “chưa thể hoàn” cần có lý do cụ thể: chưa khớp giao dịch, chưa xác minh quyền nhận, lệnh chi trước chưa rõ kết quả hay tác động hợp đồng chưa được quyết định. Mỗi lý do gắn với chứng cứ còn thiếu, đơn vị chịu trách nhiệm và cách xem xét lại.

Không dùng một trạng thái chung “từ chối” cho cả hồ sơ thiếu tài liệu, không có tiền thực nhận và hồ sơ không thuộc nghiệp vụ này. Chúng đòi hỏi thông báo và đường xử lý khác nhau.

## 6. Số tiền được hoàn: quản lý theo nguồn và theo phần

### 6.1. Một khoản thu có thể được chia nhiều phần

Ví dụ giả lập: doanh nghiệp thực nhận **12.000.000 đồng** của giao dịch T-610. Có **8.000.000 đồng** đã phân bổ sai vào hợp đồng B và **4.000.000 đồng** đang chờ phân bổ. Khách xin hoàn đủ 12.000.000 đồng.

Khoản đang chờ không có nghĩa phần đã phân bổ cũng sẵn sàng hoàn. Phải giải phóng hợp lệ phần 8.000.000 đồng khỏi phân bổ trước, hoặc có quyết định điều chỉnh và cơ chế ghi nhận được phê duyệt tương đương. Không tạo một khoản chi ngoài sổ rồi để nguyên 8.000.000 đồng đã đóng ở hợp đồng B.

Nên quản lý các **phần tiền nguồn** có mã riêng để theo dõi giữ lại, đảo, chuyển đích và hoàn. Mỗi phần tiền chỉ có một trạng thái sử dụng hiện hành, nhưng vẫn giữ toàn bộ lịch sử.

### 6.2. Hai phép kiểm soát khác nhau

**Đối chiếu nguồn tiền sau khi các bút toán đã ổn định:**

```text
Tổng tiền gốc thực nhận của nguồn (chưa trừ hoàn/thu hồi)
  = Tiền còn đang ghi nhận tại các đích hợp lệ
  + Tiền còn chờ phân bổ / chờ xử lý
  + Tiền đã hoàn hoặc đã thu hồi thành công, không tính trùng
```

Công thức này dùng **tổng tiền gốc đã thực nhận trước các khoản hoàn/thu hồi**, không dùng số dư tiền còn lại. Mỗi lần hoàn hoặc ngân hàng thu hồi thành công chỉ xuất hiện một lần ở vế phải, kể cả khi nhiều bản tin cùng phản ánh lần chi đó. Nếu hệ thống dùng số thực nhận ròng sau hoàn/thu hồi ở vế trái thì phải bỏ chính các dòng tiền ra đã trừ khỏi vế phải; không được trộn hai quy ước. Ví dụ: nhận gốc 12.000.000 đồng, ngân hàng đã thu hồi 2.000.000 đồng và còn chờ xử lý 10.000.000 đồng thì đối chiếu theo quy ước của bài là 12.000.000 = 0 + 10.000.000 + 2.000.000.

**Khả dụng cho một lệnh hoàn mới tại thời điểm quyết định:**

```text
Khả dụng hoàn mới
  = Phần nguồn đã xác minh được phép hoàn
  - Hoàn/thu hồi thành công đã sử dụng chính phần đó
  - Giữ chỗ còn hiệu lực cho các lệnh hoàn/tra soát cạnh tranh
```

Nếu “phần được phép hoàn” được lưu dưới dạng số dư chưa dùng, không trừ lần hai các khoản đã loại khỏi số dư. BA phải thống nhất cách biểu diễn với tài chính và nhóm triển khai, rồi kiểm thử bằng lịch sử nhiều giao dịch.

Giữ chỗ là ràng buộc chống sử dụng trùng, **không phải một khoản tiền cộng thêm vào đối chiếu tiền mặt**. Khi tiền đang chờ chi được giữ chỗ, nó vẫn là tiền chờ xử lý cho đến khi có kết quả chi/thu hồi tương ứng.

### 6.3. Tránh đua giữa nhiều yêu cầu

Giả sử phần nguồn đủ điều kiện là 10.000.000 đồng; chưa hoàn thành công, đang giữ chỗ 6.000.000 đồng cho lệnh H1. Lệnh H2 chỉ có tối đa 4.000.000 đồng khả dụng nếu không có thay đổi khác.

Nếu hai nhân viên cùng xem màn hình trước khi H1 giữ chỗ, cả hai có thể thấy 10.000.000 đồng. Vì vậy, việc kiểm tra khả dụng và đặt giữ chỗ phải được xác nhận trên cùng phiên bản số dư, không chỉ kiểm tra ở trình duyệt. Yêu cầu thứ hai phải nhận kết quả xung đột hoặc số khả dụng mới, không được âm thầm tạo thêm lệnh chi.

Mã chống xử lý lặp cần gắn với **quyết định hoàn và phần nguồn**, không chỉ số điện thoại khách hoặc ngày gửi. Khi bấm gửi lại cùng quyết định, hệ thống trả về lệnh đã có. Khi đổi số tiền hay người nhận, phải đi qua phiên bản quyết định mới chứ không tái dùng phê duyệt cũ.

### 6.4. Phí, lãi và khoản khấu trừ

Không tự áp dụng “phí xử lý 2%” hay lấy phí giao dịch thẻ trừ từ khoản hoàn chỉ vì có chi phí phát sinh. Cần căn cứ áp dụng cho đúng tình huống, số tiền từng khoản, bên chịu và nội dung thông báo được duyệt.

Trang hướng dẫn Manulife hiện phân biệt phí bảo hiểm và phí dịch vụ nền tảng công nghệ ở một số giao dịch. Ví dụ đó nhắc BA tách thành phần tiền và bên thu; không chứng minh một khoản phí dịch vụ luôn được hoàn hoặc luôn không được hoàn. [Manulife, Hướng dẫn thanh toán phí bảo hiểm](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html)

Đặc tả nên có các trường riêng: khoản thu bảo hiểm, phí bên thứ ba nếu có, khoản được duyệt hoàn, khấu trừ có căn cứ và số tiền chi. Không tự tính lãi hoặc bù trừ khoản nợ hợp đồng khác khi chưa có quyết định có thẩm quyền.

## 7. Quy trình xử lý có điểm kiểm soát

### 7.1. Sơ đồ tham chiếu

```mermaid
flowchart TD
    A["Tiếp nhận phản ánh nộp nhầm"] --> B["Định danh khoản tiền và người yêu cầu"]
    B --> C{"Khớp tiền thực nhận?"}
    C -->|"Chưa"| D["Tra soát, chưa tạo khoản hoàn"]
    D --> B
    C -->|"Có"| E["Liên kết hồ sơ, kiểm tra trùng và tranh chấp"]
    E --> F["Xác định phân bổ và tác động hợp đồng"]
    F --> G{"Đủ căn cứ và đã giải quyết phụ thuộc?"}
    G -->|"Chưa"| H["Bổ sung hoặc chuyển chuyên trách"]
    H --> F
    G -->|"Có"| I["Duyệt phương án, số tiền và người nhận"]
    I --> J["Giữ chỗ nguồn tiền, xác nhận phiên bản"]
    J --> K["Đảo phân bổ có liên kết nếu cần"]
    K --> L["Gửi hoàn hoặc chuyển phân bổ đã duyệt"]
    L --> M{"Kết quả cuối đã xác minh?"}
    M -->|"Chưa rõ"| N["Đối soát, không chi lại mù"]
    N --> M
    M -->|"Có"| O["Đối chiếu tiền, hợp đồng và thông báo kết quả"]
```

Sơ đồ không ngụ ý phải đảo phí trước khi biết chắc có thể hoàn qua kênh. Trước điểm đảo, cần kiểm tra kênh và các điều kiện cần thiết. Nếu thao tác sau đó thất bại, hồ sơ đi vào phục hồi có kiểm soát, không tự khôi phục một phân bổ đã xác minh là sai.

### 7.2. Trách nhiệm và đầu ra từng chặng

| Chặng | Vai trò chịu trách nhiệm trong thiết kế giả lập | Đầu ra bắt buộc |
|---|---|---|
| Tiếp nhận | Dịch vụ khách hàng | Hồ sơ có mã, khoản giao dịch, yêu cầu và kênh liên hệ đã xác minh |
| Đối chiếu tiền | Thu phí/đối soát thanh toán | Kết quả thực nhận và lịch sử phân bổ |
| Đánh giá hợp đồng | Quản lý hợp đồng, chuyên trách sản phẩm | Kết quả tác động, phương án xử lý phụ thuộc |
| Đánh giá quyền lợi nếu có | Bộ phận bồi thường theo thẩm quyền | Ý kiến riêng về hồ sơ quyền lợi, không để nhân viên thu phí tự kết luận |
| Quyết định hoàn | Người phê duyệt đúng hạn mức nội bộ | Số tiền, lý do, người nhận, kênh, điều kiện và phiên bản quyết định |
| Thực hiện | Thanh toán/tài chính | Mã lệnh và kết quả từ đối tác |
| Đóng hồ sơ | Chủ hồ sơ phối hợp đối soát | Bằng chứng hoàn/chuyển, sổ khớp, tác động đã xử lý và thông báo |

Người lập phương án không nên tự thay mọi thông tin nhận tiền rồi tự phê duyệt cùng một lệnh. Cơ chế phân quyền phải phù hợp quy mô vận hành, nhưng mọi ngoại lệ đều cần để lại dấu vết người quyết định.

### 7.3. Trạng thái cần diễn đạt đúng sự thật

```text
RECEIVED -> VERIFYING -> READY_FOR_DECISION -> APPROVED -> FUNDS_RESERVED
         -> REVERSAL_CONFIRMED -> REFUND_SUBMITTED -> REFUND_RECONCILED -> CLOSED
```

Các nhánh riêng có thể gồm `WAITING_EVIDENCE`, `DEPENDENCY_REVIEW`, `DUPLICATE_LINKED`, `RESULT_UNKNOWN`, `REFUND_FAILED`, `CANCELLED_BEFORE_EXECUTION` và `REFERRED_TO_OTHER_PROCESS`.

Không bắt mọi hồ sơ phải qua `REVERSAL_CONFIRMED`: khoản chưa phân bổ không cần tạo bút toán đảo giả. Với chuyển phân bổ, dùng kết quả riêng `REALLOCATION_RECONCILED`, không ghi thành hoàn qua ngân hàng.

**Đã duyệt** chưa phải **đã gửi chi**; **đã gửi chi** chưa phải **đã nhận tiền**; **đã đối soát tiền** chưa chắc **đã xử lý xong tác động hợp đồng**. Chỉ đóng khi các điều kiện đóng được thỏa mãn hoặc có quy trình tách hồ sơ phụ thuộc minh bạch mà không làm mất trách nhiệm theo dõi.

## 8. Dữ liệu và bất biến BA cần đặc tả

### 8.1. Mô hình dữ liệu nghiệp vụ tối thiểu

| Thực thể | Trường quan trọng | Mối liên hệ cần giữ |
|---|---|---|
| Giao dịch thu | `receipt_id`, tham chiếu đối tác, số tiền, tiền tệ, trạng thái, thời điểm | Một nguồn có thể có nhiều phần tiền và nhiều lịch sử phân bổ |
| Phân bổ | `allocation_id`, hợp đồng, sản phẩm, loại phí, kỳ phí, số tiền, phiên bản | Bút toán đảo trỏ lại phân bổ gốc, không xóa gốc |
| Hồ sơ sai sót | `case_id`, loại nhầm, ý định khai báo, kết quả xác minh, chủ hồ sơ | Có hồ sơ chủ, hồ sơ bổ sung và hồ sơ liên quan |
| Quyết định xử lý | `decision_id`, phiên bản, số tiền, phương án, căn cứ, người duyệt | Phê duyệt gắn đúng bộ dữ liệu đã xem xét |
| Người nhận | Vai trò, căn cứ nhận, phương thức xác minh, thông tin đã che bớt | Không dùng chung trường với người thụ hưởng quyền lợi |
| Giữ chỗ nguồn | Phần nguồn, số tiền, chủ sở hữu giữ chỗ, trạng thái, phiên bản số dư | Hủy/giải phóng chỉ khi đủ căn cứ về kết quả chi |
| Lệnh hoàn | `refund_id`, khóa xử lý lặp, tham chiếu đối tác, kết quả, thời điểm | Một quyết định có thể có lần thử, nhưng không được tạo chi trùng |
| Đánh giá tác động | Phiên bản hợp đồng, dữ kiện phí, quyết định hiệu lực, hồ sơ quyền lợi liên quan | Không thay quyết định chuyên môn bằng một nhãn giao dịch |

Thông tin tài khoản hiển thị cho người không cần biết phải được che bớt. Nhật ký thay đổi lưu người sửa, dữ kiện trước/sau và lý do; nhật ký thông thường không chứa bí mật xác thực phương tiện thanh toán.

### 8.2. Tám bất biến có thể kiểm thử

1. Không tạo hoàn thành công nếu chưa có khoản thực nhận và căn cứ hoàn tương ứng.
2. Một phần nguồn không bị vừa hoàn, vừa chuyển phân bổ, vừa thu hồi cho cùng số tiền.
3. Tổng sử dụng thành công cộng giữ chỗ còn hiệu lực không vượt phần nguồn được phép xử lý.
4. Bút toán điều chỉnh luôn truy ngược được phân bổ gốc và quyết định đã duyệt.
5. Thay người nhận, số tiền, kênh hoặc căn cứ quan trọng làm mất hiệu lực phê duyệt cũ theo quy tắc đã xác định.
6. Kết quả gửi lặp cùng lệnh không tạo thêm một lần chi kinh tế.
7. Hồ sơ bổ sung và hồ sơ trùng không làm tăng số tiền khả dụng.
8. Đóng hồ sơ cần có kết quả tiền và trạng thái xử lý tác động hợp đồng, không chỉ nhật ký “gửi yêu cầu thành công”.

### 8.3. Giới hạn của tự động hóa

Có thể tự động tìm giao dịch, gợi ý quan hệ trùng, tính khả dụng và đối chiếu tham chiếu. Không tự suy rằng giao dịch từ tài khoản cùng họ tên chắc chắn thuộc người yêu cầu; không tự duyệt thay đổi hợp đồng có hệ quả quyền lợi chỉ vì dữ liệu kỹ thuật khớp.

Nếu dữ liệu hợp đồng, sổ phí hoặc tra soát thay đổi sau duyệt, phải xác định trường nào khiến quyết định cần đánh giá lại. Ví dụ, một lệnh thu hồi mới từ đối tác hoặc một hồ sơ quyền lợi liên quan vừa được ghi nhận là dữ kiện có thể làm phương án trước không còn đủ điều kiện thực hiện.

## 9. Ví dụ hoàn chỉnh: 12 triệu đồng vào nhầm hợp đồng

### 9.1. Đề bài và dữ kiện đã xác minh

Doanh nghiệp giả lập Sao Việt nhận phản ánh ngày **12/11/2026**. Tất cả số tiền trong ca này là VND và không có phí dịch vụ, khoản khấu trừ, hoàn trước hoặc tra soát khác, trừ khi được nêu riêng.

| Dữ kiện | Giá trị |
|---|---|
| Giao dịch | T-610, chuyển khoản ngày 10/11/2026, thực nhận 12.000.000 đồng |
| Người thanh toán/yêu cầu | Bà An, tài khoản nguồn kết thúc 1268 đã xác minh |
| Hợp đồng dự định đóng | A-101, bên mua là bà An, người được bảo hiểm là con Bình |
| Loại phí dự định | Phí định kỳ, số phải đóng 12.000.000 đồng |
| Đích nhập nhầm | B-909, thuộc bên mua khác, sản phẩm khác |
| Ghi nhận thực tế | Phân bổ L-88: 8.000.000 đồng vào kỳ phí B-909; 4.000.000 đồng chờ phân bổ |
| Nguồn gốc sai sót | Nội dung chuyển khoản và giải trình được đối chiếu, xác minh là nhập nhầm số hợp đồng |
| Tác động B-909 | Được chuyên trách xác nhận có thể đảo L-88; không có quyền lợi, đơn vị quỹ hay thay đổi đã phát sinh phụ thuộc khoản này |
| Quyền nhận hoàn | Bộ phận có thẩm quyền xác nhận bà An được nhận khoản thu nhầm này về tài khoản nguồn theo quy tắc giả lập của ca |
| Yêu cầu chốt | Hoàn đủ 12.000.000 đồng; không chuyển sang A-101 |
| Nghĩa vụ tại A-101 | Chưa được thanh toán bằng T-610; lịch phí tiếp tục được xử lý theo hồ sơ A-101 |

Không suy thông tin người được bảo hiểm hay người thụ hưởng của B-909 để đưa vào thông báo cho bà An. Bộ dữ liệu học tập chỉ cần biết đây là đích sai thuộc người khác.

### 9.2. Phiếu quyết định xử lý đã điền

| Trường | Giá trị phương án |
|---|---|
| Hồ sơ chủ | RF-610 |
| Lý do | Sai hợp đồng, đã đối chiếu khoản thu và ý định thanh toán |
| Khoản hoàn được duyệt | 12.000.000 đồng từ nguồn T-610 |
| Phần cần đảo | L-88, 8.000.000 đồng, liên kết bút toán R-88 |
| Phần không cần đảo | 4.000.000 đồng đang chờ phân bổ |
| Người nhận/kênh | Bà An; tài khoản nguồn đã xác minh, không đổi tài khoản trong phương án |
| Điều kiện thực hiện | Giữ chỗ đủ nguồn, xác nhận phiên bản sổ, R-88 đã ghi nhận, không có lệnh cạnh tranh mới |
| Tác động B-909 | Khôi phục sổ phí theo kết quả nghiệp vụ được phê duyệt; không tự hủy hợp đồng |
| Tác động A-101 | Không ghi nhận đã đóng; thông báo riêng nghĩa vụ còn lại theo căn cứ hợp đồng |
| Kết thúc | Tiền hoàn đối soát thành công, nguồn không còn bị sử dụng trùng, hồ sơ tác động hoàn tất |

### 9.3. Dòng tiền và phân bổ từng bước

| Mốc | Đang ở B-909 | Chờ xử lý | Đã hoàn thành công | Giữ chỗ trong phần chờ xử lý |
|---|---:|---:|---:|---:|
| Trước sửa | 8.000.000 | 4.000.000 | 0 | 0 |
| Quyết định đã duyệt, chưa đảo | 8.000.000 | 4.000.000 | 0 | Giữ quyền xử lý các phần nguồn theo cơ chế nội bộ, chưa coi đủ tiền chờ chi |
| Đảo L-88 đã xác nhận | 0 | 12.000.000 | 0 | 12.000.000 |
| Đã gửi lệnh H-610, chưa rõ kết quả cuối | 0 | 12.000.000 | 0 | 12.000.000 |
| H-610 được đối soát thành công | 0 | 0 | 12.000.000 | 0 |

Tổng ba cột tiền đầu luôn là 12.000.000 đồng. Cột giữ chỗ không cộng vào tổng, vì chỉ mô tả phần tiền chờ xử lý không được cấp cho lệnh khác. Cơ chế giữ quyền trên phần còn phân bổ ở mốc thứ hai phải được phân biệt với xác nhận “đã sẵn sàng chi”; lệnh chi chỉ được gửi khi điều kiện giải phóng nguồn hoàn tất.

### 9.4. Ba lựa chọn thiết kế và lý do

**Lựa chọn 1: không tự chuyển tiền sang A-101.** Bà An đã chốt yêu cầu nhận lại tiền. Chuyển phân bổ là một phương án khác, có thể ảnh hưởng cách khách sắp xếp nguồn đóng phí. Muốn đổi phương án phải có yêu cầu và quyết định mới trước khi tiền đã chi.

**Lựa chọn 2: giữ nguyên lịch sử L-88 và ghi R-88 liên kết.** Việc xóa L-88 khiến khó chứng minh vì sao B-909 từng nhận xác nhận đóng phí. Cặp gốc/đảo giúp đối soát, sửa thông báo và xác định phiên bản dữ liệu mà các quyết định trước đã sử dụng.

**Lựa chọn 3: tách sửa B-909 khỏi tình trạng phí A-101.** Đã nhận tiền tại doanh nghiệp không tự chứng minh đúng nghĩa vụ phí của A-101 được hoàn thành. Nếu doanh nghiệp cần xử lý sai sót nội bộ hoặc áp dụng một quyết định khác về thời điểm ghi nhận, phải có căn cứ và thẩm quyền riêng, không âm thầm lùi ngày hiệu lực.

### 9.5. Nhánh ngoại lệ từ cùng ca

- **Bà An nộp thêm sao kê:** cập nhật RF-610 là tài liệu bổ sung, không tạo hồ sơ có hạn mức mới.
- **Tổng đài mở RF-611 cho T-610:** liên kết trùng với RF-610; chỉ một quyết định kinh tế được thực hiện.
- **Bà An đổi sang yêu cầu chuyển A-101 trước khi gửi lệnh:** thu hồi phương án hoàn chưa thực hiện, giải quyết giữ chỗ theo kiểm soát, duyệt chuyển phân bổ. Không giữ đồng thời hai quyền thực hiện 12.000.000 đồng.
- **Bà An đổi yêu cầu sau khi H-610 đã gửi và chưa rõ kết quả:** chưa chuyển A-101. Đối soát hoặc hủy lệnh theo khả năng kênh; chỉ quyết định tiếp khi tránh được sử dụng trùng nguồn.
- **Ngân hàng báo H-610 không thành công:** xác minh trạng thái cuối và tiền chưa ra; sửa lỗi kênh/đích theo quy trình. Không tự khôi phục L-88, vì B-909 vẫn là hợp đồng nhận nhầm.
- **Tài khoản nguồn đã đóng:** chuyển ngoại lệ xác minh người nhận và kênh phù hợp; không nhập tài khoản người thân từ một cuộc gọi rồi tiếp tục dùng phê duyệt cũ.
- **Phát hiện hồ sơ quyền lợi liên quan B-909 trước khi chi:** quay lại đánh giá phụ thuộc bằng dữ kiện mới; không để thông báo cũ “không có phụ thuộc” tiếp tục hợp thức hóa lệnh.

### 9.6. Tiêu chí nghiệm thu quan sát được

1. Khi chưa có báo có khớp T-610, chức năng chỉ cho tạo tra soát, không cho xác nhận hoàn 12.000.000 đồng thành công.
2. Khi L-88 chưa đảo theo điều kiện đã duyệt, H-610 chưa được gửi chi; hồ sơ hiển thị lý do đang chờ.
3. Sau R-88, sổ B-909 truy ngược được L-88 và RF-610; không còn tính 8.000.000 đồng này là phí đã đóng tại B-909.
4. Khi H-610 ở trạng thái kết quả chưa rõ, yêu cầu hoàn/chuyển cạnh tranh cùng nguồn bị chặn hoặc chỉ được dùng phần khác thật sự khả dụng.
5. Khi gửi lại cùng quyết định H-610, hệ thống trả mã lệnh cũ, không tăng tổng số tiền đã chi.
6. Khi người nhận thay đổi, hệ thống yêu cầu xác minh và duyệt lại; giữ nguyên bản quyết định cũ để kiểm toán.
7. Sau đối soát thành công, tổng đã hoàn T-610 là 12.000.000 đồng, số tiền đang phân bổ và chờ xử lý đều bằng 0.
8. A-101 không bị đánh dấu đã đóng chỉ vì RF-610 hoàn tất; B-909 không bị tự hủy vì một bút toán đảo.
9. RF-611 được ghi quan hệ trùng và không có nguồn khả dụng riêng.
10. Thông báo cho bà An không tiết lộ dữ liệu hợp đồng B-909 ngoài thông tin cần thiết đã được phép.

## 10. Khi khoản nộp nhầm đã liên quan sự kiện bảo hiểm

### 10.1. Tách ba câu hỏi, không ra một quyết định thay tất cả

1. Khoản tiền có thực sự bị ghi sai không, và được sửa bằng cách nào?
2. Tại thời điểm xảy ra sự kiện, hợp đồng nào, phiên bản nào và điều kiện nào có hiệu lực?
3. Hồ sơ quyền lợi nào hợp lệ, được chi theo phạm vi, mức khấu trừ, giới hạn và số tiền còn được trả nào?

Nhân viên thu phí có thể cung cấp chuỗi chứng từ và lịch sử phí. Bộ phận có thẩm quyền về hợp đồng/quyền lợi phải xử lý các câu hỏi còn lại. Không có quy tắc chung “đã xin hoàn tức là chưa từng được bảo hiểm” hoặc “đã đóng nhầm nhưng tiền có trong công ty nên mọi hợp đồng đều có hiệu lực”.

### 10.2. Dùng phiên bản tại ngày sự kiện, không lấy bản mới nhất

Ca độc lập giả lập: hợp đồng C-303 có phiên bản V2 áp dụng cho sự kiện ngày **15/10/2026**, sản phẩm sức khỏe có hạn mức chung năm bảo hiểm **100.000.000 đồng** và mức khấu trừ theo điều khoản giả lập. Phiên bản V3 tăng hạn mức từ ngày **01/11/2026**. Một khoản phí đang bị phản ánh nộp nhầm có liên quan kỳ phí của C-303.

Không lấy hạn mức V3 chỉ vì hồ sơ hoàn tiền hoặc hồ sơ quyền lợi được mở trong tháng 11. Cần xác định đúng phiên bản hợp đồng có hiệu lực tại ngày sự kiện; sau đó áp dụng đúng phạm vi bảo hiểm, mức khấu trừ, giới hạn và quy tắc cộng dồn của V2. Nếu việc sửa phí ảnh hưởng căn cứ hiệu lực, chuyển đánh giá trước khi kết luận; không tự sửa phiên bản để khớp phương án chi.

### 10.3. Hạn mức hoàn và hạn mức quyền lợi là hai sổ khác nhau

Giả sử theo kết quả chuyên môn đã xác minh trong ca C-303:

- Hạn mức chung V2: 100.000.000 đồng.
- Quyền lợi đã chi hợp lệ: 20.000.000 đồng.
- Khoản đang giữ chỗ hợp lệ cho hồ sơ CL-02: 10.000.000 đồng.
- Phần còn khả dụng để giữ chỗ quyền lợi mới: 70.000.000 đồng, trước các điều kiện khác.

Đây **không phải** số tiền được hoàn phí và cũng chưa phải số phải chi của một hồ sơ mới. Từng hồ sơ vẫn phải qua phạm vi, khấu trừ và giới hạn riêng theo sản phẩm; phải thống nhất khoản nào tính vào hạn mức chung.

Nếu khách bổ sung chứng từ cho CL-02, bổ sung vào CL-02 thay vì tạo một lần giữ chỗ 10.000.000 đồng nữa. Nếu mở hai hồ sơ cho cùng sự kiện, cần xác minh trùng; nếu là hai hồ sơ độc lập cùng dùng một hạn mức, việc cấp giữ chỗ phải xét đồng thời để không vượt 100.000.000 đồng. Khi giảm hoặc giải phóng giữ chỗ, chỉ phản ánh chênh lệch đã được quyết định, không cộng lại phần đã chi.

Quyết định hoàn một khoản nộp nhầm không tự bù trừ tiền bồi thường đã trả. Phát sinh nhu cầu điều chỉnh hay thu hồi quyền lợi phải là hồ sơ, căn cứ và quyết định riêng theo quy trình phù hợp. Ngược lại, thấy có hồ sơ quyền lợi không phải lý do để giữ vô thời hạn mọi khoản tiền không liên quan.

## 11. Đối soát và giao tiếp kết quả

### 11.1. Xử lý trạng thái chưa rõ mà không chi lại

Một lệnh có thể hết thời gian chờ phản hồi nhưng ngân hàng đã xử lý. Khi đó, `RESULT_UNKNOWN` nghĩa là chưa biết kết quả, không phải thất bại chắc chắn. Cần tra cứu bằng tham chiếu gốc, đối chiếu dữ liệu đối tác và sổ tiền trước khi gửi lại hoặc giải phóng giữ chỗ.

Nếu phải tạo lần thử mới, quan hệ giữa các lần thử phải rõ: lần thử trước đã bị hủy/chưa thực hiện hay đã thất bại cuối cùng? Tổng tác động kinh tế phải chỉ bằng số được duyệt. Một bản tin kết quả đến muộn không được tạo ghi nhận thành công lần hai.

Không chỉ đối soát danh sách lệnh đã tạo trong ngày. Cần có danh sách lệnh chưa rõ, tiền hoàn bị trả lại, hồ sơ đã đảo phân bổ nhưng chưa hoàn được, và tiền đối tác thu hồi ngoài luồng hoàn chủ động.

### 11.2. Thông báo theo từng giai đoạn

**Khi tiếp nhận:** xác nhận đã nhận phản ánh, mã hồ sơ, khoản giao dịch và nội dung cần đối chiếu; không hứa chắc số tiền/ngày nhận khi chưa duyệt.

**Khi cần bổ sung:** nói rõ tài liệu nào, để xác minh điều gì và gửi bằng kênh nào. Không bắt khách nộp lại một chứng từ đã hợp lệ chỉ vì hồ sơ chuyển bộ phận.

**Khi duyệt:** nêu phương án, số tiền, các khoản khấu trừ nếu có căn cứ, người nhận đã che bớt, kênh xử lý và phạm vi ảnh hưởng hợp đồng đã xác định. Thời gian dự kiến phải theo kênh/quy tắc thực tế, không lấy một con số của doanh nghiệp khác.

**Khi hoàn tất:** phân biệt “đã gửi yêu cầu hoàn” với “đã đối soát hoàn thành công”. Nếu chỉ biết phía doanh nghiệp đã chuyển, nói đúng mức xác minh và cung cấp đường tra cứu tiếp.

Ví dụ thông báo hoàn tất của ca giả lập T-610: “Khoản hoàn 12.000.000 đồng của hồ sơ RF-610 đã được đối soát thành công về tài khoản đã xác minh kết thúc 1268. Khoản này không được ghi nhận đóng phí cho A-101. Vui lòng kiểm tra thông tin nghĩa vụ phí A-101 trong thông báo riêng.” Không đưa thông tin cá nhân của bên mua B-909 vào thông báo.

### 11.3. Chỉ số vận hành có ý nghĩa

Theo dõi số hồ sơ theo lý do nhầm, giai đoạn chờ và kênh phát sinh; tỷ lệ phải điều chỉnh sau hoàn; hồ sơ đã đảo nhưng chưa chi; tuổi của lệnh chưa rõ; số lần chặn hoàn trùng; và số trường hợp phải sửa thông báo phí/hiệu lực.

Không coi mọi hồ sơ xử lý nhanh là tốt nếu đã bỏ qua người nhận hoặc tác động hợp đồng. Cũng không dùng “đang chờ khách” để che thời gian chờ nội bộ. Khi đo thời gian xử lý, cần chỉ rõ mốc bắt đầu, mốc hồ sơ đủ điều kiện và thời gian phụ thuộc đối tác.

## 12. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả cụ thể | Cách sửa đặc tả |
|---|---|---|
| Hoàn theo ảnh chuyển tiền, chưa khớp thực nhận | Chi tiền cho giao dịch chưa tới hoặc ảnh trùng | Bắt buộc liên kết nguồn thực nhận và kết quả đối soát |
| Coi người gửi luôn là người nhận hợp lệ | Hoàn sai người trong thanh toán hộ hoặc tranh chấp | Ma trận vai trò, căn cứ nhận và quy tắc theo kênh |
| Chỉ sửa số hợp đồng trên bản ghi cũ | Mất lịch sử thông báo và tác động từng thời điểm | Giữ bản gốc, tạo điều chỉnh liên kết |
| Hoàn đủ tiền nhưng để nguyên phí đã ghi vào hợp đồng sai | Cùng nguồn tiền vừa trả ra vừa duy trì nghĩa vụ phí | Kiểm tra bảo toàn nguồn và kết quả đảo/phân bổ |
| Thấy gửi lệnh bị chờ quá lâu thì tạo lệnh khác | Khách nhận hai lần khi phản hồi cũ về muộn | Trạng thái chưa rõ, tra cứu tham chiếu và khóa xử lý lặp |
| Hai bộ phận duyệt hai hồ sơ cùng nguồn | Tổng hoàn vượt khoản nhận | Giữ chỗ theo phần nguồn, xác nhận phiên bản và liên kết hồ sơ |
| Tự chuyển sang sản phẩm đúng thay yêu cầu hoàn | Thực hiện khác ý chí đã xác nhận của khách | Duyệt lại phương án trước thực hiện; không chạy song song |
| Dùng quy tắc hủy hợp đồng để tính hoàn nộp nhầm | Áp khoản khấu trừ sai hoặc bỏ qua nghiệp vụ hợp đồng | Phân loại lý do và nguồn căn cứ riêng |
| Tự hủy hợp đồng khi đảo phí | Có thể làm sai quyết định hiệu lực và quyền lợi | Tách bút toán thu phí khỏi quyết định hợp đồng có thẩm quyền |
| Dùng phiên bản sản phẩm hiện tại cho sự kiện cũ | Sai phạm vi, khấu trừ và giới hạn chi trả | Khóa phiên bản tại ngày sự kiện, kiểm tra lịch sử hiệu lực |
| Tạo hồ sơ mới cho mỗi lần bổ sung | Tăng giả số vụ việc hoặc giữ chỗ lặp | Phân loại bổ sung/trùng/mới, quản lý phiên bản chứng cứ |
| Đóng hồ sơ khi tiền đã chi nhưng sổ chưa khớp | Tồn tại phí ảo hoặc sai nghĩa vụ ở hai hợp đồng | Điều kiện đóng bao gồm tiền, phân bổ và tác động hợp đồng |

## 13. Bài thực hành

Các bài tập dưới đây độc lập, không cộng dồn dữ kiện hoặc số tiền giữa các bài. Chỉ sử dụng quy tắc giả lập được nêu trong từng đề.

### Bài 1. Phân loại đúng trước khi tính tiền

Ba phản ánh:

- A: khách định đóng hợp đồng P nhưng nhập Q; tiền đang chờ phân bổ, đã có báo có.
- B: khách đã đóng đúng hợp đồng R, sau đó muốn mua sản phẩm khác và xin “hoàn nộp nhầm”.
- C: cổng gửi hai thông báo thành công cùng mã giao dịch, ngân hàng chỉ xác nhận một lần ghi nợ và doanh nghiệp một lần báo có.

Hãy phân loại từng trường hợp, nêu điều không được suy ra và bước tiếp theo.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

A là phản ánh sai hợp đồng cần xác minh quyền yêu cầu, đích và người nhận; có thể xem xét hoàn hoặc chuyển nếu đủ điều kiện, không cần đảo một phân bổ chưa tồn tại. B chưa có bằng chứng sai sót thanh toán; cần xác định nghiệp vụ thay đổi/chấm dứt phù hợp, không tự dùng cách tính hoàn nộp nhầm. C là khả năng trùng thông báo, chưa phải nộp hai lần; liên kết một giao dịch kinh tế và tra soát khác biệt trước khi tạo bất kỳ khoản hoàn nào.

</details>

### Bài 2. Tính khả dụng theo phần nguồn

Khoản thực nhận 18.000.000 đồng đã được xác minh toàn bộ đủ điều kiện xử lý hoàn. Có 5.000.000 đồng đã hoàn thành công và 7.000.000 đồng đang được giữ chỗ cho một lệnh chưa rõ kết quả. Không có phân bổ, phí, thu hồi hay hồ sơ khác. Một yêu cầu mới đề nghị hoàn 8.000.000 đồng từ chính nguồn này.

Tính số khả dụng cho yêu cầu mới. Có thể giải phóng ngay 7.000.000 đồng vì lệnh cũ hết thời gian chờ phản hồi không?

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Khả dụng mới = 18.000.000 − 5.000.000 − 7.000.000 = 6.000.000 đồng. Yêu cầu 8.000.000 đồng chưa thể được cấp đủ nguồn; cần thông báo chênh lệch và xử lý theo yêu cầu đã xác nhận. Không giải phóng 7.000.000 đồng chỉ vì hết thời gian chờ; phải xác minh kết quả hoặc hủy hợp lệ để tránh khoản chi thành công đến muộn làm tổng hoàn vượt nguồn.

</details>

### Bài 3. Nhầm loại phí trong cùng hợp đồng

Khách dự định đóng phí định kỳ 9.000.000 đồng cho S-505. Hệ thống đã ghi thành phí đóng thêm và chạy xử lý sản phẩm liên kết đầu tư. Khách gửi một yêu cầu chuyển sang phí định kỳ, không yêu cầu nhận tiền về. Nhân viên đề xuất đổi trường loại phí và lùi ngày ghi nhận về ngày chuyển tiền.

Hãy chỉ ra ít nhất bốn điều cần xác minh, phương án nào chưa được làm ngay và điều kiện nghiệm thu chính.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Cần xác minh dữ liệu lựa chọn lúc thanh toán; tiền thực nhận và lịch sử phân bổ; quy tắc sản phẩm áp dụng; xử lý đơn vị quỹ/giá trị/phí đã phát sinh; căn cứ thời điểm ghi nhận; quyền yêu cầu và tác động phí định kỳ/hiệu lực. Chưa được ghi đè loại phí, tự lùi ngày hay tạo hoàn ngân hàng trái yêu cầu. Phương án cần chuyên trách sản phẩm và thẩm quyền phù hợp. Nghiệm thu phải truy ngược gốc/điều chỉnh, không tạo thêm tiền thu, không còn tính trùng ở phần đóng thêm, và kết quả phí định kỳ/hiệu lực đúng quyết định đã duyệt.

</details>

### Bài 4. Hai hồ sơ, một nguồn, đổi người nhận

RF-A và RF-B cùng phản ánh giao dịch 15.000.000 đồng. RF-A đã được duyệt hoàn về phương tiện gốc và đang giữ chỗ toàn bộ nguồn, chưa gửi chi. RF-B được mở qua tổng đài, đính kèm sao kê rõ hơn, đồng thời yêu cầu nhận vào tài khoản của người thân. Người liên hệ nói RF-B là “hồ sơ bổ sung nên không cần duyệt lại”.

Hãy mô tả cách liên kết hồ sơ, xử lý tài liệu và thay đổi người nhận, cùng hai tiêu chí chặn chi sai.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

Liên kết RF-B với RF-A theo cùng nguồn; sao kê là tài liệu bổ sung, không tạo thêm khả dụng. Đề nghị đổi người nhận là thay đổi quan trọng, không phải chỉ bổ sung chứng từ. Phải xác minh căn cứ ngoại lệ và duyệt lại trước thực hiện, hoặc giữ phương án cũ nếu không đổi và được xác nhận phù hợp. Chặn RF-B tạo lệnh sử dụng 15.000.000 đồng đang giữ cho RF-A; chặn mọi lệnh dùng người nhận mới bằng phê duyệt cũ. Nếu thu hồi quyết định cũ, phải quản lý giữ chỗ để không tạo khoảng hở cấp trùng nguồn.

</details>

### Bài 5. Sự kiện cũ, hồ sơ bổ sung và hạn mức chung

Một sản phẩm sức khỏe giả lập có V1 hiệu lực tới hết 30/09/2026, hạn mức chung 80.000.000 đồng; V2 từ 01/10/2026 tăng lên 120.000.000 đồng. Sự kiện xảy ra 25/09/2026. Chuyên trách đã xác nhận V1 là phiên bản áp dụng và các khoản sau cùng dùng một hạn mức năm: đã chi 30.000.000 đồng, giữ chỗ CL-X 15.000.000 đồng. Không có khoản khác.

Ngày 10/10, khách bổ sung chứng từ cho CL-X; một nhân viên đồng thời mở CL-Y cho cùng sự kiện với cùng khoản chi phí. Ngày 11/10, hồ sơ thu phí phát hiện một khoản nộp nhầm có thể ảnh hưởng lịch phí của hợp đồng.

Tính khả dụng hạn mức trước khi đánh giá khoản mới; nêu cách xử lý CL-Y và hồ sơ phí. Có được lấy 120.000.000 đồng hoặc tự bù trừ số tiền hoàn với quyền lợi không?

<details>
<summary>Gợi ý đối chiếu bài 5</summary>

Khả dụng giữ chỗ quyền lợi mới ban đầu là 80.000.000 − 30.000.000 − 15.000.000 = 35.000.000 đồng, chưa phải số tiền phải chi. Dùng V1 theo dữ kiện đã xác minh, không dùng V2 theo ngày nộp bổ sung. Bổ sung vào CL-X; CL-Y có dấu hiệu trùng phải liên kết và kiểm tra, không tự cấp thêm giữ chỗ cho cùng chi phí. Phát hiện phí phải chuyển đánh giá tác động và kiểm tra lại căn cứ liên quan trước quyết định thích hợp; không tự hủy quyền lợi, không tự bù trừ khoản hoàn phí với quyền lợi. Sổ nguồn hoàn phí và sổ hạn mức quyền lợi tách biệt nhưng liên kết hồ sơ khi cần.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao báo có tại doanh nghiệp chưa đủ chứng minh hợp đồng dự định đã đóng phí?
2. Người thanh toán và người thụ hưởng khác nhau ở điểm nào trong xử lý hoàn nộp nhầm?
3. Khi nào cần đảo phân bổ trước khi hoàn, và vì sao không nên xóa bản ghi gốc?
4. Hồ sơ bổ sung khác hồ sơ mới ở đâu khi cùng liên quan một giao dịch?
5. Vì sao giữ chỗ không được cộng thêm vào phương trình đối chiếu tiền mặt?
6. Phản hồi gửi lệnh quá thời gian chờ có cho phép chi lại ngay không?
7. Tại sao nhầm sản phẩm liên kết đầu tư không thể luôn sửa bằng đổi mã loại phí?
8. Vì sao quyết định hoàn phí không đủ để kết luận phạm vi bảo hiểm cho sự kiện đã xảy ra?

<details>
<summary>Đáp án định hướng cho 8 câu tự kiểm tra</summary>

1. Báo có mới chứng minh nguồn tiền; còn cần đối chiếu hợp đồng, loại phí, kỳ phí và lịch sử phân bổ thực tế.
2. Người thanh toán thực hiện giao dịch; người thụ hưởng nhận tiền bảo hiểm theo căn cứ hợp đồng. Quyền nhận hoàn phải xác định riêng, không lấy tự động từ một trong hai vai trò.
3. Khi tiền đã phân bổ và cần giải phóng khỏi đích sai theo phương án được duyệt. Giữ gốc cùng điều chỉnh giúp truy vết các trạng thái và thông báo từng phát sinh.
4. Bổ sung làm đầy đủ bằng chứng của yêu cầu đã có, không tăng nguồn; yêu cầu mới phải có khoản thu hoặc phần còn lại độc lập, xác minh được.
5. Giữ chỗ là ràng buộc trên tiền đang tồn tại, không phải khoản thu hoặc tiền ra mới; cộng thêm sẽ đếm đôi.
6. Không. Phải làm rõ kết quả cũ qua tham chiếu và đối soát; chỉ gửi lại theo cơ chế không tạo thêm tác động kinh tế.
7. Vì có thể đã phát sinh đơn vị quỹ, phí và giá trị phụ thuộc; cần quy tắc sản phẩm, định giá, thẩm quyền và lịch sử điều chỉnh.
8. Hiệu lực và quyền lợi cần xét căn cứ tại ngày sự kiện, đúng phiên bản, phạm vi, khấu trừ, giới hạn và số còn được chi; một quyết định dòng tiền không thay thế chúng.

</details>

## 15. Checklist nghiệm thu

- [ ] Phân biệt sai hợp đồng, sai sản phẩm, sai loại phí và đổi ý tham gia.
- [ ] Có giao dịch gốc cùng bằng chứng tiền doanh nghiệp thực nhận.
- [ ] Có số tiền, tiền tệ và dùng thống nhất tổng tiền gốc với các dòng hoàn/thu hồi riêng.
- [ ] Lưu riêng đích dự định, đích đã ghi và kết quả xác minh.
- [ ] Phân biệt người thanh toán, bên mua, người được bảo hiểm và người thụ hưởng.
- [ ] Người nhận hoàn có căn cứ, phương thức xác minh và kênh phù hợp.
- [ ] Không tiết lộ dữ liệu người khác do nhập nhầm số hợp đồng.
- [ ] Hồ sơ bổ sung, trùng và yêu cầu mới được phân loại theo nguồn tiền.
- [ ] Có phương án rõ: hoàn, chuyển phân bổ, chờ xác minh hoặc chuyển nghiệp vụ khác.
- [ ] Đã đánh giá phụ thuộc ở hợp đồng nhận sai và nghĩa vụ của hợp đồng dự định.
- [ ] Gốc và bút toán điều chỉnh liên kết được, không ghi đè lịch sử.
- [ ] Mọi phí/khấu trừ có căn cứ áp dụng riêng, không suy từ chi phí nội bộ.
- [ ] Giữ chỗ và kiểm tra khả dụng được xác nhận trên cùng phiên bản nguồn.
- [ ] Chống thực hiện lặp ở cả yêu cầu nội bộ và kết quả đối tác.
- [ ] Có đường xử lý lệnh chưa rõ, thất bại cuối cùng và tiền hoàn bị trả lại.
- [ ] Thay đổi người nhận, số tiền hoặc phương án được kiểm tra và duyệt lại.
- [ ] Nếu có sự kiện bảo hiểm, dùng phiên bản có hiệu lực tại ngày sự kiện.
- [ ] Phạm vi, khấu trừ, giới hạn, hồ sơ bổ sung/trùng và hạn mức chung được kiểm tra theo sản phẩm.
- [ ] Sổ hạn mức quyền lợi tách với sổ nguồn hoàn; không tự bù trừ hai nghiệp vụ.
- [ ] Đóng hồ sơ khi tiền, phân bổ, tác động hợp đồng và thông báo đều có kết quả đối chiếu.

## 16. Kết luận

Một thiết kế hoàn nộp nhầm đáng tin cậy cần trả lời được: **tiền nào, nhầm ở đâu, ai được yêu cầu và nhận, bao nhiêu còn được xử lý, ảnh hưởng hợp đồng nào, và bằng chứng nào xác nhận đã hoàn đúng một lần**. Đặc tả tốt không che phần chưa rõ bằng một nút “hoàn tất”; nó đưa từng điểm chưa rõ về đúng người quyết định và bảo toàn lịch sử để xử lý tiếp.

## 17. Tài liệu tham khảo

**Nguồn chính thức đã đối chiếu ngày 17/12/2026:**

1. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH trên Công báo Chính phủ](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf). Đối chiếu Điều 4 và Điều 17 cho phân biệt chủ thể cùng nội dung hợp đồng; không suy ra một quy trình hoàn nộp nhầm thống nhất cho mọi sản phẩm.
2. [AIA Việt Nam, Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html), phiên bản V2025.1, hiệu lực 11/09/2025. Tham khảo có giới hạn theo chính dịch vụ/kênh và nhánh giao dịch được nêu.
3. [AIA Việt Nam, Các kênh và cách kiểm tra đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo cấu trúc thông tin thanh toán và chứng từ đối chiếu, không dùng làm cam kết xử lý của doanh nghiệp giả lập.
4. [Manulife Việt Nam, Hướng dẫn thanh toán phí bảo hiểm](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo việc phân biệt thành phần thanh toán và kênh; điều kiện cụ thể có thể thay đổi.

Các bảng quyết định, trạng thái, công thức kiểm soát nguồn và tình huống trong bài là thiết kế minh họa do bài học đề xuất. Khi áp dụng, phải xác nhận với nghiệp vụ, sản phẩm, thanh toán và bộ phận có thẩm quyền dựa trên hồ sơ cùng quy định có hiệu lực thực tế.
