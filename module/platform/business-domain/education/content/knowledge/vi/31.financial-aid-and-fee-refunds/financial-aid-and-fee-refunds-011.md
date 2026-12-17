# Phê duyệt hoàn tiền và xác nhận đã chi trả

> **Trọng tâm bài học:** Tách quyết định cho phép hoàn khỏi kết quả chi tiền, đồng thời truy từng khoản về đúng lần đăng ký, nguồn đóng và người có quyền nhận. **Nguyên tắc cốt lõi:** Chỉ xác nhận đã chi đủ khi tiền chi ròng cho từng người nhận khớp nghĩa vụ hiện hành, có bằng chứng đối soát và không còn sai lệch mở; một chữ ký duyệt hoặc lệnh đã gửi không thay thế các điều kiện này.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt căn cứ được hoàn, quyết định đã duyệt, nghĩa vụ chi và lần thử thanh toán trong cùng hồ sơ.
- Kiểm chứng phạm vi hoàn bằng cơ sở đào tạo, phiên bản chính sách, lần đăng ký/lần thi và phân bổ nguồn thu cụ thể.
- Tính số chi tiền, cấn trừ, đã chi ròng và còn phải chi khi có trả một phần, thông báo trùng hoặc giao dịch trả lại.
- Thiết kế quyết định có nhiều người nhận, điều kiện chi và bằng chứng nghiệm thu đủ để tra cứu độc lập.
- Xử lý lệnh chưa rõ kết quả, đổi người nhận và hai hồ sơ tranh cùng phần tiền mà không tạo thêm quyền lợi hoàn.

## 1. Hai quyết định không được nhập làm một

Trong quản lý đào tạo, **phê duyệt hoàn tiền** là quyết định cho phép cơ sở giáo dục hoàn một số tiền xác định, theo một căn cứ và một phiên bản chính sách xác định. **Xác nhận đã chi trả** là kết luận về việc thực hiện quyết định đó, dựa trên bằng chứng tiền đã được chuyển thành công tới đúng người nhận theo tiêu chí đối soát của cơ sở.

Hai việc có thể cách nhau nhiều ngày, nằm ở hai kỳ kế toán khác nhau và do hai bộ phận chịu trách nhiệm. Một hồ sơ đã được duyệt vẫn có thể chưa lập lệnh chi, đang chờ ngân hàng, bị trả lại tiền hoặc mới trả một phần. Ngược lại, một khoản tiền đã chuyển đi nhưng không có quyết định hợp lệ phải được xử lý như một sai lệch, không được hợp thức hóa chỉ bằng cách đánh dấu hồ sơ là đã duyệt.

Bài học thuộc nghiệp vụ hỗ trợ và hoàn phí của cơ sở giáo dục, tập trung vào đoạn từ kiểm tra hồ sơ hoàn đến xác nhận kết quả chi trả. Các mức tiền, mốc thời gian và tên chính sách dưới đây là **dữ kiện giả định để học**, không phải quy định pháp luật hay quy định chung của mọi trường.

### Các phân biệt cần giữ xuyên suốt

Trong mọi hồ sơ, cần giữ rõ các điểm sau:

- Người học có căn cứ được hoàn, người có thẩm quyền đã duyệt và người nhận đã được chi trả là ba khẳng định khác nhau.
- Số được hoàn theo chính sách, số thực chi bằng tiền, số cấn trừ và số đã trả ròng cần được theo dõi riêng.
- Một quyết định hoàn có thể cần nhiều dòng người nhận, nhiều đợt chi và nhiều lần thử chuyển tiền.
- Kết quả hoàn phải truy được về cơ sở, chính sách, khoản thu và lần đăng ký cụ thể, không chỉ về tên người học hoặc mã học phần.

## 2. Xác định đúng đối tượng được hoàn

### 2.1. Từ học phần đến khoản thu có thể hoàn

Các khái niệm đào tạo liên quan nhưng không thay thế nhau:

| Khái niệm | Ý nghĩa trong hồ sơ hoàn | Lỗi nếu nhập nhằng |
|---|---|---|
| Học phần | Đơn vị kiến thức, tín chỉ trong chương trình | Hoàn mọi khoản của cùng học phần dù người học chỉ rút một lần học |
| Lớp học phần | Một lần mở lớp của học phần, gắn lịch học và đơn vị tổ chức | Không phân biệt rút lớp cũ với chuyển sang lớp khác |
| Kỳ đào tạo | Bối cảnh mở lớp, đăng ký và áp dụng mốc học vụ | Áp sai lịch rút học hoặc nhầm với kỳ kế toán chi tiền |
| Lần đăng ký | Sự kiện người học đăng ký một lớp học phần cụ thể | Hoàn cả lần đăng ký lại đã học thay vì lần bị hủy |
| Lần thi | Một lần dự thi hoặc thi lại có điều kiện và khoản phí riêng nếu có | Tự động hoàn phí thi chỉ vì học phí được hoàn |
| Dòng nghĩa vụ thu và phân bổ khoản thu | Căn cứ xác định khoản nào đã phát sinh, đã thanh toán, còn có thể hoàn | Dùng tổng số dư tài khoản người học thay cho nguồn tiền của khoản hoàn |

Ví dụ: người học rút lần đăng ký `DK-101`, sau đó đăng ký lại cùng học phần ở `DK-205`. Quyết định hoàn cho `DK-101` không được làm giảm học phí của `DK-205`. Một lần thi lại `THI-03` vẫn cần được xét riêng, ngay cả khi hai lần đăng ký cùng có mã học phần `HP101`.

Chương trình áp dụng cho khóa giúp kiểm tra học phần, tín chỉ và quan hệ với lần đăng ký; không tự xác định tỷ lệ hoàn phí. Việc học lại hoặc được công nhận tín chỉ có thể dẫn tới một quyết định học vụ riêng, nhưng không tự tạo quyền hoàn khoản thu của lần đăng ký khác.

### 2.2. Mỗi dòng đề nghị hoàn phải chỉ rõ phạm vi

Một dòng hoàn nên trả lời được các câu hỏi sau:

1. Cơ sở nào chịu trách nhiệm thu và quyết định hoàn? Khoa hoặc đơn vị đào tạo xác nhận sự kiện học vụ nhưng có được quyền quyết định chi không?
2. Người học nào, kỳ nào, học phần nào, lớp học phần nào và lần đăng ký nào liên quan?
3. Khoản hoàn là học phí, phí dịch vụ, lệ phí thi, tiền ký quỹ hay khoản khác?
4. Khoản tiền gốc đã được thu bằng giao dịch nào, do ai đóng và đã phân bổ vào nghĩa vụ thu nào?
5. Sự kiện nào tạo căn cứ hoàn: lớp không mở, rút đúng hạn, đóng thừa, quyết định miễn giảm sau khi đã thu hay sự kiện khác?
6. Chính sách phiên bản nào quy định điều kiện, tỷ lệ, hạn mức, người nhận và thẩm quyền?

Không phải trường hợp giảm nghĩa vụ thu nào cũng sinh ra chi tiền. Nếu khoản học phí chưa được đóng, kết quả có thể chỉ là điều chỉnh khoản phải thu. Nếu đã đóng một phần, phải xác định phần tiền đã thu còn khả dụng để hoàn; không lấy toàn bộ mức giảm làm số tiền sẽ chuyển.

## 3. Khóa căn cứ theo cơ sở và phiên bản chính sách

### 3.1. Quyết định cần một bộ căn cứ có thể tái lập

Hồ sơ trình duyệt cần giữ lại ảnh chụp nghiệp vụ của ít nhất các thông tin:

- Mã cơ sở và đơn vị chịu trách nhiệm khoản thu.
- Mã chính sách, phiên bản, thời gian hiệu lực và phạm vi áp dụng.
- Sự kiện dùng để chọn chính sách: ngày tiếp nhận yêu cầu, ngày rút được công nhận hay ngày lớp bị hủy, theo đúng quy tắc của phiên bản đó.
- Các mốc học vụ thực tế và chứng từ xác nhận, kèm nguồn phát hành.
- Công thức tính, cơ sở tính và kết quả làm tròn theo chính sách.
- Nguồn đóng tiền, người có quyền nhận lại và điều kiện của tài trợ hoặc học bổng liên quan.
- Những ngoại lệ được chấp thuận, người có thẩm quyền và lý do.

Ngày bấm nút duyệt không mặc nhiên là ngày chọn chính sách. Một trường có thể quy định hồ sơ rút học được xét theo ngày rút hợp lệ; trường khác có quy tắc khác. Phải ghi rõ quy tắc lựa chọn, không suy từ phiên bản đang mới nhất.

Khi cơ sở ban hành phiên bản mới, quyết định đã duyệt không tự được tính lại. Nếu có điều khoản hồi tố, hồ sơ cần một quyết định điều chỉnh liên kết với quyết định trước, thể hiện chênh lệch và cách xử lý phần đã chi. Không thay bản tính cũ rồi làm mất căn cứ đã dùng.

### 3.2. Tách chính sách gốc và ngoại lệ

Một hồ sơ quá hạn rút học nhưng được xem xét do hoàn cảnh đặc biệt không nên được ghi như hồ sơ đúng hạn. Cần giữ cả kết quả theo chính sách thông thường và quyết định ngoại lệ. Điều này giúp phân biệt tiền được hoàn do quyền lợi chung với tiền được hoàn theo thẩm quyền đặc biệt.

Nếu đề nghị vượt hạn mức của người duyệt, kết quả đúng là chuyển cấp có thẩm quyền hoặc trả hồ sơ, không chia nhỏ khoản hoàn để đi dưới ngưỡng phê duyệt. Ngưỡng được tính theo hồ sơ, người nhận, kỳ hay nhóm giao dịch phải do chính sách cơ sở quy định rõ.

## 4. Hồ sơ sẵn sàng trình duyệt gồm những gì?

### 4.1. Kiểm tra học vụ, nguồn tiền và quyền nhận

| Nhóm kiểm tra | Nội dung cần xác nhận | Khi chưa đủ căn cứ |
|---|---|---|
| Sự kiện học vụ | Lần đăng ký đã được hủy/rút hợp lệ; ngày hiệu lực; lớp bị ngừng nếu có | Chờ xác nhận học vụ, chưa kết luận đủ điều kiện hoàn |
| Điều kiện hoàn | Phiên bản chính sách đúng; loại phí được hoàn; tỷ lệ; ngoại lệ | Yêu cầu bổ sung hoặc chuyển thẩm quyền |
| Tiền đã thu | Giao dịch thu đã xác nhận; phân bổ đúng khoản; chưa bị đảo hoặc hoàn trước | Đối soát nguồn thu, tránh hoàn tiền chưa thực thu |
| Số tiền khả dụng | Trừ phần đã hoàn ròng và phần đang được dành cho các hồ sơ hoàn khác | Giữ hồ sơ để xử lý trùng hoặc xung đột |
| Nguồn tài trợ | Phần do người học, doanh nghiệp, quỹ hoặc nguồn khác đóng | Xác định người được nhận lại từng phần |
| Người nhận | Danh tính, quyền nhận, thông tin thanh toán và ủy quyền nếu có | Bổ sung chứng từ nhận thay hoặc xác minh thông tin |
| Cấn trừ | Có được cấn trừ hay không, với nghĩa vụ nào, cần đồng ý của ai | Không tự cấn trừ chỉ vì hệ thống hiện có công nợ |
| Thuế/chứng từ | Chứng từ điều chỉnh cần có theo quy định áp dụng của cơ sở | Giao bộ phận phụ trách kiểm tra, không tự suy kết luận pháp lý |

Người học không luôn là người nhận toàn bộ tiền hoàn. Phần doanh nghiệp tài trợ có thể phải trả về doanh nghiệp; học bổng cấp trực tiếp có thể có điều kiện thu hồi riêng. Phải phân biệt **người học được hỗ trợ**, **bên đã đóng tiền** và **bên có quyền nhận tiền hoàn**. Không lấy tài khoản ngân hàng của người học làm mặc định cho mọi nguồn đóng.

### 4.2. Không để hai hồ sơ sử dụng cùng một phần tiền

Trong lúc hồ sơ A chờ duyệt hoặc đã duyệt chờ chi, hồ sơ B có thể đề nghị hoàn cùng khoản đóng thừa. Nếu chỉ kiểm tra tiền đã chi, cả hai đều thấy đủ số dư và cùng được duyệt.

Do đó, cơ sở cần quy tắc giữ chỗ số tiền cho hồ sơ đang xử lý, thời điểm bắt đầu giữ chỗ và cách giải phóng khi từ chối/hủy. Số tiền đang được giữ chỗ không phải tiền đã hoàn, nhưng cũng không còn tự do để cam kết cho một hồ sơ khác. Việc lập lệnh chi lại cho cùng một quyết định không được tạo thêm quyền hoàn mới.

## 5. Phê duyệt là chấp thuận một cấu phần tiền cụ thể

### 5.1. Phân rã số tiền trước khi duyệt

Có thể dùng mô hình tính sau cho từng dòng hoàn, sau đó cộng theo đúng phạm vi hồ sơ:

```text
Quyền lợi hoàn theo căn cứ
  = Phần được hoàn theo chính sách + Phần ngoại lệ được phép

Giá trị xử lý đã duyệt
  = Tiền hoàn dự kiến chi + Giá trị cấn trừ được duyệt
```

Hai công thức không thay thế kiểm tra nguồn thu. Nếu quyền lợi hoàn lớn hơn tiền đã thu còn khả dụng, cần tách phần giảm nghĩa vụ chưa thu khỏi phần thực sự được chi tiền hoặc cấn trừ. Khoản phải thu chưa thanh toán không thể được xem như tiền mặt của người học đang nằm tại cơ sở.

Ví dụ độc lập: người học đã nộp 2.000.000 đồng; chính sách xác định 1.500.000 đồng được hoàn. Nếu cơ sở cho phép và hồ sơ hợp lệ chấp thuận cấn trừ 300.000 đồng công nợ, quyết định phải ghi rõ 300.000 đồng cấn trừ và 1.200.000 đồng chi tiền. Không ghi đã chuyển 1.500.000 đồng. Cấn trừ chỉ hoàn tất khi nghĩa vụ đích đã được điều chỉnh thành công và có dấu vết, không phải khi người duyệt chọn một ô trên hồ sơ.

Nếu không có căn cứ cấn trừ, không được tự trừ khoản nợ khác vào tiền hoàn. Đặc biệt, không dùng phần tiền phải trả nhà tài trợ để xóa công nợ cá nhân của người học nếu điều kiện tài trợ không cho phép.

### 5.2. Nội dung tối thiểu của quyết định

Một quyết định có thể được kiểm tra độc lập cần có:

- Mã quyết định và phiên bản quyết định.
- Các dòng khoản thu, lần đăng ký/lần thi liên quan và số tiền được duyệt của từng dòng.
- Cơ sở chính sách và bản tính đã được chốt.
- Người nhận hợp lệ của từng phần tiền và nguồn đóng tương ứng.
- Giá trị chi tiền, giá trị cấn trừ, loại tiền và quy tắc làm tròn.
- Người duyệt, chức danh/thẩm quyền, thời điểm quyết định và phạm vi được duyệt.
- Điều kiện trước khi được chi, nếu có, chẳng hạn xác minh tài khoản nhận.
- Lý do từ chối hoặc chấp thuận một phần đối với phần đề nghị còn lại.

