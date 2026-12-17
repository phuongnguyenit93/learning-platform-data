# Khởi tạo hạn mức kỳ mới mà không làm sai số liệu kỳ trước

> **Trọng tâm:** Tái tục có thể tạo một hạn mức mới nhưng không xóa nghĩa vụ và lịch sử sử dụng hạn mức của kỳ đã kết thúc. BA bảo hiểm phải nối đúng người, quyền lợi, kỳ bảo hiểm và phiên bản điều khoản cho từng quyết định; ngày nhận hồ sơ, ngày phê duyệt hay ngày chuyển tiền không tự chuyển một sự kiện cũ sang quỹ mới.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kỳ bảo hiểm, phiên bản quyền lợi và chu kỳ hạn mức, thay vì coi cả ba là một trường “năm”.
2. Xác định đúng phạm vi khởi tạo hạn mức cho từng người, quyền lợi, nhóm dùng chung và đơn vị tiền tệ.
3. Thiết kế việc mở kỳ mới có điều kiện, có kiểm tra chống tạo trùng và không đặt lại sổ kỳ cũ.
4. Theo dõi riêng số đã chi, cam kết chưa chi, giữ chỗ tạm thời, phần còn khả dụng và mức khấu trừ đã đáp ứng.
5. Xử lý hồ sơ bổ sung, khiếu nại, chứng từ trùng và các hồ sơ cạnh tranh cùng một hạn mức sau tái tục.
6. Đối chiếu đồng thời hai kỳ mà không chuyển số dư hoặc khoản chi giữa kỳ chỉ để làm đẹp báo cáo.
7. Viết tiêu chí nghiệm thu chứng minh việc khởi tạo, điều chỉnh và hủy kỳ mới giữ đúng trách nhiệm bảo hiểm.

## 1. Phạm vi: mở một quyền sử dụng mới, không làm mới toàn bộ lịch sử

Khách hàng thường hiểu câu “hạn mức được làm mới khi tái tục” theo nghĩa từ đầu kỳ mới lại có một mức bảo vệ theo thỏa thuận. Nhân viên chi trả lại đang cần biết một hóa đơn bổ sung của đợt điều trị năm trước phải dùng số dư nào. Hai câu hỏi này cùng tồn tại và không được trả lời bằng cùng một thao tác đặt số về không.

Một nền tảng có thể hiển thị đúng hạn mức kỳ mới nhưng vẫn sai nếu đã xóa số sử dụng kỳ cũ. Ngược lại, giữ toàn bộ số sử dụng cũ rồi trừ tiếp vào trần mới cũng có thể làm khách mất quyền lợi của kỳ mới. Bản chất của bài toán không nằm ở phép gán một con số, mà nằm ở việc xác định **con số thuộc quan hệ bảo hiểm nào và được sử dụng cho sự kiện nào**.

Bài học tập trung vào sản phẩm có quyền lợi được giới hạn theo kỳ. Không mặc định mọi sản phẩm đều có hạn mức năm, không mặc định mọi giới hạn được khôi phục toàn bộ, và không coi tất cả khoản chi là chi phí y tế thực tế. Giới hạn suốt đời, giới hạn mỗi bệnh, mỗi tai nạn, mỗi đợt điều trị hoặc cho một nhóm gia đình có thể đi qua nhiều kỳ và phải được kiểm soát riêng.

Trong bài, từ **quỹ hạn mức** chỉ sổ theo dõi quyền được sử dụng một giới hạn bảo hiểm, không phải tiền khách đã gửi, quỹ đầu tư, dự phòng kế toán hay số dư tài khoản ngân hàng. “Giữ chỗ” là quyền ưu tiên sử dụng một phần giới hạn trong quá trình xử lý; nó không chứng minh đã phát sinh một khoản bồi thường được duyệt.

### 1.1. Căn cứ được dùng như thế nào?

