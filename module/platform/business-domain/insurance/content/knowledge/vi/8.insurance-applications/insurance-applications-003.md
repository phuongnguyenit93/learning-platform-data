# Khai báo sức khỏe, tiền sử điều trị và bệnh nghề nghiệp

> Một tờ khai sức khỏe có ích phải thể hiện đúng người được khai báo, câu hỏi đã được đặt ra và thông tin mà người khai biết tại thời điểm xác nhận. Khi thông tin còn thiếu hoặc khác nhau giữa các tài liệu, hệ thống cần giữ dấu vết để làm rõ, thay vì tự biến khoảng trống thành câu trả lời “không” hoặc kết luận rằng khách hàng đã gian dối.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tình trạng sức khỏe hiện tại, tiền sử khám chữa bệnh, phơi nhiễm nghề nghiệp và kết luận bệnh nghề nghiệp.
- Xác định đúng người có thông tin sức khỏe được khai báo, người nhập dữ liệu, người xác nhận và người đánh giá chuyên môn.
- Thiết kế câu hỏi theo sản phẩm, khoảng thời gian và phiên bản, không làm mất câu trả lời gốc khi chuẩn hóa dữ liệu.
- Mô hình hóa đợt khám chữa bệnh, tài liệu y tế và yêu cầu bổ sung để không tạo trùng sự kiện hoặc dùng nhầm hồ sơ của người khác.
- Phân biệt dữ liệu chưa đủ để thẩm định với quyết định chấp thuận, điều kiện bảo hiểm và hiệu lực hợp đồng.
- Truy vết từ tờ khai đã xác nhận đến quyết định thẩm định và phiên bản hợp đồng liên quan khi phát sinh yêu cầu quyền lợi.
- Viết quy tắc kiểm tra và tiêu chí nghiệm thu cho các tình huống thiếu dữ liệu, thay đổi trước phát hành, tài liệu trùng và nhiều yêu cầu dùng chung hạn mức.

## 1. Phạm vi của bài học

Bài học tập trung vào phần phân tích nghiệp vụ bảo hiểm của hồ sơ tham gia: thu nhận, làm rõ, xác nhận và bàn giao thông tin sức khỏe, điều trị và nghề nghiệp. Đầu ra mong muốn là một bộ dữ liệu có thể giải thích được cho thẩm định viên, người quản lý hợp đồng và người xử lý quyền lợi về sau. Nội dung không thay thế hướng dẫn khám bệnh, chẩn đoán bệnh nghề nghiệp hay quyết định pháp lý đối với một hợp đồng thực tế.

BA trong bài là người phân tích nghiệp vụ. BA không tự xác định một kết quả xét nghiệm có ý nghĩa lâm sàng gì, không đặt ngưỡng y khoa để tự động loại khách hàng và không hướng dẫn người khai chọn câu trả lời để được bảo hiểm. Những nội dung chuyên môn đó cần được người có thẩm quyền xác lập, kiểm chứng và phê duyệt trong quy trình của doanh nghiệp.

