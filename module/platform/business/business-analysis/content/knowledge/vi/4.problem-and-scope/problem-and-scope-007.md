# Xác định công việc trong và ngoài phạm vi cùng các sáng kiến liên quan

Một sáng kiến dễ kéo dài khi mọi nhu cầu xuất hiện trong buổi khảo sát đều được hiểu là công việc phải làm ngay. Ngược lại, nếu chỉ ghi “ngoài phạm vi” rồi bỏ qua, nhóm có thể không nhận ra một dữ liệu hoặc quyết định từ bên ngoài đang chặn kết quả của mình. BA cần làm rõ **phần phải tạo ra, phần chưa cam kết thực hiện và mối giao tiếp vẫn phải quản lý**.

Trong chương Vấn đề và phạm vi của module BUSINESS_ANALYSIS, bài này hướng dẫn xác định ranh giới công việc, liên kết các sáng kiến và xử lý đề nghị phát sinh. Ranh giới rõ giúp khảo sát, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đo giá trị cùng phục vụ đúng kết quả đã thống nhất.

Sau bài học, bạn có thể:

- Phân biệt phạm vi sáng kiến, phạm vi giải pháp, phạm vi phân tích và phạm vi của một đợt.
- Viết nội dung trong và ngoài phạm vi theo kết quả, ranh giới và điều kiện kiểm tra được.
- Xác định giao tiếp, phụ thuộc, phần giao nhau và khoảng trống giữa các sáng kiến.
- Đánh giá một đề nghị mới mà không âm thầm nhận thêm hoặc bỏ qua nhu cầu hợp lệ.

## 1. Phạm vi cần gắn với kết quả

Một danh sách tên tính năng thường chưa đủ trả lời phạm vi. “Quản lý phiếu chi” có thể bao gồm tiếp nhận, kiểm tra, giao duyệt, quyết định, thanh toán, hạch toán hoặc báo cáo. Mỗi người có thể hiểu một phần khác nhau.

Một phát biểu phạm vi nên nêu:

- Mục tiêu và kết quả được hỗ trợ.
- Đối tượng nghiệp vụ, nhóm sử dụng và ranh giới tổ chức nếu có.
- Sự kiện bắt đầu, điểm kết thúc hoặc trách nhiệm đầu ra.
- Khả năng, quy tắc, dữ liệu và tình huống phải được xử lý.
- Phần giao tiếp với bên hoặc sáng kiến khác.
- Các giới hạn của đợt hiện tại và điều chưa được quyết định.

Ví dụ: “Phân tích và đặc tả việc tiếp nhận phiếu đề nghị chi, kiểm tra điều kiện và giao cấp duyệt lần đầu, cùng dữ liệu cần cho nghiệm thu và đo chờ/sai cấp.” Câu này rõ hơn “số hóa chi tiêu”, nhưng vẫn cần bảng chi tiết để biết các trường hợp được bao phủ.

## 2. Phân biệt các lớp phạm vi

| Lớp phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| Phạm vi sáng kiến | Nỗ lực thay đổi đang hướng tới kết quả nào và bao gồm những phần việc gì? | Cải thiện tính đúng thẩm quyền và khả năng theo dõi phiếu chi |
| Phạm vi giải pháp | Giải pháp sẽ cung cấp khả năng nào? | Kiểm tra điều kiện, trả lại hoặc xác định cấp duyệt, ghi nhận sự kiện cần thiết |
| Phạm vi phân tích BA | BA cần tìm hiểu, xác nhận và đặc tả đến đâu? | Quy trình, quy tắc, dữ liệu, giao tiếp, kịch bản nghiệm thu và chỉ số |
| Phạm vi một đợt | Phần nào được thực hiện trong mốc bàn giao cụ thể? | Đợt đầu tập trung tiếp nhận đến giao lần đầu, các phần khác có quyết định riêng |