Một quyết định có điều kiện chưa đủ để xuất tiền khi điều kiện đó chưa được đáp ứng. Cần hiển thị rõ điều kiện đang chờ; không chỉ dùng một trạng thái “Đã duyệt” khiến kế toán hiểu rằng có thể chi ngay.

### 5.3. Phân tách trách nhiệm theo rủi ro

Thông thường, đơn vị học vụ xác nhận sự kiện, bộ phận tài chính kiểm tra nguồn thu và bản tính, người có thẩm quyền quyết định, còn bộ phận chi trả thực hiện và đối soát. Cách phân quyền cụ thể phụ thuộc quy mô và quy chế cơ sở.

Điểm cần bảo vệ là người đề xuất không tự xác nhận toàn bộ các khâu nhạy cảm của chính hồ sơ đó mà không có kiểm soát độc lập. Các hành vi như đổi người nhận, tăng số tiền, duyệt ngoại lệ hoặc xác nhận chi thủ công cần dấu vết và quyền hạn tương ứng, không chỉ một quyền chung “sửa hồ sơ”.

## 6. Từ quyết định đến lệnh chi

### 6.1. Một quyết định không tương đương một giao dịch ngân hàng

Quyết định được duyệt có thể được thực hiện bằng nhiều dòng chi:

- Hai nguồn đóng dẫn đến hai người nhận.
- Một phần nhận ngay, phần còn lại chờ xác minh quyền nhận.
- Nhiều đợt thanh toán theo phương thức được chính sách cho phép.
- Một lần chuyển thất bại cần thử lại nhưng không thay đổi quyền lợi hoàn.

Nên phân biệt ba định danh: **quyết định hoàn**, **dòng nghĩa vụ chi cho người nhận** và **lần thử thanh toán**. Lần thử thứ hai vẫn thực hiện cùng nghĩa vụ chi còn thiếu, không phải một khoản hoàn thứ hai.

Trước khi phát hành một lệnh chi, cần kiểm tra lại quyết định còn hiệu lực, điều kiện chi đã đủ, số tiền còn phải chi, người nhận hiện hành đã được xác minh và không có lệnh khác đang chờ kết quả cho cùng phần tiền. “Chưa nhận được phản hồi” không đồng nghĩa “thất bại”; xuất thêm lệnh trong lúc trạng thái chưa rõ có thể tạo trả trùng.

### 6.2. Đổi thông tin nhận tiền phải có mức kiểm soát phù hợp

Sửa lỗi số tài khoản của cùng người nhận khác với đổi quyền nhận tiền sang một cá nhân khác. Trường hợp đầu cần xác minh thông tin mới và lưu phiên bản dùng cho lần chi; trường hợp sau có thể làm thay đổi nội dung quyết định và cần phê duyệt lại theo quy chế.

Không sửa thông tin người nhận trên lịch sử lệnh đã thực hiện. Hồ sơ cần giữ được tài khoản đã dùng cho từng lần chuyển, nhưng màn hình học vụ chỉ nên hiện thông tin đã che bớt, đủ để hỗ trợ tra cứu. Không yêu cầu người học cung cấp mã OTP hay mật khẩu ngân hàng để chứng minh đã nhận hoàn.

## 7. Khi nào được xác nhận “đã chi trả”?

### 7.1. Bằng chứng có các mức độ khác nhau

| Bằng chứng hoặc sự kiện | Kết luận có thể ghi nhận | Chưa đủ để kết luận |
|---|---|---|
| Người có thẩm quyền duyệt | Được phép xử lý số tiền theo quyết định | Tiền đã rời tài khoản hoặc người nhận đã nhận |
| Lệnh chi được tạo | Đã chuẩn bị khoản chi | Ngân hàng đã thực hiện |
| Ngân hàng/cổng thanh toán nhận lệnh | Đang xử lý hoặc đã tiếp nhận | Chuyển thành công cuối cùng |
| Tài khoản cơ sở bị ghi nợ | Đã có biến động tiền ra cần đối soát | Đúng người nhận đã được ghi có, nếu phương thức không bảo đảm điều đó |
| Kết quả thành công có mã giao dịch và được đối soát theo tiêu chí phương thức | Đã chi thành công cho dòng liên quan | Toàn bộ hồ sơ đã hoàn tất nếu còn dòng khác |
| Ảnh chụp do người học gửi | Tài liệu hỗ trợ kiểm tra | Bằng chứng duy nhất để xác nhận tài chính |
| Biên nhận tiền mặt hợp lệ, có xác minh theo quy chế | Đã chi tiền mặt trong phạm vi biên nhận | Hoàn tất các dòng chuyển khoản khác |

Tiêu chí xác nhận cần được cơ sở định nghĩa cho từng phương thức. Ví dụ, một phương thức chuyển khoản có thể cần trạng thái ghi có hoặc kết quả hoàn tất đáng tin cậy từ ngân hàng kết hợp đối soát; không nên hứa rằng mọi mạng thanh toán đều cung cấp cùng một loại xác nhận.

### 7.2. Ba thời điểm nên giữ riêng

- **Ngày quyết định:** khi người có thẩm quyền chấp thuận.
- **Ngày giá trị thanh toán:** ngày khoản chi có hiệu lực theo bằng chứng thanh toán.
- **Ngày ghi nhận/xác nhận:** khi cơ sở nhận và kiểm tra đủ bằng chứng.

Một khoản hoàn cho kỳ học I có thể được duyệt cuối tháng 12 và chi trong tháng 1. Kỳ đào tạo của quyền lợi không đổi theo ngày chi; kỳ ghi nhận tài chính cần xử lý theo quy định kế toán áp dụng, không được sửa ngày thực tế để khớp mong muốn báo cáo.

### 7.3. Đo mức hoàn tất bằng tiền trả ròng

Đối với các dòng chi tiền của một quyết định và cùng loại tiền:

```text
Đã chi trả ròng
  = Tổng khoản chi thành công đã đối soát
    - Tổng khoản trả lại/đảo giao dịch đã xác nhận

Còn phải chi
  = Giá trị chi tiền đã duyệt hiện hành - Đã chi trả ròng
```

Một giao dịch bị từ chối ngay từ đầu không phải khoản chi thành công. Một thông báo trùng về giao dịch đã biết không được làm tăng số đã trả. Phí chuyển tiền không tự được tính vào tiền người nhận đã nhận; nếu cơ sở hoặc người nhận chịu phí, quyết định và quy tắc thanh toán phải thể hiện cách xử lý, tránh thiếu tiền hoàn mà hồ sơ vẫn báo đủ.

Nếu kết quả tính ra âm, không nên chỉ ép về 0 rồi đóng hồ sơ. Đó có thể là dấu hiệu trả thừa, trùng chi hoặc quyết định bị giảm sau khi đã chi. Cần mở sai lệch để xử lý, giữ số liệu thực tế và không tự trích lại tiền từ người nhận.

## 8. Trạng thái phải phản ánh cả xét duyệt lẫn thực hiện

Nên theo dõi riêng ít nhất hai chiều, thay vì một trường trạng thái bao trùm mọi việc:

| Chiều theo dõi | Một số trạng thái nghiệp vụ | Điều cần tránh |
|---|---|---|
| Xét duyệt | Chờ bổ sung, chờ duyệt, từ chối, duyệt một phần, đã duyệt, đã điều chỉnh/hủy hiệu lực | Dùng “Đã duyệt” để khẳng định đã trả tiền |
| Chi trả | Chưa lập lệnh, đang xử lý, trả một phần, đủ tiền, chưa rõ kết quả, bị trả lại, có sai lệch | Dùng “Lệnh đã gửi” thay cho “Đã chi trả” |
| Đối soát | Chưa đối soát, khớp, lệch số tiền, lệch người nhận, thiếu bằng chứng | Đóng hồ sơ khi thiếu dòng thanh toán hoặc có lệch |

Ví dụ hiển thị cho người học: “Đã duyệt hoàn 1.440.000 đồng. Đã chi 960.000 đồng; 480.000 đồng còn chờ xử lý.” Câu này minh bạch hơn một nhãn “Hoàn tiền thành công” cho cả hồ sơ.

Nếu tiền bị ngân hàng trả lại sau khi hồ sơ đã đủ tiền, chiều xét duyệt có thể vẫn là “Đã duyệt”, nhưng chiều chi trả phải phản ánh số ròng mới và phần cần chi tiếp. Không xóa lịch sử lần thành công trước đó; ghi nhận thêm sự kiện trả lại và kết quả xử lý.

### Luồng kiểm soát từ căn cứ đến chốt hồ sơ

```mermaid
flowchart TD
    A["Hồ sơ hoàn và xác nhận học vụ"] --> B["Kiểm tra cơ sở, chính sách, nguồn thu và quyền nhận"]
    B --> C{"Đủ căn cứ và tiền khả dụng?"}
    C -->|Không| D["Chờ bổ sung hoặc xử lý xung đột"]
    D --> B
    C -->|Có| E["Giữ chỗ và trình đúng thẩm quyền"]
    E --> F{"Được duyệt?"}
    F -->|Từ chối| G["Lưu lý do và giải phóng giữ chỗ"]
    F -->|Có| H["Chốt dòng người nhận và điều kiện chi"]
    H --> I{"Đủ điều kiện phát lệnh?"}
    I -->|Chưa| J["Chờ xác minh hoặc tra soát lệnh cũ"]
    J --> I
    I -->|Đủ| K["Phát lệnh cho nghĩa vụ còn thiếu"]
    K --> L{"Kết quả đã xác minh?"}
    L -->|Chưa rõ| J
    L -->|Thất bại hoặc trả lại| M["Ghi nhận sự kiện và cập nhật tiền ròng"]
    M --> I
    L -->|Thành công| N["Đối soát đúng người nhận và số tiền"]
    N --> O{"Đủ từng dòng và hết sai lệch?"}
    O -->|Chưa| I
    O -->|Đủ| P["Chốt hồ sơ và thông báo đúng phạm vi"]
    P -->|Phát sinh trả lại| M
```

Luồng quay lại sau khoản trả lại xử lý **nghĩa vụ chi còn thiếu**, không quay lại tạo quyền lợi hoàn mới. Các bước ghi nhận kết quả và cập nhật số ròng phải nhận diện được giao dịch đã xử lý để thông báo trùng không làm tăng tiền đã chi.

## 9. Sản phẩm mẫu: hai nguồn đóng, một hồ sơ hoàn

### 9.1. Dữ kiện và chính sách giả định

Cơ sở `CS-A` tổ chức kỳ đào tạo `2027-HK1`. Chính sách nội bộ giả định `HTHP-CS-A`, phiên bản `v2`, áp dụng theo ngày rút học hợp lệ trong phạm vi kỳ này, quy định:

- Rút trong mốc R1 được hoàn 80% học phí đã thu của lần đăng ký đủ điều kiện.
- Hoàn về các bên đóng tiền theo tỷ lệ nguồn đóng đã phân bổ vào khoản học phí đó; không có thỏa thuận thay thế trong tình huống này.
- Phí của lần thi đã thực hiện không được hoàn trong trường hợp rút học này.
- Không cấn trừ, không thu phí chuyển khoản và không có khoản hoàn trước hoặc tiền đang giữ chỗ khác.

Người học thuộc khóa `K2026`, chương trình áp dụng `CT-K2026/v1`, ghi nhận `HP-A` là 3 tín chỉ và `HP-B` là 2 tín chỉ. Đơn vị học vụ đối chiếu các lần đăng ký dưới đây với chương trình này; tỷ lệ hoàn vẫn lấy từ `HTHP-CS-A/v2`, không lấy từ phiên bản chương trình mới của khóa khác.

Người học `SV-024` có các khoản đã thu, đã đối soát:

| Phạm vi khoản thu | Tiền thu | Người học đóng | Doanh nghiệp đóng |
|---|---:|---:|---:|
| `DK-A1`, lớp `LHP-A`, học phần `HP-A`, 3 tín chỉ | 1.800.000 | 1.200.000 | 600.000 |
| `DK-B1`, lớp `LHP-B`, học phần `HP-B`, 2 tín chỉ | 1.200.000 | 1.200.000 | 0 |
| `THI-A1`, một lần thi đã thực hiện | 200.000 | 200.000 | 0 |
| **Tổng tiền đã thu** | **3.200.000** | **2.600.000** | **600.000** |

Đơn vị học vụ xác nhận `DK-A1` được rút hợp lệ trong R1. `DK-B1` vẫn học bình thường; lần thi `THI-A1` không thuộc phạm vi được hoàn. Việc rút `DK-A1` không xóa kết quả hoặc tự hoàn phí của `THI-A1`.

### 9.2. Số tiền trình duyệt

```text
Học phí DK-A1 được hoàn = 1.800.000 × 80% = 1.440.000 đồng
Phần trả người học       = 1.200.000 × 80% =   960.000 đồng
Phần trả doanh nghiệp    =   600.000 × 80% =   480.000 đồng
Phần không hoàn DK-A1    = 1.800.000 - 1.440.000 = 360.000 đồng
```

Phần không hoàn của `DK-A1` gồm 240.000 đồng từ nguồn người học và 120.000 đồng từ nguồn doanh nghiệp. Hai khoản của `DK-B1` và `THI-A1`, tổng cộng 1.400.000 đồng, không bị thay đổi bởi hồ sơ này.

Quyết định `QDH-018` duyệt tổng cộng 1.440.000 đồng, gồm dòng nhận `N1` cho người học 960.000 đồng và `N2` cho doanh nghiệp 480.000 đồng. Bộ phận chi trả phải thực hiện đúng hai dòng này, không chuyển hết cho `SV-024` chỉ vì hồ sơ mang tên người học.

### 9.3. Nhật ký thực hiện và tính số đã trả

Các dòng dưới đây là chuỗi sự kiện của cùng một hồ sơ, không phải nhiều khoản quyền lợi hoàn độc lập:

| Sự kiện | Kết quả đã xác minh | Biến động số đã chi ròng | Đã chi ròng toàn hồ sơ | Còn phải chi |
|---|---|---:|---:|---:|
| E1 | N1 chuyển thành công, đã đối soát | +960.000 | 960.000 | 480.000 |
| E2 | Lần thử đầu cho N2 bị từ chối, không phát sinh chi thành công | 0 | 960.000 | 480.000 |
| E3 | Lần thử tiếp theo cho N2 thành công, đã đối soát | +480.000 | 1.440.000 | 0 |
| E4 | Ngân hàng xác nhận trả lại toàn bộ khoản của E3 | -480.000 | 960.000 | 480.000 |
| E5 | Sau khi sửa thông tin nhận hợp lệ, lần thử mới cho N2 thành công và đối soát | +480.000 | 1.440.000 | 0 |