Điều 17–18 Luật Kinh doanh bảo hiểm yêu cầu làm rõ nội dung thỏa thuận, thời hạn, hiệu lực và bằng chứng giao kết. Với bài toán này, BA cần truy lại đúng bộ điều khoản và xác nhận áp dụng, không suy một quy tắc khởi tạo hạn mức bắt buộc cho mọi sản phẩm chỉ từ tên giao dịch tái tục. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 17–18](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

Bộ điều khoản **Sống Khỏe Toàn Gia** ban hành theo Quyết định 02617/2025/MVL-Product thể hiện các giới hạn theo năm hợp đồng cùng giới hạn đợt điều trị và giới hạn phụ. Điều 8 mô tả thời hạn một năm và cơ chế tái tục. Điều này minh họa việc cần giữ đồng thời nhiều phạm vi giới hạn, không phải căn cứ lấy mọi dòng trong bảng quyền lợi rồi tạo lại đồng loạt sau một năm. [Manulife, bảng quyền lợi và Điều 8](https://www.manulife.com.vn/content/dam/insurance/vn/documents/song-khoe-toan-gia/HC2025_Full-TnC.pdf#page=6).

Ở **Sống Chất phiên bản 2022**, định nghĩa 8.4–8.5 tách số tiền tối đa theo năm với hạn mức cho loại chi phí; Điều 2 còn có cơ chế san sẻ giữa thành viên với điều kiện riêng. Ví dụ này nhắc BA rằng giới hạn theo người và giới hạn dùng chung không thể xử lý như nhiều bản sao độc lập. Không chuyển cơ chế của phiên bản này sang Sống Chất 2.0 hoặc sản phẩm khác. [Sun Life, Điều 2, 5.1 và định nghĩa 8.4–8.5](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-song-chat.pdf#page=12).

Các số tiền, ngày giờ, mã hợp đồng, tỷ lệ, cách tính khấu trừ và quy tắc giữ chỗ trong những phần sau **đều là giả lập phục vụ học tập**. Chúng không mô phỏng đầy đủ sản phẩm dẫn nguồn và không phải kết luận cho một hợp đồng thực tế.

## 2. Ba trục phải tách: kỳ bảo hiểm, phiên bản quyền lợi và chu kỳ giới hạn

### 2.1. Kỳ bảo hiểm không đồng nghĩa năm dương lịch

Kỳ mới có thể bắt đầu vào ngày kỷ niệm hợp đồng, không phải ngày 01/01. Một hợp đồng có nhiều người và nhiều bổ trợ cũng có thể có mốc bắt đầu hoặc kết thúc khác nhau. BA cần câu trả lời có mốc cụ thể, gồm múi giờ và quy ước biên, thay vì một nhãn như “năm 2027”.

Ví dụ cấu trúc giả lập:

```text
Quan hệ quyền lợi: HD-RN09 / NGUOI-AN / NOI-TRU
Kỳ K26: [01/01/2026 00:00, 01/01/2027 00:00)
Kỳ K27: [01/01/2027 00:00, 01/01/2028 00:00)
Múi giờ: Asia/Ho_Chi_Minh
Quy ước [a, b): có a, không có b
```

Theo cấu trúc này, đúng 00:00 ngày 01/01/2027 thuộc K27, không đồng thời thuộc K26. Nếu tài liệu khách hàng dùng cách diễn đạt ngày cuối cùng bao gồm cả ngày, bộ quy tắc vận hành phải chuyển đổi nhất quán, không tự tạo một giây vừa thiếu vừa trùng ở ranh giới.

### 2.2. Phiên bản quyền lợi có thể đổi trong một kỳ

Một kỳ K27 có thể khởi đầu bằng nội trú 160 triệu, sau đó có sửa đổi được chấp thuận. Phiên bản mới không nhất thiết tạo một kỳ mới hoặc một quỹ sử dụng độc lập. Ngược lại, hai kỳ khác nhau có thể dùng cùng mã phiên bản điều khoản nhưng phải có hai sổ giới hạn năm riêng.

Cần giữ riêng:

| Đối tượng | Câu hỏi được trả lời | Không dùng để suy ra |
|---|---|---|
| Kỳ bảo hiểm | Khoảng bảo vệ nào được xét? | Mọi giới hạn đều đặt lại |
| Phiên bản quyền lợi | Điều kiện, tỷ lệ, trần nào có hiệu lực? | Đã phát sinh sự kiện hay đã được chi |
| Chu kỳ giới hạn | Số sử dụng được cộng trong phạm vi thời gian nào? | Luôn trùng kỳ hợp đồng chính |
| Sự kiện bảo hiểm | Điều gì đã xảy ra, khi nào? | Ngày nộp hồ sơ là ngày sự kiện |
| Hồ sơ yêu cầu | Bằng chứng và quy trình xử lý nào đang mở? | Mỗi hồ sơ có một hạn mức mới |
| Lệnh thanh toán | Khoản đã được gửi hoặc đã trả cho ai? | Ngày chuyển tiền xác định kỳ quyền lợi |

Một sửa đổi tăng trần giữa kỳ cần quy tắc về trần tổng và phần tăng. Không được tự coi 160 triệu cũ cộng 200 triệu mới thành 360 triệu chỉ vì có hai xác nhận. Quy tắc của sản phẩm có thể là thay trần, thêm một lớp giới hạn hoặc một cách khác; BA phải nêu đúng cách và minh họa lịch sử sử dụng.

### 2.3. Những giới hạn không được đặt lại chỉ vì có tái tục

Trước khi lập danh sách “khởi tạo”, phân loại từng giới hạn:

- Giới hạn theo kỳ bảo hiểm của một quyền lợi.
- Giới hạn theo năm dương lịch, nếu hợp đồng thực sự dùng năm dương lịch.
- Giới hạn cho mỗi sự kiện hoặc đợt điều trị, có thể còn kéo dài qua ngày tái tục.
- Giới hạn cho mỗi bệnh, mỗi người trong toàn thời gian tham gia.
- Giới hạn suốt đời hoặc toàn bộ thời hạn sản phẩm.
- Giới hạn dùng chung giữa các quyền lợi hay giữa thành viên.
- Giới hạn số lượt, số ngày, số lần thay vì số tiền.

Danh sách này là phân loại cần kiểm tra, không phải tuyên bố sản phẩm nào cũng có đủ các loại trên. Nếu bộ điều khoản không cho phép chuyển phần dư sang kỳ mới, việc khách còn 10 triệu không biến nó thành 10 triệu tiền gửi hoặc một khoản được cộng mặc nhiên vào trần mới.

## 3. Đúng người, đúng quyền và đúng phạm vi sổ

### 3.1. Không lấy người nộp phí làm khóa hạn mức

Bên mua, người được bảo hiểm và người thụ hưởng có thể là ba người khác nhau. Bên mua đóng phí cho vợ và hai con không có nghĩa cả bốn người cùng dùng một sổ nội trú. Người nhận thay hoặc bệnh viện nhận thanh toán trực tiếp cũng không trở thành chủ thể của hạn mức năm.

| Vai trò | Việc cần xác minh | Giới hạn không được vượt qua |
|---|---|---|
| Bên mua bảo hiểm | Quyền lựa chọn tái tục và thay đổi gói | Không mặc nhiên xem mọi chi tiết y tế của người khác |
| Người được bảo hiểm | Danh tính và quan hệ quyền lợi được bảo vệ | Không tạo người mới khi chỉ đổi giấy tờ định danh |
| Người thụ hưởng | Quyền hưởng theo đúng loại quyền lợi | Không sao chép chỉ định tử vong sang mọi quyền lợi y tế |
| Người nhận thay | Phạm vi ủy quyền hoặc đại diện | Đổi tài khoản nhận tiền không đổi sổ hạn mức |
| Doanh nghiệp bảo hiểm | Chấp thuận, hiệu lực, giải quyết nghĩa vụ | Không dùng một nhãn kỹ thuật để thay điều khoản |
| Cơ sở y tế | Chứng từ, dịch vụ và khoản thanh toán | Mã bệnh viện không quyết định kỳ của người được bảo hiểm |

### 3.2. Một định danh nghiệp vụ đủ rõ

Đối với giới hạn theo cá nhân, một khóa khái niệm có thể gồm:

```text
Hợp đồng hoặc quan hệ bảo hiểm có nguồn gốc xác định
+ Người được bảo hiểm ổn định qua thay đổi giấy tờ
+ Quan hệ quyền lợi và phạm vi được giới hạn
+ Chu kỳ giới hạn cụ thể
+ Loại giới hạn
+ Đơn vị tiền tệ hoặc đơn vị lượt/ngày
```

Đối với giới hạn dùng chung, thành phần chủ thể có thể là mã nhóm được xác định theo thỏa thuận. Không tạo mỗi người một bản đầy đủ của cùng quỹ chung. Ví dụ, quỹ chung gia đình 100 triệu là một quyền sử dụng 100 triệu có nhiều người tham chiếu, không phải ba quỹ 100 triệu cho ba người.

Đây là mô hình thông tin nghiệp vụ để bàn giao, không ấn định công nghệ lưu trữ. Câu hỏi nghiệm thu là hai thao tác có nhìn thấy cùng nguồn giới hạn và cùng số sử dụng hay không, chứ không chỉ hai màn hình có cùng tên khách hàng.

### 3.3. Trường hợp đổi mã hoặc đổi người tham gia

Tái tục có thể phát hành số chứng nhận mới nhưng vẫn kế thừa lịch tham gia. Giữ nguyên số hợp đồng cũng không bảo đảm đó là cùng chu kỳ giới hạn. BA phải chỉ ra quan hệ giữa mã cũ và mã mới, đồng thời bảo tồn các hồ sơ đang mở.

Khi một thành viên rời nhóm, hạn mức của người đó không tự phân bổ cho thành viên còn lại. Khi có người mới, không sao chép lịch sử khấu trừ của người cũ sang người mới. Nếu có điều khoản quỹ chung, cần đánh giá thay đổi thành viên làm thay đổi quy mô quỹ từ mốc nào và xử lý các cam kết trước mốc ra sao.

## 4. Sổ hạn mức: không nhập số đã chi, cam kết và giữ chỗ

### 4.1. Năm đại lượng của một sổ giới hạn

Trong mô hình giả lập của bài:

- **Trần được phép sử dụng:** mức tối đa áp dụng cho sổ, đã xét phiên bản và các điều chỉnh có căn cứ.
- **Đã chi hợp lệ:** quyền lợi đã thanh toán có kết quả xác nhận theo quy tắc nghiệp vụ.
- **Cam kết chưa chi:** quyền lợi đã được duyệt, tiếp tục chiếm giới hạn dù chưa chuyển tiền xong.
- **Giữ chỗ tạm thời:** phần đang dành cho hồ sơ chưa có quyết định cuối cùng, chưa nằm trong cam kết.
- **Khả dụng chưa dành:** phần còn có thể dành cho một quyết định khác ở thời điểm kiểm tra.

Nếu số đã chi, cam kết chưa chi và giữ chỗ là ba tập không trùng nhau:

```text
Khả dụng = Trần áp dụng
           - Đã chi hợp lệ
           - Cam kết chưa chi
           - Giữ chỗ còn hiệu lực
```

Một hệ thống dùng “đã duyệt” bao gồm cả phần đã chi không được trừ thêm “đã chi” lần nữa. Trước khi dùng công thức, định nghĩa mỗi cột bằng dữ liệu và hành vi, không chỉ đổi tên cột trên màn hình. Cùng một khoản 8 triệu phải chuyển từ giữ chỗ sang cam kết, rồi từ cam kết sang đã chi, không tồn tại cả ba nơi như ba khoản độc lập.

### 4.2. Khấu trừ là một sổ theo dõi khác

Mức khấu trừ có thể theo sự kiện, theo lần khám, theo năm hoặc theo điều kiện khác. Việc hạn mức kỳ mới được mở không đủ để biết phần khấu trừ nào cần đặt lại. Trong ca chính, hợp đồng giả lập quy định khấu trừ theo năm của quyền lợi nội trú, nên K27 có trạng thái đáp ứng riêng với K26.

Ví dụ: K26 có khấu trừ năm 4 triệu đã đáp ứng đủ. K27 quy định khấu trừ năm 6 triệu. Hồ sơ K26 được bổ sung trong tháng 01/2027 vẫn dùng lịch khấu trừ K26; không khấu trừ thêm 6 triệu chỉ vì nhân viên đang ở năm 2027. Sự kiện K27 không tự được miễn khấu trừ do K26 đã đáp ứng đủ.

Không nhầm các khái niệm sau:

| Đại lượng | Ý nghĩa trong ca giả lập | Có được cộng vào hạn mức mới? |
|---|---|---|
| Khấu trừ đã đáp ứng K26 | Phần trách nhiệm người được bảo hiểm đã tính cho K26 | Không |
| Chi phí chưa đủ bằng chứng | Khoản chưa được xác nhận đủ điều kiện | Không |
| Quyền lợi đã duyệt K26 | Nghĩa vụ doanh nghiệp đã cam kết theo K26 | Không chuyển kỳ |
| Tiền khách nộp phí K27 | Nguồn thanh toán nghĩa vụ phí | Không phải quỹ chi trả |
| Hạn mức năm K27 | Trần trách nhiệm theo phiên bản K27 | Chỉ theo căn cứ được duyệt |
| Nợ tạm ứng hoặc khoản đối trừ | Nghĩa vụ tiền cần kiểm tra riêng | Không tự giảm mức sử dụng quyền lợi gộp |

### 4.3. Dự phòng ước tính không tự là quyết định chiếm giới hạn

Bộ phận tài chính có thể ước tính một khoản dự phòng cho tổn thất chưa đủ hồ sơ. Số đó có mục đích khác với giữ chỗ xử lý trên hạn mức khách hàng. Nếu sản phẩm hoặc quy trình dùng dự phòng làm đầu vào giữ chỗ, cần một quy tắc chuyển đổi và thẩm quyền rõ ràng; không lấy mọi số dự phòng để trừ khỏi số còn được hưởng.

Ngược lại, một khoản đã duyệt chưa chuyển tiền không được bỏ khỏi kiểm soát chỉ vì báo cáo thanh toán chưa ghi “đã chi”. Nếu bỏ, hai hồ sơ có thể cùng được duyệt trên một phần khả dụng. Khách hàng nhìn thấy “còn 20 triệu” phải biết đó là trước hay sau các khoản đang cam kết.

## 5. Khởi tạo kỳ mới có điều kiện và có thể giải thích

### 5.1. Bộ đầu vào phải chốt trước khi kích hoạt

Một bản dự kiến K27 cần ít nhất các thông tin sau:

| Nhóm thông tin | Nội dung cần có | Nếu chưa xác định |
|---|---|---|
| Quan hệ bảo hiểm | Đúng hợp đồng, người, quyền lợi hoặc nhóm chung | Không kích hoạt theo tên gần giống |
| Khoảng bảo vệ | Bắt đầu, kết thúc, múi giờ và quy ước biên | Chờ xác minh điều khoản hoặc xác nhận |
| Căn cứ tái tục | Điều kiện đã đạt và chấp thuận cần thiết | Chỉ để dự kiến, không công bố đã bảo vệ |
| Phiên bản quyền lợi | Gói, trần, giới hạn phụ, đồng chi trả, khấu trừ | Không sao chép mù từ kỳ trước |
| Điều kiện phí | Số phải hoàn thành và bằng chứng theo sản phẩm | Không suy từ một ảnh chuyển khoản |
| Chu kỳ giới hạn | Theo năm hợp đồng, sự kiện, đời người hoặc nhóm | Đưa về đúng loại, không reset tất cả |
| Quan hệ kế thừa | Những gì giữ lại, những gì bắt đầu lại | Không lấy một cờ “liên tục” quyết định mọi thứ |
| Hồ sơ đang mở | Liên kết sổ cũ và các cam kết còn hiệu lực | Không chuyển chúng thành sử dụng K27 |

Kỳ dự kiến có thể được chuẩn bị trước ngày bắt đầu. Việc chuẩn bị giúp rà soát dữ liệu và báo trước giới hạn, nhưng không tự cấp quyền chi cho một sự kiện chưa thuộc phạm vi bảo vệ. Một bản dự kiến bị thay thế phải có dấu vết; không để hai phương án cùng được hiểu là đã áp dụng.

### 5.2. Các trạng thái nên có nghĩa nghiệp vụ

Các tên trạng thái dưới đây là minh họa, không phải bộ nhãn bắt buộc:

- **Dự kiến:** thông tin đang chuẩn bị, chưa đủ điều kiện để chiếm trách nhiệm kỳ mới.
- **Đã xác nhận chờ mốc:** điều kiện đã hoàn tất nhưng thời điểm áp dụng chưa tới.
- **Đang áp dụng:** đã tới mốc và đáp ứng các điều kiện hiệu lực.
- **Kết thúc bảo vệ, còn xử lý nghĩa vụ:** kỳ không nhận sự kiện mới ngoài phạm vi, nhưng hồ sơ cũ vẫn có thể tiếp tục.
- **Không được kích hoạt:** phương án dự kiến không đáp ứng hoặc bị hủy trước khi áp dụng.
- **Đang điều chỉnh có kiểm soát:** có căn cứ sửa sai, vẫn giữ các quyết định cũ để đối chiếu.

Không dùng một nhãn “đóng” cho cả kết thúc thời hạn bảo vệ và ngừng mọi xử lý dữ liệu. K26 có thể đã kết thúc bảo vệ mà vẫn phải tiếp nhận hồ sơ hợp lệ, giải quyết khiếu nại và hoàn tất khoản chi đã duyệt theo điều khoản.

### 5.3. Chống khởi tạo trùng không chỉ là chặn bấm hai lần

Cùng một yêu cầu tái tục có thể đến qua cổng khách hàng, tác vụ theo lịch và người vận hành. Hai lần gửi lại vì mất phản hồi không được tạo hai quỹ 160 triệu. Mỗi lần xử lý cần tra cứu kết quả khởi tạo đã có cho đúng quan hệ và chu kỳ trước khi tạo mới.

Nếu đã tồn tại đúng K27 với cùng căn cứ, trả lại kết quả hiện có. Nếu cùng khóa nghiệp vụ nhưng hai phiên bản khác nhau, đưa vào xử lý xung đột; không tự chọn bản có trần lớn hơn. Nếu kỳ trước chưa có mã liên kết nhưng dữ liệu có dấu hiệu cùng người, việc đối sánh phải được xác minh, không hợp nhất bằng họ tên và ngày sinh một cách máy móc.

Đối chiếu tổng số sổ được tạo theo người và quyền lợi, không chỉ số hợp đồng. Một hợp đồng ba người, hai quyền lợi độc lập và một giới hạn chung có thể cần nhiều cấu phần khác nhau; số lượng đúng phụ thuộc cấu trúc bảo vệ, không có công thức “một hợp đồng bằng một quỹ”.

## 6. Chọn đúng kỳ cho hồ sơ đến sau tái tục

### 6.1. Không bắt đầu từ ngày tạo hồ sơ

Trình tự phân tích nên là:

1. Xác minh người được bảo hiểm và quyền lợi được yêu cầu.
2. Xác định sự kiện hoặc loại chi phí mà điều khoản lấy làm căn cứ phát sinh trách nhiệm.
3. Xác lập mốc của sự kiện bằng bằng chứng phù hợp.
4. Chọn khoảng bảo vệ và phiên bản điều khoản áp dụng cho mốc đó.
5. Kiểm tra điều kiện hiệu lực, thời gian chờ, loại trừ và bằng chứng còn thiếu.
6. Chọn đúng sổ khấu trừ, trần sự kiện, giới hạn phụ và sổ giới hạn dùng chung.
7. Tính quyền lợi lũy kế rồi chỉ ghi nhận phần thay đổi hợp lệ.

Ngày khám, ngày bắt đầu đợt điều trị, ngày chẩn đoán hoặc ngày xảy ra tai nạn có thể đóng vai trò khác nhau tùy quyền lợi. Không thay mọi mốc bằng một trường “ngày tổn thất”. Khi bằng chứng chưa đủ để chọn kỳ, lưu kết luận chưa xác định và yêu cầu bổ sung có mục tiêu; không tạm trừ vào K27 vì K27 đang còn nhiều hơn.

### 6.2. Điều trị kéo dài qua ranh giới kỳ

Một đợt nhập viện bắt đầu trước tái tục và kết thúc sau tái tục là câu hỏi điều khoản, không phải phép chia ngày tự động. Sản phẩm có thể gắn cả đợt vào ngày bắt đầu, phân theo chi phí phát sinh, hoặc có quy tắc riêng cho điều trị trước và sau nhập viện. BA phải hỏi và ghi rõ cách áp dụng đối với từng loại chi phí.

Trong ca chính của bài, mọi sự kiện đều nằm trọn trong một kỳ. Quy tắc giả lập chọn ngày bắt đầu đợt điều trị nội trú cho cả đợt, nên không dùng ngày xuất viện hay ngày nhận hóa đơn để đổi kỳ. Đối chứng độc lập: nếu một đợt bắt đầu ngày 30/12/2026 và kết thúc ngày 03/01/2027, cùng quy tắc giả lập đó gắn cả đợt với K26, phiên bản NT-R26, khấu trừ năm 4 và trần 120; vẫn phải kiểm tra các điều kiện chi trả và số còn khả dụng K26. Không tự tách chi phí tháng 01 sang K27 hoặc áp khấu trừ 6 và trần 160 cho phần đó. Đối chứng này không cộng vào số liệu ca chính.

### 6.3. Bổ sung hồ sơ không tạo sự kiện mới

Một hóa đơn bổ sung hoặc kết quả khiếu nại làm thay đổi quyền lợi của sự kiện C-A phải liên kết lại C-A, không tự tạo C-A2 với khấu trừ mới và hạn mức mới. Cần phân biệt:

| Thông tin mới | Cách xử lý cần xem xét | Không được mặc định |
|---|---|---|
| Bản sao của hóa đơn đã có | Nhận diện trùng, không tăng chi phí hợp lệ | Mỗi lần tải lên được tính thêm |
| Hóa đơn mới cùng đợt | Đánh giá lũy kế trên cùng sự kiện | Nộp sau tái tục thuộc K27 |
| Kết quả khiếu nại tăng số được hưởng | Ghi quyết định mới, phần chênh lệch và căn cứ | Xóa quyết định trước để không thấy điều chỉnh |
| Đợt điều trị khác sau tái tục | Đánh giá sự kiện mới theo K27 nếu đủ điều kiện | Cùng bệnh thì luôn là cùng kỳ hoặc luôn là sự kiện mới |
| Sửa ngày sự kiện do bằng chứng chính xác hơn | Tái đánh giá có phê duyệt tác động | Sửa ngày chỉ để còn hạn mức |

Khi quyết định lũy kế giảm, phải xác định giảm ở phần chưa chi hay đã chi. Một khoản thu hồi chưa nhận được không phải tiền đã hoàn lại và cũng không tự giải phóng phần hạn mức đã sử dụng. Cách hoàn nguyên giới hạn cần quy tắc được phê duyệt, không suy từ việc đã gửi thư yêu cầu hoàn tiền.

## 7. Luồng nghiệp vụ từ chuẩn bị tái tục đến đối chiếu hai kỳ

```mermaid
flowchart TD
    A["Nhận căn cứ tái tục và phạm vi quyền lợi"] --> B{"Đúng người, đúng kỳ và đủ căn cứ?"}
    B -- "Chưa" --> C["Xác minh có mục tiêu, chưa kích hoạt"]
    B -- "Có" --> D["Phân loại giới hạn đặt lại và giới hạn liên tục"]
    D --> E{"Đã có sổ cho cùng quan hệ và chu kỳ?"}
    E -- "Có, cùng căn cứ" --> F["Trả kết quả hiện có, không tạo thêm"]
    E -- "Có, khác căn cứ" --> G["Xử lý xung đột có thẩm quyền"]
    E -- "Chưa" --> H["Tạo kỳ dự kiến, giữ nguyên sổ cũ"]
    H --> I{"Đã đủ điều kiện và tới mốc áp dụng?"}
    I -- "Chưa" --> J["Theo dõi điều kiện hoặc kết luận không kích hoạt"]
    I -- "Có" --> K["Kích hoạt đúng phạm vi kỳ mới"]
    K --> L["Tiếp nhận hồ sơ và liên kết sự kiện gốc"]
    S["Hồ sơ kỳ cũ đến khi kỳ mới chưa kích hoạt"] --> L
    L --> M{"Đủ bằng chứng xác định kỳ và quyền lợi?"}
    M -- "Chưa" --> N["Bổ sung bằng chứng sự kiện, không chọn kỳ thay thế"]
    M -- "Có" --> O["Chọn phiên bản và kiểm tra mọi điều kiện chi trả"]
    O --> P{"Đủ điều kiện và còn nguồn giới hạn?"}
    P -- "Chưa rõ" --> N
    P -- "Không" --> Q["Kết luận có căn cứ, nêu phần chưa được chấp nhận"]
    P -- "Có" --> R["Chốt phần tăng một lần và đối chiếu từng kỳ"]
```

Đầu vào S độc lập với K: tiếp nhận và giải quyết hồ sơ K26 không phụ thuộc việc K27 đã được kích hoạt hay chưa. Nhánh thiếu bằng chứng của hồ sơ quyền lợi không quay lại khởi tạo toàn bộ kỳ mới. Nhánh không đủ điều kiện phải cho biết là thiếu tài liệu, hết phần khả dụng hay không thuộc phạm vi, vì mỗi vấn đề có hành động khác nhau. Sơ đồ chỉ mô tả điểm kiểm soát chính; các lệnh thanh toán và ghi nhận kết quả vẫn có vòng đời riêng.

Điểm kiểm tra nguồn giới hạn phải có lại ngay tại thời điểm cam kết. Đọc thấy còn 14 triệu lúc mở màn hình không cho phép hai nhân viên mỗi người duyệt 10 triệu khi cùng một sổ chỉ có 14 triệu. Nếu căn cứ hoặc số dư thay đổi, một quyết định phải tính lại hoặc chuyển xử lý, không cùng thành công dựa trên ảnh chụp cũ.

## 8. Dữ liệu bàn giao và các bất biến cần giữ

### 8.1. Bản ghi một lần khởi tạo

Bản ghi khởi tạo cần giải thích được **tại sao có sổ mới**, không chỉ ai bấm nút:

```text
Mã đợt tái tục và phiên bản phương án đã chọn
Quan hệ hợp đồng – người – quyền lợi hoặc nhóm chung
Kỳ trước, kỳ mới và khoảng thời gian áp dụng
Nguồn điều khoản, xác nhận và điều kiện phí liên quan
Loại giới hạn; đơn vị tiền/lượt/ngày
Trần ban đầu và giới hạn phụ tương ứng
Quy tắc khấu trừ và trạng thái đáp ứng ban đầu
Giới hạn nào tiếp tục qua kỳ, giới hạn nào bắt đầu lại
Kết quả kiểm tra tạo trùng/xung đột
Thời điểm, người hoặc tác vụ thực hiện; người phê duyệt nếu cần
Liên kết các điều chỉnh sau này, không ghi đè căn cứ gốc
```

Một đường dẫn tài liệu có thể trỏ đến phiên bản mới trên website sau vài tháng. Hồ sơ vận hành cần giữ định danh phiên bản thực sự đã dùng để ra quyết định, cùng bằng chứng hợp lệ về nội dung, không chỉ tên sản phẩm.

### 8.2. Các bất biến để đọc báo cáo không bị đánh lừa

- Một phạm vi giới hạn của một chu kỳ chỉ có một sổ đang áp dụng cho cùng căn cứ.
- Sổ K27 không được khởi tạo bằng cách đổi mã kỳ trên sổ K26 đã có giao dịch.
- Mọi khoản chiếm giới hạn đều chỉ ra sự kiện, quyền lợi và kỳ của nó.
- Một khoản đã duyệt chuyển sang đã chi không làm tổng chiếm giới hạn tăng lần nữa.
- Một khoản giữ chỗ chuyển sang cam kết không còn tồn tại như giữ chỗ độc lập.
- Bổ sung bằng chứng không làm hai bản sao cùng hóa đơn tăng chi phí được hưởng.
- Sự kiện K26 không tự chuyển sang K27 vì K26 đã hết khả dụng.
- Mức khấu trừ áp dụng theo đúng quy tắc và chu kỳ đã chọn.
- Sửa số liệu lịch sử phải giữ được giá trị trước, sau, lý do và thẩm quyền.
- Quyết định hủy kỳ mới không xóa nghĩa vụ hợp lệ của kỳ cũ.

Các bất biến phải được kiểm tra trên từng quyền lợi và nhóm dùng chung, không chỉ tổng hợp toàn hợp đồng. Hai lỗi trái chiều có thể triệt tiêu trong tổng tiền mà vẫn làm sai cả hai người được bảo hiểm.

## 9. Ví dụ hoàn chỉnh: mở 160 triệu kỳ mới trong khi kỳ cũ còn hồ sơ bổ sung

### 9.1. Dữ kiện và quy tắc giả lập

Công ty bảo hiểm giả lập An Bình tiếp tục bảo hiểm sức khỏe cho bà An. Ông Bình là bên mua, bà An là người được bảo hiểm. Trong ca này, bà An là người có quyền nhận hoàn trả chi phí nội trú; ông Bình không tự trở thành người nhận vì đã đóng phí. Mọi số tiền tại các bảng của ca dùng **triệu đồng**, trừ khi ghi khác.

| Dữ kiện | K26 | K27 |
|---|---|---|
| Hợp đồng và người | HD-RN09 / NGUOI-AN | Cùng quan hệ bảo hiểm |
| Kỳ bảo vệ | 01/01/2026 00:00 đến trước 01/01/2027 00:00 | 01/01/2027 00:00 đến trước 01/01/2028 00:00 |
| Quyền lợi | Nội trú NT | Nội trú NT |
| Phiên bản áp dụng | NT-R26 | NT-R27 |
| Trần nội trú theo kỳ | 120 | 160 |
| Khấu trừ năm | 4, đã đáp ứng đủ trước 31/12/2026 | 6, ban đầu chưa đáp ứng |
| Tỷ lệ doanh nghiệp chịu sau khấu trừ | 80% | 80% |
| Chuyển phần dư hoặc phần sử dụng giữa kỳ | Không | Không |
| Mốc chọn kỳ cho cả đợt nội trú | Ngày bắt đầu đợt điều trị | Ngày bắt đầu đợt điều trị |
| Giới hạn khác | Trong ca, không có giới hạn phụ chặn thêm các khoản đã xác nhận | Tương tự |

Tất cả sự kiện của ca chính nằm trọn trong một kỳ, đã vượt thời gian chờ và không vướng loại trừ. Giới hạn theo kỳ được đo bằng **quyền lợi doanh nghiệp chấp nhận**, sau khấu trừ và tỷ lệ 80%, không bằng tổng hóa đơn. Giữ chỗ chỉ hỗ trợ điều phối; quyết định cuối cùng vẫn phải kiểm tra đầy đủ căn cứ và số sử dụng.

K27 đã được xác nhận theo phương án tái tục ngày 29/12/2026; điều kiện phí hoàn tất ngày 28/12/2026. Bản dự kiến được tạo ngày 20/12 nhưng chỉ bắt đầu áp dụng đúng 00:00 ngày 01/01/2027. Các điều kiện này là giả định riêng của ca, không phải một mẫu áp dụng cho mọi sản phẩm.

### 9.2. Ảnh chụp cuối K26 không phải “sổ được xóa”

Tại 23:59 ngày 31/12/2026:

| Cấu phần K26 | Giá trị | Ghi chú |
|---|---:|---|
| Trần | 120 | Đúng phiên bản NT-R26 |
| Đã chi hợp lệ | 92 | Đã bao gồm 12 cho sự kiện C-A |
| Cam kết chưa chi | 8 | Sự kiện C-B, đã duyệt |
| Giữ chỗ tạm thời | 6 | Sự kiện C-C, chưa duyệt cuối |
| Khả dụng chưa dành | 14 | 120 − 92 − 8 − 6 |
| Khấu trừ năm còn chưa đáp ứng | 0 | Mức 4 đã đáp ứng đủ |

Nếu chương trình tái tục đặt cả ba cột sử dụng về 0 trên sổ này, báo cáo sẽ giả vờ K26 còn 120 triệu. Nếu chương trình chỉ đổi trần từ 120 thành 160, K26 cũng bị biến thành một quyền bảo hiểm khác. Cả hai cách đều sai, dù tổng tiền ngân hàng chưa thay đổi.

Tại 00:00 ngày 01/01/2027, tạo trạng thái áp dụng K27 độc lập:

| Sổ | Trần | Đã chi | Cam kết chưa chi | Giữ chỗ | Khả dụng | Khấu trừ chưa đáp ứng |
|---|---:|---:|---:|---:|---:|---:|
| K26 / NT | 120 | 92 | 8 | 6 | 14 | 0 |
| K27 / NT | 160 | 0 | 0 | 0 | 160 | 6 |

Không cộng 14 vào 160. Không trừ 106 đang chiếm K26 khỏi 160. Hai con số khả dụng có hai phạm vi trách nhiệm khác nhau; chúng không phải một túi tiền 174 triệu để nhân viên lựa chọn.

### 9.3. Hồ sơ bổ sung C-A đến ngày 05/01 vẫn dùng K26

C-A là đợt điều trị từ 22/12 đến 24/12/2026. Chi phí đủ điều kiện ban đầu 15 triệu; khấu trừ năm K26 đã đáp ứng trước đợt này nên quyền lợi ban đầu là 15 × 80% = 12 triệu, đã thanh toán và đã nằm trong số 92.

Ngày 05/01/2027, bà An nộp chứng từ mới hợp lệ thêm 10 triệu cùng đợt. Bộ phận chi trả xác minh không trùng hóa đơn, tổng chi phí đủ điều kiện của C-A tăng thành 25 triệu. Theo quy tắc ca:

```text
Quyền lợi lũy kế C-A sau bổ sung = 25 × 80% = 20
Đã chấp nhận và đã chi trước đó   = 12
Phần tăng còn cần cam kết         = 20 − 12 = 8
```

Không tính lại 25 × 80% rồi chi thêm toàn bộ 20. Không khấu trừ thêm 6 của K27. C-A vẫn là một sự kiện của K26 dù mã bổ sung và mã quyết định được sinh trong năm 2027.

Ngay trước khi cam kết thêm 8, nhân viên kiểm tra K26 còn khả dụng 14 trên số dư mới nhất. Sau khi cam kết, K26 còn 6 chưa dành. K27 vẫn nguyên 160 vì chưa có sự kiện K27 được chấp nhận.

### 9.4. Ba hồ sơ cũ cùng đi đến quyết định cuối

C-B có cam kết 8 từ cuối năm trước. C-C có giữ chỗ 6 được kiểm tra đủ điều kiện, quyền lợi cuối cùng đúng 6. C-D là sự kiện 30/12/2026, hồ sơ nhận ngày 06/01/2027, quyền lợi tính trước giới hạn năm là 10. Thứ tự phê duyệt và việc dành nguồn trong ca được xác lập có thẩm quyền như bảng dưới; đây không phải tuyên bố về một quy tắc ưu tiên chung cho mọi hợp đồng.

| Mốc K26 | Đã chi | Cam kết chưa chi | Giữ chỗ | Khả dụng | Giải thích |
|---|---:|---:|---:|---:|---|
| Cuối 31/12 | 92 | 8 | 6 | 14 | C-B cam kết; C-C giữ chỗ |
| C-A bổ sung được duyệt thêm 8 | 92 | 16 | 6 | 6 | Chỉ ghi phần tăng C-A |
| C-C được duyệt đúng 6 | 92 | 22 | 0 | 6 | Chuyển giữ chỗ sang cam kết |
| C-D được duyệt 6 theo phần còn lại | 92 | 28 | 0 | 0 | 4 vượt trần năm được nêu rõ |
| Chi C-B, C-C, C-A bổ sung và C-D thành công | 120 | 0 | 0 | 0 | Tổng chi thêm 28 |

Đối chiếu cuối:

```text
Đã chi đầu chuỗi 92
+ C-B 8
+ C-C 6
+ C-A bổ sung 8
+ C-D được chấp nhận 6
= 120, bằng trần K26
```

C-D không được chuyển 4 vượt trần sang K27. Thông báo cho khách cần giải thích tổng quyền lợi tính trước giới hạn, phần trần còn lại và lý do giới hạn, không ghi ngắn gọn “hồ sơ năm cũ không xử lý”. Trong ca, hồ sơ được xử lý đầy đủ theo K26; kết quả không đồng nghĩa được chi toàn bộ 10.

Nếu C-C chưa có quyết định cuối, chưa được gọi giữ chỗ 6 là chi trả cuối cùng để kết luận vĩnh viễn C-D chỉ được 6. Phải theo dõi phần chờ phụ thuộc và quy tắc ưu tiên. Bảng ca đã làm rõ C-C được duyệt đủ trước khi kết luận cuối của C-D; không cộng một kết quả có điều kiện với một kết quả cuối cùng.

### 9.5. Hồ sơ K27 dùng khấu trừ và giới hạn mới

C-E bắt đầu điều trị ngày 03/01/2027. Chi phí đủ điều kiện 26 triệu. Không có quyền lợi K27 trước đó và mức khấu trừ năm 6 chưa đáp ứng:

```text
Chi phí đủ điều kiện C-E            26
Khấu trừ năm K27 còn phải đáp ứng    6
Cơ sở sau khấu trừ                  20
Quyền lợi theo tỷ lệ 80%            16
Khả dụng K27 sau khi cam kết        144
```

C-F bắt đầu điều trị ngày 07/01/2027, chi phí đủ điều kiện 20 triệu. Khấu trừ K27 đã đáp ứng qua C-E nên quyền lợi là 20 × 80% = 16. Sau cam kết C-E và C-F, tổng chiếm K27 là 32; phần khả dụng 128.

| Sổ sau toàn bộ quyết định của ca | Trần | Đã chi hoặc cam kết hợp lệ, không đếm hai lần | Khả dụng |
|---|---:|---:|---:|
| K26 / NT | 120 | 120 | 0 |
| K27 / NT | 160 | 32 | 128 |

Đây là tổng theo sổ hạn mức, không phải bảng xác nhận mọi lệnh chi K27 đã tới tài khoản. Nếu C-E đã chi còn C-F đang chờ chuyển tiền, cần giữ riêng hai trạng thái; tổng chiếm giới hạn vẫn là 32.

Một bản tải lại hóa đơn C-F vào ngày 12/01 không tạo thêm 16. Khi thông báo thanh toán bị mất phản hồi, tra cứu kết quả lệnh cũ trước; không tạo lệnh và quyết định hạn mức mới. Nếu có chứng từ thực sự mới cùng C-F, tính lũy kế trên C-F và kiểm tra khả dụng K27 mới nhất.

### 9.6. Ba quyết định thiết kế và lý do

**Quyết định 1: tạo K27 mới thay vì đặt lại K26.** Việc này giữ được C-A, C-B, C-C và C-D trên cùng nền K26, đồng thời cho C-E, C-F dùng nền K27. Nếu chỉ lưu một hàng “hạn mức hiện tại”, không thể chứng minh vì sao một quyết định tháng 01 vẫn chịu trần 120 và khấu trừ cũ.

**Quyết định 2: tính lũy kế sự kiện rồi ghi phần tăng.** C-A có hai lần chứng từ nhưng chỉ một sự kiện. Cách tính 20 − 12 ngăn trả lại phần đã chi, giữ nguyên bằng chứng gốc và cho phép giải thích cả quyết định đầu lẫn quyết định bổ sung. Khấu trừ không được làm lại chỉ vì xuất hiện mã hồ sơ mới.

**Quyết định 3: kiểm tra và cam kết nguồn ngay tại điểm duyệt.** C-A bổ sung và C-D đều có thể được nhân viên nhìn thấy K26 còn 14. Chỉ nhìn ảnh chụp không đủ. Sau C-A chiếm 8 và C-C được chốt, C-D phải đọc phần còn 6; hai yêu cầu không thể cùng dùng 14 như hai nguồn độc lập.

### 9.7. Ba ngoại lệ độc lập, không cộng vào ca chính

**Ngoại lệ A: K27 không đủ điều kiện kích hoạt.** Giữ nguyên mọi kết quả K26. Bản dự kiến K27 không được trình bày là đã có bảo vệ. Tiền phí đã nhận xử lý theo đúng căn cứ và thẩm quyền; không lấy việc giữ tiền làm bằng chứng mặc định K27 có hiệu lực. C-E phải được đánh giá lại theo sự thật về phạm vi bảo vệ, không tự chuyển sang K26.

**Ngoại lệ B: chứng từ C-A bị xác định là bản sao.** C-A giữ quyền lợi 12, không có phần tăng 8. K26 trước các quyết định tiếp theo vẫn có phần khả dụng ban đầu 14, với C-C giữ chỗ 6 như đã nêu. Quyết định nào sau đó được xét phải đọc số dư của nhánh này; không giữ kết quả C-D bằng 6 lấy từ nhánh thành công rồi cộng thêm 8 “được trả lại”.

**Ngoại lệ C: ngày bắt đầu C-F bị nhập sai.** Bằng chứng xác thực cho thấy đợt thực sự bắt đầu 30/12/2026 thay vì 07/01/2027. Đưa vào điều chỉnh có phê duyệt: xác định khoản K27 đã cam kết hay đã chi, đánh giá C-F theo K26 và xem lại trần K26. Không chỉ đổi nhãn kỳ trên dòng đã thanh toán. Nếu phát sinh phải thu hồi hoặc tranh chấp, theo dõi riêng và không hứa cả K26 lẫn K27 đều lập tức có số dư như chưa từng sai.

## 10. Những giao cắt phải đặc tả trước khi mở kỳ hàng loạt

### 10.1. Điều chỉnh hồi tố có căn cứ không phải tùy ý viết lại lịch sử

Một sai sót dữ liệu có thể làm kỳ áp dụng bị chọn nhầm. BA cần hai cách nhìn: căn cứ có hiệu lực cho sự kiện và thông tin doanh nghiệp đã biết tại từng thời điểm. Quyết định cũ phải còn xem được với căn cứ lúc đó; quyết định điều chỉnh nêu bằng chứng mới, phần bị ảnh hưởng và tác động tiền.

Nếu sửa ngày của C-F dẫn tới giải phóng cam kết K27 chưa chi, có thể đảo cam kết có liên kết khi điều kiện được phê duyệt. Nếu K27 đã chi, không xóa dòng chi rồi tuyên bố không có gì xảy ra. Việc khôi phục khả dụng trong trường hợp đã trả sai cần quy tắc và bằng chứng tương ứng; nghĩa vụ thu hồi không đồng nghĩa đã thu hồi.

Khi số dư K26 đã hết, phải làm rõ kết quả quyền lợi điều chỉnh và quyền khiếu nại. Không chuyển khoản thiếu sang K27 để né giới hạn, không hồi tố tăng trần chỉ vì kỳ mới có gói cao hơn. Điều chỉnh căn cứ và thay đổi thỏa thuận là hai nghiệp vụ khác nhau.

### 10.2. Một sự kiện dùng nhiều giới hạn

Một hồ sơ có thể bị đồng thời giới hạn bởi trần năm, trần đợt điều trị và giới hạn phụ. Khởi tạo trần năm mới không làm giới hạn mỗi bệnh trở thành mới. Nếu hai quyền lợi dùng cùng trần chung, phải kiểm tra cả giới hạn riêng và trần chung trước khi cam kết.

Ví dụ độc lập: tại một kỳ, nội trú còn 30 và phẫu thuật còn 20 nhưng trần chung còn 12. Quyền lợi tính được 18 không được duyệt 18 chỉ vì từng giới hạn riêng đều đủ. Nếu chấp nhận 12 theo đầy đủ điều kiện, ghi tác động vào các phạm vi liên quan đúng một lần; không cộng 12 trên từng sổ rồi báo tổng khách dùng 36.

Tương tự, số ngày giường tối đa trong năm không được làm mới giữa chừng chỉ vì hóa đơn được phân loại lại. Đơn vị giới hạn cần giữ đúng tiền, ngày, lần hoặc lượt. Không cộng 5 lần khám với 5 triệu để tạo một số còn lại không có nghĩa.

### 10.3. Quỹ gia đình và thành viên thay đổi

Với quỹ dùng chung, mọi thành viên tham gia cần được xác định đúng thời gian và quyền lợi. Không coi phần chưa dùng của một người đã rời nhóm là mặc nhiên thuộc người còn lại. Nếu điều khoản cho phép phân bổ cuối kỳ theo điều kiện, cần lịch riêng và dữ kiện của toàn nhóm; đó không phải chuyển số dư đơn giản khi tái tục.

Ví dụ độc lập: quỹ chung K1 là 90, đã cam kết 70; K2 được xác nhận 120 cho nhóm có thành viên mới. Một hồ sơ K1 đến muộn chỉ xem phần K1 theo điều kiện liên quan; không dùng thêm 120 của K2 vì cùng bên mua. Người mới không được hưởng lịch sử đã đáp ứng khấu trừ của người cũ nếu điều khoản quy định theo người.

### 10.4. Tái tục liên tục không đồng nghĩa mọi đồng hồ đều giữ nguyên

Một sản phẩm có thể bảo lưu thời gian tham gia hoặc không áp lại thời gian chờ đối với phần duy trì đủ điều kiện. Điều đó không quyết định hộ chu kỳ trần năm. Ngược lại, trần năm mới có thể được khởi tạo trong khi phần tăng quyền lợi còn thời gian chờ riêng. Cần biểu diễn phần có thể dùng ngay, phần có điều kiện và căn cứ tính số chứ không chỉ tổng trần lớn nhất.

Khi có phần tăng giữa kỳ, BA phải hỏi cách đo mức sử dụng phần cũ và phần tăng. Không coi phần cũ chưa dùng cộng trần tổng mới thành hai nguồn. Nếu thỏa thuận có giới hạn đời người, nó vẫn liên tục dù hạn mức năm bắt đầu một chu kỳ khác.

## 11. Chống trùng, cạnh tranh và sửa lỗi khởi tạo

### 11.1. Các loại trùng khác bản chất

| Loại trùng | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Gửi lại yêu cầu tái tục | Cùng căn cứ, cùng kỳ, khác mã lần gửi | Trả kết quả hiện có, không tạo quỹ mới |
| Hai phương án tái tục | Cùng kỳ, khác gói hoặc trần | Xác minh phương án cuối cùng và hủy hiệu lực bản dự kiến không dùng |
| Hai người có tên giống | Trùng tên nhưng khác danh tính | Không hợp nhất sổ chỉ bằng tên |
| Cùng hóa đơn tải nhiều lần | Nội dung chứng từ hoặc tham chiếu trùng | Không cộng chi phí thêm |
| Hai khoản thu phí thật | Có hai giao dịch thực nhận khác nhau | Đối soát tiền dư, không tạo hai quyền bảo vệ cùng kỳ |
| Hai lệnh chi cho cùng nghĩa vụ | Cùng khoản được hưởng, khác lần thử | Tra soát kết quả, ngăn trả trùng; giữ một tác động hạn mức |

Một mã lần gửi duy nhất có ích nhưng không thay thế khóa nghiệp vụ. Cùng một hợp đồng bị nhập lại với mã yêu cầu mới vẫn có thể tạo trùng. Ngược lại, hai quyền lợi độc lập không được chặn vì dùng cùng một yêu cầu tái tục của khách hàng.

### 11.2. Hai nhân viên cùng dùng số dư cũ

Giả lập K26 còn 14 chưa dành; C-A cần 8 và C-D cần 10. Cả hai màn hình mở lúc 09:00 cùng thấy 14. Khi C-A chốt lúc 09:02, phần khả dụng trở thành 6. C-D chốt lúc 09:03 phải nhận kết quả theo 6 hoặc quay lại đánh giá theo quy tắc, không thành công với 10 dựa trên ảnh chụp cũ.

Điều này không tự đặt ra ai được ưu tiên. Thứ tự xử lý phải phù hợp thỏa thuận, chính sách được duyệt và nghĩa vụ với khách hàng. BA phải yêu cầu quyết định có thể giải thích, xử lý được trường hợp đang bảo lãnh viện phí hoặc có cam kết trước, không chọn ưu tiên theo tốc độ bấm một cách vô thức.

Giữ chỗ hết hạn cũng cần kiểm soát. Hết thời gian thao tác không chứng minh một bảo lãnh còn hiệu lực đã được giải phóng. Trước khi trả nguồn cho hồ sơ khác, xác minh trạng thái nghĩa vụ và thẩm quyền hủy giữ chỗ; lưu dấu vết để không có hai bên đều được hứa một nguồn.

### 11.3. Sửa trần mới bị nhập sai

Nếu K27 dự kiến 160 nhưng căn cứ cuối cùng chỉ cho phép 140, kiểm tra có khoản nào đã được cam kết hoặc chi chưa. Khi chưa kích hoạt, sửa dự kiến có lịch sử và xác nhận. Khi đã áp dụng, cần quyết định điều chỉnh, đối chiếu các hồ sơ dựa trên trần 160 và thông báo phù hợp; không âm thầm gõ 140 rồi để hệ thống báo số dư âm không giải thích.

Không mặc định xóa khoản chi đã hợp lệ để làm cân trần. Nếu nguồn sai là thỏa thuận bị áp dụng nhầm, cần người có thẩm quyền xác định trách nhiệm và phương án. BA ghi rõ luồng xử lý ngoại lệ, không tự giải quyết một vấn đề hợp đồng bằng công thức giới hạn.

## 12. Đối chiếu, báo cáo và tiêu chí nghiệm thu minh họa

### 12.1. Ba góc nhìn báo cáo phải cùng đúng

**Theo kỳ quyền lợi:** cho biết các sự kiện thuộc K26 đã chiếm bao nhiêu trần K26 dù ngày duyệt và chi ở tháng 01/2027. Đây là góc nhìn cần cho hạn mức còn lại và đánh giá quyền lợi.

**Theo ngày vận hành:** cho biết ngày 05/01 đã xử lý các quyết định nào, trong đó có thể gồm K26 và K27. Đây là khối lượng công việc, không được dùng thay số tổn thất của K27.

**Theo dòng tiền:** cho biết tiền được chuyển ngày nào, tới ai, có quay lại hay không. Một khoản chi K26 trong năm 2027 không biến thành sử dụng hạn mức K27; một khoản đã duyệt chưa chi vẫn cần được kiểm soát ở sổ quyền lợi.

Ví dụ C-A bổ sung 8: báo cáo theo kỳ gắn K26; báo cáo quyết định ghi ngày duyệt tháng 01; báo cáo dòng tiền ghi ngày lệnh được xác nhận thanh toán. Không bắt ba ngày và ba nhãn phải giống nhau để báo cáo “khớp”. Chúng khớp bằng quan hệ truy vết và số tiền, không bằng việc ép tất cả về kỳ hiện tại.

### 12.2. Tiêu chí nghiệm thu minh họa

**AC1 — Dự kiến chưa tạo bảo vệ.** Given K27 dự kiến 160 được chuẩn bị ngày 20/12; When chưa đủ điều kiện kích hoạt; Then không cho một sự kiện sử dụng K27 chỉ vì đã có bản ghi dự kiến.

**AC2 — Kích hoạt không đặt lại kỳ cũ.** Given K26 có 92 đã chi, 8 cam kết, 6 giữ chỗ; When K27 bắt đầu với trần 160; Then giữ nguyên cả ba cấu phần K26 và tạo K27 với sử dụng bằng 0 theo đúng căn cứ.

**AC3 — Gửi lại không tạo trùng.** Given K27 đã được khởi tạo cho đúng người và quyền lợi; When nhận lại cùng yêu cầu qua tác vụ khác; Then trả kết quả hiện có, không có quỹ 160 thứ hai.

**AC4 — Hai phương án không cùng áp dụng.** Given hai phương án K27 cùng người nhưng khác gói; When chưa xác định phương án cuối; Then chặn xung đột theo phạm vi đó, không tự chọn mức cao hơn hoặc cộng cả hai.

**AC5 — Bổ sung giữ kỳ sự kiện.** Given C-A thuộc K26, đã chi 12; When chứng từ tháng 01 nâng quyền lợi lũy kế lên 20; Then chỉ ghi tăng 8 vào K26, không đổi K27 hoặc khấu trừ lại theo K27.

**AC6 — Qua năm không trả lại phần đã chi.** Given khoản 12 của C-A đã nằm trong 92; When tính lại C-A sau bổ sung; Then không cộng thêm 20 vào 92 và không loại 12 cũ chỉ vì quyết định mới được phát hành.

**AC7 — Giữ chỗ chuyển thành cam kết một lần.** Given C-C giữ chỗ 6; When được duyệt đúng 6; Then giảm giữ chỗ 6 và tăng cam kết 6, tổng chiếm giới hạn không thay đổi.

**AC8 — Kiểm tra đồng thời tại điểm chốt.** Given C-A và C-D cùng đọc khả dụng 14; When C-A đã chốt 8 trước; Then C-D không được cam kết 10 trên ảnh cũ, phải kiểm tra phần còn lại và quy tắc ưu tiên hiện hành.

**AC9 — Không bù từ kỳ mới.** Given K26 hết khả dụng và C-D còn 4 vượt trần; When K27 vẫn còn 160; Then không chuyển 4 sang K27 chỉ để thanh toán đủ C-D.

**AC10 — Khấu trừ đúng chu kỳ.** Given K26 đáp ứng đủ khấu trừ 4 còn K27 chưa đáp ứng 6; When xét C-E của K27 với chi phí đủ điều kiện 26; Then cơ sở sau khấu trừ là 20, quyền lợi 16 theo ca, không miễn trừ dựa trên K26.

**AC11 — Chứng từ trùng không tăng sử dụng.** Given C-F đã được chấp nhận 16; When tải lại đúng hóa đơn; Then không tạo quyền lợi 16 hoặc giữ chỗ mới, vẫn lưu được dấu vết tiếp nhận trùng.

**AC12 — Kết thúc bảo vệ không chặn hồ sơ cũ.** Given K26 đã hết khoảng bảo vệ; When hồ sơ hợp lệ của sự kiện K26 đến sau; Then vẫn phân tuyến xử lý theo điều khoản và bằng chứng, không từ chối chỉ vì K26 không còn là kỳ hiện tại.

**AC13 — Điều chỉnh ngày không xóa lịch sử.** Given C-F bị chọn nhầm K27; When có bằng chứng ngày sự kiện thuộc K26; Then tạo quyết định điều chỉnh có phê duyệt và xử lý cam kết/đã chi tương ứng, không đơn thuần đổi mã kỳ trên giao dịch đã hoàn tất.

**AC14 — Hai góc báo cáo không bị nhập một.** Given C-A bổ sung được duyệt và chi trong tháng 01/2027; When lập báo cáo; Then ghi sử dụng quyền lợi ở K26, hoạt động quyết định ở ngày thực tế và dòng tiền ở ngày thanh toán, tất cả nối cùng nghĩa vụ mà không tăng K27.

## 13. Lỗi thường gặp và cách sửa

| Hành động sai | Hậu quả cụ thể | Cách sửa |
|---|---|---|
| Đặt sử dụng sổ hiện tại về 0 khi tái tục | Mất 92 đã chi và các cam kết K26 | Tạo sổ chu kỳ mới, giữ nguyên sổ cũ |
| Chỉ đổi trần K26 từ 120 thành 160 | Sự kiện cũ được hưởng trần mới không có căn cứ | Giữ phiên bản K26 và trần mới ở K27 |
| Mang mọi sử dụng K26 sang K27 | Làm giảm quyền bảo vệ thực sự của kỳ mới | Phân loại chu kỳ từng giới hạn trước khởi tạo |
| Cộng phần dư 14 vào 160 | Tạo quyền lợi chuyển tiếp không được thỏa thuận | Chỉ chuyển dư khi có quy tắc rõ và riêng |
| Chọn kỳ theo ngày nhận hóa đơn | C-A chuyển sai kỳ và sai khấu trừ | Chọn theo mốc phát sinh trách nhiệm đã xác minh |
| Mỗi lần bổ sung là một sự kiện mới | Tính lại khấu trừ, chi trùng hoặc có trần mới | Tính lũy kế cùng sự kiện rồi ghi chênh lệch |
| Trừ cả đã duyệt bao gồm đã chi và đã chi riêng | Cùng một khoản làm giảm hạn mức hai lần | Định nghĩa tập dữ liệu không chồng lấn |
| Bỏ cam kết chưa chi khỏi kiểm tra | Hai hồ sơ được hứa trên cùng phần còn lại | Tính cả cam kết đang có hiệu lực tại điểm chốt |
| Xem giữ chỗ như từ chối vĩnh viễn | Hồ sơ sau bị giảm dù hồ sơ trước có thể không được duyệt | Phân biệt kết quả tạm thời và quyết định cuối |
| Tạo quỹ chung đầy đủ cho từng thành viên | Nhân tổng trách nhiệm lên nhiều lần | Một nguồn chung, nhiều quan hệ tham chiếu có thời gian |
| Áp khấu trừ K27 cho hóa đơn C-A bổ sung | Khách chịu khấu trừ mới cho sự kiện cũ | Gắn lịch khấu trừ vào đúng chu kỳ và sự kiện |
| Cho hai lần duyệt dùng cùng ảnh số dư | Vượt trần dù mỗi nhân viên tính riêng đều đúng | Kiểm tra và dành nguồn lại ngay khi cam kết |
| Xóa sổ sai thay vì điều chỉnh có dấu vết | Không giải thích được khoản đã chi hoặc báo cáo cũ | Giữ bản gốc, quyết định đảo/điều chỉnh và tác động riêng |
| Ép báo cáo dòng tiền trùng kỳ quyền lợi | Mọi khoản chi muộn làm sai sử dụng K27 | Báo cáo theo ba góc nhìn, nối bằng nghĩa vụ gốc |

## 14. Bài thực hành

Mỗi bài sau là **một tình huống độc lập**, không cộng số sử dụng giữa các bài hoặc với ca chính. Các số tiền dùng triệu đồng. Chỉ áp dụng những quy tắc đã cho, không tự đưa tỷ lệ hay thời gian chờ từ sản phẩm dẫn nguồn vào đề.

### Bài 1. Tái tục bị gửi lại và kỳ cũ chưa hết việc

Kỳ A có trần 80, đã chi 58, cam kết chưa chi 7, giữ chỗ 5. Kỳ B đã đủ điều kiện áp dụng với trần 100; không chuyển dư hoặc sử dụng giữa hai kỳ. Khởi tạo B thành công nhưng người vận hành mất phản hồi, sau đó tác vụ theo lịch gửi lại cùng căn cứ. Chưa có sự kiện B.

Hãy nêu số còn khả dụng của A, số sổ B đang áp dụng, khả dụng B và bằng chứng cần đối chiếu. Nếu báo cáo hiện 200 khả dụng B, xác định lỗi và việc cần làm trước khi cho duyệt hồ sơ.

<details>
<summary>Tự đối chiếu bài 1</summary>

A còn 80 − 58 − 7 − 5 = 10. B chỉ có một sổ áp dụng với khả dụng 100. Mất phản hồi là chưa biết kết quả lần đầu, không phải căn cứ tạo thêm. Cần so khóa nghiệp vụ, quan hệ người/quyền lợi, khoảng kỳ, căn cứ phương án, kết quả tạo đầu và lần gửi lại.

Số 200 thể hiện có thể đã cộng hai sổ trùng, không phải trần được tăng. Chặn phạm vi xung đột, kiểm tra đã có cam kết/đã chi trên từng sổ hay chưa rồi điều chỉnh có thẩm quyền. Không xóa tùy ý một sổ nếu đã có giao dịch, cũng không tác động 58/7/5 của A để bù sai B.

</details>

### Bài 2. Chứng từ bổ sung sau ngày tái tục

Sự kiện X thuộc kỳ A. Khấu trừ năm A đã đáp ứng đủ. Chi phí đủ điều kiện ban đầu 20, doanh nghiệp chịu 75%, đã chấp nhận và chi 15. Sau khi kỳ B bắt đầu, nhận hóa đơn mới hợp lệ thêm 12 cùng sự kiện. Không có giới hạn phụ chặn, A còn 11 khả dụng ngay trước quyết định bổ sung. B có trần mới 150 và khấu trừ năm 5 chưa đáp ứng.

Tính quyền lợi lũy kế, phần bổ sung được cam kết, kỳ bị tác động và số khả dụng A sau cam kết. Nếu có thêm một bản sao của hóa đơn 12, xử lý ra sao?

<details>
<summary>Tự đối chiếu bài 2</summary>

Chi phí lũy kế là 32; quyền lợi lũy kế 32 × 75% = 24. Phần tăng là 24 − 15 = 9, nhỏ hơn khả dụng A là 11, nên có thể cam kết 9 nếu các điều kiện còn lại đủ và số dư tại điểm chốt không đổi. A còn 2; B không đổi và khấu trừ 5 của B không áp vào X.

Bản sao hóa đơn không làm chi phí thành 44 hoặc tạo thêm quyền lợi 9. Giữ một sự kiện X, nhận diện chứng từ đã có, lưu lần tiếp nhận và giải thích kết quả. Nếu bản mới chỉ là hóa đơn sửa hợp lệ thay cho bản cũ, đánh giá quan hệ thay thế và tổng chi phí thực, không cộng cả hai.

</details>

### Bài 3. Hai quyết định cạnh tranh phần còn lại

Một sổ kỳ cũ có 18 khả dụng, chưa tính thêm hai hồ sơ G và H đang được kiểm tra. G có quyền lợi đủ điều kiện 11; H có quyền lợi đủ điều kiện 12. Cả hai nhân viên cùng mở ảnh khả dụng 18. Quy tắc giả lập của bài cho phép cam kết phần còn lại theo thứ tự phê duyệt đã được xác lập; G chốt hợp lệ trước. Kỳ mới còn 200 và không được dùng cho sự kiện của kỳ cũ.

Nêu kết quả khi H chốt sau G. Vì sao không chỉ kiểm tra “11 không vượt 18” và “12 không vượt 18”? Nếu sau đó một khoản giữ chỗ khác của kỳ cũ được giải phóng hợp lệ 3, cần làm gì với H?

<details>
<summary>Tự đối chiếu bài 3</summary>

Sau G, sổ còn 7. H được xem xét tối đa 7 tại mốc đó theo quy tắc giả lập, không được cam kết 12 trên ảnh cũ; phần chưa được chấp nhận là 5. Hai phép kiểm riêng cùng ảnh 18 sẽ tạo tổng 23, vượt phần thực còn 18. Không mượn 5 từ kỳ mới 200.

Nếu sau đó giải phóng hợp lệ 3, kiểm tra lại H, các quyết định khác và thẩm quyền điều chỉnh. Có thể xem xét thêm tối đa 3 theo điều kiện và thứ tự của bài, nâng H lên 10 chứ không tự thêm 5 hoặc chi lại toàn bộ 12. Kết quả cần có quyết định bổ sung và liên kết mức đã cam kết trước đó; không sửa 7 thành 10 mà mất dấu.

</details>

### Bài 4. Khấu trừ của hai kỳ khác nhau

Kỳ A có khấu trừ năm 3 đã đáp ứng đủ. Kỳ B có khấu trừ năm 5 chưa đáp ứng; cả hai dùng tỷ lệ doanh nghiệp chịu 80% sau khấu trừ, không có giới hạn khác chặn. Sự kiện U thuộc A có chi phí đủ điều kiện ban đầu 10, đã chi 8, sau đó bổ sung hợp lệ 5 trong kỳ B. Sự kiện V thuộc B có chi phí đủ điều kiện 20 và là sự kiện đầu tiên của B.

Tính khoản bổ sung U, quyền lợi V và phần khấu trừ B còn chưa đáp ứng sau V. Chỉ rõ ba lỗi nếu nhân viên dùng “năm xử lý hiện tại” làm căn cứ chung.

<details>
<summary>Tự đối chiếu bài 4</summary>

U có quyền lợi lũy kế (10 + 5) × 80% = 12; bổ sung 12 − 8 = 4 theo A. V áp khấu trừ B là 5, quyền lợi (20 − 5) × 80% = 12. B đã đáp ứng đủ 5, phần còn chưa đáp ứng bằng 0. Những phép tính này còn cần khả dụng đúng kỳ đủ để cam kết; đề đã loại các giới hạn khác chặn chứ không cho phép vượt trần.

Ba lỗi thường gặp: khấu trừ thêm 5 vào U dù A đã đáp ứng; cho V bỏ khấu trừ vì A đã đáp ứng; gộp U bổ sung và V thành một lần sử dụng của B. Cần hai sổ khấu trừ và hai quan hệ sự kiện rõ ràng, không lấy ngày nhân viên xử lý để quyết định tất cả.

</details>

### Bài 5. Báo cáo theo kỳ, quyết định và thanh toán

Sự kiện Z thuộc kỳ A, được duyệt tổng 18 vào ngày 04/01 trong thời gian kỳ B đã bắt đầu. A đã cam kết 18 chưa chi; B chưa có sự kiện. Ngày 06/01, chuyển 10 thành công và gửi lệnh 8 chưa rõ kết quả. Ngày 08/01, đối tác xác nhận lệnh 8 đã thành công từ 06/01. Một tác vụ nhận lại cùng thông báo thành công ngày 09/01.

Mô tả sổ hạn mức A tại ba mốc 04/01, 06/01 trước tra soát, 08/01 sau xác nhận. Sử dụng B có đổi không? Báo cáo cần thể hiện thời gian nào và có được trả thêm 8 sau thông báo ngày 09/01 không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Ngày 04/01 A có cam kết 18; ngày 06/01 có 10 đã chi và 8 vẫn chiếm giới hạn dưới nghĩa vụ chưa xác nhận hoàn tất. Ngày 08/01 cập nhật xác nhận để A có 18 đã chi, cam kết còn 0. Tổng chiếm A luôn là 18, không thành 26 hoặc tạm giảm còn 10 chỉ vì lệnh 8 chưa có phản hồi. B không đổi.

Báo cáo giữ kỳ quyền lợi A, ngày quyết định 04/01, ngày thanh toán theo bằng chứng 06/01 và ngày doanh nghiệp biết kết quả 08/01 nếu cần truy vết. Thông báo lặp ngày 09/01 không tạo nghĩa vụ hay lệnh mới, không trả thêm 8. Khi cần báo cáo ngày đã biết tại thời điểm cũ, phải đọc lịch sử, không giả vờ hệ thống đã có xác nhận ngay 06/01.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một kỳ đã hết thời gian bảo vệ vẫn cần giữ sổ hạn mức có thể điều chỉnh?
2. Đổi mã hợp đồng khi tái tục có đủ để coi mọi giới hạn và lịch sử khấu trừ là mới không?
3. Trường hợp nào việc cộng đã chi và đã duyệt làm đếm hai lần?
4. Hóa đơn nộp trong kỳ mới nhưng thuộc sự kiện cũ cần qua những bước nào trước khi chọn sổ?
5. Vì sao giữ chỗ 6 chưa tương đương một kết luận cuối rằng hồ sơ khác mất vĩnh viễn 6 khả dụng?
6. Bảo lưu thời gian chờ có quyết định hộ việc đặt lại hạn mức năm hay không?
7. Nếu phát hiện sổ kỳ mới bị tạo trùng nhưng đã có khoản chi, vì sao không được xóa một sổ ngay?
8. Báo cáo dòng tiền tháng 01 và báo cáo sử dụng quyền lợi kỳ trước có thể cùng ghi một khoản không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Sự kiện thuộc kỳ đó có thể còn thời hạn nộp hồ sơ, bổ sung, khiếu nại hoặc nghĩa vụ đã cam kết. Kết thúc bảo vệ không xóa trách nhiệm và bằng chứng cũ.
2. Không. Mã kỹ thuật không quyết định bản chất chu kỳ; phải kiểm tra quan hệ người/quyền lợi, loại giới hạn, điều khoản và kế thừa.
3. Khi “đã duyệt” đã bao gồm phần đã chi. Chọn các tập không chồng lấn hoặc điều chỉnh công thức theo định nghĩa, không trừ hai lần.
4. Xác minh người và quyền lợi, mốc phát sinh trách nhiệm, khoảng bảo vệ, phiên bản, các điều kiện chi trả, lịch khấu trừ và các giới hạn cùng áp dụng; sau đó mới tính chênh lệch lũy kế.
5. Giữ chỗ còn chờ điều kiện và có thể được duyệt, giảm hoặc giải phóng. Cần phân biệt phần đang phụ thuộc và quyết định cuối, theo đúng quy tắc ưu tiên.
6. Không. Liên tục tham gia, tín dụng thời gian chờ, chu kỳ hạn mức và khấu trừ là những quyết định khác nhau, dù chúng có thể dùng chung một số bằng chứng.
7. Vì xóa có thể mất khoản chi, cam kết và đường truy vết. Chặn xung đột, đối chiếu giao dịch và xử lý hợp nhất hoặc điều chỉnh có thẩm quyền, không tự tạo lại số dư.
8. Có, nếu hai báo cáo trả lời hai câu hỏi khác nhau và nối cùng nghĩa vụ. Không được cộng chúng như hai khoản sử dụng hoặc ép khoản chi muộn sang hạn mức kỳ mới.

</details>

## 16. Checklist nghiệm thu

- [ ] Đã định danh đúng hợp đồng, người được bảo hiểm và quan hệ quyền lợi, không chỉ họ tên người nộp phí.
- [ ] Đã xác định rõ chu kỳ của từng giới hạn: theo kỳ, năm, sự kiện, nhóm hay toàn thời gian.
- [ ] Khoảng kỳ cũ và kỳ mới có mốc, múi giờ và quy ước biên không trùng hoặc thiếu ngoài thỏa thuận.
- [ ] Phiên bản quyền lợi áp dụng được liên kết với chứng cứ chấp thuận, không mặc định tài liệu mới nhất trên website.
- [ ] Bản dự kiến và kỳ đã có hiệu lực có trạng thái, điều kiện và thông báo khác nhau.
- [ ] Điều kiện phí và điều kiện tái tục đã được xác minh riêng với việc tạo bản ghi hạn mức.
- [ ] Cơ chế gửi lại cùng căn cứ không thể tạo thêm một quỹ cho cùng phạm vi và chu kỳ.
- [ ] Hai phương án khác nhau cùng kỳ được phát hiện như xung đột, không cộng trần hoặc chọn tùy tiện.
- [ ] Khởi tạo kỳ mới không đổi mã kỳ hoặc đặt lại số sử dụng trên sổ cũ.
- [ ] Mức khấu trừ và phần đã đáp ứng được quản lý theo đúng phạm vi, không nhập vào số dư hạn mức.
- [ ] Đã chi, cam kết chưa chi và giữ chỗ được định nghĩa không đếm trùng.
- [ ] Chuyển giữ chỗ sang cam kết hoặc cam kết sang đã chi chỉ tác động nguồn một lần.
- [ ] Hồ sơ bổ sung tính lũy kế theo cùng sự kiện, chỉ ghi phần tăng hoặc giảm có căn cứ.
- [ ] Chứng từ, hồ sơ, thông báo và lần thử thanh toán trùng không tạo thêm quyền sử dụng.
- [ ] Hồ sơ đến sau tái tục vẫn chọn đúng kỳ và phiên bản theo mốc phát sinh trách nhiệm.
- [ ] Hai hồ sơ cạnh tranh cùng nguồn được kiểm tra lại ngay tại thời điểm cam kết.
- [ ] Giới hạn phụ, giới hạn sự kiện và quỹ dùng chung được kiểm tra cùng trần năm, không nhân bản theo người nhận tiền.
- [ ] Điều chỉnh hoặc hủy kỳ mới bảo tồn lịch sử và không xóa nghĩa vụ hợp lệ kỳ cũ.
- [ ] Báo cáo theo kỳ quyền lợi, ngày quyết định và dòng tiền đối chiếu được nhưng không ép cùng một ngày hoặc kỳ.
- [ ] Bộ bàn giao có số dư trước/sau, căn cứ, thẩm quyền, phần còn chờ và người xử lý tiếp theo.

## 17. Kết luận

Khởi tạo đúng hạn mức kỳ mới không có nghĩa mọi dữ liệu cũ phải đóng băng, cũng không có nghĩa mọi đồng hồ được đặt lại. Cần tạo đúng quyền sử dụng theo chu kỳ và giữ nguyên khả năng giải quyết nghĩa vụ của các kỳ trước theo điều khoản. Mỗi hồ sơ phải tìm được đường đi từ sự kiện tới phiên bản, các giới hạn, quyết định lũy kế và khoản thanh toán thực tế.

Ở ca HD-RN09, K27 bắt đầu với 160 nhưng K26 vẫn tiếp tục từ trạng thái 92 đã chi, 8 cam kết và 6 giữ chỗ. Bổ sung C-A làm tăng quyền lợi K26 thêm 8; các hồ sơ cũ cùng chốt trong trần 120. Hai sự kiện mới dùng 32 của K27 và để lại 128. Không có một đồng nào được chuyển kỳ chỉ vì thao tác duyệt hoặc chuyển tiền diễn ra sau ngày tái tục.

Một đặc tả có thể nghiệm thu phải chứng minh được cả hai điều: kỳ mới thực sự có quyền bảo vệ đã được thỏa thuận, và lịch sử kỳ cũ vẫn trả lời đúng những gì khách hàng còn có quyền yêu cầu. Chỉ kiểm tra màn hình hiện “160 triệu” là chưa đủ.

## 18. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Điều 17–18 được dùng cho yêu cầu truy lại nội dung và bằng chứng thỏa thuận, không suy ra một công thức đặt lại hạn mức chung.
2. [Manulife — Quy tắc, Điều kiện và Điều khoản Sống Khỏe Toàn Gia, Quyết định 02617/2025/MVL-Product ngày 07/05/2025](https://www.manulife.com.vn/content/dam/insurance/vn/documents/song-khoe-toan-gia/HC2025_Full-TnC.pdf). Bảng quyền lợi và Điều 8 minh họa nhiều phạm vi giới hạn cùng thời hạn tái tục; số liệu bài học không lấy từ sản phẩm này.
3. [Sun Life — Quy tắc và Điều khoản Bảo hiểm bổ sung Sống Chất, phiên bản 2022](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/qtdk-song-chat.pdf). Điều 2, 5.1 và định nghĩa 8.4–8.5 minh họa việc phân biệt giới hạn theo năm, loại chi phí và cơ chế dùng chung có điều kiện; không áp thay điều khoản của phiên bản khác.