BA có thể phải tìm hiểu một phần ngoài phạm vi xây dựng để làm rõ giao tiếp. Ví dụ, cần biết thông tin nào được chuyển sang thanh toán sau khi duyệt, dù đợt này chưa đặc tả chức năng thanh toán.

Tìm hiểu không tự đồng nghĩa cam kết triển khai. Ghi một câu hỏi trong biên bản cũng không tự biến nó thành yêu cầu đã được chấp nhận.

## 3. Dùng nhiều chiều để kiểm tra ranh giới

| Chiều phạm vi | Câu hỏi kiểm tra |
|---|---|
| Quy trình | Bắt đầu từ sự kiện nào, kết thúc bằng kết quả nào; nhánh trả lại có được bao gồm không? |
| Đối tượng và dữ liệu | Loại hồ sơ nào, trường dữ liệu nào và nguồn nào cần được làm rõ? |
| Vai trò | Ai tạo, kiểm tra, nhận việc, quyết định và chịu trách nhiệm? |
| Quy tắc | Điều kiện và ngoại lệ nào thuộc phần phải thực hiện? |
| Hệ thống | Phần nào thay đổi; thông tin nào phải trao đổi với hệ thống khác? |
| Nhóm sử dụng | Áp dụng cho bộ phận hoặc loại người dùng nào? |
| Thời gian | Đợt nào, thời điểm hiệu lực nào; lịch sử có phải xử lý lại không? |
| Đo lường | Chỉ số nào cần hỗ trợ; dữ liệu nền và dữ liệu sau thay đổi lấy ở đâu? |

Không cần cố điền một câu trả lời giả cho mọi chiều. Nếu chưa biết, ghi câu hỏi cùng người phụ trách và tác động đến quyết định phạm vi.

### Trong phạm vi không có nghĩa mọi chi tiết đã được chốt

“Kiểm tra chứng từ” có thể thuộc phạm vi nhưng danh mục chứng từ vẫn chưa được cung cấp. Khi đó cần phân tích tiếp và làm rõ điều kiện sẵn sàng. Không được đánh dấu phần này đủ để triển khai chỉ vì đã có tên trong danh sách.

### Ngoài phạm vi không có nghĩa không quan trọng

Một yêu cầu có thể có giá trị nhưng chưa nằm trong đợt này vì cần nguồn lực khác, có phụ thuộc chưa sẵn sàng hoặc thuộc một sáng kiến riêng. Lý do phải đủ rõ để người đọc biết nội dung được hoãn, chuyển nơi khác hay chưa được quyết định.

## 4. Tình huống giả lập: ranh giới cải tiến phiếu đề nghị chi

### 4.1. Quy tắc nghiệp vụ bắt buộc

Dùng đúng các quy tắc sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không vượt qua bước này.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, thuộc trưởng bộ phận.
4. Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20.000.000 đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25.000.000 đồng thiếu chứng từ phải được trả lại, chưa chọn cấp.

Đề bài chưa cho danh mục chứng từ, cách sửa và gửi lại, nguồn xác định người giữ chức danh hoặc cơ chế ủy quyền. BA phải làm rõ những nội dung cần cho phạm vi thực hiện, không tự thêm thành quy tắc đã được xác nhận.

### 4.2. Bảng phạm vi mẫu cho một đợt

Giả sử người có thẩm quyền của bài tập chọn đợt A tập trung tiếp nhận đến giao cấp duyệt lần đầu, cùng dữ liệu để kiểm chứng kết quả. Đây là lựa chọn phạm vi giả lập, không phải quy định áp dụng mọi dự án.