E2 không tăng số đã chi. E4 khiến hồ sơ không còn đủ tiền dù trước đó E3 từng cho phép xác nhận đủ. E5 không tạo quyết định hoàn mới vì vẫn thực hiện số tiền đã duyệt còn thiếu của N2.

Tổng tiền chuyển ra thành công trong chuỗi là 1.920.000 đồng, nhưng đã có 480.000 đồng trả lại; **tiền chi ròng là 1.440.000 đồng**. Nếu chỉ cộng số tiền của các lệnh hoặc cộng các lần thành công mà bỏ qua khoản trả lại, báo cáo sẽ sai.

Sau E5, số thu còn lại gắn với các khoản trong tình huống là 3.200.000 − 1.440.000 = 1.760.000 đồng, gồm 360.000 đồng phần không hoàn của `DK-A1`, 1.200.000 đồng của `DK-B1` và 200.000 đồng của `THI-A1`. Con số này là kiểm tra phân bổ của ví dụ, không tự suy ra số dư ngân hàng chung của cơ sở hoặc kết luận về doanh thu kế toán.

### 9.4. Bộ đầu ra để nghiệm thu hồ sơ

Hồ sơ giả định có xác nhận học vụ `HV-018`, bảng đối soát nguồn thu `DS-018`, quyết định do người có thẩm quyền của `CS-A` ký và bằng chứng thanh toán gắn với từng sự kiện E1–E5. Các mã này chỉ là định danh tài liệu trong tình huống, không phải liên kết đến chứng từ thật.

| Thành phần đầu ra | Giá trị chốt của QDH-018, phiên bản 1 |
|---|---|
| Phạm vi và căn cứ | CS-A; SV-024; K2026; CT-K2026/v1; 2027-HK1; DK-A1/LHP-A/HP-A; HV-018 xác nhận rút trong R1; HTHP-CS-A/v2 |
| Cơ sở tính | DS-018 xác nhận 1.800.000 đồng đã thu cho DK-A1; tỷ lệ 80%; quyền lợi 1.440.000 đồng; không hoàn DK-B1 hoặc THI-A1 |
| N1 | Người nhận: SV-024; nguồn người học đã đóng 1.200.000 đồng; duyệt chi 960.000 đồng; cấn trừ 0 đồng |
| N2 | Người nhận: doanh nghiệp đóng tiền; nguồn doanh nghiệp đã đóng 600.000 đồng; duyệt chi 480.000 đồng; cấn trừ 0 đồng |
| Điều kiện phát lệnh | Quyết định còn hiệu lực; quyền nhận và thông tin thanh toán được xác minh; không có lệnh đang chờ cho cùng phần tiền; giữ lịch sử phiên bản thông tin nhận |
| Quy tắc xác nhận | Chỉ tính giao dịch thành công đúng người nhận đã đối soát; trừ khoản trả lại đã xác nhận; sự kiện trùng không cộng lại; không thu phí chuyển khoản |
| Kết quả sau E5 | N1 chi ròng 960.000 đồng, N2 chi ròng 480.000 đồng; tổng chi ròng 1.440.000 đồng; còn phải chi 0 đồng; không còn sai lệch hoặc lệnh chờ |
| Thông báo và đóng hồ sơ | Ghi nhận đủ tiền theo từng dòng, lưu ngày giá trị và ngày xác nhận của chứng từ; chỉ người có quyền xem mới thấy chi tiết người nhận tương ứng |

Các tiêu chí nghiệm thu đi cùng bộ đầu ra:

| Mã | Giả sử – Khi – Thì |
|---|---|
| AC1 | Giả sử hồ sơ mới chỉ có chữ ký duyệt, khi tra cứu kết quả chi, thì hiện “đã duyệt 1.440.000 đồng; chưa chi”, không hiện “đã hoàn đủ”. |
| AC2 | Giả sử E1 đã đối soát và E2 bị từ chối, khi tính số ròng, thì N1 đủ 960.000 đồng, N2 còn thiếu 480.000 đồng; lần thử mới liên kết N2 chứ không tạo quyết định mới. |
| AC3 | Giả sử đã ghi nhận E3, khi nhận lại cùng kết quả giao dịch, thì số ròng vẫn 1.440.000 đồng; khi nhận E4 có bằng chứng trả lại, thì số ròng giảm về 960.000 đồng và mở lại phần N2. |
| AC4 | Giả sử E5 khớp đúng người nhận và hết sai lệch, khi chốt hồ sơ, thì tổng chi ròng bằng 1.440.000 đồng; DK-B1 và THI-A1 không bị điều chỉnh. |

Ba lựa chọn thiết kế quan trọng:

1. **Khóa căn cứ theo khóa và chính sách riêng:** chương trình xác định đúng học phần/tín chỉ, còn chính sách hoàn xác định quyền lợi. Tách hai căn cứ giúp người kiểm tra tái lập bản tính mà không áp nhầm quy tắc của khóa mới.
2. **Tách N1, N2 khỏi lần thử chi:** phân bổ nguồn đóng quyết định đúng người nhận; E2, E3 và E5 chỉ là các lần thực hiện N2. Nhờ vậy, thử lại không làm tăng tiền được duyệt hoặc chuyển phần doanh nghiệp cho người học.
3. **Giữ sổ sự kiện và số ròng:** lưu cả thành công lẫn trả lại cho phép mở lại hồ sơ sau E4 mà không xóa E3. Tiêu chí “đủ từng dòng và không còn sai lệch” ngăn việc tổng tiền khớp nhưng trả sai người.

Nhánh biên E4 cho thấy một hồ sơ từng đủ tiền vẫn có thể cần mở lại. Nếu trước E5 thông tin nhận đổi sang một pháp nhân khác, phải tạm dừng và xác minh quyền nhận/thẩm quyền điều chỉnh; không coi đó là sửa lỗi tài khoản thông thường.

## 10. Những ngoại lệ cần giữ luồng xử lý riêng

### 10.1. Chuyển tiền chưa rõ kết quả

Khi lệnh hết thời gian chờ nhưng chưa có kết quả cuối cùng, cần đánh dấu “chưa rõ kết quả” và tra soát theo mã giao dịch. Chỉ thử lại khi đã loại trừ nguy cơ lệnh cũ vẫn được thực hiện, hoặc có cơ chế kiểm soát bảo đảm không trả hai lần. Không hướng dẫn người học nộp hồ sơ hoàn mới chỉ để xử lý sự cố thanh toán.

### 10.2. Quyết định bị hủy sau khi đã chi một phần

Không thể xóa quyết định để làm số đã chi biến mất. Cần xác định phần chưa chi có được dừng hay không; phần đã chi có phải thu hồi không và theo thẩm quyền nào. Quyết định điều chỉnh phải thể hiện giá trị mới và chênh lệch so với tiền thực trả. Nếu phát sinh nghĩa vụ thu hồi, theo dõi riêng và thông báo đúng quy trình, không tự ghi người học đã trả lại khi chưa có bằng chứng.

### 10.3. Ngân hàng trả lại hoặc người nhận báo chưa nhận

Người nhận báo chưa nhận là tín hiệu mở tra soát, chưa đủ kết luận khoản chi thất bại. Nếu ngân hàng xác nhận khoản chi thành công nhưng sai người nhận, đây là sai lệch người nhận, không phải hoàn tất đúng nghĩa vụ. Nếu ngân hàng trả lại tiền, ghi giảm đã chi ròng theo bằng chứng và mở phần cần xử lý lại. Không đánh đồng khoản trả lại với khoản thu học phí mới của người học.

### 10.4. Người nhận không còn tài khoản hoặc cần nhận thay