Luật Kinh doanh bảo hiểm quy định trách nhiệm cung cấp thông tin khi giao kết và bảo mật thông tin do khách hàng cung cấp. Khi triển khai hồ sơ thực tế, cần đối chiếu quy định đang áp dụng, tài liệu sản phẩm và phạm vi của từng trường hợp. [Văn bản hợp nhất 31/VBHN-VPQH, Điều 20–22](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Các tên người, mã hồ sơ, bệnh sử, số tiền, thời điểm, trạng thái và quy tắc sản phẩm trong các ví dụ dưới đây đều là dữ liệu giả định để học phân tích nghiệp vụ. Mọi thiết kế bảng, trạng thái và cách kiểm soát trong bài là đề xuất mô hình hóa, không phải mô tả bắt buộc của một doanh nghiệp bảo hiểm cụ thể.

## 2. Bốn nhóm thông tin cần tách riêng

| Nhóm | Câu hỏi nghiệp vụ điển hình | Điều cần giữ lại | Không được tự suy ra |
|---|---|---|---|
| Sức khỏe hiện tại | Hiện có triệu chứng, đang dùng thuốc, đang theo dõi hoặc đang chờ kết quả nào thuộc câu hỏi không? | Nội dung khai, thời điểm ghi nhận, tình trạng đã được xác nhận đến đâu | Không có chẩn đoán đồng nghĩa không có triệu chứng |
| Tiền sử khám chữa bệnh | Đã khám, nhập viện, phẫu thuật hoặc điều trị trong phạm vi được hỏi khi nào? | Đợt điều trị, cơ sở y tế, ngày tháng và tài liệu liên quan | Đã xuất viện đồng nghĩa không cần khai đợt điều trị |
| Nghề nghiệp và phơi nhiễm | Thực tế làm công việc gì, ở đâu, trong khoảng nào, tiếp xúc yếu tố nào? | Nhiệm vụ, môi trường và lịch sử công việc cần thiết theo câu hỏi | Cùng chức danh đồng nghĩa cùng mức tiếp xúc |
| Bệnh nghề nghiệp được khai báo hoặc ghi nhận | Người khai cho biết đã có kết luận nào? Tài liệu nào ghi nhận? | Phát biểu gốc, nguồn tài liệu, đơn vị và ngày kết luận nếu có | Mọi triệu chứng xuất hiện khi đi làm đều đã là bệnh nghề nghiệp được xác định |

### 2.1 Tình trạng hiện tại không thay thế lịch sử

Một người có thể đang cảm thấy khỏe nhưng từng nhập viện trong khoảng thời gian mà biểu mẫu yêu cầu khai báo. Ngược lại, một người chưa từng nhập viện vẫn có thể đang chờ xét nghiệm hoặc được theo dõi. Nếu màn hình chỉ có một ô “sức khỏe tốt”, cả hai tình huống đều bị làm mờ.

Thiết kế hợp lý là cho phép trả lời từng nhóm câu hỏi và ghi chi tiết theo đợt. Câu trả lời tổng quát chỉ có giá trị nếu ý nghĩa của nó đã được quy định rõ trong đúng biểu mẫu; không dùng câu đó để thay cho các câu hỏi cụ thể.

### 2.2 Tên bệnh, triệu chứng và kết luận có nguồn khác nhau

Ví dụ, người khai nhập “tôi nghĩ mình bị hen”; giấy khám ghi “theo dõi triệu chứng hô hấp”; tài liệu khác chưa có kết luận cuối cùng. Hệ thống nên giữ ba nội dung cùng nguồn tương ứng, không đổi tất cả thành một bệnh đã được xác định.

Nếu cần mã hóa để tìm kiếm hoặc báo cáo, phải phân biệt:

- Nội dung nguyên văn do người khai cung cấp.
- Thuật ngữ đã chuẩn hóa và người thực hiện chuẩn hóa.
- Tình trạng của kết luận: tự khai, nghi ngờ, được ghi nhận trong tài liệu, cần làm rõ hoặc trạng thái khác do nghiệp vụ phê duyệt.
- Tài liệu và đoạn thông tin làm căn cứ, kèm phiên bản.

Chuẩn hóa phục vụ quản lý dữ liệu không được làm tăng mức độ chắc chắn của thông tin ban đầu.

### 2.3 Nghề nghiệp không phải một nhãn duy nhất

“Nhân viên kỹ thuật” có thể là làm việc tại văn phòng, thường xuyên ở xưởng, hoặc kết hợp nhiều nhiệm vụ. Để thẩm định có đủ ngữ cảnh, câu hỏi cần bám công việc thực tế theo phạm vi sản phẩm. Không tự hỏi mọi thông tin có thể thu được nếu không có mục đích cần thiết.

Tài liệu ATSDR nhấn mạnh vai trò của lịch sử tiếp xúc trong đánh giá liên quan sức khỏe và môi trường nghề nghiệp. Đây là nguồn tham khảo để hiểu vì sao cần phân biệt lịch sử công việc với kết luận chuyên môn, không phải bộ tiêu chí chấp nhận bảo hiểm tại Việt Nam. [ATSDR, Taking an Exposure History](https://atsdr.cdc.gov/environmental-medicine/hcp/csemtakinganexposurehistory/index.html).

## 3. Đúng người, đúng vai trò, đúng thẩm quyền

Một hồ sơ có thể có nhiều người được bảo hiểm và nhiều người tham gia nhập dữ liệu. Tên người xuất hiện ở đầu hồ sơ chưa đủ để xác định chủ thể của từng câu trả lời.

| Vai trò | Trong phần khai sức khỏe | Kiểm soát BA cần đặc tả |
|---|---|---|
| Bên mua bảo hiểm | Giao kết hợp đồng; có thể đồng thời là người được bảo hiểm hoặc là người khác | Gắn rõ quan hệ với người được khai và nội dung họ xác nhận |
| Người được bảo hiểm | Người có sức khỏe, tính mạng hoặc quyền lợi liên quan được bảo hiểm trong ví dụ này | Mỗi câu trả lời, đợt điều trị và tài liệu phải gắn đúng mã người |
| Người thụ hưởng | Người được chỉ định nhận tiền theo thỏa thuận phù hợp của hợp đồng | Không dùng sức khỏe người thụ hưởng thay cho người được bảo hiểm; không mặc nhiên cấp quyền xem bệnh sử |
| Người nhập hỗ trợ | Có thể là tư vấn viên hoặc nhân viên tiếp nhận trong phạm vi được phép | Ghi người nhập khác người xác nhận; không tự trả lời hoặc sửa ý nghĩa thay khách hàng |
| Người đại diện | Thực hiện phần việc theo căn cứ đại diện áp dụng | Ghi căn cứ, phạm vi và hiệu lực của việc đại diện; chuyển trường hợp chưa rõ để kiểm tra |
| Thẩm định viên | Đánh giá thông tin phục vụ quyết định bảo hiểm theo thẩm quyền | Quyết định phải tham chiếu bộ hồ sơ và phiên bản đã được xem xét |
| Chuyên môn y tế | Giải thích hoặc cung cấp đánh giá y khoa theo quy trình được phép | Không coi kết quả xử lý dữ liệu của BA là kết luận y khoa |

Ví dụ, chị Mai mua bảo hiểm cho chồng là anh Nam, còn mẹ anh Nam được chỉ định làm người thụ hưởng quyền lợi tử vong trong sản phẩm giả định. Câu hỏi về nhập viện của người được bảo hiểm phải gắn với anh Nam. Việc chị Mai trả phí hoặc mẹ anh Nam là người thụ hưởng không biến bệnh sử của họ thành đầu vào thay thế.

Nếu anh Nam và một con cùng là người được bảo hiểm trong hồ sơ, màn hình cần chỉ ra rõ đang khai cho ai. Chuyển người mà vẫn giữ tệp đính kèm hoặc câu trả lời của người trước là lỗi nghiệp vụ nghiêm trọng dù giao diện không báo lỗi kỹ thuật.

## 4. Thiết kế bộ câu hỏi theo sản phẩm và phiên bản

Một câu hỏi phải đủ rõ để có thể xác định người khai đã trả lời điều gì. Mã câu hỏi đơn lẻ không đủ nếu nội dung hoặc khoảng thời gian đã thay đổi giữa các phiên bản.

### 4.1 Những thành phần cần quản lý

| Thành phần | Ví dụ giả định | Lý do cần có |
|---|---|---|
| Mã và phiên bản bộ câu hỏi | `SK-2028/v2` | Tái hiện đúng bộ câu hỏi khi xác nhận |
| Mã và phiên bản câu hỏi | `Q-TREATMENT/v2` | Phân biệt các lần sửa nội dung |
| Nguyên văn câu hỏi hiển thị | Hỏi về đợt khám chữa bệnh trong khoảng đã nêu | Giải thích được câu trả lời sau này |
| Chủ thể được hỏi | Người được bảo hiểm `P-NAM` | Không lẫn giữa các thành viên |
| Sản phẩm và quyền lợi áp dụng | `YT-MAU/v1`, quyền lợi nội trú | Chỉ bật nhóm câu hỏi phù hợp |
| Mốc đánh giá và khoảng thời gian | Ngày xác nhận, hoặc ngày khác đã được quy định | Không tự trượt khoảng hỏi khi mở lại hồ sơ |
| Lựa chọn trả lời | Có, không, cần làm rõ trong luồng hỗ trợ | Phân biệt chưa xác định với phủ định |
| Nhánh chi tiết | Ngày, nơi điều trị, diễn biến khai báo, tài liệu | Làm rõ câu trả lời có điều kiện |
| Hướng dẫn và điều kiện hiển thị | Diễn giải được phê duyệt, áp dụng cho nhóm đối tượng phù hợp | Tránh tư vấn viên tự giải thích khác nhau |
| Cơ chế xác nhận | Ai xác nhận, lúc nào, trên nội dung nào | Liên kết trách nhiệm với bộ nội dung cụ thể |

Tờ khai `UW03`, phiên bản `V11_07/2024` của Prudential tách thông tin các bên, câu hỏi sức khỏe và phần khai chi tiết. Tài liệu được công bố cho các giao dịch như điều chỉnh, chuyển nhượng hoặc khôi phục hồ sơ/hợp đồng; ở đây chỉ tham khảo cấu trúc, không coi là biểu mẫu tham gia mới áp dụng chung. [Tờ khai sức khỏe do Prudential công bố](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/to-khai-suc-khoe.pdf).

### 4.2 Không gom nhiều ý đến mức không giải thích được câu trả lời

Nếu một câu hỏi gồm nhiều sự kiện, trả lời “có” phải dẫn đến chi tiết cho sự kiện tương ứng. Ví dụ, câu hỏi giả định gộp nhập viện và phẫu thuật cần cho biết người khai có nhập viện, có phẫu thuật, hay cả hai, trong những đợt nào.

Ngược lại, không được tự tách một câu hỏi đã được phê duyệt thành các câu khác rồi coi kết quả mới là xác nhận của bản gốc. BA cần nêu rõ đề xuất thay đổi để chủ sở hữu biểu mẫu xem xét, đồng thời giữ khả năng ánh xạ từ giao diện đến biểu mẫu chính thức.

### 4.3 Khoảng thời gian cần có quy tắc biên

Trong ví dụ học tập, bộ câu hỏi `SK-2028/v2` quy định câu `Q-TREATMENT` xét các đợt khám chữa bệnh từ ngày 01/04/2025 đến hết ngày 31/03/2028. Hai đầu mốc đều được tính. Đây là quy ước được cung cấp riêng cho bài, không suy ra từ một số năm làm tròn.

Hệ quả:

- Đợt ngày 01/04/2025 nằm trong khoảng hỏi.
- Đợt ngày 31/03/2025 nằm ngoài khoảng của riêng câu này.
- Một đợt kéo dài qua ngày 01/04/2025 cần áp dụng quy tắc giao khoảng được cấu hình, không chỉ nhìn ngày xuất viện.
- Đợt ngoài khoảng này vẫn có thể liên quan một câu hỏi khác có phạm vi khác; không xóa khỏi hồ sơ chỉ vì không thuộc một câu.
- Khi xác nhận lại vào thời điểm khác, phải biết đang dùng bộ khoảng cố định cũ hay cần tính lại theo quy tắc của biểu mẫu. Không tự thay đổi âm thầm.

Nếu người khai chỉ nhớ tháng và năm, trường dữ liệu cần thể hiện độ chính xác đó. Không tự điền ngày đầu tháng và trình bày như ngày người khai đã xác nhận. Nếu không đủ để quyết định thuộc khoảng hỏi, ghi cần làm rõ và chuyển theo luồng đã định.

## 5. Câu trả lời không chỉ có có và không

Ở tầng thu nhận dữ liệu, việc phân biệt trạng thái giúp tránh hồ sơ “đầy đủ giả”. Không nhất thiết tất cả trạng thái dưới đây đều là nút trên biểu mẫu chính thức; một số thuộc luồng hỗ trợ và trạng thái xử lý nội bộ.

| Trạng thái thu nhận | Ý nghĩa | Cách xử lý đề xuất |
|---|---|---|
| Chưa trả lời | Chưa có câu trả lời được ghi nhận | Nhắc hoàn thiện; không tự chọn “không” |
| Có | Người khai xác nhận có tình huống thuộc câu hỏi | Mở nhánh chi tiết đúng đối tượng |
| Không | Người khai xác nhận không có tình huống thuộc phạm vi hỏi | Lưu cùng câu hỏi và mốc xác nhận |
| Cần làm rõ | Người khai chưa hiểu, không nhớ hoặc chưa đủ thông tin để xác định | Giữ nguyên mô tả, tạo yêu cầu hỗ trợ hoặc bổ sung |
| Không áp dụng | Câu hỏi không áp dụng theo điều kiện đã phê duyệt | Lưu lý do và phiên bản quy tắc, không dùng tùy ý |
| Chưa được hỏi | Câu hỏi chưa xuất hiện do cấu hình hoặc luồng | Phân biệt với khách hàng đã trả lời “không” |

Một ô bỏ trống trong nháp có thể hợp lệ để lưu tạm, nhưng không vì thế được coi là hợp lệ để chuyển thẩm định. BA cần tách hai bộ điều kiện: điều kiện lưu nháp và điều kiện hoàn tất khai báo.

### 5.1 Đủ về hình thức và đủ để đánh giá

- **Đủ về hình thức:** Đã có câu trả lời cho nhóm bắt buộc, đúng định dạng, đúng người và đúng cơ chế xác nhận.
- **Đủ để đánh giá:** Thông tin và tài liệu cần thiết cho thẩm định cụ thể đã được cung cấp hoặc đã được người có thẩm quyền chấp nhận xử lý theo ngoại lệ.
- **Đã được đánh giá:** Có kết quả chuyên môn gắn với bộ dữ liệu đã xem xét.
- **Đã được chấp thuận bảo hiểm:** Có quyết định bảo hiểm phù hợp; vẫn cần kiểm tra các điều kiện phát hành và hiệu lực riêng.

Bốn lớp trên không được gộp vào một cờ `complete=true`. Một hồ sơ có thể đủ chữ ký nhưng còn thiếu giấy ra viện; một hồ sơ có đủ tài liệu cũng chưa chắc được chấp thuận bảo hiểm.

### 5.2 Ví dụ thông báo không dẫn dắt

Thông báo phù hợp: “Bạn đã chọn có đợt điều trị trong phạm vi câu hỏi. Vui lòng bổ sung thời gian, cơ sở khám chữa bệnh và thông tin bạn biết; nếu chưa có tài liệu, chọn lý do để được hướng dẫn bước tiếp theo.”

Thông báo không phù hợp: “Muốn qua bước này hãy chọn không” hoặc “Không nhớ tức là không có”. Cả hai đều làm sai ý nghĩa khai báo và khiến dữ liệu thẩm định không đáng tin cậy.

## 6. Mô hình hóa tiền sử khám chữa bệnh theo đợt

### 6.1 Đợt, lần khám và tài liệu là các đối tượng khác nhau

Một đợt điều trị có thể gồm khám ban đầu, nhập viện, ra viện, tái khám và nhiều tài liệu. Một tài liệu có thể nhắc đến nhiều ngày hoặc nhiều vấn đề sức khỏe. Vì vậy, quan hệ một tệp bằng một bệnh hoặc một hóa đơn bằng một đợt không đủ dùng.

| Đối tượng | Nội dung tối thiểu đề xuất | Ví dụ |
|---|---|---|
| Đợt khai báo sức khỏe | Người, mốc bắt đầu/kết thúc theo mức chính xác biết được, nội dung tự khai | `EP-01`, theo dõi triệu chứng trong tháng 08/2027 |
| Lần khám chữa bệnh | Đợt liên quan, ngày, cơ sở, loại tiếp xúc | `VIS-01`, khám ngoại trú ngày 12/08/2027 |
| Nội dung được ghi nhận | Phát biểu gốc, nguồn, trạng thái chắc chắn, ghi chú chuẩn hóa | “Chờ kết quả” theo lời khai |
| Tài liệu | Mã tệp, loại, người liên quan, cơ sở cấp, ngày cấp, phiên bản | `DOC-01`, bản chụp phiếu khám |
| Liên kết bằng chứng | Tài liệu làm rõ nội dung nào, đã kiểm tra điều gì | `DOC-01` hỗ trợ mốc khám, chưa giải quyết phần kết luận |
| Yêu cầu làm rõ | Câu hỏi cần giải quyết, người tiếp nhận, hạn xử lý nghiệp vụ, trạng thái | Cần xác định đã có kết quả cuối cùng hay chưa |

Không bắt buộc mọi doanh nghiệp dùng đúng những tên đối tượng này. Giá trị của mô hình nằm ở việc không đánh đồng sự kiện, lời khai và bằng chứng.

### 6.2 Các trường nên tách thay vì nhập trong một đoạn dài

1. Mã người được bảo hiểm và mã đợt.
2. Loại sự kiện do biểu mẫu hoặc quy trình xác định: khám, theo dõi, điều trị, nhập viện, phẫu thuật hoặc nhóm khác phù hợp.
3. Nội dung người khai biết, giữ nguyên văn khi cần.
4. Ngày hoặc khoảng thời gian và mức chính xác của ngày.
5. Cơ sở khám chữa bệnh, theo thông tin có căn cứ.
6. Diễn biến hoặc tình trạng hiện tại theo nguồn: đã kết thúc đợt, đang theo dõi, chờ kết quả, chưa rõ.
7. Tài liệu đang có và nội dung còn thiếu.
8. Câu hỏi của biểu mẫu mà đợt này liên quan.
9. Người nhập, người xác nhận và thời điểm của mỗi hành động.
10. Phiên bản lời khai, lý do sửa và mối liên hệ với bản trước.

Không yêu cầu người khai tự chọn mã bệnh chuyên môn mà họ không biết. Có thể thu thập mô tả trước và chuẩn hóa sau theo quy trình được phê duyệt. Khi có trường mã hóa, phải giữ đường dẫn truy vết về tài liệu và nội dung gốc.

### 6.3 Xử lý mâu thuẫn không làm mất lịch sử

Ví dụ, lời khai ghi “khám tháng 7”, còn phiếu khám ghi ngày 02/08. Đây là một điểm cần làm rõ, chưa đủ để kết luận có hai đợt khác nhau hoặc có hành vi cố ý.

Luồng đề xuất:

1. Ghi nhận hai nguồn và nội dung khác nhau.
2. Kiểm tra có đúng người, đúng cơ sở và đúng tài liệu hay không.
3. Đặt câu hỏi làm rõ có mục đích cụ thể.
4. Nhận phần giải thích hoặc tài liệu phù hợp.
5. Tạo bản điều chỉnh đã xác nhận nếu cần; giữ liên kết đến bản trước.
6. Cho người có thẩm quyền quyết định thông tin nào đủ để đánh giá và có cần bước khác hay không.

Chỉ ghi “đã xử lý” là không đủ. Hồ sơ cần nêu khác biệt nào đã được giải quyết, căn cứ nào được dùng và ai thực hiện.

## 7. Khai báo nghề nghiệp và bệnh nghề nghiệp

### 7.1 Thu thập công việc thực tế theo phạm vi cần thiết

Với một người từng làm nhiều nghề, có thể cần nhiều đoạn lịch sử công việc. Trong phạm vi bộ câu hỏi được phê duyệt, mỗi đoạn nên nêu thời gian, công việc cụ thể, nơi làm việc theo mức cần thiết, yếu tố tiếp xúc được khai và tài liệu hỗ trợ nếu được yêu cầu hợp lệ.

| Khía cạnh | Câu hỏi làm rõ mang tính nghiệp vụ | Ranh giới cần giữ |
|---|---|---|
| Công việc | Làm nhiệm vụ gì, có trực tiếp thực hiện hay chủ yếu quản lý? | Không xếp nhóm chỉ dựa tên chức danh |
| Khoảng làm việc | Từ thời gian nào đến thời gian nào, hiện còn làm không? | Không tự xem nghỉ việc là hết mọi liên quan của lịch sử |
| Môi trường | Ở văn phòng, xưởng, công trường hoặc môi trường nào theo lời khai? | Không suy ra loại phơi nhiễm khi chưa có dữ kiện |
| Tiếp xúc | Người khai có cho biết tiếp xúc yếu tố thuộc câu hỏi không? | Không tự chẩn đoán từ loại yếu tố |
| Biện pháp bảo vệ | Có thông tin nào được hỏi và đã cung cấp? | Không dùng câu trả lời này để tự xác nhận an toàn y khoa |
| Hồ sơ sức khỏe nghề nghiệp | Có kết luận hoặc tài liệu nào liên quan được yêu cầu không? | Không mặc nhiên thu toàn bộ hồ sơ của người lao động |

### 7.2 Phân biệt ba phát biểu dễ bị nhập chung

- “Tôi làm việc ở nơi có nhiều bụi” là mô tả môi trường hoặc tiếp xúc theo lời khai.
- “Tôi bị ho khi làm việc” là mô tả triệu chứng và mối liên hệ thời gian do người khai nhận thấy.
- “Tôi đã có kết luận bệnh nghề nghiệp trong tài liệu X” là phát biểu về một kết luận có nguồn cần kiểm tra.

Hệ thống phải cho phép lưu riêng. Hai phát biểu đầu không tự động tạo phát biểu thứ ba. Ngay cả khi đã có tài liệu ghi nhận bệnh nghề nghiệp, việc sản phẩm có bảo hiểm sự kiện cụ thể hay không vẫn cần xem điều khoản, điều kiện và quyết định phù hợp.

### 7.3 Không trộn bảo hiểm thương mại với chế độ khác

Một hồ sơ có thể có tài liệu từ chương trình khám sức khỏe nghề nghiệp hoặc hồ sơ thuộc chế độ khác. Tài liệu đó có thể là nguồn thông tin cần kiểm tra, nhưng không tự chuyển thành quyết định quyền lợi của hợp đồng bảo hiểm thương mại.

BA cần yêu cầu nghiệp vụ làm rõ sản phẩm đang xét, quyền lợi được yêu cầu, điều kiện áp dụng, cơ quan hoặc bộ phận nào có thẩm quyền và tài liệu nào chứng minh nội dung nào. Không lấy tên bệnh làm một công thức quyết định chi trả cho mọi loại hợp đồng.

## 8. Yêu cầu bổ sung và kiểm soát trùng

### 8.1 Yêu cầu bổ sung phải trả lời một câu hỏi cụ thể

“Bổ sung hồ sơ y tế” quá rộng để biết khi nào hoàn tất. Một yêu cầu tốt nên có:

- Mã hồ sơ tham gia, mã người và phiên bản tờ khai liên quan.
- Nội dung cần làm rõ, chẳng hạn thời điểm đợt điều trị hoặc tình trạng đang chờ kết quả.
- Nhóm tài liệu hoặc cách giải trình được chấp nhận theo quy trình đã phê duyệt.
- Người có trách nhiệm xem xét, trạng thái và cách thông báo kết quả.
- Điều kiện hoàn thành yêu cầu; nếu chưa thể cung cấp thì chuyển theo luồng nào.
- Liên kết các lần nộp, phản hồi và kết luận, không thay thế bằng một ghi chú mất cấu trúc.

Khách hàng có thể nộp từng phần. Nhận tệp thành công chỉ xác nhận việc tiếp nhận, chưa xác nhận tệp đúng người, đọc được, đúng thời kỳ hay đã giải quyết yêu cầu.

### 8.2 Bốn loại trùng cần phân biệt

| Loại | Ví dụ giả định | Cách xử lý đề xuất |
|---|---|---|
| Trùng tệp tuyệt đối | Cùng tệp được tải lên hai lần | Nhận biết cùng nội dung; giữ dấu vết nộp, không tăng số tài liệu độc lập |
| Khác tệp nhưng cùng tài liệu | Một giấy ra viện được chụp lại ở góc khác | Đánh dấu nghi trùng, kiểm tra nguồn và nội dung; không chỉ dùng tên tệp |
| Cùng đợt, khác tài liệu | Phiếu khám, kết quả xét nghiệm và giấy ra viện | Liên kết cùng đợt; không gộp thành một tệp rồi mất nguồn |
| Khác đợt nhưng nội dung tương tự | Hai lần khám cùng cơ sở trong hai tháng | Giữ riêng khi có căn cứ là hai lần; không xóa chỉ vì tên chẩn đoán giống |

Một lần nộp bổ sung cũng không phải một hồ sơ tham gia mới. Tương tự, tài liệu dùng để thẩm định không tự tạo yêu cầu bồi hoàn chi phí. Hệ thống cần mã đối tượng rõ ràng để không đếm nhầm số sự kiện hoặc làm phát sinh giao dịch quyền lợi không có yêu cầu hợp lệ.

### 8.3 Phát hiện nghi trùng không đồng nghĩa kết luận gian lận

Cùng tên người, cùng ngày khám hoặc cùng cơ sở là tín hiệu đối chiếu, không phải bằng chứng đủ để loại hồ sơ. Hai người có thể trùng tên; một người có thể có nhiều chứng từ trong cùng ngày. Kết quả so khớp nên nêu tiêu chí và mức chắc chắn, chuyển người có thẩm quyền xem xét khi cần.

## 9. Phiên bản, xác nhận và thay đổi trước phát hành

### 9.1 Hai dòng thời gian cần phân biệt

- **Thời gian của sự kiện:** lúc khám, điều trị, thay đổi công việc hoặc phát sinh thông tin liên quan.
- **Thời gian của hồ sơ:** lúc thông tin được nhập, được gửi, được xác nhận và được thẩm định viên xem xét.

Một kết quả xét nghiệm được cấp ngày 05/04 nhưng nộp ngày 08/04 có ít nhất hai mốc. Nếu cần đối chiếu nghĩa vụ hoặc quy tắc thời gian, không dùng ngày tải lên thay cho ngày cấp hoặc ngày thực hiện xét nghiệm.

### 9.2 Bản đã xác nhận phải tái hiện được

Bộ nội dung được xác nhận cần liên kết đến:

1. Người được khai và vai trò của người xác nhận.
2. Bộ câu hỏi, hướng dẫn và các lựa chọn đã hiển thị.
3. Câu trả lời, chi tiết các đợt và danh sách tài liệu tương ứng.
4. Thời điểm, phương thức và bằng chứng xác nhận trong quy trình được chấp nhận.
5. Những mục còn thiếu hoặc ngoại lệ đã được thông báo và xử lý theo thẩm quyền.

Sau đó sửa câu trả lời không được làm cho bản cũ biến mất. Một bản mới phải cho biết thay đổi nào xảy ra, lý do gì và có cần xác nhận hoặc đánh giá lại hay không.

### 9.3 Không áp dụng biểu mẫu mới hồi tố âm thầm

Khi biểu mẫu `v3` được đưa vào sử dụng, hồ sơ đã xác nhận bằng `v2` phải vẫn xem lại được đúng nội dung `v2`. Nếu quy trình yêu cầu khai lại hoặc bổ sung, đó là một bước có chủ thể, phạm vi và xác nhận riêng.

Không được thay nguyên văn câu hỏi ở dữ liệu dùng chung rồi hiển thị câu trả lời cũ như thể người khai đã trả lời câu mới. Sai sót này làm mất khả năng giải thích hồ sơ, ngay cả khi mọi trường vẫn có dữ liệu.

## 10. Luồng nghiệp vụ từ khai báo đến bàn giao thẩm định

```mermaid
flowchart TD
    A[Chọn sản phẩm và đúng người được khai] --> B[Nạp bộ câu hỏi có phiên bản]
    B --> C[Ghi câu trả lời và chi tiết theo đợt]
    C --> D{Còn thiếu hoặc cần làm rõ?}
    D -- Có --> E[Tạo yêu cầu làm rõ có mục đích]
    E --> F[Nhận và đối chiếu phần bổ sung]
    F --> C
    D -- Không --> G[Cho người có thẩm quyền kiểm tra nội dung]
    G --> H[Xác nhận và khóa ảnh chụp tờ khai]
    H --> I[Bàn giao thẩm định đúng phiên bản]
    I --> J{Có thay đổi hoặc yêu cầu mới?}
    J -- Có --> K[Tạo bản cập nhật và đánh giá ảnh hưởng]
    K --> G
    J -- Không --> L[Ghi quyết định theo thẩm quyền]
    L --> M[Bàn giao điều kiện cho phát hành và quản lý]
```

Sơ đồ mô tả luồng học tập, không ấn định rằng mọi hồ sơ phải thu đủ mọi tài liệu ngay trước xác nhận. Nếu doanh nghiệp cho phép xác nhận tờ khai rồi tiếp tục bổ sung tài liệu, cần biểu diễn riêng trạng thái của tờ khai và của bộ hồ sơ thẩm định. Điều quan trọng là không đưa nhầm bản chưa được xác nhận vào một quyết định mà quy trình yêu cầu bản đã xác nhận.

### 10.1 Tách trạng thái các đối tượng

| Đối tượng | Ví dụ trạng thái | Không được đánh đồng với |
|---|---|---|
| Tờ khai | Nháp, chờ làm rõ, chờ xác nhận, đã xác nhận, có bản thay thế | Trạng thái hiệu lực hợp đồng |
| Yêu cầu bổ sung | Mở, nhận một phần, chờ kiểm tra, hoàn tất, xử lý theo ngoại lệ | Mọi tài liệu đã đủ cho cả hồ sơ |
| Bộ hồ sơ thẩm định | Chưa đủ, sẵn sàng đánh giá, đang đánh giá, có kết quả, cần đánh giá lại | Bảo hiểm đã bắt đầu |
| Quyết định thẩm định | Theo các loại và thẩm quyền được phê duyệt của sản phẩm | Kết luận bệnh hoặc xác nhận quyền lợi bồi thường |
| Hợp đồng | Theo vòng đời phát hành và hiệu lực riêng | Hồ sơ tham gia đã gửi thành công |

Khi một tài liệu mới làm thay đổi thông tin đang dùng, BA cần đặc tả điều kiện đánh giá ảnh hưởng. Không phải mọi bổ sung đều làm mất hiệu lực quyết định trước; cũng không phải mọi bổ sung đều có thể bỏ qua. Quyết định đó cần quy tắc và người chịu trách nhiệm rõ ràng.

## 11. Ví dụ hoàn chỉnh: một tờ khai, nhiều nguồn thông tin

### 11.1 Dữ kiện giả định

Doanh nghiệp giả định An Tâm cung cấp sản phẩm học tập `YT-MAU`. Hồ sơ tham gia `AP-SK003` có:

| Thuộc tính | Giá trị giả định |
|---|---|
| Bên mua bảo hiểm | Mai, mã `P-MAI` |
| Người được bảo hiểm | Nam, mã `P-NAM` |
| Người thụ hưởng của quyền lợi được chỉ định | Bà Lan; không phải chủ thể của tờ khai sức khỏe này |
| Bộ câu hỏi | `SK-2028/v2` |
| Ngày dự kiến xác nhận | 31/03/2028 |
| Khoảng hỏi của `Q-TREATMENT` | 01/04/2025–31/03/2028, bao gồm hai đầu mốc |
| Câu về tình trạng hiện tại | Hỏi riêng về thông tin đang theo dõi hoặc đang chờ kết quả tại ngày xác nhận |
| Quy tắc học tập về hoàn tất | Câu bắt buộc phải có câu trả lời; nội dung chưa rõ phải được làm rõ hoặc xử lý theo ngoại lệ được phê duyệt trước khi bàn giao như hồ sơ đủ |
| Quy tắc về thay đổi | Thông tin mới trước phát hành phải được ghi nhận và chuyển đánh giá ảnh hưởng theo quy trình, không sửa bản đã xác nhận |

Những thông tin đang có:

1. Nam cho biết đã khám ngoại trú ngày 12/08/2027 và tái khám ngày 26/08/2027, cùng liên quan một vấn đề được theo dõi.
2. Tệp `DOC-A` là phiếu khám ngày 12/08. Tệp `DOC-A2` là bản chụp lại của cùng phiếu, rõ hơn, không phải lần khám thứ hai.
3. Nam khai hiện đang chờ kết quả của một lần kiểm tra ngày 29/03/2028; chưa có kết luận cuối cùng trong dữ liệu bài.
4. Nam làm kỹ thuật tại xưởng từ tháng 06/2023 đến tháng 12/2026, sau đó chuyển nhiệm vụ văn phòng. Phần mô tả cũ ghi có tiếp xúc bụi; chưa có tài liệu kết luận bệnh nghề nghiệp được cung cấp.
5. Người nhập hỗ trợ đã chọn “không” ở câu về tình trạng đang chờ kết quả, vì nghĩ chỉ cần khai khi đã có chẩn đoán.
6. Mai là người mua, còn Nam cung cấp nội dung sức khỏe. Bài giả định quy trình yêu cầu cả hai xác nhận các phần thuộc trách nhiệm của mình trước khi bộ hồ sơ được coi là đủ để bàn giao.

### 11.2 Nhận diện vấn đề trước khi quyết định

Có ít nhất bốn vấn đề nghiệp vụ:

- Câu trả lời về thông tin đang chờ kết quả không khớp với nội dung đã được cung cấp; cần sửa theo xác nhận đúng người.
- Hai tệp cùng một phiếu không được đếm thành hai lần khám; lần tái khám 26/08 cần có bản ghi riêng nếu được khai như dữ kiện đã nêu.
- Công việc hiện tại ở văn phòng không làm mất lịch sử làm tại xưởng trong phần câu hỏi liên quan.
- Chưa có tài liệu kết luận bệnh nghề nghiệp, nên không được tự gắn nhãn “đã xác định bệnh nghề nghiệp” hoặc “chắc chắn không có bệnh nghề nghiệp”.

Chưa có căn cứ trong tình huống để quyết định Nam được chấp thuận chuẩn, bị loại trừ, bị tăng phí hay bị từ chối. Bài chỉ có đủ dữ kiện để xác định cách hoàn thiện và bàn giao hồ sơ.

### 11.3 Bản ghi làm rõ đề xuất

| Mã | Vấn đề | Việc cần thực hiện | Điều kiện đóng |
|---|---|---|---|
| `CLR-01` | Câu hiện tại ghi không nhưng có dữ kiện chờ kết quả | Hiển thị lại câu hỏi, ghi nhận câu trả lời và chi tiết đúng do người có trách nhiệm xác nhận | Có bản trả lời nhất quán đã xác nhận; các bước tài liệu tiếp theo được xác định |
| `CLR-02` | `DOC-A` và `DOC-A2` có vẻ cùng phiếu | Đối chiếu người, ngày, cơ sở và nội dung; lưu quan hệ bản chụp rõ hơn | Xác nhận cùng tài liệu hoặc nêu khác biệt cần xem xét |
| `CLR-03` | Cần phân biệt đợt theo dõi và các lần khám | Liên kết ngày 12/08 và 26/08 vào đợt phù hợp theo thông tin xác nhận | Không tạo trùng đợt; vẫn giữ từng lần khám và tài liệu |
| `CLR-04` | Lịch sử công việc chưa được diễn đạt rõ | Ghi hai khoảng công việc và nội dung đã khai trong phạm vi câu hỏi | Người khai xác nhận, phần chưa có bằng chứng được ghi đúng tình trạng |

Với `CLR-01`, việc đã sửa câu trả lời không tự đóng mọi yêu cầu liên quan đến kết quả kiểm tra. Nếu thẩm định yêu cầu tài liệu kết quả, cần một yêu cầu có mục đích và điều kiện đóng riêng hoặc một mục con được quản lý rõ trong cùng yêu cầu.

### 11.4 Ba quyết định thiết kế có đánh đổi

**Quyết định A: Lưu cả câu trả lời gốc và bản điều chỉnh.** Chi phí là dữ liệu và giao diện lịch sử phức tạp hơn. Lợi ích là giải thích được ai nhập “không”, ai đã sửa, Nam xác nhận nội dung nào và quyết định thẩm định dùng bản nào. Chỉ lưu giá trị cuối sẽ không đáp ứng nhu cầu này.

**Quyết định B: Liên kết tài liệu với sự kiện, không dùng tên tệp làm mã sự kiện.** Cần thêm bước đối chiếu và công cụ hỗ trợ người xử lý. Đổi lại, hệ thống không biến bản chụp rõ hơn thành một đợt điều trị mới và cũng không làm mất lần tái khám có thật.

**Quyết định C: Giữ riêng thông tin tiếp xúc và kết luận bệnh nghề nghiệp.** Cần nhiều trường và hướng dẫn rõ hơn một ô có/không. Đổi lại, không buộc khách hàng tự chẩn đoán, đồng thời cung cấp được dữ liệu có nguồn cho người thẩm định theo thẩm quyền.

### 11.5 Kết quả bàn giao mong muốn

Bản `DECL-SK003/v2` được giả định hoàn tất sau khi làm rõ, gồm:

- Chủ thể sức khỏe là `P-NAM`, không phải `P-MAI` hoặc bà Lan.
- Câu `Q-TREATMENT` và câu về tình trạng hiện tại có câu trả lời và chi tiết nhất quán với nội dung đã xác nhận.
- Một đợt theo dõi của năm 2027 với hai lần khám đã nêu; hai bản chụp `DOC-A` và `DOC-A2` liên kết cùng tài liệu nguồn.
- Một mục riêng cho lần kiểm tra ngày 29/03/2028 đang chờ kết quả, không tự thêm kết luận y khoa.
- Hai khoảng công việc, cùng mô tả và mức chắc chắn của thông tin liên quan.
- Bằng chứng xác nhận từng phần theo quy tắc học tập; không coi người nhập hỗ trợ là người khai.
- Danh sách yêu cầu tài liệu còn mở, nếu có; nếu còn mục ảnh hưởng điều kiện đủ thì không gắn nhãn bộ hồ sơ đủ.

Nếu ngày 04/04/2028 Nam cung cấp kết quả mới trong lúc chưa phát hành, tạo bản cập nhật, liên kết tài liệu, ghi ngày cấp và ngày nhận riêng, rồi chuyển đánh giá ảnh hưởng. Không thay nội dung của bản `v2` đã xác nhận và không tự quyết định kết quả mới cho phép phát hành.

**Sản phẩm bàn giao mẫu tại ngày 31/03/2028.** Để khép kín kịch bản, giả định Nam đã xác nhận các dữ kiện ở mục 11.1, Mai đã xác nhận phần thuộc trách nhiệm bên mua và người tiếp nhận đã đối chiếu hai bản chụp. Thẩm định viên yêu cầu nhận kết quả của lần kiểm tra 29/03 trước khi coi bộ hồ sơ đủ để đánh giá, chưa phê duyệt ngoại lệ. Đây là giả định quy trình riêng của ví dụ, không phải kết luận về sức khỏe của Nam.

| Thành phần của bản bàn giao `HANDOFF-SK003/01` | Giá trị đã chốt trong kịch bản |
|---|---|
| Hồ sơ và chủ thể | `AP-SK003`; bên mua `P-MAI`; người được khai `P-NAM`; bà Lan không phải chủ thể sức khỏe |
| Bản được xác nhận | `DECL-SK003/v2`, bộ câu hỏi `SK-2028/v2`; lưu bằng chứng xác nhận từng phần của Nam và Mai |
| Câu `Q-TREATMENT` | Có; liên kết đợt theo dõi năm 2027 gồm lần khám 12/08 và tái khám 26/08, cùng mục riêng cho lần kiểm tra 29/03/2028 thuộc phạm vi hỏi; không suy ra hai đợt từ hai bản chụp cùng phiếu |
| Câu tình trạng hiện tại | Có thông tin đang chờ kết quả; liên kết lần kiểm tra 29/03/2028; trường kết luận cuối cùng vẫn chưa có dữ liệu |
| Tài liệu | `DOC-A2` là bản chụp rõ hơn của cùng phiếu nguồn với `DOC-A`; giữ cả lịch sử nộp và quan hệ bản chụp |
| Nghề nghiệp | Xưởng 06/2023–12/2026, sau đó văn phòng; giữ mô tả tiếp xúc bụi theo lời khai, không tạo kết luận bệnh nghề nghiệp |
| Các mục đã giải quyết | `CLR-01`–`CLR-04` đóng trong phạm vi sửa câu trả lời, đối chiếu bản chụp, liên kết lần khám và xác nhận lịch sử công việc |
| Việc còn mở | `REQ-RESULT-01`: chờ kết quả lần kiểm tra 29/03; điều kiện đóng là tài liệu đúng người, đúng lần kiểm tra, đọc được và được người có thẩm quyền xác nhận đã giải quyết yêu cầu |
| Trạng thái cần bàn giao | Tờ khai đã xác nhận; bộ hồ sơ chưa đủ theo quy tắc đang áp dụng, chờ bổ sung; chưa có quyết định chấp thuận hay chỉ thị phát hành |

Bản bàn giao có thể được gửi cho người thẩm định để theo dõi phần còn thiếu, nhưng không được gắn nhãn “sẵn sàng đánh giá đầy đủ”. Tách hai ý này giúp hoàn tất việc thu nhận có kiểm soát mà không che mất điểm đang chặn.

| Biến cố tiếp theo | Xử lý và đầu ra kiểm chứng được |
|---|---|
| Nhận một tệp nhưng chưa đối chiếu | `REQ-RESULT-01` chuyển chờ kiểm tra; trạng thái đủ của bộ hồ sơ chưa đổi |
| Tệp đúng người, đúng lần kiểm tra và đã đáp ứng yêu cầu | Người có thẩm quyền ghi kết quả kiểm tra, đóng yêu cầu và đánh giá lại điều kiện đủ; nếu nội dung mới ảnh hưởng lời khai thì tạo bản cập nhật, xác nhận theo quy trình trước khi dùng |
| Tệp sai người hoặc không giải quyết nội dung cần làm rõ | Không đóng yêu cầu; xử lý nộp nhầm hoặc yêu cầu bổ sung có lý do; không tự kết luận gian lận |
| Không thể cung cấp tài liệu | Chuyển cơ chế giải trình/ngoại lệ theo thẩm quyền; khi chưa được duyệt thì giữ trạng thái chưa đủ |

### 11.6 Tiêu chí nghiệm thu Given–When–Then

| Mã | Given: điều kiện đã có | When: thao tác | Then: kết quả cần kiểm chứng |
|---|---|---|---|
| `AC-01` | Hồ sơ có Mai và Nam, câu hỏi thuộc Nam | Người nhập đổi người đang xem | Câu trả lời và tệp vẫn gắn đúng mã người; không sao chép sang Mai |
| `AC-02` | Nhánh bắt buộc chưa được trả lời | Người nhập chọn hoàn tất | Hệ thống nêu đúng mục còn thiếu; không mặc định thành không |
| `AC-03` | Bản nháp có không nhưng chi tiết nêu chờ kết quả | Người xử lý rà soát | Tạo điểm cần làm rõ; không tự kết luận gian lận hoặc tự đổi câu trả lời đã xác nhận |
| `AC-04` | Hai bản chụp đã được đối chiếu là cùng phiếu | Nhận `DOC-A2` | Ghi lần nộp và liên kết bản rõ hơn; số lần khám không tăng chỉ vì tệp mới |
| `AC-05` | `DECL-SK003/v2` đã xác nhận | Thêm tài liệu mới trước phát hành | Giữ nguyên `v2`, tạo liên kết cập nhật và yêu cầu đánh giá ảnh hưởng theo quy tắc |
| `AC-06` | Có lịch sử tiếp xúc tại xưởng nhưng không có kết luận bệnh nghề nghiệp | Tạo bộ dữ liệu bàn giao | Hiển thị thông tin đúng nguồn và trạng thái chưa có tài liệu kết luận; không tự tạo chẩn đoán |
| `AC-07` | Bộ hồ sơ còn yêu cầu bổ sung ảnh hưởng điều kiện đủ | Người nhập đã tải một tệp | Chỉ chuyển sang trạng thái chờ kiểm tra tương ứng; không tự công bố đủ cho thẩm định |

### 11.7 Ngoại lệ cần mô tả trước

Nếu tài liệu nộp nhầm của người khác, tách khỏi việc xem xét hồ sơ đúng người, ghi sự cố theo quy trình và hạn chế tiếp tục lộ thông tin. Không sửa tên trên tài liệu để “khớp” người đang khai.

Nếu khách hàng không nhớ ngày chính xác hoặc không thể xin lại tài liệu, giữ nội dung họ biết và lý do thiếu. Chuyển cơ chế giải trình, tài liệu thay thế hoặc ngoại lệ nếu quy trình cho phép; không tự tạo một ngày hoặc một kết luận để qua bước.

Nếu người khai không đồng ý với nội dung do người nhập hỗ trợ ghi, hồ sơ không được xem là đã xác nhận nội dung đó. Cần sửa hoặc giải quyết theo luồng phù hợp trước khi dùng làm bản khai được chấp nhận.

## 12. Liên kết với hợp đồng và yêu cầu quyền lợi

### 12.1 Tờ khai là nguồn truy vết, không phải công thức chi trả

Khi có sự kiện sau này, người xử lý có thể cần đối chiếu hồ sơ tham gia, phần bổ sung, quyết định thẩm định và hợp đồng đã giao kết. Một thông tin sức khỏe có trong tờ khai không tự có nghĩa là được bảo hiểm; một thông tin mới xuất hiện trong tài liệu yêu cầu quyền lợi cũng chưa tự đủ để kết luận người khai vi phạm nghĩa vụ.

BA cần thiết kế nơi ghi nhận điểm khác biệt, nguồn tài liệu và quy trình người có thẩm quyền xem xét. Không đặt quy tắc chung “khác dữ liệu là từ chối”.

### 12.2 Chọn phiên bản theo ngày sự kiện

Trong ví dụ độc lập, hợp đồng giả định `POL-SK-B` có:

- Bản `P1` có hiệu lực từ 01/05/2028 đến trước 01/09/2028.
- Bản `P2` có hiệu lực từ 01/09/2028, thay đổi một quyền lợi theo thỏa thuận giả định.
- Sự kiện được khai xảy ra ngày 20/08/2028; yêu cầu được nộp ngày 10/09/2028.

Khi xác định phạm vi của sự kiện 20/08, phải bắt đầu từ `P1`, không dùng `P2` chỉ vì đây là bản mới nhất vào ngày tiếp nhận. Sau đó tiếp tục kiểm tra các điều kiện và căn cứ áp dụng của hợp đồng; bài không cung cấp đủ để kết luận được chi trả.

Tài liệu cấp muộn có thể giúp chứng minh sự kiện cũ nhưng không tự đổi ngày sự kiện hoặc phiên bản hợp đồng. Tách ba mốc: ngày sự kiện, ngày tài liệu và ngày nộp.

### 12.3 Hạn mức dùng chung và hồ sơ trùng

Để thấy ranh giới với phần khai báo ban đầu, xét một ví dụ khác hoàn toàn độc lập. Sản phẩm học tập quy định quyền lợi bồi hoàn có hạn mức chung 100 triệu đồng cho kỳ giả định; đã chi 60 triệu đồng và đã dành trước hợp lệ 15 triệu đồng cho một yêu cầu khác. Không có khấu trừ hay đồng chi trả trong ví dụ này. Số còn khả dụng cho yêu cầu mới là:

```text
Còn khả dụng = 100 - 60 - 15 = 25 triệu đồng
```

Một yêu cầu mới có chi phí đủ điều kiện giả định 30 triệu đồng chỉ có thể được xem xét tối đa 25 triệu đồng theo riêng hạn mức chung đang còn, nếu mọi điều kiện khác đều đã đạt. Chưa đạt điều kiện khác thì con số này chỉ là trần minh họa, không phải quyết định trả tiền.

Nếu cùng yêu cầu đó được gửi lại với tệp chụp rõ hơn, không tạo thêm một yêu cầu độc lập để dành trước hoặc chi thêm 25 triệu đồng. Nếu là yêu cầu khác thật sự, cùng dùng một hạn mức, phải kiểm soát cập nhật đồng thời để tổng mức đã chi và đã dành trước hợp lệ không vượt trần theo quy tắc sản phẩm.

Quy tắc dành trước, giải phóng, thứ tự xử lý và cách xác định chi phí đủ điều kiện phải được sản phẩm quy định. Không áp mô hình bồi hoàn này cho quyền lợi trả số tiền cố định nếu cơ chế của quyền lợi khác. Hồ sơ sức khỏe phục vụ thẩm định ban đầu cũng không làm giảm hạn mức bồi hoàn chỉ vì có một đợt điều trị được khai.

## 13. Bảo mật và truy cập trong quy trình khai sức khỏe

Thông tin cần cho thẩm định thường chi tiết hơn thông tin mà người tiếp nhận thông thường cần thấy. Thiết kế nên phân quyền theo vai trò, mục đích xử lý và hồ sơ được giao; không chỉ theo việc một người “có tài khoản nội bộ”. Các biện pháp dưới đây là đề xuất kiểm soát, cần được bộ phận pháp chế và bảo vệ dữ liệu rà soát khi triển khai.

| Điểm kiểm soát | Yêu cầu đề xuất |
|---|---|
| Thu thập | Chỉ hỏi thông tin phục vụ mục đích đã xác định trong phạm vi phù hợp; không yêu cầu toàn bộ bệnh sử vô hạn mặc định |
| Xác nhận và căn cứ xử lý | Cho thấy đúng nội dung, đúng chủ thể, phạm vi và bằng chứng theo quy trình được phê duyệt |
| Vai trò tư vấn hoặc hỗ trợ | Chỉ thấy và thực hiện phần được giao; không mặc nhiên xem mọi tài liệu sức khỏe |
| Người thụ hưởng | Không tự được truy cập tờ khai sức khỏe chỉ vì được chỉ định nhận quyền lợi |
| Tệp đính kèm | Kiểm soát đường dẫn và quyền tải; không biến liên kết thành tài liệu công khai |
| Thông báo | Dùng mã hồ sơ và yêu cầu hành động cần thiết; tránh đưa bệnh sử chi tiết vào tiêu đề hoặc thông báo dễ lộ |
| Nhật ký | Ghi ai truy cập, thay đổi hoặc tải dữ liệu theo chính sách; tránh chép nguyên bệnh sử vào log kỹ thuật rộng quyền |
| Trích xuất và môi trường thử | Dùng dữ liệu giả hoặc dữ liệu được xử lý phù hợp; không mang hồ sơ thật sang ví dụ đào tạo tùy tiện |
| Lưu giữ và xử lý yêu cầu | Thực hiện thời hạn, căn cứ và quy trình được phê duyệt; không tự xóa hồ sơ cần lưu hoặc giữ mọi thứ vô hạn |

Một người mua bảo hiểm cho người khác không vì thế được mặc nhiên xem mọi tài liệu y tế của người đó trong mọi bước. Quyền truy cập cụ thể cần được xác lập theo căn cứ và phạm vi phù hợp, tách khỏi vai trò trả phí hoặc người nhập hỗ trợ.

## 14. Quy tắc nghiệp vụ cốt lõi để đặc tả

Các mã sau là bộ quy tắc đề xuất cho mô hình học tập; khi dùng thực tế phải được chủ sở hữu nghiệp vụ xác nhận.

| Mã | Quy tắc | Dấu hiệu đạt |
|---|---|---|
| `BR-SK01` | Mọi câu trả lời sức khỏe gắn một người cụ thể và một phiên bản câu hỏi | Truy lại được người, câu và bộ nội dung khi xác nhận |
| `BR-SK02` | Chưa trả lời, chưa được hỏi và không áp dụng không bị đổi thành không | Lưu và hiển thị đúng trạng thái, lý do khi có |
| `BR-SK03` | Mỗi câu hỏi áp dụng phạm vi thời gian của đúng phiên bản | Có kiểm thử hai đầu mốc và trường hợp không rõ ngày |
| `BR-SK04` | Câu trả lời có dẫn đến chi tiết cần thiết theo quy tắc của câu | Không chuyển đủ khi nhánh bắt buộc còn thiếu |
| `BR-SK05` | Người nhập và người xác nhận là hai thuộc tính độc lập | Xem được ai làm hành động nào |
| `BR-SK06` | Tài liệu bổ sung phải được đối chiếu trước khi đóng yêu cầu liên quan | Có kết quả kiểm tra và mục đã được giải quyết |
| `BR-SK07` | Cùng tài liệu nộp lại không tạo thêm đợt khám hoặc giao dịch quyền lợi | Giữ dấu vết nộp và liên kết đúng đối tượng |
| `BR-SK08` | Bản đã xác nhận không bị ghi đè bởi chỉnh sửa sau đó | Tái hiện được bản trước và bản cập nhật |
| `BR-SK09` | Thay đổi trước phát hành được đánh giá ảnh hưởng theo quy trình | Quyết định tham chiếu đúng bộ thông tin |
| `BR-SK10` | Phơi nhiễm nghề nghiệp, triệu chứng và kết luận bệnh được lưu riêng theo nguồn | Không tự nâng thành kết luận chuyên môn |
| `BR-SK11` | Hồ sơ đủ hình thức không tự đồng nghĩa chấp thuận hoặc bảo hiểm có hiệu lực | Trạng thái và điều kiện chuyển rõ ràng |
| `BR-SK12` | Quyền lợi phát sinh được xét theo phiên bản hợp đồng áp dụng tại ngày sự kiện | Không chọn theo ngày nhận tài liệu hoặc bản mới nhất mặc định |
| `BR-SK13` | Các yêu cầu độc lập dùng chung hạn mức phải cập nhật nhất quán; yêu cầu trùng không được chi lặp | Theo dõi đúng kỳ, quyền lợi, mức đã dùng và mức còn khả dụng theo sản phẩm |
| `BR-SK14` | Quyền xem thông tin sức khỏe không suy từ việc trả phí hoặc nhận quyền lợi | Có kiểm thử vai trò không được phép |

Các quy tắc phải đi kèm điều kiện và ngoại lệ đủ rõ. Ví dụ, `BR-SK06` không có nghĩa mọi tệp đều phải qua cùng một người hoặc mất cùng một thời gian; nó yêu cầu có tiêu chí hoàn tất có thể kiểm chứng, đúng thẩm quyền và đúng nội dung cần giải quyết.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ có một ô “sức khỏe tốt” | Không thể biết phạm vi đã hỏi và sự kiện nào cần làm rõ | Dùng bộ câu hỏi được phê duyệt và chi tiết có cấu trúc |
| Tự mặc định không khi lưu nháp | Biến thiếu dữ liệu thành xác nhận phủ định | Tách chưa trả lời; kiểm soát riêng khi hoàn tất |
| Chỉ lưu câu trả lời, không lưu phiên bản câu hỏi | Không tái hiện được khách hàng đã được hỏi điều gì | Khóa bộ nội dung khi xác nhận |
| Dùng tên bên mua để gắn mọi tài liệu | Nhầm bệnh sử giữa người mua và người được bảo hiểm | Gắn mã người ở từng câu, đợt và tài liệu |
| Coi nghề văn phòng hiện tại là toàn bộ lịch sử | Mất thông tin nghề trước trong phạm vi cần hỏi | Quản lý các khoảng công việc phù hợp |
| Gắn bệnh nghề nghiệp từ mô tả tiếp xúc | Tự tạo kết luận y khoa không có nguồn | Tách tiếp xúc, triệu chứng và kết luận |
| Đổi “chờ kết quả” thành một bệnh đã xác định | Làm sai mức chắc chắn của dữ liệu | Giữ tình trạng chờ và nguồn; bổ sung khi có tài liệu |
| Đếm số tệp thành số đợt điều trị | Tạo trùng bệnh sử và yêu cầu làm rõ không cần thiết | Mô hình hóa quan hệ tài liệu–lần khám–đợt |
| Đóng yêu cầu ngay sau tải tệp | Tài liệu sai người hoặc thiếu trang vẫn được coi đủ | Chờ đối chiếu nội dung và điều kiện hoàn tất |
| Ghi đè bản khai sau xác nhận | Mất căn cứ của quyết định thẩm định trước | Tạo bản cập nhật, giữ lịch sử và xác nhận tương ứng |
| Coi bất nhất là đủ căn cứ từ chối | Vượt thẩm quyền và bỏ qua bước làm rõ | Ghi vấn đề, nguồn, giải trình và quyết định theo quy trình |
| Dùng phiên bản hợp đồng mới nhất cho mọi sự kiện | Xét sai phạm vi và giới hạn | Chọn phiên bản theo ngày sự kiện và căn cứ áp dụng |
| Đưa bệnh sử chi tiết vào thông báo phổ thông | Lộ dữ liệu cho người không cần biết | Thông báo tối thiểu, dẫn về kênh có quyền truy cập |

## 16. Bài thực hành

Các bài độc lập trừ khi được nêu rõ. Dữ kiện không dùng để tự đưa ra kết luận y khoa hoặc kết luận có hành vi cố ý. Đáp án gợi ý nằm sau phần đề để người học tự đối chiếu.

### Bài 1. Phân loại đúng nguồn thông tin

Một tờ khai nháp ghi: “Tôi từng làm tại xưởng có bụi từ 2024 đến 2026; tháng 11/2026 có ho; đã khám nhưng chưa có kết luận bệnh nghề nghiệp trong tài liệu tôi đang có.”

Yêu cầu:

1. Tách tối thiểu ba nhóm dữ liệu và chỉ ra chủ thể còn phải xác định.
2. Nêu hai kết luận mà hệ thống không được tự tạo.
3. Viết một yêu cầu làm rõ ngắn, không dẫn dắt câu trả lời.

### Bài 2. Kiểm tra phạm vi thời gian

Câu hỏi học tập `Q-X/v1` hỏi các đợt khám trong khoảng 01/07/2025 đến hết 30/06/2028, tính cả hai đầu. Đây là câu hỏi về lần khám đơn lẻ, không phải khoảng điều trị. Người được bảo hiểm khai ba lần ngày 30/06/2025, 01/07/2025 và 30/06/2028; thêm một lần chỉ nhớ “tháng 07/2025”.

Yêu cầu:

1. Phân loại các lần có ngày đầy đủ theo phạm vi câu hỏi.
2. Nêu cách lưu trường hợp chỉ nhớ tháng; có cần tự điền ngày 01 không?
3. Giải thích vì sao một lần ngoài phạm vi câu này không nhất thiết được xóa khỏi hồ sơ.

### Bài 3. Tài liệu bổ sung và trùng

Hồ sơ giả định của người được bảo hiểm `P-03` có yêu cầu `REQ-01`: cần làm rõ thời gian điều trị và tình trạng kết thúc đợt. Nhận ba tệp: `A` là giấy ra viện đúng người, `B` là bản chụp rõ hơn của cùng giấy đã được xác nhận khi đối chiếu, `C` là phiếu khám mang tên một người khác. Tài liệu `A` đã có thời gian điều trị nhưng không có thông tin cần thiết để giải quyết toàn bộ phần tình trạng kết thúc theo yêu cầu đã phê duyệt của bài.

Yêu cầu:

1. Xác định quan hệ giữa `A` và `B`; có tăng số đợt không?
2. Xử lý `C` như thế nào trong phạm vi hồ sơ này?
3. `REQ-01` đã được đóng chưa? Ghi nhận phần hoàn thành và phần còn thiếu ra sao?
4. Nêu một thông báo trạng thái không làm lộ bệnh sử chi tiết.

### Bài 4. Thay đổi trước phát hành

Tờ khai `D/v1` đã được xác nhận ngày 10/05/2028 và đang được đánh giá. Ngày 12/05 người được bảo hiểm nộp thêm thông tin mới phát sinh, cùng một tài liệu được cấp ngày 11/05. Chưa có hợp đồng phát hành. Quy tắc học tập yêu cầu ghi bản cập nhật và đánh giá ảnh hưởng trước khi sử dụng quyết định cuối cùng. Trong cấu hình của bài, người thụ hưởng không có quyền đọc tờ khai hoặc tài liệu y tế, kể cả qua bản xem trước của liên kết.

Yêu cầu:

1. Nêu các mốc thời gian cần giữ và bản nào không được ghi đè.
2. Mô tả đường đi từ tiếp nhận thông tin mới đến bộ hồ sơ dùng cho quyết định.
3. Viết hai tiêu chí Given–When–Then, một cho lịch sử phiên bản và một cho quyền xem thông tin.
4. Chỉ ra hai điều chưa thể kết luận từ dữ kiện.

### Bài 5. Truy vết hợp đồng, hạn mức và yêu cầu gửi lại

Sản phẩm bồi hoàn học tập có hợp đồng `P1` hiệu lực từ 01/01/2028 đến trước 01/07/2028; bản `P2` từ 01/07/2028. Sự kiện ngày 20/06/2028, yêu cầu được nộp ngày 05/07/2028. Theo dữ kiện bài, `P1` có hạn mức chung đúng kỳ là 80 triệu đồng, đã chi 45 triệu và có khoản dành trước hợp lệ 10 triệu cho yêu cầu khác. Yêu cầu mới có chi phí đủ điều kiện giả định 30 triệu, không có khấu trừ hay đồng chi trả và đã đạt mọi điều kiện khác. Chưa có khoản dành trước nào cho chính yêu cầu mới. Ngày 06/07 khách hàng gửi lại đúng yêu cầu đó với tệp rõ hơn; hai lần gửi đã được xác định cùng yêu cầu.

Yêu cầu:

1. Chọn phiên bản để xét sự kiện và giải thích mốc quyết định.
2. Tính mức tối đa có thể dành cho yêu cầu mới theo hạn mức còn lại.
3. Nêu cách xử lý lần gửi lại để không chi hoặc giữ hạn mức hai lần.
4. Đề xuất đầu ra bàn giao gồm ít nhất sáu thông tin đủ để kiểm tra quyết định này.
5. Thiết kế hai tiêu chí Given–When–Then: lần gửi lại không giữ hạn mức lặp, và hai người xử lý không cùng dành trước dựa trên một số dư cũ. Không cần chọn công nghệ; nêu điều kiện cập nhật thành công và việc phải làm khi số dư đã thay đổi.

## 17. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1: Tách lời khai, lịch sử công việc và kết luận có nguồn</summary>

- Tách lịch sử công việc/tiếp xúc trong 2024–2026, triệu chứng tháng 11/2026 và thông tin đã đi khám nhưng chưa có tài liệu kết luận bệnh nghề nghiệp được cung cấp. Xác định mã người được bảo hiểm; không chỉ dựa tài khoản đang nhập.
- Không tự kết luận đã mắc bệnh nghề nghiệp hoặc chắc chắn không có bệnh nghề nghiệp. Không tự quyết định chấp thuận, loại trừ hay chi trả.
- Một yêu cầu phù hợp: “Vui lòng xác nhận thông tin này thuộc người được bảo hiểm nào và bổ sung thời điểm, cơ sở khám cùng tài liệu liên quan mà bạn có theo phạm vi câu hỏi. Nếu chưa có kết luận hoặc không nhớ chính xác, vui lòng ghi rõ.”
- Không yêu cầu người khai tự chẩn đoán hoặc thay đổi câu trả lời để hoàn tất hồ sơ.

</details>

<details>
<summary>Bài 2: Kiểm tra ngày và giữ độ chính xác</summary>

- Ngày 30/06/2025 ngoài phạm vi riêng câu `Q-X/v1`; ngày 01/07/2025 và 30/06/2028 nằm trong phạm vi vì hai đầu đều được tính.
- Lưu “tháng 07/2025” với độ chính xác tháng. Với khoảng hỏi này, toàn bộ tháng 07/2025 nằm trong khoảng, nên có thể phân loại thuộc phạm vi nếu quy tắc cho phép đánh giá ở mức tháng; vẫn không biến nó thành một ngày khám cụ thể.
- Nếu nghiệp vụ yêu cầu ngày cụ thể cho một mục khác thì cần làm rõ riêng. Không tự điền ngày 01 và trình bày như lời khai chính xác.
- Lần ngoài phạm vi câu này có thể được dùng cho câu khác hoặc giữ trong lịch sử có căn cứ; không dùng phạm vi của một câu làm lệnh xóa chung.

</details>

<details>
<summary>Bài 3: Một tài liệu có nhiều bản chụp, một yêu cầu có nhiều nội dung</summary>

- `A` và `B` là hai bản chụp của cùng tài liệu đã được đối chiếu, không tạo thêm đợt. Giữ mối liên hệ, lần nộp và cách chọn bản dễ đọc phục vụ xem xét.
- `C` không được dùng làm bằng chứng sức khỏe của `P-03`. Tách khỏi xem xét hồ sơ, xử lý tài liệu nộp nhầm và quyền truy cập theo quy trình, không sửa tên để khớp.
- `REQ-01` chưa hoàn tất vì chưa giải quyết đủ điều kiện đóng. Có thể ghi “đã làm rõ thời gian điều trị; còn phần tình trạng kết thúc cần bổ sung hoặc xử lý theo cơ chế đã phê duyệt”.
- Thông báo đề xuất: “Hồ sơ P-03 đã nhận tài liệu bổ sung. Còn một nội dung cần làm rõ; vui lòng xem yêu cầu trong kênh hồ sơ bảo mật.” Không đưa tên bệnh hoặc chi tiết điều trị vào thông báo phổ thông.

</details>

<details>
<summary>Bài 4: Tạo bản cập nhật và đánh giá đúng bộ dữ liệu</summary>

- Giữ ngày xác nhận 10/05, ngày cấp tài liệu 11/05, ngày tiếp nhận 12/05 và ngày phát sinh thông tin mới nếu đã xác định. Nếu chưa biết mốc phát sinh, ghi chưa rõ và làm rõ khi cần, không dùng ngày nhận thay thế.
- Không ghi đè `D/v1`. Liên kết thông tin mới vào bản cập nhật, kiểm tra đúng người và nguồn, xác nhận phần thay đổi theo quy trình rồi chuyển đánh giá ảnh hưởng. Bộ hồ sơ và quyết định sau đó phải chỉ rõ bản nào đã được xem xét.
- Tiêu chí phiên bản: Given `D/v1` đã xác nhận, When nhận phần bổ sung, Then xem lại được nguyên `v1` và phần cập nhật với người, thời điểm và căn cứ tương ứng.
- Tiêu chí quyền xem: Given người thụ hưởng không có quyền truy cập tài liệu y tế theo cấu hình đã phê duyệt của tình huống, When mở liên kết tài liệu bổ sung, Then bị từ chối truy cập và không được nhận nội dung qua bản xem trước.
- Chưa thể kết luận bệnh cụ thể, kết quả chấp thuận cuối cùng, phí hoặc thời điểm hiệu lực. Chưa phát hành không đồng nghĩa hồ sơ không cần quản lý lịch sử.

</details>

<details>
<summary>Bài 5: Xét đúng phiên bản và chỉ xử lý một yêu cầu</summary>

- Sự kiện 20/06/2028 thuộc khoảng hiệu lực `P1`; ngày nhận 05/07 không tự chuyển sự kiện sang `P2`.
- Còn khả dụng theo dữ kiện: `80 - 45 - 10 = 25` triệu đồng. Chi phí đủ điều kiện 30 triệu nên mức tối đa của yêu cầu mới là `min(30, 25) = 25` triệu đồng trong giả định mọi điều kiện khác đã đạt.
- Lần gửi lại liên kết về cùng mã yêu cầu; nhận tài liệu rõ hơn như bổ sung, không tạo một giao dịch giữ hoặc chi hạn mức độc lập. Nếu đã dành trước 25 triệu cho yêu cầu này, không dành thêm lần nữa chỉ vì có lần gửi thứ hai.
- Đầu ra nên có: mã hợp đồng, mã người, ngày sự kiện, bản `P1`, kỳ và mã quyền lợi/hạn mức, chi phí đủ điều kiện, số đã chi 45, số dành trước cho yêu cầu khác 10, mức còn 25, mã yêu cầu duy nhất, quan hệ lần gửi lại và căn cứ quyết định. Lưu cả số liệu hạn mức tại thời điểm kiểm tra để có thể đối chiếu các cập nhật sau.
- Tiêu chí gửi lại: Given yêu cầu duy nhất đã được dành trước 25 triệu, When nhận lại đúng yêu cầu với tệp rõ hơn, Then liên kết lần nộp bổ sung và giữ khoản dành trước của yêu cầu ở 25 triệu, không cộng thêm 25 triệu. Nhờ vậy việc truyền lại không trở thành nghiệp vụ quyền lợi mới.
- Tiêu chí cập nhật đồng thời: Given hai người đang xem cùng số dư 25 triệu và cùng phiên bản sổ hạn mức, When người thứ nhất ghi thành công khoản dành trước, Then thao tác của người còn lại chỉ được hoàn tất nếu số dư/phiên bản kiểm tra vẫn còn hợp lệ; nếu đã đổi thì phải đọc lại và tính lại, không ghi tiếp từ số dư cũ. Với chính yêu cầu đã được dành 25 triệu, nhận diện trùng trước khi tạo khoản mới; với yêu cầu khác thật sự, dùng số dư sau cập nhật. Tổng đã chi cộng các khoản dành trước hợp lệ không được vượt 80 triệu theo dữ kiện bài.
- Trong sản phẩm thực tế còn phải dùng đúng cơ chế dành trước, giải phóng, khấu trừ và giới hạn phụ được quy định; không tự mang số liệu bài sang sản phẩm khác.

</details>

## 18. Câu hỏi tự kiểm tra

1. Vì sao người mua bảo hiểm không nhất thiết là chủ thể của câu trả lời sức khỏe?
2. “Chưa có kết quả cuối cùng” khác “không có bệnh” ở điểm nào trong mô hình dữ liệu?
3. Cần giữ thông tin gì để biết một câu trả lời đã được đưa ra cho đúng câu hỏi?
4. Vì sao số tệp đính kèm không thể dùng làm số đợt điều trị?
5. Tài liệu bổ sung đã tải lên có đủ để đóng yêu cầu không? Cần kiểm tra thêm điều gì?
6. Việc chuyển sang nghề văn phòng có tự xóa ý nghĩa của lịch sử công việc trước không?
7. Khi nhận thông tin mới trước phát hành, vì sao không sửa trực tiếp bản đã xác nhận?
8. Tại sao ngày nộp yêu cầu quyền lợi không phải mốc mặc định để chọn phiên bản hợp đồng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Các vai trò có thể do những người khác nhau đảm nhận; từng câu trả lời phải gắn người được bảo hiểm cụ thể và phần xác nhận đúng trách nhiệm.
2. Chưa có kết quả là trạng thái thiếu hoặc chưa chắc chắn của thông tin; phủ định là một câu trả lời có nghĩa riêng trong phạm vi câu hỏi. Không tự chuyển hai trạng thái cho nhau.
3. Mã và phiên bản câu, nguyên văn được hiển thị, hướng dẫn liên quan, phạm vi thời gian, chủ thể, câu trả lời và bằng chứng xác nhận.
4. Một đợt có nhiều tài liệu, một tài liệu có nhiều bản chụp và một tài liệu có thể nhắc nhiều lần khám; cần quan hệ dữ liệu rõ ràng.
5. Cần đúng người, đúng nội dung, đọc được, liên quan phạm vi cần làm rõ và được kiểm tra theo tiêu chí đóng; tải thành công chỉ là tiếp nhận.
6. Không. Lịch sử trước vẫn được giữ và xem xét nếu thuộc phạm vi cần khai; không tự suy ra kết luận sức khỏe hoặc quyết định bảo hiểm từ thay đổi nghề.
7. Phải tái hiện được nội dung trước đó và căn cứ của quyết định; bản cập nhật cần có nguồn, thời điểm, xác nhận và đánh giá ảnh hưởng phù hợp.
8. Phạm vi cần gắn với phiên bản áp dụng tại ngày sự kiện cùng căn cứ hợp đồng; ngày nộp và ngày cấp tài liệu có vai trò riêng.

</details>

## 19. Checklist trước khi bàn giao đặc tả

- [ ] Từng câu trả lời, đợt và tài liệu gắn đúng mã người được bảo hiểm.
- [ ] Phân biệt bên mua, người được bảo hiểm, người thụ hưởng, người nhập và người xác nhận.
- [ ] Bộ câu hỏi và hướng dẫn có phiên bản, phạm vi sản phẩm và điều kiện hiển thị rõ.
- [ ] Khoảng thời gian có quy tắc hai đầu mốc và cách xử lý ngày không đủ chính xác.
- [ ] Không tự đổi chưa trả lời, chưa được hỏi hoặc cần làm rõ thành không.
- [ ] Nhánh chi tiết được mở đúng điều kiện và có tiêu chí đủ riêng.
- [ ] Tách tình trạng hiện tại, lịch sử điều trị, tiếp xúc nghề nghiệp và kết luận có nguồn.
- [ ] Giữ lời khai gốc khi chuẩn hóa thuật ngữ hoặc mã hóa dữ liệu.
- [ ] Đợt, lần khám, tài liệu và lần nộp được mô hình hóa riêng.
- [ ] Tài liệu trùng và tài liệu nộp nhầm có luồng đối chiếu, không tự xóa hoặc gộp sai.
- [ ] Mỗi yêu cầu bổ sung có mục đích, phần đã giải quyết và điều kiện đóng.
- [ ] Xem lại được trọn bộ nội dung đã xác nhận và vai trò của từng người xác nhận.
- [ ] Bản cập nhật không ghi đè bản cũ; có đánh giá ảnh hưởng trước phát hành theo quy tắc.
- [ ] Tách trạng thái tờ khai, bộ hồ sơ thẩm định, quyết định và hiệu lực hợp đồng.
- [ ] Không tự chẩn đoán, tự kết luận cố ý hoặc tự xác nhận quyền lợi từ một điểm bất nhất.
- [ ] Phần xử lý quyền lợi chọn đúng phiên bản tại ngày sự kiện, không mặc định bản mới nhất.
- [ ] Hồ sơ trùng không chi lặp; nhiều yêu cầu thật dùng chung hạn mức được kiểm soát theo sản phẩm.
- [ ] Quyền truy cập và thông báo không làm lộ thông tin sức khỏe vượt phạm vi cần thiết.

## 20. Tài liệu tham khảo

1. [Văn phòng Quốc hội, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu Điều 20–22 cho nghĩa vụ cung cấp và bảo mật thông tin; khi áp dụng thực tế cần kiểm tra văn bản và điều kiện có hiệu lực trong trường hợp liên quan.
2. [Prudential Việt Nam, Tờ khai sức khỏe UW03, V11_07/2024](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/to-khai-suc-khoe.pdf). Tham khảo cấu trúc chủ thể, câu hỏi và chi tiết; tài liệu dành cho các giao dịch được nêu trên biểu mẫu, không thay biểu mẫu tham gia mới hoặc phiên bản đúng của sản phẩm đang triển khai.
3. [ATSDR/CDC, Taking an Exposure History Case Study](https://atsdr.cdc.gov/environmental-medicine/hcp/csemtakinganexposurehistory/index.html). Tham khảo khái niệm lịch sử tiếp xúc trong bối cảnh chuyên môn sức khỏe; không phải hướng dẫn thẩm định hay căn cứ chi trả của sản phẩm bảo hiểm Việt Nam.