| Nội dung | Cam kết của đợt A | Ranh giới hoặc điều kiện cần nêu |
|---|---|---|
| Kiểm tra số tiền | Thuộc phạm vi | Thực hiện trước chứng từ và chọn cấp; xác định phản hồi cho dữ liệu không hợp lệ |
| Kiểm tra chứng từ | Thuộc phạm vi | Cần danh mục có người sở hữu và cách ghi nhận kết quả đủ/thiếu |
| Trả lại bổ sung | Thuộc phạm vi đối với nhánh chưa đủ hồ sơ | Cần làm rõ thông tin phản hồi; cách gửi lại phải có quyết định nếu đi tiếp vào đợt này |
| Xác định và giao cấp duyệt lần đầu | Thuộc phạm vi | Đúng ngưỡng, điều kiện tiên quyết và nguồn người giữ vai trò |
| Nhật ký phục vụ nghiệm thu và chỉ số | Thuộc phạm vi | Cần mã phiếu, cấp chuẩn/thực tế và mốc thời gian phù hợp |
| Quyết định chấp thuận hoặc từ chối của người duyệt | Chưa thuộc phần xây dựng mới của đợt A trong giả định này | Cần hiểu giao tiếp và nguồn dữ liệu bắt đầu xử lý; không tự bỏ qua phụ thuộc |
| Thanh toán ngân hàng và hạch toán | Ngoài phần xây dựng của đợt A | Ghi đầu mối, thông tin đầu ra liên quan; nếu cần thay đổi phải có đánh giá riêng |
| Quản lý ngân sách hoặc mua sắm | Chưa thuộc phạm vi đã chọn | Không suy ra từ tên phiếu đề nghị chi; ghi nhận nhu cầu nếu phát sinh |
| Xử lý lại toàn bộ phiếu lịch sử | Chưa cam kết | Cần quyết định về chuyển đổi, hiệu lực và dữ liệu trước mốc triển khai nếu có |

Bảng phải được điều chỉnh nếu tổ chức chọn ranh giới khác. Không nên dùng nó như một mẫu chốt sẵn trước khi xác nhận mục tiêu và khả năng vận hành.

### 4.3. Điểm kết thúc quy trình không phải ranh giới của mọi bằng chứng

Nếu đợt A phải đo chờ từ giao đến bắt đầu xử lý, cần lấy được sự kiện “bắt đầu xử lý” dù thao tác nghiệp vụ của người duyệt được hệ thống khác thực hiện. Có thể đây là giao tiếp hoặc phụ thuộc dữ liệu, không nhất thiết phải xây lại chức năng duyệt.

Nếu không có nguồn cung cấp mốc bắt đầu, kế hoạch đo chưa khả thi. BA cần nêu khoảng thiếu và các lựa chọn: bổ sung ghi nhận ở nguồn, thay đổi phạm vi có thẩm quyền hoặc tách việc đo sang điều kiện cụ thể. Không tự đổi cách đo mà giữ cùng tên chỉ số.

## 5. Nhận diện các sáng kiến liên quan

Một sáng kiến có thể liên quan qua mục tiêu, quy trình, dữ liệu, vai trò, hệ thống hoặc thời điểm. Cần dùng các mối quan hệ này để tìm phần giao nhau và phụ thuộc.

### 5.1. Phân loại quan hệ

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Phụ thuộc đầu vào | Cần một kết quả từ sáng kiến khác để thực hiện hoặc kiểm chứng | Cần danh mục người giữ chức danh từ sáng kiến quản lý vai trò |
| Cung cấp đầu ra | Sáng kiến khác dùng kết quả của mình | Nhóm báo cáo sử dụng sự kiện giao và bắt đầu xử lý |
| Phần giao nhau | Hai bên cùng dự kiến tạo hoặc thay đổi một nội dung | Hai nhóm đều định nghĩa trạng thái “chờ bổ sung” |
| Xung đột | Hai quyết định hoặc thay đổi không thể cùng áp dụng như mô tả | Một bên dùng ngưỡng “từ 20 triệu”, bên kia dùng “trên 20 triệu” |
| Cùng mục tiêu, khác phần đóng góp | Không nhất thiết phụ thuộc trực tiếp nhưng cần tránh đo trùng lợi ích | Hướng dẫn hồ sơ và tự động giao đều đóng góp vào cải thiện vận hành |
| Liên quan thời điểm | Chuyển đổi hoặc hiệu lực cần được phối hợp | Nguồn vai trò thay đổi đúng lúc giải pháp mới bắt đầu dùng |