Người học chưa đủ điều kiện tự nhận, người đóng tiền đã thay đổi tình trạng hoặc doanh nghiệp đổi thông tin pháp nhân đều có thể cần bộ chứng từ riêng. Cơ sở phải xác định quyền nhận theo quy định và hồ sơ thực tế. Nhân viên hỗ trợ không nên tự chọn người thân hoặc người quản lý để thay thế chỉ vì họ liên hệ nhanh hơn.

### 10.5. Sai số tiền hoặc trùng chi

Nếu chuyển thiếu, xác định số còn phải chi trên cùng nghĩa vụ. Nếu chuyển thừa hoặc trùng, mở sai lệch và quy trình thu hồi có thẩm quyền; không sửa tiền đã chi thành số đúng trên màn hình. Nếu số được duyệt đúng nhưng quyết định nhập nhầm người nhận, cần xử lý cả hiệu lực quyết định và giao dịch, không chỉ đổi nhãn hồ sơ.

## 11. Chốt hồ sơ và báo cáo không gây hiểu nhầm

### 11.1. Điều kiện hoàn tất

Một hồ sơ hoàn tiền chỉ nên được chốt khi:

- Quyết định hiện hành hợp lệ; phần chấp thuận và phần từ chối đã rõ.
- Mọi dòng tiền phải chi đã được chi đủ ròng cho đúng người nhận và có bằng chứng theo phương thức.
- Mọi dòng cấn trừ đã có kết quả thành công và truy được nghĩa vụ được giảm.
- Không còn lệnh chờ, kết quả chưa rõ, khoản bị trả lại chưa xử lý hoặc sai lệch mở.
- Tổng quyết định, tổng chi ròng và tổng cấn trừ khớp; chứng từ cần thiết đã được liên kết.
- Thông báo kết quả dùng đúng số tiền, phương thức và ngày, không lộ dữ liệu thanh toán của bên tài trợ cho người không có quyền xem.

Việc người học đã đọc thông báo không phải điều kiện thay thế bằng chứng chi tiền. Ngược lại, thiếu xác nhận “đã nhận” từ người học cũng không tự phủ định bằng chứng thanh toán đã được xác minh theo quy chế.

### 11.2. Các chỉ số cần tách

| Chỉ số | Câu hỏi được trả lời |
|---|---|
| Giá trị được duyệt theo kỳ đào tạo | Cơ sở đã chấp thuận quyền lợi hoàn cho kỳ nào? |
| Tiền thực chi ròng theo ngày giá trị | Trong khoảng thời gian này cơ sở đã thực trả ròng bao nhiêu? |
| Giá trị còn phải chi | Nghĩa vụ hoàn đã duyệt nào chưa thực hiện đủ? |
| Giá trị đang chờ tra soát | Bao nhiêu tiền chưa đủ căn cứ kết luận kết quả? |
| Thời gian từ hồ sơ đủ điều kiện đến quyết định | Khâu xét duyệt đang mất bao lâu? |
| Thời gian từ đủ điều kiện chi đến chi đủ | Khâu thực hiện thanh toán đang mất bao lâu? |

Không dùng tổng tiền được duyệt làm chỉ tiêu tiền đã trả. Không trộn các loại tiền vào một tổng duy nhất khi chưa có quy tắc quy đổi và nguồn tỷ giá phù hợp. Khi báo cáo tuổi hồ sơ, cần nói rõ thời gian chờ người học bổ sung có được tách khỏi thời gian xử lý nội bộ không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đánh dấu “đã chi trả” ngay khi ký duyệt | Gộp quyền được nhận với kết quả thực hiện, khiến người học tưởng đã nhận tiền và báo cáo chi bị tăng | Sai: ký QDH-018 là đã trả 1.440.000 đồng. Đúng: giữ “đã duyệt”, chỉ tăng số chi ròng theo giao dịch đã đối soát của N1/N2. |
| Hoàn theo mã học phần, không chỉ rõ lần đăng ký | Một học phần có nhiều lần học và lần thi; có thể hoàn nhầm học phí học lại hoặc phí thi đã thực hiện | Gắn dòng hoàn với DK-A1/LHP-A/2027-HK1 và khoản thu; loại DK-B1, THI-A1 khỏi phạm vi nếu không có căn cứ riêng. |
| Dùng chính sách mới nhất để sửa bản tính đã duyệt | Mất căn cứ lịch sử và thay quyền lợi mà không có thẩm quyền | Giữ HTHP-CS-A/v2 cùng sự kiện chọn phiên bản; nếu được hồi tố thì lập quyết định điều chỉnh thể hiện chênh lệch, không ghi đè v2. |
| Chuyển hết cho người học vì hồ sơ mang tên người học | Đồng nhất người hưởng hỗ trợ với người có quyền nhận, có thể chiếm phần phải trả nhà tài trợ | Tách nguồn đóng và dòng N1/N2; xác minh điều kiện tài trợ, quyền nhận và phê duyệt thay đổi trước khi chuyển sang người khác. |
| Tạo hồ sơ hoàn mới hoặc phát lệnh mới khi lệnh cũ chưa rõ kết quả | Nhầm lỗi thực hiện với quyền lợi mới, có thể giữ chỗ hai lần hoặc chi trùng | Tra soát cùng mã giao dịch, giữ nghĩa vụ chi cũ; chỉ thử lại khi đã loại trừ khả năng lệnh cũ còn thực hiện hoặc có kiểm soát chống trùng phù hợp. |
| Cộng mọi lần thành công và bỏ qua thông báo trùng/khoản trả lại | Không phân biệt sự kiện mới với bản sao thông báo; số đã trả cao hơn tiền ròng thực tế | Nhận diện giao dịch/sự kiện đã ghi nhận; trừ E4 đúng 480.000 đồng. Sau E5 số ròng là 1.440.000 đồng, không phải 1.920.000 đồng. |
| Chỉ đối chiếu tổng tiền để đóng hồ sơ | Hai dòng có thể bù sai cho nhau, chẳng hạn N1 trả thừa và N2 trả thiếu nhưng tổng vẫn khớp | Kiểm tra đủ ròng cho từng người nhận, hết lệnh chờ và sai lệch; số âm phải mở sai lệch trả thừa chứ không ép về 0. |

## Bài thực hành

Mọi cơ sở và chính sách ở các bài dưới đây đều giả định. Bốn bài là **bốn hồ sơ độc lập**, đơn vị đồng Việt Nam, không cộng dồn số tiền giữa các bài và không thu phí chuyển khoản.

### Bài 1. Lập bảng trình duyệt theo nguồn đóng

`CS-BT1` áp dụng chính sách `HP-BT1/v1` theo ngày rút được học vụ xác nhận trong kỳ `2027-HK1`: hoàn 80% tiền đã thu cho lần đăng ký đủ điều kiện, trả lại đúng bên đóng theo tỷ lệ nguồn đóng; phí thi đã thực hiện không hoàn. Người học `SV-101`, khóa `K2026`, chương trình `CT-BT1/v1`, rút hợp lệ `DK-X1` của `HP-X`, lớp `LHP-X`. Khoản học phí đã đối soát là 1.500.000 đồng, gồm người học đóng 1.000.000 đồng và doanh nghiệp đóng 500.000 đồng. Không có hoàn trước, giữ chỗ, cấn trừ hoặc ngoại lệ. Phí `THI-X1` đã thi là 150.000 đồng; `DK-Y1` vẫn học có học phí đã thu 900.000 đồng.

**Đầu ra:** lập bảng trình duyệt có phạm vi, chính sách, số chi cho từng bên, phần không hoàn và những khoản giữ nguyên; nêu điều kiện để chuyển từ “đã duyệt” sang “đã chi đủ”.

