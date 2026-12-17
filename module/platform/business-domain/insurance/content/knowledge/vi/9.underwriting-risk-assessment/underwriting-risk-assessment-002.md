# Điều kiện chấp nhận tự động và trường hợp cần chuyên viên

> Chấp nhận tự động chỉ an toàn khi hệ thống chứng minh được hồ sơ nằm trọn trong phạm vi đã được giao quyền, bằng dữ liệu đủ tin cậy và đúng phiên bản. Một điều kiện chưa biết, một dấu hiệu cần đánh giá hoặc một kết quả đã lỗi thời phải được xử lý thành nhánh rõ ràng, không được âm thầm biến thành “đạt”.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt đủ điều kiện chạy tự động, chấp nhận thẩm định, phát hành và có hiệu lực bảo hiểm.
- Chuyển chính sách nhận bảo hiểm đã được phê duyệt thành các cổng kiểm tra có đầu vào, phạm vi và lý do kết quả.
- Phân biệt điều kiện không đạt, thông tin chưa đủ và lỗi phụ thuộc kỹ thuật để chọn đúng hàng đợi.
- Xác định khi nào hồ sơ phải được chuyên viên xem xét, ai có thẩm quyền và hệ thống phải bàn giao những gì.
- Kiểm soát bổ sung, gửi trùng, sửa dữ liệu, thay đổi bộ quy tắc và nhiều yêu cầu đồng thời.
- Viết bảng quyết định, tiêu chí nghiệm thu và dấu vết giải thích cho một luồng chấp nhận tự động.
- Giữ ranh giới giữa tổng mức phục vụ thẩm định với phạm vi, hạn mức và số tiền chi trả của hợp đồng.

## 1. Phạm vi: tự động hóa quyết định đã được giao quyền

Bài học dành cho BA phân tích nghiệp vụ bảo hiểm, không dạy lại kỹ thuật BA nền tảng và không hướng dẫn chẩn đoán, định phí hay tự đặt khẩu vị nhận rủi ro. Người sở hữu nghiệp vụ thẩm định phải xác định chính sách, điều kiện, ngoại lệ và thẩm quyền. BA làm cho các nội dung đó đủ rõ để triển khai, kiểm thử và vận hành có trách nhiệm.

Tài liệu tổng quan thẩm định của AIA nêu các nhóm thông tin sức khỏe, tài chính, nghề nghiệp và những dạng kết quả thẩm định khác nhau. Điều này giúp nhận ra rằng kiểm tra đủ giấy tờ không thay thế đánh giá rủi ro. Tài liệu công khai ấy không phải bộ quy tắc chấp nhận tự động của một sản phẩm cụ thể. [Nguồn: AIA Việt Nam, tổng quan thẩm định bảo hiểm](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html).

Toàn bộ sản phẩm **NH-SIMPLE**, tổ chức **Bảo hiểm Minh Họa**, ngưỡng tiền, tuổi, mã hồ sơ, tài khoản tác nghiệp, phiên bản và mốc thời gian dưới đây đều là **giả lập phục vụ học tập**. Không áp dụng các ngưỡng này để tư vấn khách hàng hoặc đánh giá một hồ sơ ngoài đời. Không có dữ liệu thực hành ngoài bài cần tra cứu.

### 1.1 Bốn mốc không được gộp

| Mốc | Ý nghĩa trong thiết kế của bài | Chưa chứng minh điều gì? |
|---|---|---|
| Đủ đầu vào kiểm tra | Hồ sơ có dữ liệu và bằng chứng cần cho lần đánh giá | Chưa kết luận đạt điều kiện nhận bảo hiểm |
| Ứng viên chấp nhận tự động | Một lần tính cho thấy các cổng đều đạt | Chưa phải quyết định đã ghi nhận; dữ liệu có thể đổi trước khi chốt |
| Đã chấp nhận thẩm định | Kết quả được ghi nhận bằng đúng quyền hạn, phiên bản và kiểm soát đồng thời | Chưa tự chứng minh đã phát hành hoặc đã bắt đầu bảo vệ |
| Phát hành, có hiệu lực | Thực hiện theo quy trình và điều kiện hợp đồng tương ứng | Không được suy ngược từ một cờ “auto” trên hồ sơ |

Trong bài, `AUTO_ACCEPTED` là kết quả thẩm định đã chốt theo ủy quyền giả lập, không phải lời hứa chắc chắn chi trả mọi sự kiện. Phát hành vẫn cần đối chiếu hồ sơ, quyết định, điều kiện được chấp thuận và các cổng phát hành liên quan. Thời điểm hiệu lực phải được xác định từ hợp đồng, không lấy thời điểm chương trình chạy xong làm mặc định.

### 1.2 Căn cứ và lựa chọn thiết kế