Không coi mọi sáng kiến cùng dùng một hệ thống đều phụ thuộc nhau. Phải nêu nội dung cụ thể, chiều phụ thuộc và hậu quả nếu không sẵn sàng.

### 5.2. Sổ giao tiếp và phụ thuộc

Với mỗi quan hệ, ghi tối thiểu:

- Kết quả hoặc quyết định cần nhận/cung cấp.
- Bên sở hữu, người xác nhận và đầu mối phối hợp.
- Định nghĩa dữ liệu, phạm vi và phiên bản áp dụng.
- Mốc cần sẵn sàng so với kế hoạch.
- Điều kiện chấp nhận và cách kiểm tra giao tiếp.
- Tác động nếu chậm, thiếu hoặc mâu thuẫn.
- Trạng thái cùng hành động tiếp theo.

“Phụ thuộc nhóm khác” chưa đủ để quản lý. Một phụ thuộc dùng được phải nói rõ cần gì, từ ai, khi nào và thế nào là đạt.

### 5.3. Phân định nguồn chính

Khi hai sáng kiến cùng mô tả một nội dung, xác định nơi giữ định nghĩa chính và ai có quyền thay đổi. Các bên có thể tham chiếu cùng nguồn thay vì duy trì hai bản quy tắc rồi cập nhật lệch nhau.

Trách nhiệm phải được xác nhận, không tự phân công cho nhóm vắng mặt. BA có thể lập đề xuất, chỉ ra khoảng trống và điều phối quyết định. Một bảng trách nhiệm đẹp chưa có nghĩa các bên đã chấp nhận.

## 6. Kết nối phạm vi với tiêu chí nghiệm thu và đo giá trị

### 6.1. Kiểm chứng ranh giới bằng tình huống

Dùng các ví dụ để xem mô tả phạm vi có đủ rõ:

| Tình huống | Câu hỏi về phạm vi |
|---|---|
| Số tiền 0 | Ai phản hồi và phiếu có bị chặn trước chọn cấp không? |
| Đủ chứng từ, 19.999.999 đồng | Đợt này có xác định và giao trưởng bộ phận không? |
| Đủ chứng từ, 20.000.000 đồng | Có bằng chứng cấp chuẩn là giám đốc không? |
| 25.000.000 đồng thiếu chứng từ | Có nhánh trả lại trước chọn cấp không? |
| Người duyệt bắt đầu xử lý ở ứng dụng khác | Ai cung cấp mốc thời gian và nó có thuộc giao tiếp cần nghiệm thu không? |
| Phiếu được trả lại rồi gửi lại | Phần nào được xử lý trong đợt này; thông tin còn thiếu cần quyết định ra sao? |

Nếu những câu hỏi này chưa có câu trả lời, tên tính năng chưa đủ để xác định cam kết.

### 6.2. Giữ định nghĩa đo nhất quán

Một định nghĩa làm việc của bài tập:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu được báo riêng tuổi chờ đến thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu tiên; không dùng số dòng lịch sử giao làm số phiếu nếu chưa xử lý đúng đơn vị.

Một sáng kiến khác có thể xây báo cáo, nhưng đợt A vẫn phải làm rõ và cung cấp các sự kiện mà báo cáo cần nếu đó là cam kết đã chọn. Cần thống nhất ai xác nhận công thức, ai bảo đảm nguồn và ai kiểm tra dữ liệu giao tiếp.

Không tính cùng một lợi ích giảm chờ hai lần cho hai sáng kiến nếu không có cách tách đóng góp. Nếu nhiều thay đổi cùng triển khai, kế hoạch đánh giá phải ghi rõ giới hạn quy kết kết quả cho từng phần.

## 7. Xử lý đề nghị ngoài phạm vi hiện tại

Một đề nghị mới có thể cần thiết hoặc cho thấy phạm vi ban đầu thiếu. BA cần đánh giá, không chỉ dựa vào việc nó xuất hiện muộn.