### Bài 2. Tách cấn trừ, chi một phần và kết quả chưa rõ

`CS-BT2`, chính sách `HP-BT2/v2`, quyết định `QD-202` hợp lệ đã duyệt quyền lợi hoàn 1.800.000 đồng trên khoản thu đủ nguồn. Chính sách và người học đã cho phép cấn trừ 300.000 đồng vào đúng công nợ `CN-202`; còn 1.500.000 đồng chi cho người học. Cấn trừ đã ghi nhận thành công, có dấu vết. Lần chuyển T1 1.000.000 đồng đã đối soát thành công; T2 500.000 đồng đã gửi nhưng chưa có kết quả cuối cùng. Không có khoản trả lại hoặc lệnh khác.

**Đầu ra:** tính giá trị xử lý đã thực hiện, chi tiền ròng, tiền còn phải chi và số đang tra soát; viết thông báo ngắn cho người học và quyết định có được phát lệnh T3 ngay không, kèm lý do.

### Bài 3. Ghi nhận thông báo trùng và khoản trả lại một phần

`CS-BT3` có quyết định `QD-303` theo `HP-BT3/v1`, nghĩa vụ chi một người nhận là 900.000 đồng. Chuỗi sự kiện đã xác minh: T1 chi thành công 900.000 đồng; nhận lại bản sao thông báo của chính T1; ngân hàng trả lại 200.000 đồng của T1; sau khi đủ điều kiện thử lại, T2 chi thành công 150.000 đồng. Khoản trả lại một phần được phương thức này xác nhận rõ; mọi khoản thành công đều đúng người nhận và đã đối soát. Quyết định không bị điều chỉnh, không có cấn trừ.

**Đầu ra:** lập bảng bốn sự kiện với biến động ròng, lũy kế và còn phải chi; xác định trạng thái xét duyệt, chi trả cuối chuỗi và điều kiện còn thiếu để chốt hồ sơ.

### Bài 4. Thiết kế kiểm soát hai hồ sơ tranh cùng phần tiền

`CS-BT4`, kỳ `2027-HK1`, xác nhận rút hợp lệ `DK-Z1` theo `HP-BT4/v3`: được hoàn tối đa 60% khoản học phí đã thu 3.000.000 đồng của lần đăng ký này; chỉ người học là bên đóng và bên nhận, không có ngoại lệ hay cấn trừ. Hồ sơ A đã giữ chỗ hợp lệ 1.200.000 đồng và chưa chi. Hồ sơ B trình 900.000 đồng cho **cùng quyền lợi** của `DK-Z1`, không phải một sự kiện mới. Chính sách cho phép người có thẩm quyền duyệt một phần trong phần quyền lợi còn khả dụng. Không có hoàn trước hoặc giữ chỗ khác.

**Đầu ra:** tính hạn mức quyền lợi, phần còn khả dụng và mức tối đa có thể xét cho B; lập bảng quyết định cho B. Thiết kế ít nhất ba tiêu chí nghiệm thu bao gồm kiểm soát yêu cầu đồng thời, giải phóng giữ chỗ và phân tách trách nhiệm học vụ/tài chính/người duyệt/chi trả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng trình duyệt tối thiểu:

| Phạm vi / bên nhận | Căn cứ và kết quả |
|---|---|
| DK-X1/LHP-X/HP-X, K2026, CT-BT1/v1, 2027-HK1 | CS-BT1; HP-BT1/v1; rút hợp lệ; 1.500.000 × 80% = 1.200.000 đồng được hoàn |
| Người học SV-101 | Chi 1.000.000 × 80% = 800.000 đồng |
| Doanh nghiệp | Chi 500.000 × 80% = 400.000 đồng |
| Phần không hoàn DK-X1 | 300.000 đồng, gồm nguồn người học 200.000 đồng và doanh nghiệp 100.000 đồng |
| THI-X1 và DK-Y1 | Giữ nguyên lần lượt 150.000 đồng và 900.000 đồng, vì không thuộc phạm vi đủ điều kiện hoàn |

Chỉ xác nhận chi đủ khi hai dòng đúng người nhận lần lượt đạt ròng 800.000 và 400.000 đồng, có bằng chứng đối soát, không còn lệnh chờ/sai lệch. Tổng khoản thu còn lại trong phạm vi dữ kiện là 2.550.000 − 1.200.000 = 1.350.000 đồng; không suy con số này thành doanh thu hoặc số dư ngân hàng.

**Bài 2.** Giá trị xử lý đã thực hiện là 300.000 cấn trừ + 1.000.000 chi tiền = **1.300.000 đồng**; riêng chi ròng là **1.000.000 đồng**, tiền còn phải chi là **500.000 đồng**. Số đang tra soát 500.000 đồng chính là phần còn phải chi đang có lệnh chờ, không cộng thành nghĩa vụ mới 1.000.000 đồng. Thông báo: “Đã cấn trừ 300.000 đồng công nợ CN-202 và chi 1.000.000 đồng; 500.000 đồng còn đang tra soát kết quả chuyển tiền.” Chưa phát T3 chỉ vì T2 chưa phản hồi: T2 có thể vẫn thành công; cần kết luận tra soát hoặc cơ chế kiểm soát chống trả trùng trước khi thử lại.

**Bài 3.** Bảng đối soát:

| Sự kiện | Biến động ròng | Lũy kế chi ròng | Còn phải chi |
|---|---:|---:|---:|
| T1 thành công | +900.000 | 900.000 | 0 |
| Bản sao thông báo T1 | 0 | 900.000 | 0 |
| Trả lại một phần T1 | −200.000 | 700.000 | 200.000 |
| T2 thành công | +150.000 | 850.000 | 50.000 |

Xét duyệt vẫn là đã duyệt 900.000 đồng; chi trả mới đạt một phần, thiếu 50.000 đồng. Cần thực hiện đúng phần còn thiếu và đối soát, bảo đảm không còn lệnh chờ/sai lệch rồi mới chốt. Thông báo trùng không là lần chi mới, còn khoản trả lại làm giảm số ròng dù T1 từng thành công.

**Bài 4.** Quyền lợi tối đa = 3.000.000 × 60% = **1.800.000 đồng**. Trừ 1.200.000 đồng A đang giữ chỗ, phần còn khả dụng là **600.000 đồng**. Dù nguồn thu gốc vẫn là 3.000.000 đồng, không được dùng phần ngoài quyền lợi để duyệt B.

| Phần B đề nghị | Quyết định tối đa trong dữ kiện | Lý do |
|---|---|---|
| 600.000 đồng | Có thể trình duyệt một phần và giữ chỗ đúng thẩm quyền | Nằm trong quyền lợi còn khả dụng; chưa đồng nghĩa đã chi |
| 300.000 đồng còn lại | Không chấp thuận trong phạm vi quyền lợi hiện tại | Vượt phần còn khả dụng; lưu lý do và liên kết A/B để tránh đề nghị trùng |

Tiêu chí nghiệm thu gợi ý: (1) Khi hai người cùng xét phần còn lại 600.000 đồng, chỉ cam kết tổng tối đa 600.000 đồng tại thời điểm chốt giữ chỗ; yêu cầu đến sau phải thấy phần còn lại đã cập nhật. (2) Khi A bị từ chối hoặc hủy hợp lệ, chỉ giải phóng đúng số giữ chỗ chưa được chuyển thành nghĩa vụ/chi trả khác, lưu dấu vết và không tự tăng quyết định B; B phải được xét lại nếu muốn thay đổi. Khi phát lệnh, chuyển tiếp cùng khoản giữ chỗ, không giải phóng để hồ sơ khác dùng trong lúc tiền còn đang xử lý. (3) Học vụ xác nhận DK-Z1 rút hợp lệ; tài chính kiểm tra nguồn, quyền lợi và các cam kết; người có thẩm quyền duyệt B một phần; chi trả chỉ thực hiện dòng đã duyệt, đối soát có kiểm soát độc lập. Người đề xuất không tự xác nhận toàn bộ chuỗi nhạy cảm. Cả ba kiểm soát bảo vệ cùng một quyền lợi, không phải tăng tổng số được hoàn.