Luật Kinh doanh bảo hiểm được hợp nhất tại 31/VBHN-VPQH có các quy định về thông tin trong hợp đồng, bằng chứng giao kết và trách nhiệm cung cấp thông tin. Khi chuyển thành yêu cầu hệ thống, phải đối chiếu điều khoản áp dụng và thời điểm liên quan, không dùng một điểm đánh giá thay cho chứng cứ giao kết. Các cổng và mã trạng thái trong bài là **lựa chọn thiết kế minh họa**, không phải tên trạng thái do luật quy định. [Nguồn chính thức: Luật Kinh doanh bảo hiểm, các Điều 17, 18 và 22](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Quy trình trực tuyến do AIA công bố cũng tách lập hồ sơ, thẩm định và phát hành; có bước yêu cầu thêm thông tin khi cần. Ta có thể dùng nguồn này để thảo luận điểm bàn giao, không suy ra rằng mọi hồ sơ số đều được duyệt tự động hoặc mọi doanh nghiệp dùng cùng một trình tự chi tiết. [Nguồn: AIA Việt Nam, quy trình cung cấp sản phẩm và dịch vụ trên môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html).

## 2. Đúng đối tượng và đúng tư cách trước khi xét điều kiện

Một hồ sơ có thể có ba người khác nhau:

- **Bên mua bảo hiểm** đề nghị giao kết và thực hiện các quyền, nghĩa vụ của bên mua theo hồ sơ, hợp đồng và quy định áp dụng.
- **Người được bảo hiểm** là người có rủi ro được xem xét trong ví dụ nhân thọ; tuổi, nghề và khai báo sức khỏe phải gắn với người này.
- **Người thụ hưởng** được chỉ định nhận quyền lợi theo điều kiện tương ứng; không vì được chỉ định mà có quyền sửa khai báo sức khỏe hoặc chấp nhận thay đổi phí thay bên mua.

| Câu hỏi nghiệp vụ | Đối tượng cần kiểm tra | Ví dụ lỗi nếu gắn sai |
|---|---|---|
| Tuổi có trong phạm vi tự động? | Người được bảo hiểm, theo cách tính tuổi của sản phẩm | Lấy tuổi người đóng phí để duyệt |
| Ai xác nhận phần khai báo rủi ro? | Đúng chủ thể hoặc đại diện hợp lệ theo ma trận yêu cầu | Tư vấn viên tích hộ ô xác nhận |
| Ai chấp thuận phương án phí/quyền lợi thay đổi? | Chủ thể có quyền đối với nội dung đó | Chỉ cần người thụ hưởng đồng ý |
| Tổng mức đang xem xét thuộc về ai? | Cùng người được bảo hiểm đã đối chiếu, đúng nhóm cộng gộp | Cộng tất cả hợp đồng của bên mua, kể cả bảo hiểm cho người khác |
| Ai xem được lý do chuyển chuyên viên? | Vai trò được cấp quyền, theo mức cần biết | Hiện nguyên văn thông tin sức khỏe cho mọi người theo dõi hồ sơ |

Không dùng số điện thoại, tên gần giống hoặc cùng địa chỉ làm bằng chứng duy nhất rằng hai hồ sơ thuộc cùng người. Nếu nhận diện chưa chắc chắn, kết quả tổng mức phải ghi “chưa xác định được phạm vi cộng gộp”, không được mặc định tổng bằng không.

## 3. Một quyết định tự động cần chứng minh những gì?

Thiết kế tốt không bắt đầu bằng câu “nếu điểm rủi ro thấp thì duyệt”. Trước hết cần trả lời bảy câu hỏi:

1. Sản phẩm, quyền lợi, đơn vị phát hành và kênh nào được phép tự động?
2. Ai đã phê duyệt bộ quy tắc và giao quyền ra quyết định cho cơ chế tự động?
3. Lần đánh giá sử dụng đúng phiên bản khai báo, tài liệu và xác nhận nào?
4. Dữ liệu phụ thuộc có đủ, đúng người, đúng phạm vi và còn giá trị sử dụng không?
5. Tất cả điều kiện bắt buộc đã đạt hay chỉ chưa tìm thấy lý do chuyển tuyến?
6. Ngay trước lúc ghi quyết định có thay đổi hồ sơ, tổng mức hoặc cơ chế cho phép tự động không?
7. Nếu cần giải thích sau này, có tái hiện được đầu vào và quy tắc đã dùng không?

### 3.1 Không có nhánh mặc định “được chấp nhận”

Mỗi cổng nên trả một trong ba giá trị nghiệp vụ:

| Giá trị | Ý nghĩa | Ví dụ |
|---|---|---|
| `PASS` | Có đủ bằng chứng và đáp ứng đúng điều kiện | Ngày sinh đã đối chiếu, tuổi tính theo quy tắc là 34 |
| `FAIL_AUTO` | Đủ thông tin để biết không thuộc phạm vi tự động | Tuổi 46, trong khi phạm vi giả lập kết thúc ở 45 |
| `UNKNOWN` | Chưa đủ căn cứ để đánh giá | Không lấy được tổng mức, câu trả lời thiếu hoặc tài liệu mâu thuẫn |

`FAIL_AUTO` không đồng nghĩa từ chối nhận bảo hiểm. `UNKNOWN` không đồng nghĩa rủi ro cao. Cả hai đều không được đi qua cổng chấp nhận tự động, nhưng cách xử lý tiếp theo có thể khác nhau.

Ví dụ, “có thông tin sức khỏe cần xem xét” dẫn tới chuyên viên theo quy tắc giả lập; “hệ thống chưa tải được tờ khai” dẫn tới giữ chờ dữ liệu hoặc xử lý sự cố. Không yêu cầu khách hàng kê khai lại chỉ vì một dịch vụ nội bộ tạm thời không phản hồi.

### 3.2 Phạm vi tự động phải được cho phép rõ ràng

Chỉ có danh sách điều kiện rủi ro là chưa đủ. Cần một bản giao quyền có thể kiểm chứng:

- Mã và phiên bản sản phẩm, quyền lợi bổ sung được hỗ trợ.
- Kênh và đơn vị kinh doanh được áp dụng.
- Loại quyết định tự động được phép tạo, ví dụ chỉ chấp thuận điều kiện chuẩn.
- Trần từng hồ sơ và trần tổng mức; cách tính và các tập dữ liệu được cộng.
- Thời gian áp dụng, người phê duyệt và điều kiện tạm dừng.
- Tình huống buộc chuyển chuyên viên, kể cả khi các ngưỡng số học đều đạt.
- Người nhận khi phát sinh lỗi, hết thời hạn chờ hoặc không xác định được quy tắc.

Một người quản trị kỹ thuật bật nút cấu hình không tự tạo ra thẩm quyền nhận bảo hiểm. Bản cấu hình phải liên kết được với phê duyệt nghiệp vụ tương ứng.

## 4. Bộ điều kiện giả lập cho NH-SIMPLE

### 4.1 Định nghĩa trước khi đặt ngưỡng

Bộ quy tắc `AUTO-NHS/v3` và ma trận quyền hạn `AUTH-NHS/v2` có hiệu lực trong ví dụ từ **00:00 ngày 01/03/2027, UTC+07:00**, đến khi có phiên bản thay thế. Nếu công bố bản mới tại một mốc, bản cũ kết thúc ngay trước mốc đó; tại đúng mốc chuyển, dùng bản mới. Lần chốt phải dùng bộ đang có hiệu lực tại thời điểm chốt theo chính sách giả lập này, không trộn một phần của v3 với một phần của v4.

Các khái niệm tiền được quy định như sau:

- **Số tiền đề nghị của hồ sơ:** số tiền bảo hiểm của quyền lợi tử vong chính, tính bằng VND; không cộng phí đóng hoặc hạn mức viện phí vào con số này.
- **Nhóm cộng gộp `TA-LIFE-01`:** cùng người được bảo hiểm, tại Bảo hiểm Minh Họa, gồm số tiền của các quyền lợi tử vong đã được quy định là tương đương trong danh mục giả lập.
- **Tổng mức sau đề nghị:** tổng đang hiệu lực trong nhóm, cộng các yêu cầu hợp lệ đang giữ mức trong nhóm, cộng hồ sơ hiện tại nếu chưa có trong tập giữ mức.
- **Tập đang giữ mức:** yêu cầu riêng biệt đang xử lý và quyết định đã chấp thuận nhưng chưa chuyển thành hợp đồng hiệu lực; mỗi ý định được tính một lần. Hồ sơ đã rút hoặc không còn giữ mức được loại theo trạng thái có bằng chứng, không xóa tùy ý để hạ tổng.

Tập này không đại diện cho mọi hợp đồng ở doanh nghiệp bảo hiểm khác. Thông tin khai về bảo hiểm ngoài doanh nghiệp được xử lý theo chính sách riêng; nếu bộ quy tắc yêu cầu xác minh mà chưa có kết quả thì không được tự xem là đã hoàn tất.

### 4.2 Các cổng bắt buộc

| Mã | Điều kiện cho phép tự động trong ví dụ | Nếu không đạt hoặc chưa biết |
|---|---|---|
| G01 | Đúng NH-SIMPLE, bộ quyền lợi được hỗ trợ, VND, kênh số K1 và đơn vị đã giao quyền | Ngoài phạm vi chuyển tuyến phù hợp; không có quy tắc thì giữ chờ chủ sở hữu quy tắc |
| G02 | Người được bảo hiểm được đối chiếu danh tính; quan hệ và yêu cầu xác nhận của từng chủ thể đã đạt | Chờ xác minh hoặc hoàn thiện đúng mục; không suy ra từ việc có tài khoản đăng nhập |
| G03 | Hồ sơ hiện tại đủ mục bắt buộc, tài liệu đọc được, xác nhận gắn với đúng nội dung và phiên bản | Chờ bổ sung hoặc xác nhận lại; bảo toàn nội dung đã nhận |
| G04 | Tuổi tròn tại ngày dự kiến bắt đầu bảo hiểm thuộc đoạn **18 đến 45**, gồm cả hai đầu | Ngoài đoạn chuyển chuyên viên; ngày sinh hoặc ngày dự kiến chưa xác định thì chưa thể tính |
| G05 | Nghề thuộc O1 hoặc O2 trong danh mục nghề được phê duyệt `OCC/v5`; mô tả đã đủ để phân loại | Nghề ngoài phạm vi hoặc mô tả mâu thuẫn cần chuyên viên; thiếu mô tả thì yêu cầu làm rõ |
| G06 | Bộ câu hỏi rủi ro hiện hành đầy đủ và không có cờ yêu cầu xem xét theo `AUTO-NHS/v3` | Có cờ chuyển chuyên viên; thiếu câu trả lời không được biến thành “không” |
| G07 | Số tiền đề nghị quyền lợi chính từ **300.000.000 đến 1.000.000.000 VND**, gồm cả hai đầu | Ngoài đoạn chuyển chuyên viên/luồng sản phẩm thích hợp, không tự sửa số tiền |
| G08 | Tổng mức sau đề nghị trong `TA-LIFE-01` **không quá 1.500.000.000 VND** | Vượt trần chuyển chuyên viên đúng quyền hạn; không lấy được tổng thì giữ chờ |
| G09 | Kết quả các kiểm tra tài chính/tuân thủ bắt buộc đã đủ và đạt phạm vi tự động được giao | Cờ cần xem xét chuyển đúng chuyên môn; không tiết lộ lý do nhạy cảm ngoài quyền |
| G10 | Không có xung đột hồ sơ hoặc cảnh báo đang mở buộc xem xét; không có điều kiện riêng cần thương lượng | Chuyển chuyên viên; không coi số cảnh báo rỗng do lỗi truy vấn là không có cảnh báo |
| G11 | Cấu hình đang được phép chạy, chưa bị thu hồi; toàn bộ phiên bản đầu vào và tổng mức vẫn hợp lệ khi chốt | Dừng chốt, làm mới đánh giá hoặc bàn giao theo nguyên nhân |

Những ngưỡng trên chỉ mô tả **phạm vi tự động** của sản phẩm giả lập. Không thể lấy tuổi 46, nghề khác O1/O2 hoặc một câu trả lời cần làm rõ để kết luận người đó không thể tham gia bảo hiểm. BA không tự xây dựng bảng bệnh, mức tăng phí hoặc loại trừ để lấp phần chính sách còn thiếu.

### 4.3 Các biên cần làm rõ

- Tuổi tròn tính theo ngày sinh đã đối chiếu và ngày dự kiến bắt đầu bảo hiểm, không lấy tuổi nhập tay hoặc tự đổi sang “tuổi gần sinh nhật nhất”. Quy tắc riêng cho ngày sinh đặc biệt phải có trong cấu hình được phê duyệt; nếu chưa có thì không tự suy diễn.
- `1.000.000.000` là đạt G07; `1.000.000.001` là ngoài phạm vi. Tương tự, tổng đúng `1.500.000.000` đạt G08, tổng lớn hơn một đồng thì không đạt.
- Nếu quyền lợi bổ sung chưa nằm trong bộ được hỗ trợ, không được tự duyệt phần chính rồi ngầm coi toàn bộ gói đã được chấp thuận. Chỉ tách quyết định nếu chính sách cho phép và khách hàng được xử lý theo đúng phạm vi tách.
- Thời hạn giá trị của một bằng chứng hoặc kiểm tra phải lấy từ quy định của cổng đó. Không đặt chung “30 ngày cho mọi giấy tờ” chỉ vì thuận tiện.
- Hồ sơ nhiều người được bảo hiểm phải có cách đánh giá từng người và kết quả cấp hồ sơ được quy định riêng; không áp dụng máy móc luồng một người trong bài.

## 5. Chọn kết quả và hàng đợi bằng bảng quyết định

Không nên dùng một trường “trạng thái hồ sơ” để chứa cả thiếu tài liệu, kết quả rủi ro, lỗi hệ thống và tình trạng phát hành.

### 5.1 Ba trục trạng thái

| Trục | Các giá trị minh họa | Câu hỏi nó trả lời |
|---|---|---|
| Độ sẵn sàng của hồ sơ | `INCOMPLETE`, `READY`, `CHANGED_AFTER_CHECK` | Dữ liệu nào đã có và còn dùng được? |
| Xử lý thẩm định | `WAIT_INPUT`, `WAIT_DEPENDENCY`, `REFER`, `AUTO_CANDIDATE`, `AUTO_ACCEPTED` | Ai cần làm gì tiếp theo, hoặc quyết định nào đã chốt? |
| Phát hành/hiệu lực | `NOT_ISSUED`, `ISSUANCE_CHECK`, `ISSUED`; mốc hiệu lực riêng | Đã có hợp đồng nào, có hiệu lực khi nào? |

`AUTO_CANDIDATE` nên là trạng thái đánh giá nội bộ, không hiển thị cho khách hàng như thông báo đã được bảo vệ. Trong bài, chưa có nhánh từ chối tự động; mọi trường hợp ngoài phạm vi tự động đều có luồng tiếp nhận tương ứng.

### 5.2 Quy tắc ưu tiên có trách nhiệm

Các điều kiện có thể xảy ra đồng thời. Giải pháp không phải dừng ở lỗi đầu tiên rồi quên phần còn lại.

| Thứ tự xử lý trong ví dụ | Điều kiện | Kết quả và tác vụ chính |
|---|---|---|
| 1 | Lần gửi đã được nhận trước đó với cùng khóa, cùng nội dung | Trả lại hồ sơ/kết quả đã có; không tạo quyết định hoặc giữ mức thứ hai |
| 2 | Khác phiên bản nền, không xác định được danh tính/phạm vi, quy tắc không hợp lệ hoặc phụ thuộc bắt buộc chưa dùng được | Chặn chốt tự động; ghi đúng nguyên nhân chờ và tác vụ của bên có trách nhiệm |
| 3 | Có điều kiện buộc chuyên viên và đủ dữ kiện để nhận diện điều kiện đó | `REFER`; chuyển đúng tuyến, kèm các mục còn thiếu nếu có |
| 4 | Chỉ thiếu đầu vào do khách hàng/chủ thể cần hoàn thiện | `WAIT_INPUT`; yêu cầu đúng mục và đúng người |
| 5 | Mọi cổng bắt buộc đều `PASS`, đủ quyền và giữ mức được xác lập trên dữ liệu hiện hành | Chốt `AUTO_ACCEPTED` và ghi dấu vết |

Bảng ưu tiên này điều khiển việc **chốt tự động**, không cấm chuẩn bị công việc song song. Nếu hệ thống tổng mức đang lỗi và đã có cờ sức khỏe cần chuyên viên, có thể tạo tác vụ chuyên viên theo chính sách vận hành, đồng thời giữ tác vụ khôi phục tổng mức. Không báo “chỉ chờ bổ sung” làm mất dấu việc cần đánh giá chuyên môn.

Để triển khai rõ hơn, tách:

- `blockingReasons`: tập đầy đủ các nguyên nhân đang ngăn tự động, có cổng và phiên bản nguồn.
- `primaryWorkQueue`: nơi chịu trách nhiệm điều phối hiện tại, không nhất thiết là nơi xử lý mọi nguyên nhân.
- `openTasks`: công việc độc lập có người nhận, điều kiện đóng và quan hệ phụ thuộc.
- `nextEvaluationTrigger`: biến cố nào cho phép đánh giá lại, ví dụ mục bổ sung được xác nhận hoặc nguồn tổng mức được phục hồi.

## 6. Khi nào phải có chuyên viên?

### 6.1 Không chỉ là “số tiền lớn”

| Nhóm tình huống | Vì sao tự động không đủ? | Tuyến nhận minh họa |
|---|---|---|
| Khai báo sức khỏe có thông tin cần đánh giá | Cần xem xét nội dung và bằng chứng trong phạm vi chuyên môn | Thẩm định sức khỏe |
| Mô tả nghề không khớp mã hoặc có nhiều hoạt động | Một mã chọn trên màn hình không đại diện đầy đủ rủi ro | Thẩm định nghề nghiệp |
| Quan hệ giữa số tiền và căn cứ tài chính cần làm rõ | Không đủ điều kiện dùng kết quả chuẩn | Thẩm định tài chính |
| Vượt phạm vi tự động hoặc thẩm quyền cấp xử lý | Cần người có quyền quyết định mức đó | Chuyên viên/cấp phê duyệt theo ma trận |
| Cần điều kiện riêng, tăng phí hoặc giới hạn khác đề nghị | Có nội dung mới cần quyết định và xử lý chấp thuận thích hợp | Thẩm định và phối hợp phát hành |
| Nhiều hồ sơ có thể trùng hoặc nguồn mâu thuẫn | Chưa xác định đúng ý định, tổng mức và dữ kiện | Điều phối thẩm định phối hợp tiếp nhận |
| Cảnh báo kiểm soát đang mở | Tự động không được phép bỏ qua yêu cầu rà soát | Tuyến kiểm soát được phân quyền |

Đây là phân công giả lập theo loại vấn đề, không phải hướng dẫn chuyên viên phải chấp nhận hay từ chối bệnh, nghề hoặc hoàn cảnh tài chính nào. Khi nhiều chuyên môn cùng cần xem xét, BA phải xác định điều phối viên và điều kiện tổng hợp, tránh “ai bấm cuối cùng thì ghi đè mọi kết luận”.

### 6.2 Chuyển chuyên viên không phải một quyết định bất lợi

Thông báo ngoài được phép nêu: “Hồ sơ cần được chuyên viên xem xét thêm; kết quả chấp nhận chưa được ghi nhận.” Không nên nêu “bị từ chối vì rủi ro cao” khi mới chỉ vượt phạm vi tự động.

Chuyên viên cũng không được vượt quyền chỉ vì hồ sơ đang nằm trong hàng đợi của mình. Ví dụ, ma trận giả lập quy định cấp U1 chỉ được chốt trong tổng mức đến 2 tỷ VND, còn trường hợp vượt đó cần U2. Đây là ví dụ về kiểm tra quyền, không phải ngưỡng nghiệp vụ thật. Hệ thống phải kiểm tra ma trận đang hiệu lực tại lúc chốt, không chỉ kiểm tra khi giao việc.

Nếu chuyển cho chuyên viên vì thiếu khả năng tự động, không bắt khách hàng nộp lại các tài liệu đã được kiểm tra hợp lệ. Bản bàn giao phải chỉ ra tài liệu nào còn dùng được, tài liệu nào cần bổ sung và lý do.

## 7. Đầu vào và bản ghi giải thích tối thiểu

### 7.1 Không lưu mỗi câu “đạt quy tắc”

| Nhóm thông tin | Nội dung cần giữ trong ví dụ | Giá trị đối với truy nguyên |
|---|---|---|
| Nhận diện | Mã hồ sơ, mã ý định, người được bảo hiểm, vai trò các bên | Không tính nhầm người hoặc lần gửi |
| Nội dung đề nghị | Sản phẩm/bộ quyền lợi, số tiền, ngày dự kiến, kênh, tiền tệ | Xác định đúng phạm vi áp dụng |
| Phiên bản nền | Hồ sơ, bộ câu hỏi, tài liệu và bằng chứng xác nhận | Biết chính xác khách hàng đã xác nhận nội dung nào |
| Quy tắc/quyền hạn | Mã, bản, thời gian hiệu lực, phê duyệt và cờ cho phép chạy | Chứng minh cơ chế có quyền chốt |
| Kết quả từng cổng | `PASS`/`FAIL_AUTO`/`UNKNOWN`, mã lý do, giá trị và nguồn | Tái hiện được vì sao có kết quả |
| Tổng mức | Nhóm, các mục được tính, trạng thái, số tiền, thời điểm/bản nguồn | Kiểm tra đủ phạm vi và không cộng trùng |
| Lần chốt | Mã quyết định, phiên bản đã chốt, tổng mức khi chốt, thao tác giữ mức | Phân biệt dự tính với kết quả đã ghi |
| Chuyển tuyến | Người/nhóm nhận, câu hỏi cần giải, tài liệu còn thiếu, điều kiện đóng | Không để hồ sơ chỉ “đã chuyển” nhưng không ai xử lý |

Khi một hồ sơ khác làm tổng mức thay đổi, bản đánh giá cũ vẫn cần được lưu để giải thích nhưng phải đánh dấu không còn đủ điều kiện chốt. Không sửa lịch sử để làm nó trông như đã được tính từ dữ liệu mới.

### 7.2 Tách lý do nội bộ khỏi lời giải thích cho khách hàng

Ví dụ cùng một sự kiện có thể cần ba cách hiển thị:

- Tư vấn viên thấy hồ sơ đang chờ chuyên viên và mục khách hàng có thể bổ sung, không mặc nhiên thấy toàn bộ tài liệu sức khỏe.
- Chuyên viên được phân quyền thấy giá trị, bằng chứng và cờ liên quan đến nhiệm vụ của mình.
- Bộ phận phát hành thấy quyết định nào còn hiệu lực cho phiên bản nào, không cần biết mọi thông tin chuyên môn không liên quan.

Không ghi toàn bộ câu trả lời nhạy cảm vào thông báo lỗi, nhật ký phổ thông hoặc mã lý do có thể đoán dễ dàng từ bên ngoài. Dấu vết vẫn phải đủ giải thích trong khu vực được kiểm soát quyền truy cập.

## 8. Luồng nghiệp vụ từ tiếp nhận đến bàn giao

```mermaid
flowchart TD
    A["Nhận hồ sơ và khóa gửi"] --> B{"Lần gửi đã có?"}
    B -->|Có| C["Trả kết quả hiện có, không tạo thêm"]
    B -->|Không| D["Khóa phạm vi, chủ thể và phiên bản đầu vào"]
    D --> E["Kiểm tra dữ liệu, quy tắc và các nguồn phụ thuộc"]
    E --> F{"Có điều kiện chặn tự động?"}
    F -->|Có| G["Lập tác vụ chờ hoặc chuyển chuyên viên, giữ đủ lý do"]
    F -->|Không| H["Tạo ứng viên chấp nhận và kiểm tra tổng mức"]
    H --> I["Đối chiếu lại phiên bản, quyền và tổng mức ngay khi chốt"]
    I --> J{"Còn đúng và giữ mức được?"}
    J -->|Không| K["Không chốt, làm mới hoặc bàn giao đúng tuyến"]
    J -->|Có| L["Ghi quyết định cùng giữ mức một lần"]
    L --> M["Bàn giao phát hành, chưa mặc định có hiệu lực"]
```

Luồng không có đường đi từ lỗi dịch vụ sang chấp nhận. Nhánh chuyển chuyên viên phải kèm tác vụ và bằng chứng, không chỉ gửi một thông báo. Nhánh làm mới không được lặp vô hạn: quá điều kiện chờ hoặc số lần thử theo chính sách vận hành thì chuyển người điều phối, nhưng vẫn không hạ cổng bắt buộc để đạt tốc độ xử lý.

### 8.1 Tổng mức phải nhất quán tại lúc chốt

Hai hồ sơ riêng biệt có thể cùng thấy “còn dưới trần” nếu đọc trước khi hồ sơ kia giữ mức. Vì vậy, phép kiểm tra tổng và việc ghi nhận giữ mức phải tạo ra một kết quả nhất quán: hoặc quyết định và phần giữ mức cùng được ghi nhận, hoặc chưa có quyết định chấp nhận nào được công bố.

Không bắt buộc BA chọn kỹ thuật khóa dữ liệu cụ thể. BA phải đặc tả được bất biến nghiệp vụ:

> Sau mỗi lần chốt chấp nhận tự động thành công, tổng trong phạm vi quy định không vượt trần; mỗi ý định chỉ được giữ mức một lần và việc thử lại không làm tăng tổng lần nữa.

Khi hợp đồng được phát hành và trở thành mục hiệu lực trong tập tổng mức, chuyển phần đang giữ sang phần hiệu lực theo liên kết. Không vừa cộng toàn bộ hợp đồng mới vừa giữ nguyên phần chờ cho cùng một ý định. Khi rút hồ sơ, chỉ giải phóng phần giữ có quan hệ xác định và có trạng thái cho phép; không xóa mục hiệu lực của một hợp đồng khác.

## 9. Ví dụ hoàn chỉnh: hồ sơ đạt ngưỡng riêng nhưng tổng mức thay đổi

### 9.1 Dữ kiện độc lập của tình huống

Tất cả nhân vật, chứng cứ và kết quả trong mục này là giả lập. Ngày xử lý là **15/03/2027**, giờ địa phương UTC+07:00. Nhân sự nghiệp vụ trong bài đã phê duyệt `AUTO-NHS/v3`, `AUTH-NHS/v2` và cách cộng `TA-LIFE-01` nêu trên; không có bản mới hoặc lệnh dừng trong khoảng xử lý.

Hồ sơ `APP-AUTO-902`, ý định `INT-902`, bản v4:

| Nội dung | Dữ kiện đã xác định trong tình huống |
|---|---|
| Bên mua | Chị Lan, mã `PTY-L`; đúng quan hệ và các xác nhận của bên mua đã đạt |
| Người được bảo hiểm | Anh Minh, mã đã đối chiếu `INS-M`; không phải lấy danh tính của chị Lan để cộng mức |
| Người thụ hưởng | Bé An, mã `BEN-A`; việc chỉ định đã được xử lý theo yêu cầu hồ sơ, không thay quyền xác nhận của người khác |
| Sản phẩm/bộ quyền lợi | NH-SIMPLE, đúng bộ được hỗ trợ, kênh K1, VND |
| Ngày sinh/ngày dự kiến | 20/06/1992 và 01/04/2027; tuổi tròn là 34 |
| Nghề | O1 theo `OCC/v5`, mô tả đã được kiểm tra |
| Khai báo rủi ro/tài chính/tuân thủ | Đủ và không có cờ bắt buộc chuyển tuyến theo bộ giả lập; không có thông tin nào bị bỏ trống |
| Số tiền đề nghị | 700.000.000 VND, quyền lợi chính thuộc `TA-LIFE-01` |
| Bằng chứng phiên bản | `DEC-902/v4` và tập tài liệu `MAN-902/v4`; xác nhận đúng chủ thể được ghi trong `ACK-902/v4` |
| Lần gửi hiện tại | `SUB-902/04`; khóa `SEND-902-04`, chưa được xử lý trước đó |

Tập tổng mức đã đối chiếu tại ảnh chụp `TA-M/41` gồm:

| Mục | Trạng thái | Số tiền được tính | Cách xử lý |
|---|---|---:|---|
| `POL-M/01` | Hợp đồng hiệu lực, đúng nhóm | 500.000.000 | Tính một lần |
| `APP-M/17`, ý định `INT-17` | Đang giữ mức hợp lệ | 200.000.000 | Tính một lần |
| `SUB-17-RETRY` | Lần gửi lại của `INT-17` | 0 cộng thêm | Liên kết mục trước, không phải ý định mới |
| `APP-X/09` | Bên mua là Lan nhưng người được bảo hiểm khác | 0 | Ngoài phạm vi cùng người được bảo hiểm |
| `INT-902` | Đề nghị hiện tại, chưa giữ mức | 700.000.000 | Cần cộng khi xem xét chốt |

Tổng dự tính cho `APP-AUTO-902/v4` là **500 + 200 + 700 = 1.400 triệu VND**. Riêng tại ảnh chụp này, G08 đạt, còn 100 triệu so với trần tự động. Đây chưa phải quyết định đã chốt.

### 9.2 Biến cố đồng thời đã xảy ra

Trong lúc `APP-AUTO-902` chuẩn bị chốt, hồ sơ khác `APP-M/28`, ý định riêng `INT-28`, cũng cho `INS-M` trong cùng nhóm đã được một quy trình có thẩm quyền ghi nhận giữ mức **300 triệu VND**. Mục này không phải lần gửi trùng. Nguồn tổng mức chuyển sang `TA-M/42`.

Kiểm tra cuối của `APP-AUTO-902` phải tính lại:

**500 + 200 + 300 + 700 = 1.700 triệu VND.**

Tổng mới vượt trần tự động **200 triệu VND**. Không được dùng ảnh chụp `TA-M/41` để chốt. Hồ sơ hiện tại không tạo thêm giữ mức 700 triệu; tổng đã hiệu lực/đang giữ trước hồ sơ hiện tại là 1.000 triệu. Con số 1.700 triệu là tổng nếu nhận thêm đề nghị này, không phải sổ đã ghi nhận 1.700 triệu.

Kết quả đã xác định của tình huống: lần ứng viên `EVAL-902/01` được đánh dấu không còn dùng để chốt; đánh giá `EVAL-902/02` cho kết quả `REFER`, lý do `AGGREGATE_ABOVE_AUTO_AUTHORITY`. Chưa có quyết định chấp nhận cho `INT-902`, chưa phát hành hợp đồng từ hồ sơ này và chưa có kết luận từ chối nhận bảo hiểm.

### 9.3 Bản bàn giao đã điền

Các mã dưới đây biểu diễn bằng chứng đã có **trong kịch bản**, không phải khẳng định có chứng từ ngoài đời.

| Thành phần `HANDOFF-AUTO902/01` | Giá trị, kết quả và trách nhiệm đã chốt |
|---|---|
| Hồ sơ/ý định | `APP-AUTO-902/v4`, `INT-902`; chủ thể được cộng mức `INS-M` |
| Đầu vào đã xác nhận | `DEC-902/v4`, `MAN-902/v4`, `ACK-902/v4`; không có bản v5 trong tình huống chính |
| Quy tắc/quyền | `AUTO-NHS/v3`, `AUTH-NHS/v2`, `OCC/v5`; đã xác định còn hiệu lực tại lần kiểm tra cuối |
| Kết quả các cổng | G01–G07, G09–G11 đạt; G08 `FAIL_AUTO` theo `TA-M/42`; G11 ở đây xác nhận kiểm soát cuối đã chạy và không chốt sai, không thay việc G08 thất bại |
| Tổng mức dùng để bàn giao | 500 + 200 + 300 + 700 = 1.700 triệu; liệt kê đủ bốn ý định/nguồn, loại lần gửi lại |
| Kết quả hiện tại | `REFER`; không có `AUTO_ACCEPTED`, không có giữ mức của `INT-902` |
| Người điều phối nhận | Tài khoản giả lập `UW-COORD-03`, hàng đợi `UW-GENERAL`; đã ghi nhận tiếp nhận bằng `RECEIPT-902/01` |
| Vấn đề cần quyết định | Đánh giá đề nghị ở tổng mức 1,7 tỷ theo quyền hạn chuyên viên; không yêu cầu tăng phí hay giảm quyền lợi khi chưa có quyết định |
| Tài liệu thiếu | Không có mục thiếu đã biết trong dữ kiện; chuyên viên vẫn có thể yêu cầu thêm nếu có căn cứ theo quy trình |
| Thông báo cho bên mua | Hồ sơ cần chuyên viên xem xét; chưa thông báo chấp thuận hoặc từ chối; không tiết lộ chi tiết hồ sơ khác ngoài phạm vi cho phép |
| Trạng thái bàn giao | `RECEIVED`: UW-COORD-03 đã nhận trách nhiệm theo `RECEIPT-902/01`; phần chuyển trách nhiệm hoàn tất, không có nghĩa việc thẩm định đã hoàn tất |
| Việc chuyên môn còn mở | Chuyên viên được phân quyền xem xét đề nghị theo tổng 1,7 tỷ, ghi quyết định riêng cho đúng bản hồ sơ; chưa có kết quả chuyên môn trong tình huống chính |
| Điều kiện đóng từng việc | Đóng tác vụ chuyển trách nhiệm khi xác nhận tiếp nhận hợp lệ đã được ghi; chỉ đóng tác vụ thẩm định khi có kết quả đúng thẩm quyền và đúng bản. Gửi thông báo đơn thuần không đáp ứng cả hai điều kiện |
| Trạng thái phát hành | `NOT_ISSUED`; chưa có điều kiện hiệu lực được tạo từ một kết quả tự động |

Điểm chốt bàn giao ghi rõ bộ `APP-AUTO-902/v4`–`DEC-902/v4`–`MAN-902/v4`–`ACK-902/v4`, nguồn `TA-M/42` và quyền hạn còn áp dụng. Nếu bản hồ sơ hoặc nguồn đổi trước khi ghi kết quả, không công bố bản bàn giao này như kết quả của lần kiểm tra mới: giữ bản lịch sử, đánh giá ảnh hưởng và tạo bản bàn giao kế tiếp. Nếu ghi bàn giao thất bại, không báo đã chuyển trách nhiệm; thử lại phải liên kết cùng tác vụ để không tạo hai bên cùng được xem là chủ trì.

### 9.4 Ba quyết định thiết kế và lý do

1. **Tách ứng viên khỏi quyết định đã chốt.** Nếu hiển thị “đã duyệt” ngay khi tính 1,4 tỷ, một kết quả đã lỗi thời sẽ thành cam kết sai. Trạng thái nội bộ giữ được tốc độ tính mà không công bố sớm.
2. **Cộng theo cùng người được bảo hiểm, nhóm và ý định riêng.** Nếu cộng theo bên mua sẽ lẫn `APP-X/09`; nếu cộng theo lần gửi sẽ tính lại `INT-17`; nếu bỏ yêu cầu đang giữ mức sẽ thiếu `INT-28`.
3. **Bàn giao lý do vượt quyền tự động, không gắn nhãn bị từ chối.** Ngưỡng 1,5 tỷ giới hạn cơ chế tự động, không thay kết quả xem xét của người có thẩm quyền. Việc này cũng tránh tự giảm số tiền 700 triệu mà bên mua đã đề nghị.

### 9.5 Các nhánh ngoại lệ độc lập

Những nhánh sau **thay thế** biến cố tương ứng, không cộng dồn vào kết quả chính:

- **Nguồn tổng mức không phản hồi:** chưa biết có `INT-28` hay không. Kết quả là `WAIT_DEPENDENCY`, không tự điền 0, không khẳng định tổng vẫn là 1,4 tỷ. Điều phối viên nhận tác vụ nguồn dữ liệu; chỉ đánh giá lại khi có ảnh chụp hợp lệ.
- **Có bản v5 sửa câu trả lời trong lúc kiểm tra:** kết quả trên v4 không được dùng cho v5. Giữ lịch sử `EVAL-902/01`, hoàn thiện xác nhận đúng nội dung thay đổi và đánh giá bản mới; không kéo nguyên dấu xác nhận v4 sang v5.
- **Lần gửi lại đúng khóa và đúng nội dung sau khi đã REFER:** trả cùng hồ sơ và tác vụ đã có; không tạo một hồ sơ mới để thử tránh ngưỡng. Nếu cùng khóa nhưng khác nội dung, báo xung đột lần gửi, không ghi đè dữ liệu cũ.
- **Không có `INT-28` và mọi điều kiện cuối vẫn đạt:** có thể chốt tự động 700 triệu với tổng sau chốt 1,4 tỷ, kèm giữ mức một lần. Đây là kết quả của biến thể, không phải kết quả đã xảy ra ở tình huống chính.

### 9.6 Tiêu chí nghiệm thu của tình huống

| Mã | Given — điều kiện | When — hành động | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC01 | `TA-M/41` và hồ sơ v4 cho tổng dự tính 1,4 tỷ | Hệ thống đánh giá trước chốt | Chỉ có ứng viên, chưa thông báo chấp nhận hoặc tạo hợp đồng |
| AC02 | `INT-28` đã giữ 300 triệu và nguồn sang `/42` | `INT-902` kiểm tra cuối | Dùng tổng 1,7 tỷ, không chốt từ `/41`, không giữ thêm 700 triệu |
| AC03 | Lý do duy nhất ngoài phạm vi là tổng 1,7 tỷ | Chuyển tuyến | Có `REFER`, đúng mã lý do và người nhận; không có kết quả từ chối tự động |
| AC04 | `SUB-17-RETRY` cùng ý định với `APP-M/17` | Tạo bảng thành phần tổng | Chỉ tính 200 triệu một lần, giữ liên kết để giải thích |
| AC05 | Nguồn tổng mức bắt buộc không phản hồi | Đánh giá | Có `WAIT_DEPENDENCY` và tác vụ nội bộ; không coi nguồn rỗng là tổng 0 |
| AC06 | v5 được chấp nhận làm bản hồ sơ hiện tại trước lúc chốt | Kết quả v4 trở về | Không công bố chấp nhận v5 từ kết quả v4; lịch sử v4 còn nguyên |
| AC07 | `REFER` và `RECEIPT-902/01` đã tồn tại | Cùng lần gửi được thử lại | Trả kết quả cũ, không thêm quyết định, giữ mức hay tác vụ trùng |
| AC08 | Biến thể không có `INT-28`, mọi cổng đạt và ghi giữ mức thành công | Chốt | Một quyết định `AUTO_ACCEPTED` đúng v4; tổng 1,4 tỷ; phát hành vẫn là bước riêng |
| AC09 | Đã có `RECEIPT-902/01` nhưng chưa có quyết định chuyên môn | Xem hoặc đóng công việc | Chuyển trách nhiệm được ghi đã tiếp nhận; việc thẩm định vẫn mở và hồ sơ không được hiển thị đã chấp nhận |

## 10. Hồ sơ bổ sung, sửa đổi và yêu cầu trùng

### 10.1 Bổ sung không chỉ là đính kèm thêm một tệp

Một tài liệu bổ sung phải trả lời: thuộc hồ sơ nào, của chủ thể nào, xử lý yêu cầu nào, có thay đổi nội dung khai báo hay chỉ bổ sung bằng chứng, ai đã kiểm tra và phiên bản nào dùng để đánh giá lại.

Ví dụ `REQ-HEALTH/02` yêu cầu làm rõ một câu trả lời. Nhận tệp ảnh không đồng nghĩa yêu cầu đã được đáp ứng. Khi tài liệu thực sự đổi câu trả lời, cần áp dụng quy trình sửa/xác nhận tương ứng; khi chỉ chứng minh nội dung đã khai, vẫn phải kiểm tra phù hợp và liên kết với bản đánh giá mới. Chỉ đóng yêu cầu bổ sung khi đáp ứng điều kiện nghiệp vụ đã định nghĩa.

Đừng “làm sạch” mọi cờ rủi ro khi chuyển trạng thái tài liệu sang đã nhận. Chuyên viên có thể nhận đủ tài liệu nhưng vẫn cần đánh giá, hoặc phát hiện thông tin mới cần chuyển tuyến khác.

### 10.2 Trùng ở những lớp khác nhau

| Hiện tượng | Phân loại đúng | Hành động cần đặc tả |
|---|---|---|
| Cùng khóa và cùng nội dung được gửi lại | Thử lại thao tác | Trả kết quả cũ, không nhân đôi |
| Cùng khóa nhưng nội dung khác | Xung đột thao tác | Chặn ghi đè, yêu cầu tạo lần sửa đúng quy trình |
| Hai kênh gửi có thể cùng một ý định | Nghi trùng nghiệp vụ | Xác minh, chọn liên kết chuẩn có bằng chứng; không tự hủy theo tên giống |
| Một người muốn hai bảo vệ riêng biệt | Nhiều đề nghị hợp lệ | Đánh giá riêng, cộng tổng theo phạm vi quy định |
| Một tệp được gửi cho hai yêu cầu bổ sung | Tài liệu có thể tái sử dụng | Kiểm tra từng mục đích; không tự coi cả hai yêu cầu đều hoàn tất |

Xác định trùng không có nghĩa kết luận gian lận. Hệ thống nên giữ nguyên nguồn, quan hệ giữa các lần tiếp nhận và quyết định xử lý đã được phân quyền.

### 10.3 Quyết định về muộn hoặc sau phát hành

Một chuyên viên có thể hoàn tất nhận xét trên v4 sau khi v5 đã được nộp. Hệ thống lưu nhận xét trên đúng bản, kiểm tra còn áp dụng được không và ngăn chốt vào bản mới khi chưa đánh giá ảnh hưởng.

Nếu phát hiện sai khác sau khi hợp đồng đã phát hành, chuyển vào quy trình xử lý sau phát hành có thẩm quyền. Không xóa quyết định cũ, không sửa lùi ngày hiệu lực và không dùng cấu hình mới để viết lại lịch sử bảo vệ. Kết luận pháp lý/nghiệp vụ cụ thể cần người có thẩm quyền xem xét hồ sơ và căn cứ áp dụng.

## 11. Tổng mức thẩm định không phải hạn mức chi trả

Ở trên, trần 1,5 tỷ giới hạn **quyền chấp nhận tự động**, không phải tài khoản quyền lợi còn được chi trả. Một hợp đồng được nhận sau thẩm định chuyên viên có thể có cấu trúc khác; khi có sự kiện, phải tra đúng hợp đồng và điều kiện hiệu lực tại ngày sự kiện.

### 11.1 Tình huống quyền lợi riêng, không cộng với case 902

Sản phẩm sức khỏe giả lập `SK-POOL` có quy tắc đã cho trong bài: quyền lợi nội trú dùng hạn mức chung 200 triệu mỗi năm hợp đồng, số tiền trước giới hạn được xác định bằng chi phí hợp lệ trừ khấu trừ theo từng yêu cầu độc lập, không âm. Các yêu cầu trong ví dụ cùng năm và cùng nhóm hạn mức. Chính sách sản phẩm này **tính cả khoản giữ chỗ hợp lệ** khi xác định phần còn có thể phân bổ; đây là giả định riêng, không phải quy tắc chung của mọi sản phẩm.

Tại thời điểm xét yêu cầu mới:

- Hợp đồng `SK-01/v1` có hiệu lực từ 01/01 đến hết 30/06/2027, hạn mức 200 triệu, khấu trừ 2 triệu/yêu cầu.
- `SK-01/v2` có hiệu lực từ 01/07/2027, hạn mức tăng thành 250 triệu; không hồi tố sự kiện tháng 6.
- Trong năm, đã chi 80 triệu; yêu cầu riêng C2 đang giữ 30 triệu hợp lệ; không có khoản giữ nào khác.
- C3 có sự kiện ngày 20/06/2027, chi phí hợp lệ 120 triệu, chưa giữ chỗ và không trùng yêu cầu cũ.

Phiên bản áp dụng C3 là v1. Phần còn có thể phân bổ trước C3 là **200 − 80 − 30 = 90 triệu**. Số tiền sau khấu trừ là **120 − 2 = 118 triệu**, nên theo các giả định này C3 chỉ có thể được phân bổ tối đa **min(118, 90) = 90 triệu**. Không lấy v2 để nâng phần còn lên 140 triệu; cũng không coi ngưỡng tự động 1,5 tỷ ở sản phẩm nhân thọ là giới hạn của quyền lợi này.

Nếu tài liệu bổ sung của C2 được nộp lại với cùng ý định, không giữ thêm 30 triệu lần nữa. Nếu hai yêu cầu mới cùng cần dùng 90 triệu còn lại, kiểm tra và ghi nhận phân bổ phải bảo đảm tổng không vượt phần còn theo chính sách; không để cả hai cùng dựa trên ảnh chụp cũ. Khoản giữ chưa phải khoản đã chi: khi thanh toán, phải chuyển trạng thái đúng liên kết, tránh trừ hai lần.

### 11.2 Liên kết cần bàn giao từ thẩm định

BA nên bảo đảm đường nối từ đề nghị, kết quả thẩm định, phương án được chấp thuận đến hợp đồng đã phát hành có thể truy vết. Nhưng không nhét toàn bộ quyết định bồi thường vào bộ quy tắc nhận bảo hiểm. Cần giữ ít nhất:

- Bản hợp đồng và điều chỉnh nào chứa quyền lợi được áp dụng.
- Thời điểm hiệu lực của từng thay đổi và ngày xảy ra sự kiện.
- Hạn mức/giới hạn phụ, khấu trừ và phương pháp tính của đúng sản phẩm.
- Yêu cầu đã chi, đang giữ, đã giải phóng và quan hệ gửi trùng/bổ sung trong cùng hạn mức.

## 12. Quản trị bộ quy tắc và cơ chế dừng tự động

### 12.1 Một thay đổi cấu hình có thể đổi quyết định

Khi chuyển từ v3 sang v4, phải xác định:

1. Ngày giờ bắt đầu áp dụng, múi giờ, phạm vi sản phẩm/kênh và mốc chọn phiên bản.
2. Những hồ sơ đang đánh giá, đang chờ, đã chấp thuận nhưng chưa phát hành được xử lý ra sao.
3. Cách lưu lịch sử và phân biệt chạy mô phỏng với chốt thật.
4. Ai phê duyệt, ai triển khai, ai kiểm tra độc lập và ai có quyền dừng.
5. Những quyết định nào cần rà soát khi phát hiện quy tắc hoặc dữ liệu nguồn có lỗi.

Trong chính sách giả lập của bài, phải kiểm tra bản đang hiệu lực khi chốt. Một đánh giá v3 không được chốt bằng quyền hạn v4 mà không đánh giá lại phần bị ảnh hưởng. Quyết định đã chốt trước mốc chuyển vẫn giữ lịch sử v3; cách xử lý tiếp theo không được tự suy ra là hồi tố hay hủy.

### 12.2 Dừng tự động không được dừng trách nhiệm

Nếu phát hiện lỗi bộ quy tắc, chủ thể có quyền có thể tạm dừng cơ chế tự động theo quy trình. Khi đó:

- Hồ sơ mới đi vào luồng chờ hoặc chuyên viên đã quy định, không bị rơi khỏi hệ thống.
- Ứng viên chưa chốt phải kiểm tra lại cờ cho phép khi chốt.
- Quyết định đã ghi nhưng thông báo chưa gửi không được tạo thêm một quyết định khi thử lại; trạng thái gửi thông báo được xử lý riêng.
- Danh sách hồ sơ bị ảnh hưởng được lập theo phiên bản, thời gian và phạm vi, có người nhận rà soát.
- Tái bật phải có điều kiện rõ ràng, không chỉ vì hàng đợi đang đông.

### 12.3 Đo hiệu quả mà không khuyến khích duyệt sai

Tỷ lệ chấp nhận tự động cần ghi rõ mẫu số, ví dụ số quyết định chấp nhận tự động chia số hồ sơ thuộc phạm vi đã được tiếp nhận đủ để đánh giá. Không so trực tiếp với một tỷ lệ dùng mọi hồ sơ nháp làm mẫu số.

Ngoài tốc độ, nên theo dõi tỷ lệ chờ vì nguồn dữ liệu, số lần phải đánh giá lại do bản thay đổi, hồ sơ chuyển sai tuyến, quyết định phải sửa qua quy trình có thẩm quyền, lần gửi trùng được chặn và biến cố tổng mức bị cạnh tranh. Không hạ tiêu chuẩn dữ liệu hoặc quyền hạn để làm đẹp tỷ lệ tự động.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Không có cờ chuyển tuyến nên coi là đạt | Hồ sơ thiếu dữ liệu vẫn được nhận | Mọi cổng bắt buộc phải có kết quả xác định và nguồn |
| Vượt ngưỡng tự động đồng nghĩa từ chối | Gửi thông báo sai, mất cơ hội được xem xét | Dùng kết quả `REFER` và tuyến có thẩm quyền |
| Lấy tuổi, nghề của bên mua cho người được bảo hiểm | Đánh giá sai rủi ro | Gắn từng dữ kiện với vai trò/mã chủ thể |
| Tổng mức chỉ tính hợp đồng hiệu lực | Hai yêu cầu đang xử lý cùng vượt quyền | Quy định rõ mục giữ mức, ý định và kiểm tra khi chốt |
| Cộng mọi quyền lợi có đơn vị VND | Trộn số tiền bảo hiểm, viện phí và phí đóng | Lập nhóm tương đương được phê duyệt, không cộng khác bản chất |
| Thử lại là tạo hồ sơ mới | Tăng tổng giả và thêm tác vụ | Khóa lần gửi, kiểm tra nội dung và trả kết quả hiện có |
| Nhận tài liệu là tự bỏ cờ chuyên viên | Chưa đánh giá đã chấp thuận | Tách đã nhận, đã kiểm tra và kết luận chuyên môn |
| Dùng kết quả v4 cho bản v5 | Quyết định không khớp nội dung xác nhận | Kiểm tra bản nền và làm mới đúng phạm vi |
| Không kiểm tra quyền trước lúc chốt | Người hoặc cơ chế đã mất quyền vẫn quyết định | Xác nhận ma trận và cờ cho phép đang hiệu lực |
| Công bố chấp nhận trước khi ghi giữ mức thành công | Có cam kết nhưng sổ kiểm soát thiếu | Chỉ công bố kết quả đã chốt nhất quán |
| Dùng quy tắc nhận bảo hiểm để giải quyết mọi quyền lợi | Nhầm phiên bản, khấu trừ và hạn mức | Tra hợp đồng có hiệu lực tại sự kiện, đúng sổ quyền lợi |
| Tối ưu tỷ lệ tự động bằng cách bỏ hồ sơ khó khỏi số liệu | Đánh giá sai hiệu quả, che lỗi vận hành | Công bố phạm vi/mẫu số và đo cả chất lượng chuyển tuyến |

## 14. Bài thực hành

Các bài dưới đây độc lập với nhau và với ví dụ 902, trừ quy tắc nào được nêu lại trong đề. Không cộng dữ kiện giữa các bài.

### Bài 1. Phân biệt thiếu điều kiện với ngoài phạm vi

Sản phẩm giả lập chỉ được tự chấp nhận khi mọi cổng đều `PASS`; tuổi tròn tại ngày dự kiến nằm trong 18–45; số tiền riêng 300–1.000 triệu; tổng sau đề nghị không quá 1.500 triệu. Hồ sơ có đủ dữ liệu ngoài các vấn đề nêu ở từng dòng. Không có nhánh từ chối tự động.

| Hồ sơ | Dữ kiện riêng |
|---|---|
| A | Tuổi 45; riêng 1.000 triệu; tổng sau đề nghị 1.500 triệu; mọi cổng khác đạt |
| B | Tuổi 46; riêng 500 triệu; tổng sau đề nghị 900 triệu; các cổng khác đạt |
| C | Tuổi 32; riêng 400 triệu; dịch vụ tổng mức bắt buộc không phản hồi |
| D | Tuổi 28; riêng 500 triệu; tổng 1.000 triệu; một câu hỏi rủi ro bắt buộc chưa trả lời, chưa có cờ chuyên viên đã biết |
| E | Tuổi 30; riêng 500 triệu; tổng 1.000 triệu; có thông tin đủ rõ để bộ quy tắc yêu cầu chuyên viên xem xét |

**Đầu ra:** phân loại từng hồ sơ thành ứng viên tự động, chờ phụ thuộc, chờ đầu vào hoặc chuyển chuyên viên; nêu lý do và điều kiện trước khi công bố chấp nhận.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

- A là ứng viên tự động vì cả hai đầu ngưỡng đều bao gồm trong phạm vi. Vẫn phải kiểm tra cuối và ghi quyết định/giữ mức thành công mới công bố chấp nhận.
- B chuyển chuyên viên vì ngoài phạm vi tuổi tự động, không phải từ chối bảo hiểm.
- C chờ phụ thuộc và có tác vụ nội bộ xử lý nguồn tổng mức. Không điền tổng 0, không ép khách hàng sửa khai báo để khắc phục lỗi nguồn.
- D chờ đúng câu trả lời và xác nhận có liên quan; thiếu không có nghĩa câu trả lời là “không”. Sau hoàn thiện phải đánh giá lại.
- E chuyển chuyên viên đúng loại vấn đề; không dùng việc tổng tiền đạt để vượt cờ cần đánh giá.

Tất cả trường hợp đều chưa thể suy ra đã phát hành hoặc có hiệu lực. Lý do chờ/chuyển phải có người nhận và biến cố cho phép xử lý tiếp.

</details>

### Bài 2. Tính tổng không cộng trùng, không lẫn vai trò

Cần xét người được bảo hiểm `INS-Q`, cùng nhóm `TA-Q`, trong một doanh nghiệp giả lập. Trần tự động là 1.500 triệu VND; đề nghị mới 600 triệu đã đạt điều kiện riêng. Mọi cổng ngoài tổng mức đều đạt. Nguồn hiện hành có các dòng:

| Dòng | Dữ kiện |
|---|---|
| P1 | Hợp đồng hiệu lực cho INS-Q trong TA-Q: 650 triệu |
| W1 | Ý định đang giữ cho INS-Q trong TA-Q: 250 triệu |
| W1-R | Lần gửi lại, cùng ý định và nội dung với W1: 250 triệu hiển thị trên bản nhận |
| P2 | Bên mua cùng với P1, nhưng người được bảo hiểm khác: 400 triệu |
| W2 | Ý định đã rút, phần giữ 150 triệu đã có bản ghi giải phóng hợp lệ |
| N1 | Chính đề nghị mới 600 triệu; chưa có giữ mức |

**Đầu ra:** lập bảng số được cộng, tổng sau đề nghị, kết quả phạm vi tự động và một yêu cầu kiểm soát lúc chốt. Không tự hủy W1 để hạ tổng.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

P1 cộng 650, W1 cộng 250, W1-R cộng thêm 0, P2 cộng 0, W2 cộng 0, N1 cộng 600. Tổng sau đề nghị là **1.500 triệu**, đúng trần nên G08 đạt. Số 250 trên bản nhận W1-R không tạo thêm ý định; bằng chứng rút/giải phóng làm W2 không còn giữ, chứ không phải xóa bằng tay để đủ ngưỡng.

Kết quả mới là ứng viên nếu chưa chốt. Yêu cầu kiểm soát: trước lúc ghi nhận chấp nhận N1, phải xác định tập tổng còn hiện hành và thực hiện kiểm tra tổng cùng ghi giữ mức một lần; nếu có ý định khác giữ thêm khiến tổng vượt, không được dùng ảnh chụp cũ. Khi thành công, N1 chỉ xuất hiện một lần trong sổ giữ và một quyết định chấp nhận tương ứng.

</details>

### Bài 3. Kết quả về muộn và hồ sơ bổ sung

`APP-R/v2` có tờ khai `DECL/v2`, tài liệu `MAN/v2`, đủ xác nhận. Bộ quy tắc `R/v7` còn hiệu lực trong toàn bộ tình huống. Một lần đánh giá v2 đang chạy; chưa có quyết định đã chốt và chưa có giữ mức. Trước khi lần đánh giá đó trả về, bên có quyền nộp bản sửa v3 làm thay đổi câu trả lời rủi ro từ “không” sang “có, cần mô tả”; tài liệu giải thích đã nhận nhưng chưa được kiểm tra và v3 chưa có xác nhận theo ma trận. Hệ thống đã ghi v3 là bản hiện tại. Sau đó kết quả “các cổng v2 đều đạt” trở về.

**Đầu ra:** xác định cái gì được giữ làm lịch sử, cái gì không được chốt, các tác vụ còn mở cho v3 và hai tiêu chí Given–When–Then. Không tự chẩn đoán nội dung sức khỏe từ câu trả lời mới.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Giữ nguyên kết quả và đầu vào v2 như lịch sử, đánh dấu không áp dụng để chốt v3. Không sửa nhãn v2 thành v3 và không mang xác nhận v2 sang nội dung mới. Chưa có giữ mức nên không có phần của APP-R để giải phóng trong dữ kiện này.

V3 cần hoàn thiện mô tả nếu bộ câu hỏi yêu cầu, kiểm tra tài liệu đã nhận và xác nhận đúng chủ thể/nội dung. Khi đủ để xác định có điều kiện chuyển chuyên viên, tạo tác vụ chuyên môn theo quy tắc; không coi mới nhận tài liệu là đã xử lý xong hoặc tự chuyển thành câu “không”. Điều phối viên giữ danh sách mục còn mở, tránh yêu cầu lại tài liệu đã có mà chưa đọc.

1. **Given** v3 là bản hiện tại và kết quả v2 vừa về; **When** hệ thống xử lý kết quả; **Then** chỉ lưu lịch sử v2, không ghi chấp nhận hoặc giữ mức cho v3.
2. **Given** tài liệu của v3 mới ở trạng thái đã nhận và xác nhận còn thiếu; **When** người dùng xem tiến trình; **Then** hiển thị đúng hai việc chưa hoàn tất trong phạm vi quyền, không hiển thị đã đủ điều kiện tự động.

</details>

### Bài 4. Không dùng nhầm phiên bản hợp đồng và hạn mức

Sản phẩm sức khỏe giả lập có năm hạn mức 01/01–31/12/2027. V1 hiệu lực từ 01/01 đến hết 30/06, hạn mức chung 180 triệu, khấu trừ 3 triệu mỗi yêu cầu độc lập. V2 hiệu lực từ 01/07, hạn mức 230 triệu, không hồi tố. Đến lúc xử lý yêu cầu N, đã chi 50 triệu và yêu cầu khác M giữ 20 triệu hợp lệ trong cùng nhóm/năm; không có mục khác. Sản phẩm tính giữ chỗ khi xác định phần còn có thể phân bổ.

N có sự kiện 25/06, chi phí hợp lệ 130 triệu, chưa giữ. Khoản trước giới hạn bằng chi phí hợp lệ trừ khấu trừ, không âm. Một tệp bổ sung cho M được nộp lại đúng cùng ý định, không đổi số tiền. Không dùng dữ kiện sản phẩm khác trong bài.

**Đầu ra:** xác định bản áp dụng, phần còn có thể phân bổ và mức phân bổ tối đa của N; giải thích tác động của tệp nộp lại và vì sao “được chấp nhận tự động lúc tham gia” không quyết định con số này.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Dùng v1 theo ngày sự kiện 25/06, không theo ngày nhận tài liệu hoặc xử lý sau 01/07. Phần còn là **180 − 50 − 20 = 110 triệu**. Khoản trước giới hạn của N là **130 − 3 = 127 triệu**, nên mức tối đa theo dữ kiện là **min(127, 110) = 110 triệu**.

Tệp gửi lại của M không tạo thêm yêu cầu hoặc giữ thêm 20 triệu. Cần liên kết nó với M và kiểm tra yêu cầu bổ sung tương ứng; nhận tệp không tự giải phóng phần giữ. Kết quả thẩm định tham gia chỉ là một phần lịch sử hình thành hợp đồng. Quyền lợi phải được tính theo bản điều khoản hiệu lực, phạm vi, khấu trừ, giới hạn và trạng thái sử dụng hạn mức tại sự kiện/quá trình xử lý thích hợp.

</details>

### Bài 5. Thiết kế quyết định khi hai hồ sơ cạnh tranh tổng mức

Tổ chức giả lập áp dụng quy tắc `AUTO-T/v1`, mọi cổng ngoài tổng mức đều đạt. Trần tự động là 1.500 triệu VND, số tiền riêng 300–1.000 triệu. Tập nguồn `T/10` của cùng người, cùng nhóm có hợp đồng hiệu lực 700 triệu và không có yêu cầu đang giữ. Hồ sơ A đề nghị 500 triệu, hồ sơ B đề nghị 400 triệu; đây là hai ý định hợp lệ riêng, không phải gửi trùng. Cả hai đang ở ứng viên, chưa chốt, cùng đã đọc `T/10`. A được xử lý chốt trước và ghi nhận thành công, nguồn chuyển thành `T/11`. Không có thay đổi nào khác. Bộ phận điều phối `UW-05` được chỉ định nhận trường hợp vượt trần tự động và có thể xác nhận tiếp nhận, nhưng đề bài **chưa cho** quyết định chuyên môn của họ.

Mã đầy đủ để điền sản phẩm bàn giao: A là `APP-A/v1`, ý định `INT-A`; B là `APP-B/v2`, ý định `INT-B`, khóa gửi `SEND-B/02`. Cả hai thuộc người được bảo hiểm `INS-T`, nhóm `TA-T`; bằng chứng khai báo, tài liệu và xác nhận đúng bản đã đạt. Quyền tự động `AUTH-T/v1` còn hiệu lực suốt tình huống chính. Không cần tự đặt ngày sinh hoặc nội dung sức khỏe để giải bài.

**Đầu ra:**

1. Lập bảng trước/sau mỗi lần chốt: số hiệu lực, số đang giữ, đề nghị hiện tại, tổng sau đề nghị, trạng thái quyết định và giữ mức của từng ý định.
2. Viết ba Given–When–Then cho chốt A, chốt B từ ảnh chụp cũ và gửi lại B đúng khóa/nội dung.
3. Điền bản bàn giao B với nguồn, lý do, bên nhận và điều kiện đóng. Phân biệt kết quả đã biết với bước cần thực hiện; không tự tạo bằng chứng rằng UW-05 đã nhận hoặc đã đồng ý.
4. Xử lý biến thể độc lập: A vẫn chưa chốt; sau khi tạo ứng viên, quyền `AUTH-T/v1` bị thu hồi trước bước ghi quyết định, các dữ kiện khác giữ như T/10. Nêu kết quả quyết định/giữ mức và một Given–When–Then. Không cộng biến thể này vào sổ của tình huống chính.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

| Lần xem xét | Hiệu lực | Đang giữ trước đề nghị hiện tại | Đề nghị | Tổng nếu nhận | Kết quả |
|---|---:|---:|---:|---:|---|
| A trên T/10 và kiểm tra cuối không đổi | 700 | 0 | 500 | 1.200 | Chốt A, giữ 500 một lần, nguồn sang T/11 |
| B tính ban đầu trên T/10 | 700 | 0 | 400 | 1.100 | Chỉ ứng viên, chưa có quyết định |
| B kiểm tra cuối trên T/11 | 700 | 500 của A | 400 | 1.600 | REFER, không chấp nhận B, không giữ 400 |

Không ghi tổng sổ 1.600 triệu vì B chưa được nhận; trạng thái thực sau bước B là hiệu lực 700 và giữ 500, tổng đang tính 1.200 triệu. Tổng 1.600 là tổng sau đề nghị dùng để xác định B ngoài quyền tự động.

- **Given** A chưa chốt, nguồn T/10 còn hiện hành và mọi cổng đạt; **When** chốt A thành công; **Then** có một quyết định đúng bản A và một phần giữ 500, tổng 1.200 triệu.
- **Given** B cầm kết quả từ T/10 nhưng A đã chốt thành T/11; **When** B thực hiện kiểm tra cuối; **Then** dùng 1.600 triệu để chuyển tuyến, không công bố chấp nhận B hoặc tạo giữ 400 từ kết quả cũ.
- **Given** B đã có kết quả REFER và cùng khóa/nội dung được gửi lại; **When** tiếp nhận lần thử lại; **Then** trả cùng kết quả/tác vụ, không tạo thêm ý định, quyết định hoặc giữ mức.

Bản bàn giao dự kiến cho B: `APP-B/v2`, `INT-B`, khóa `SEND-B/02`, người được bảo hiểm `INS-T`, nhóm `TA-T`; `AUTO-T/v1` và `AUTH-T/v1`; nguồn T/11 gồm hiệu lực 700 và giữ `INT-A` 500; đề nghị B 400; tổng sau đề nghị 1.600; lý do vượt trần tự động 100 triệu; trạng thái REFER, giữ mức B bằng 0; tuyến nhận UW-05. Nhiệm vụ tiếp theo là gửi bàn giao và lấy xác nhận tiếp nhận qua cơ chế thực tế. Chưa có bằng chứng UW-05 đã nhận và chưa có quyết định chấp nhận/từ chối chuyên môn. Điều kiện đóng tác vụ bàn giao là nhận được xác nhận trách nhiệm phù hợp; kết quả chuyên môn là tác vụ tiếp theo và phải kiểm tra quyền tại lúc chốt.

Ở biến thể thu hồi quyền, A không được chốt tự động dù tổng dự tính 1.200 triệu vẫn thấp hơn trần. Giữ ứng viên cũ làm lịch sử; không ghi `AUTO_ACCEPTED`, không tạo giữ 500 và lập tác vụ chờ/chuyển theo quy trình dừng tự động. Không suy ra doanh nghiệp đã từ chối bảo hiểm hoặc tự cấp quyền thay thế. **Given** A được đánh giá bằng AUTH-T/v1 nhưng quyền đó đã bị thu hồi trước lúc ghi; **When** A kiểm tra quyền cuối; **Then** chặn chấp nhận và giữ mức, lưu lý do mất quyền cùng tác vụ có người điều phối. Đây là một sổ độc lập: phần hiệu lực vẫn 700 triệu, chưa có giữ của A hoặc B từ các lần chốt trong tình huống chính.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao “không phát hiện cờ rủi ro” không đủ chứng minh một hồ sơ được chấp nhận tự động?
2. Vượt trần tự động có đồng nghĩa doanh nghiệp bảo hiểm từ chối đề nghị không?
3. Ba vai trò bên mua, người được bảo hiểm, người thụ hưởng ảnh hưởng thế nào đến dữ liệu và xác nhận?
4. Khác nhau giữa lỗi truy vấn tổng mức và kết quả tổng mức bằng 0 là gì?
5. Vì sao phải kiểm tra lại bản hồ sơ và quyền hạn ngay trước khi chốt?
6. Một lần gửi trùng và một ý định bảo hiểm riêng ảnh hưởng tổng mức khác nhau ra sao?
7. Khi một phần giữ được chuyển thành hợp đồng hiệu lực, bất biến nào phải được duy trì?
8. Vì sao một quyết định AUTO_ACCEPTED không thay việc xác định phiên bản hợp đồng tại ngày sự kiện?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Có thể thiếu câu trả lời, nguồn chưa được tải hoặc quy tắc ngoài phạm vi. Tất cả cổng bắt buộc phải đạt bằng đầu vào đủ tin cậy, không chỉ vắng cờ chuyển tuyến.
2. Không. Trần giới hạn quyền của cơ chế tự động; chuyên viên có thẩm quyền phải xem xét theo quy trình áp dụng, chưa thể kết luận kết quả cuối.
3. Tuổi/rủi ro và tổng mức gắn với đúng người được bảo hiểm; quyền đề nghị/chấp thuận và xác nhận phải theo vai trò, nội dung và tư cách. Người thụ hưởng không tự có quyền sửa phần khai báo của người khác.
4. Lỗi truy vấn là chưa biết, phải chờ/khắc phục. Tổng 0 là kết quả có căn cứ từ nguồn đầy đủ, đúng người/phạm vi/thời điểm và có thể giải thích vì sao không có mục được cộng.
5. Kết quả có thể về muộn sau bản sửa, bản quy tắc mới hoặc thu hồi quyền. Chỉ quyết định trên đầu vào và quyền còn áp dụng tại thời điểm chốt mới được công bố theo thiết kế.
6. Thử lại cùng ý định được liên kết và không cộng thêm. Ý định riêng hợp lệ được xử lý và cộng theo nhóm quy định; không tự hủy chỉ vì cùng người hoặc cùng kênh.
7. Chỉ tính cùng ý định một lần; chuyển trạng thái/liên kết thay vì cộng cả mục hiệu lực mới lẫn phần giữ cũ. Khi thử lại không tạo thêm phần sử dụng.
8. Chấp nhận thẩm định, phát hành và hiệu lực là các mốc khác nhau. Phạm vi, khấu trừ, giới hạn và phần còn chi trả phụ thuộc đúng hợp đồng/sản phẩm và lịch sử sử dụng, không phụ thuộc riêng nhãn auto.

</details>

## 16. Checklist nghiệm thu luồng chấp nhận tự động

- [ ] Có sản phẩm, quyền lợi, kênh, tiền tệ và đơn vị được phép chạy rõ ràng.
- [ ] Có phê duyệt nghiệp vụ và phạm vi giao quyền cho kết quả tự động.
- [ ] Tuổi, nghề, khai báo và tổng mức gắn với đúng người/chủ thể.
- [ ] Có quy định riêng cho `PASS`, `FAIL_AUTO` và `UNKNOWN`.
- [ ] Mọi điều kiện bắt buộc và các biên bằng/vượt ngưỡng đều có tiêu chí kiểm thử.
- [ ] Không biến thiếu thông tin hoặc lỗi nguồn thành giá trị thuận lợi.
- [ ] Có phạm vi cộng gộp, nhóm tương đương và quy tắc cho hiệu lực/đang giữ/rút/chuyển trạng thái.
- [ ] Phân biệt lần gửi trùng với ý định riêng, giữ được nguồn và quan hệ xử lý.
- [ ] Kiểm tra và ghi giữ mức nhất quán tại lúc chốt, thử lại không tăng mức lần nữa.
- [ ] Có bản hồ sơ, tài liệu, xác nhận, quy tắc và quyền hạn trong dấu vết quyết định.
- [ ] Bản sửa hoặc nguồn mới làm vô hiệu ứng viên cũ đúng cách, không xóa lịch sử.
- [ ] Chuyển chuyên viên có lý do, bên nhận, mục còn mở và điều kiện đóng tác vụ.
- [ ] Chuyên viên cũng được kiểm tra quyền tại lúc chốt; không dùng tài khoản quản trị để bỏ qua.
- [ ] Thông báo chấp nhận chỉ dựa trên quyết định đã ghi nhận, tách trạng thái gửi thông báo.
- [ ] Không đồng nhất chấp nhận thẩm định với phát hành, hiệu lực hoặc cam kết chi trả.
- [ ] Có cơ chế dừng tự động, tuyến tiếp tục xử lý và điều kiện tái bật.
- [ ] Dữ liệu nhạy cảm chỉ được hiện theo vai trò và mục đích cần thiết.
- [ ] Khi nối sang quyền lợi, dùng phiên bản hợp đồng tại sự kiện, khấu trừ/giới hạn và sổ dùng chung đúng sản phẩm.

## 17. Tài liệu tham khảo và cách sử dụng

1. [Văn phòng Quốc hội: Luật Kinh doanh bảo hiểm, hợp nhất số 31/VBHN-VPQH ngày 13/03/2026, bản chính thức trên Cổng thông tin Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc các Điều 17, 18 và 22 cùng quy định liên quan và điều khoản chuyển tiếp để kiểm tra căn cứ về nội dung, bằng chứng và thông tin khi giao kết; không coi các ngưỡng giả lập trong bài là yêu cầu của văn bản này.
2. [AIA Việt Nam: Thẩm định bảo hiểm là gì, quy trình và các nhóm thông tin được xem xét](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html). Nguồn giải thích nghiệp vụ tổng quan, không công bố đủ để tái tạo quy tắc hoặc thẩm quyền tự động của bất kỳ sản phẩm nào.
3. [AIA Việt Nam: Mô tả quy trình cung cấp sản phẩm và dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html). Tham khảo sự phân tách giữa lập hồ sơ, thẩm định, bổ sung thông tin và phát hành; không dùng để gán tên trạng thái hoặc ngưỡng kỹ thuật của ví dụ cho AIA.

Các nguồn được mở kiểm tra ngày 17/12/2026. Bảng quyết định, mã trạng thái, chính sách chọn phiên bản, ngưỡng và dữ liệu số trong bài là mô hình học tập tự xây dựng, cần được thay bằng tài liệu sản phẩm, phê duyệt và quy trình thực tế khi áp dụng.