### Luồng xử lý gọn

1. **Làm rõ nhu cầu:** đề nghị giải quyết vấn đề gì, cho ai và với bằng chứng nào?
2. **So với cam kết:** đã được bao phủ, làm rõ chi tiết, sửa thiếu sót hay là khả năng mới?
3. **Đánh giá tác động:** quy trình, quy tắc, dữ liệu, giao tiếp, nghiệm thu, lịch và nguồn lực thay đổi ra sao?
4. **Chuẩn bị lựa chọn:** giữ đợt hiện tại, đổi ưu tiên, tách đợt, điều chỉnh thời hạn hoặc chuyển sang sáng kiến khác.
5. **Xin quyết định đúng thẩm quyền khi cần thay đổi cam kết:** trình nội dung cụ thể và tác động để người quyết định lựa chọn.
6. **Cập nhật và truy vết:** sửa phạm vi, kết quả bàn giao, phụ thuộc và bản ghi quyết định phù hợp.

Làm rõ một ca biên bắt buộc đã nằm trong quy tắc không nhất thiết là thêm phạm vi. Ví dụ, đúng 20 triệu đồng thuộc giám đốc là hệ quả của quy tắc “từ 20 triệu”, không phải tính năng mới. Ngược lại, tích hợp thanh toán ngân hàng bổ sung khả năng và trách nhiệm khác, cần đánh giá riêng.

Không phải mọi thay đổi cần thủ tục giống nhau. Quyền xử lý trong nhóm hoặc cấp quyết định phải theo phân quyền của nhiệm vụ; điều quan trọng là cam kết được cập nhật minh bạch.

## 8. Thực hành: phân loại công việc và quản lý phụ thuộc

### Đề bài

Dùng quy tắc ở phần 4 và giả định phạm vi đợt A đã chọn: tiếp nhận, kiểm tra, trả lại khi thiếu chứng từ, xác định và giao cấp lần đầu, cùng dữ liệu cho nghiệm thu và hai chỉ số. Phần xây dựng mới về quyết định duyệt, thanh toán và hạch toán chưa thuộc đợt A. Chưa có quyết định về cách gửi lại sau bổ sung.

Ba sáng kiến liên quan giả lập:

| Mã | Sáng kiến và thông tin đã cung cấp |
|---|---|
| I-ROLE | Quản lý danh mục người giữ chức danh; dự kiến cung cấp bộ phận, vai trò, người nhận và khoảng hiệu lực. Mốc sẵn sàng và người xác nhận chưa được thống nhất |
| I-DOC | Chuẩn hóa danh mục chứng từ; mới có hai bản hướng dẫn khác nhau, chưa chọn nguồn chính |
| I-BI | Xây báo cáo vận hành; yêu cầu mã phiếu, điều kiện đầu vào, cấp giao đầu tiên, thời điểm giao và bắt đầu xử lý. Chưa xác nhận nguồn mốc bắt đầu |

Nhóm nhận thêm các công việc:

| Mã | Công việc hoặc đề nghị |
|---|---|
| W01 | Kiểm tra số tiền có phần thập phân |
| W02 | Xử lý phiếu đúng 20.000.000 đồng và đủ chứng từ |
| W03 | Chuyển phiếu 25.000.000 đồng thiếu chứng từ thẳng tới giám đốc cho nhanh |
| W04 | Làm rõ dữ liệu nhận người giữ chức danh từ I-ROLE |
| W05 | Xây chức năng chuyển tiền ngân hàng ngay trong đợt A |
| W06 | Xác định nơi phát sinh sự kiện bắt đầu xử lý để cung cấp cho I-BI |
| W07 | Thêm tự động nhắc việc sau hai giờ; chưa có nhu cầu hoặc mức thời gian được xác nhận |
| W08 | Xử lý lại toàn bộ phiếu lịch sử trước khi triển khai |
| W09 | Xác định hành vi khi người đề nghị gửi lại sau bổ sung chứng từ |

Hãy thực hiện:

1. Phân loại W01–W09 thành thuộc cam kết, giao tiếp/phụ thuộc cần làm rõ, trái quy tắc hoặc đề nghị cần quyết định phạm vi. Có thể một việc cần hơn một nhãn.
2. Lập sổ phụ thuộc tối thiểu cho I-ROLE, I-DOC và I-BI.
3. Chỉ ra phần nào có nguy cơ bị hai nhóm làm trùng hoặc không nhóm nào chịu trách nhiệm.
4. Viết một phát biểu phạm vi ngắn cùng ba điều kiện nghiệm thu trọng yếu.
5. Đề xuất cách xử lý W05 mà không mặc định phải nhận vào lịch hiện tại.
6. Giải thích vì sao W02 không phải tính năng mới, còn W09 không thể tự coi đã có đủ chi tiết.

### Tự đối chiếu: phân loại

| Việc | Cách xử lý phù hợp |
|---|---|
| W01 | Thuộc kiểm tra số nguyên dương; giá trị có phần thập phân phải bị chặn, không làm tròn ngầm |
| W02 | Thuộc quy tắc đã cam kết; cấp giám đốc |
| W03 | Trái thứ tự bắt buộc; phải trả lại bổ sung trước chọn cấp |
| W04 | Giao tiếp và phụ thuộc của việc xác định người nhận; cần rõ định nghĩa, hiệu lực và đầu mối |
| W05 | Khả năng mới ngoài phần xây dựng của đợt A; đánh giá nhu cầu, tác động và quyết định |
| W06 | Thuộc việc làm rõ dữ liệu chỉ số; có thể là giao tiếp với nơi thực hiện duyệt, cần xác nhận chủ nguồn |
| W07 | Đề xuất mới hoặc chi tiết mở cần làm rõ nhu cầu, điều kiện và phạm vi; hai giờ chưa phải cam kết |
| W08 | Chưa có cam kết; cần quyết định về dữ liệu lịch sử, hiệu lực và khả năng thực hiện |
| W09 | Câu hỏi ranh giới phải giải quyết; đề bài chưa chọn hành vi và mức thực hiện sau bổ sung |

W09 không nên bị bỏ mặc vì liên quan nhánh trả lại. Cần quyết định cụ thể phần trải nghiệm, dữ liệu và xử lý nào thuộc đợt A, phần nào được bàn giao sang quy trình hiện có. Không tự tạo vòng gửi lại có quy tắc chưa được xác nhận.

### Tự đối chiếu: sổ phụ thuộc

| Sáng kiến | Cần nhận hoặc cung cấp | Điều kiện sẵn sàng cần xác nhận | Tác động nếu thiếu |
|---|---|---|---|
| I-ROLE | Nhận danh mục người giữ vai trò theo bộ phận và hiệu lực | Khóa nhận diện, phạm vi vai trò, nguồn chính, người xác nhận và mốc bàn giao | Biết cấp chuẩn nhưng chưa xác định được người nhận cụ thể |
| I-DOC | Nhận tiêu chí đủ chứng từ và cách tham chiếu phiên bản | Chọn nguồn chính, chủ danh mục, phạm vi áp dụng và cách cập nhật | Chưa thể đặc tả chi tiết hoặc nghiệm thu kiểm tra hồ sơ |
| I-BI | Cung cấp các sự kiện và dữ liệu đã thống nhất; nhận định nghĩa báo cáo | Đúng đơn vị phiếu/lượt, mốc giao và bắt đầu, thời điểm chốt, dữ liệu thiếu và người sở hữu | Không tính được hoặc tính sai hai chỉ số dù chức năng giao đã chạy |

Mốc và người cụ thể chưa được cho, nên phải ghi là cần thống nhất thay vì tự đặt thành cam kết. Một bảng chưa điền người sở hữu là công cụ phát hiện việc cần làm, chưa phải bằng chứng phụ thuộc đã được giải quyết.