</details>

## Câu hỏi tự kiểm tra

Dựa vào tình huống `QDH-018`, hãy trả lời trước khi xem phần đối chiếu:

1. Sau E1, có thể thông báo toàn bộ hồ sơ “đã hoàn tiền” không? Câu thông báo ngắn nào phản ánh đúng kết quả?
2. Sau E2, nhân viên đề xuất lập hồ sơ mới hoàn 480.000 đồng cho doanh nghiệp. Vì sao cách này làm tăng rủi ro?
3. Sau E3, người học yêu cầu nhận thêm 480.000 đồng vì cho rằng doanh nghiệp đã hỗ trợ mình. Cần kiểm tra điều gì trước mọi thay đổi?
4. Sau E4, trạng thái xét duyệt và số còn phải chi thay đổi ra sao?
5. Có người muốn hoàn thêm 200.000 đồng của `THI-A1` do học phần A đã rút. Hồ sơ hiện tại có đủ căn cứ không?
6. Nếu `CS-A` ban hành `v3` sau khi duyệt, có được thay bản tính của `QDH-018` bằng v3 mà không có quyết định điều chỉnh không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. Có thể ghi: “Đã chi 960.000 đồng cho người học; 480.000 đồng hoàn về doanh nghiệp còn đang xử lý.” Không chia sẻ chi tiết tài khoản của doanh nghiệp trong thông báo không đúng đối tượng.
2. Quyền lợi 480.000 đồng đã nằm trong N2; sự cố nằm ở lần thử chi. Hồ sơ mới có thể giữ chỗ và duyệt lại cùng một phần tiền. Cần xử lý lại nghĩa vụ N2 sau khi xác nhận lệnh trước đã thất bại.
3. Cần kiểm tra điều kiện tài trợ, quyền nhận và thẩm quyền sửa quyết định. Yêu cầu của người học không tự chuyển quyền nhận từ doanh nghiệp sang người học.
4. Quyết định vẫn có hiệu lực nếu chưa có sự kiện khác làm thay đổi; đã chi ròng còn 960.000 đồng và còn phải chi 480.000 đồng. Phần chi trả phải được mở lại để xử lý khoản trả về.
5. Không. `THI-A1` là lần thi riêng đã thực hiện và giả định chính sách v2 không cho hoàn khoản đó trong trường hợp này. Muốn xem xét ngoại lệ phải có căn cứ và thẩm quyền riêng, không suy từ việc rút lần đăng ký.
6. Không. Cần giữ căn cứ ban đầu; chỉ điều chỉnh khi điều khoản áp dụng và quyết định có thẩm quyền cho phép, đồng thời xử lý phần đã chi theo chênh lệch thực tế.

</details>

## Checklist nghiệm thu

- [ ] Dòng hoàn truy được cơ sở, kỳ học, chương trình áp dụng cho khóa và đúng lần đăng ký/lần thi; không kéo theo khoản ngoài phạm vi.
- [ ] Hồ sơ giữ mã, phiên bản, sự kiện chọn chính sách và bản tính có thể tái lập; ngoại lệ có thẩm quyền riêng.
- [ ] Khoản thu gốc đã đối soát, phân bổ đúng nguồn và đã loại khoản đảo/hoàn trước; quyền lợi còn khả dụng trừ cả giữ chỗ đang có.
- [ ] Kiểm tra hai hồ sơ đồng thời không cam kết vượt cùng quyền lợi; giải phóng hoặc chuyển tiếp giữ chỗ có điều kiện và dấu vết.
- [ ] Quyết định ghi riêng người nhận, nguồn đóng, chi tiền, cấn trừ, điều kiện chi và phần từ chối; không chia nhỏ để né thẩm quyền.
- [ ] Tài khoản nhận và quyền nhận được kiểm tra riêng; đổi quyền nhận được xử lý đúng thẩm quyền, lịch sử cũ không bị ghi đè.
- [ ] Mỗi lần thử gắn một nghĩa vụ còn thiếu; lệnh chưa rõ kết quả được tra soát trước khi thử lại để tránh trả trùng.
- [ ] Số ròng không tăng khi nhận thông báo trùng, có giảm khi trả lại và có cảnh báo khi trả thừa; không ép chênh lệch âm về 0.
- [ ] Tiêu chí bằng chứng theo phương thức được đáp ứng; ngày quyết định, ngày giá trị và ngày xác nhận được giữ riêng.
- [ ] Chỉ chốt khi từng dòng người nhận đủ ròng, cấn trừ đã thành công và không còn lệnh chờ hoặc sai lệch mở; phát sinh trả lại phải mở lại phần tương ứng.
- [ ] Thông báo phản ánh đúng phần đã chi/còn thiếu và giới hạn quyền xem; báo cáo không dùng tiền được duyệt thay tiền đã trả hoặc trộn loại tiền.

## 13. Điểm cần nhớ

**Duyệt đúng quyền lợi, chi đúng người nhận, đối soát đúng tiền thực trả** là ba lớp kiểm soát của cùng một hồ sơ. Mọi kết luận phải truy được về cơ sở, phiên bản chính sách, khoản thu và sự kiện đào tạo cụ thể. Chỉ gọi là “đã chi trả đủ” khi số tiền chi ròng đã khớp với nghĩa vụ chi hiện hành, không phải khi quyết định đã ký hoặc lệnh chuyển đã gửi.

## Tài liệu tham khảo

1. **Luật Kế toán số 88/2015/QH13, nhóm quy định về chứng từ, sổ kế toán và kiểm tra kế toán** — Tra cứu căn cứ chứng từ cho giao dịch chi, dấu vết điều chỉnh và việc bảo toàn thông tin đã ghi; đối chiếu văn bản sửa đổi và hiệu lực tại thời điểm cơ sở áp dụng trên [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/). Nguồn này không tự ấn định tỷ lệ hoàn học phí của từng trường.
2. **U.S. Department of Education, Federal Student Aid Handbook, Volume 4: Processing Aid and Managing FSA Funds** — Tra cứu mục giải ngân, số dư có Title IV và việc trả tiền cho người học/phụ huynh để đối chiếu cách xác định bên nhận, điều kiện và chứng từ hoàn; chọn đúng năm hỗ trợ tại [FSA Handbook](https://fsapartners.ed.gov/knowledge-center/fsa-handbook). Đây là quy định của hệ thống hỗ trợ liên bang Hoa Kỳ, chỉ dùng làm tham chiếu so sánh, không áp thành quy chế của CS-A.
3. **Electronic Code of Federal Regulations, 34 CFR § 668.22 và § 668.164** — Tra cứu nghĩa vụ xử lý tiền hỗ trợ khi rút học và yêu cầu giải ngân/số dư có; dùng để phân biệt hoàn cho nguồn tài trợ với chi cho người học, không đồng nhất mọi khoản giảm học phí với tiền phải chuyển. Tìm theo số điều tại [eCFR chính thức](https://www.ecfr.gov/); phạm vi là chương trình Title IV của Hoa Kỳ, không thay thế chính sách có hiệu lực của cơ sở tại Việt Nam.