Phần có thể trùng là định nghĩa trạng thái, cấp chuẩn hoặc công thức chỉ số nếu cả đợt A và I-BI cùng duy trì riêng. Phần có thể bị bỏ trống là nguồn sự kiện bắt đầu xử lý, vì chức năng quyết định duyệt chưa được xây mới trong A. Cần xác định nguồn và bên cung cấp thay vì giả định I-BI tự có dữ liệu.

### Tự đối chiếu: phạm vi và nghiệm thu

Một phát biểu phạm vi phù hợp là:

> Đợt A phân tích và cung cấp khả năng tiếp nhận, kiểm tra điều kiện, trả lại thiếu chứng từ và giao cấp duyệt lần đầu theo quy tắc đã cho, cùng dữ liệu cần để kiểm chứng và tính chờ/sai cấp. Giao tiếp với danh mục vai trò, danh mục chứng từ và nguồn sự kiện bắt đầu xử lý phải được xác nhận. Thanh toán, hạch toán và xây mới quyết định duyệt cần phạm vi riêng; hành vi gửi lại sau bổ sung còn chờ quyết định.

Ba điều kiện nghiệm thu trọng yếu:

- Số tiền không phải số nguyên dương chưa được chuyển duyệt.
- Phiếu thiếu chứng từ được trả lại trước chọn cấp; phiếu đủ điều kiện đúng 20 triệu đồng thuộc giám đốc.
- Có bằng chứng dữ liệu đúng đơn vị và nguồn để đối chiếu cấp giao đầu tiên, mốc giao và mốc bắt đầu; phần chưa có dữ liệu được báo rõ theo quyết định phạm vi.

Các điều kiện này chưa thay toàn bộ bộ nghiệm thu; chúng kiểm tra các ranh giới quan trọng của bài.

### Tự đối chiếu: xử lý đề nghị thanh toán

Với W05, BA làm rõ vấn đề và giá trị của tích hợp thanh toán, nhận diện thêm đối tác, quy tắc, dữ liệu, trạng thái và trách nhiệm. Sau đó đánh giá ảnh hưởng tới kế hoạch và chuẩn bị lựa chọn: tách đợt, thay ưu tiên khác hoặc điều chỉnh nguồn lực và thời hạn.

Người có quyền quyết định cần xem một đề nghị cụ thể có tác động trước khi thay cam kết. BA không chỉ nói “ngoài phạm vi” rồi bỏ nhu cầu, cũng không tự đưa toàn bộ phần thanh toán vào lịch hiện có.

W02 là ca biên đã bao hàm trong “từ 20 triệu”; việc làm rõ kết quả giúp thực hiện đúng cam kết. W09 liên quan một nhánh đã biết nhưng hành vi sau bổ sung chưa được quy định, nên cần khảo sát và quyết định mức bao phủ thay vì tự cho rằng đã đủ chi tiết.

## 9. Kiểm tra phạm vi trước khi bàn giao

- Có thể nhận biết một công việc thuộc đợt hiện tại bằng kết quả và điều kiện rõ không?
- Điểm bắt đầu, kết thúc, nhánh không đủ điều kiện và dữ liệu cần thiết đã được nêu chưa?
- Các phần chưa cam kết có lý do và hướng xử lý phù hợp không?
- Giao tiếp, phụ thuộc và phần giao nhau đã có đầu mối cùng điều kiện chấp nhận chưa?
- Có khoảng trống trách nhiệm nào đang bị che bởi câu “nhóm khác xử lý” không?
- Bộ nghiệm thu và cách đo có đủ dữ liệu dù một phần chức năng nằm ở sáng kiến khác không?
- Đề nghị mới đã được phân biệt với làm rõ hoặc sửa thiếu sót trong cam kết hiện có chưa?

Phạm vi hữu ích giúp các bên cùng biết phải tạo ra gì, cần phối hợp ở đâu và ai quyết định khi có thay đổi. Nó cần được cập nhật theo hiểu biết và quyết định mới, với ranh giới và phụ thuộc vẫn truy lại được.