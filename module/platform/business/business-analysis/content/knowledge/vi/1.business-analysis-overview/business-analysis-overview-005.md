# Phân biệt vai trò của BA, Product Owner, quản lý dự án và phân tích viên hệ thống

Một nhóm có thể biết rõ phải xây chức năng gì nhưng vẫn bị chậm vì chưa biết ai làm rõ quy tắc, ai quyết định ưu tiên, ai xử lý phụ thuộc và ai xác định cách các hệ thống trao đổi dữ liệu. Bốn vai trò BA, Product Owner, quản lý dự án và phân tích viên hệ thống thường cùng tham gia một thay đổi, nhưng nhìn thay đổi từ các góc khác nhau.

Phân biệt vai trò giúp đưa câu hỏi đến đúng người, làm rõ quyền quyết định và giảm các khoảng trống trách nhiệm. Tên chức danh chưa đủ để xác định thẩm quyền. Trong tổ chức cụ thể, cần kiểm tra người được giao trách nhiệm, phạm vi được ủy quyền và cơ chế xử lý bất đồng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích trọng tâm đóng góp của bốn vai trò bằng một tình huống thực tế.
- Phân biệt người phân tích, người đề xuất, người quyết định và người điều phối thực hiện.
- Xác định câu hỏi cần chuyển đến chủ nghiệp vụ hoặc người có thẩm quyền ngoài bốn vai trò.
- Phối hợp các vai trò khi làm rõ yêu cầu, ưu tiên, thiết kế, nghiệm thu và đánh giá kết quả.
- Nhận diện rủi ro khi một người kiêm nhiều vai trò mà quyền hạn chưa được thống nhất.

## 1. Bốn góc nhìn đối với cùng một thay đổi

| Vai trò | Câu hỏi trọng tâm | Đóng góp điển hình | Điều không thể suy ra chỉ từ tên vai trò |
|---|---|---|---|
| Business Analyst — BA, chuyên viên phân tích nghiệp vụ | Nhu cầu là gì, quy tắc nào phải giữ, thay đổi nào phù hợp và đánh giá bằng cách nào? | Khảo sát, phân tích vấn đề, mô hình quy trình, đặc tả yêu cầu, tiêu chí chấp nhận, hỗ trợ đối chiếu kết quả. | BA được quyền tự ban hành chính sách hoặc phê duyệt mọi yêu cầu. |
| Product Owner — PO | Sản phẩm nên tạo giá trị gì và việc nào nên được ưu tiên? | Làm rõ mục tiêu sản phẩm, sắp thứ tự công việc sản phẩm, cân nhắc giá trị và phản hồi người dùng. | PO có quyền bỏ mọi quy định nghiệp vụ, tự quyết ngân sách hoặc chỉ huy cách làm kỹ thuật. |
| Quản lý dự án — PM | Làm thế nào tổ chức thực hiện thay đổi trong các giới hạn đã thống nhất? | Lập kế hoạch, điều phối nguồn lực và phụ thuộc, quản lý rủi ro, theo dõi tiến độ, đưa vướng mắc đến đúng cấp. | PM được quyền đổi quy tắc nghiệp vụ hoặc thiết kế kỹ thuật chỉ để giữ ngày bàn giao. |
| Phân tích viên hệ thống — System Analyst, SA | Hệ thống phải xử lý dữ liệu, tương tác và ngoại lệ như thế nào để đáp ứng yêu cầu? | Phân tích chức năng hệ thống, luồng dữ liệu, hợp đồng tích hợp, trạng thái, lỗi, yêu cầu kỹ thuật liên quan. | SA được tự quyết mục tiêu kinh doanh hoặc thay đổi ý nghĩa nghiệp vụ của dữ liệu. |

Bảng mô tả trọng tâm phổ biến, không phải một sơ đồ tổ chức bắt buộc. Có nơi BA cũng phân tích API; có nơi SA tham gia khảo sát người dùng; có nơi PO trực tiếp viết yêu cầu. Phần giao nhau không gây vấn đề nếu nhóm vẫn thống nhất ai chịu trách nhiệm và ai có quyền quyết định.

### BA giữ sự rõ ràng của nhu cầu và yêu cầu

BA tìm hiểu điều tổ chức cần đạt, làm rõ sự khác nhau giữa hiện trạng và mong muốn, kiểm tra giả định, rồi diễn đạt yêu cầu để các bên cùng hiểu. BA có thể dùng phỏng vấn, bảng quy tắc, mô hình quy trình, truy vấn SQL hoặc ví dụ nghiệm thu tùy câu hỏi cần giải quyết.

Một đặc tả rõ không chỉ mô tả màn hình. Nó còn thể hiện quy tắc, dữ liệu, trường hợp ngoại lệ, giới hạn phạm vi và cách biết giải pháp đáp ứng nhu cầu. BA hỗ trợ quyết định bằng phân tích; quyền phê duyệt thuộc người hoặc cơ chế đã được giao thẩm quyền.

### PO giữ định hướng giá trị và thứ tự ưu tiên của sản phẩm

PO cân nhắc sản phẩm cần đạt điều gì và công việc nào có giá trị hơn trong bối cảnh hiện tại. Trong nhóm dùng Scrum, PO chịu trách nhiệm tối đa hóa giá trị sản phẩm và quản lý Product Backlog hiệu quả; người khác có thể hỗ trợ công việc này nhưng trách nhiệm của PO vẫn cần rõ.

PO không chỉ nhận yêu cầu rồi chuyển cho nhóm phát triển. PO có thể yêu cầu làm rõ bằng chứng giá trị, thu hẹp phạm vi hoặc thay đổi thứ tự thực hiện. Những quyết định đó vẫn phải tuân thủ chính sách, quyền hạn và ràng buộc mà tổ chức áp dụng.

Không phải mọi dự án đều có PO. Một dự án nội bộ theo mô hình khác có thể giao việc ưu tiên cho chủ sản phẩm, ban điều hành hoặc chủ nghiệp vụ. Không nên tự gắn tên PO cho bất kỳ ai thường xuyên gửi yêu cầu.

### PM giữ khả năng thực hiện và tính minh bạch của kế hoạch

PM quan tâm đến mục tiêu dự án, mốc bàn giao, nguồn lực, chi phí, rủi ro và phụ thuộc. Ví dụ, đặc tả đã rõ nhưng môi trường kiểm thử chưa được cấp, đối tác chưa mở API hoặc người nghiệm thu chưa có lịch thì dự án vẫn có thể chậm. PM giúp nhận diện và điều phối các vướng mắc đó.

PM có thể đề xuất thay đổi phạm vi hoặc lịch, nhưng quyết định cuối cùng phụ thuộc cơ chế quản trị và mức được ủy quyền. Theo dõi tiến độ không thay thế việc xác minh yêu cầu; một công việc được đánh dấu hoàn thành chưa chứng minh nghiệp vụ đã đúng.

### SA nối yêu cầu với hành vi của hệ thống

SA làm rõ hệ thống nào chịu trách nhiệm cho dữ liệu và xử lý nào, trao đổi thông điệp ra sao, phản ứng thế nào khi dữ liệu thiếu, trùng hoặc đến sai thứ tự. SA có thể xác định cấu trúc trường dữ liệu, quy tắc chuyển trạng thái và cách hệ thống phát hiện lỗi.

SA cần hiểu ý nghĩa nghiệp vụ để tránh thiết kế đúng về cấu trúc nhưng sai về hành vi. Tuy nhiên, phương án kiến trúc hoặc triển khai cuối cùng có thể do kiến trúc sư, trưởng nhóm kỹ thuật hoặc nhóm phát triển quyết định theo phân quyền. SA không mặc nhiên là người quyết định toàn bộ công nghệ.

## 2. Đừng nhầm trách nhiệm công việc với quyền quyết định

Với một câu hỏi quan trọng, nên tách bốn việc:

1. **Phân tích:** thu thập dữ kiện, tìm phương án và tác động.
2. **Đề xuất:** đưa ra hướng xử lý kèm lý do.
3. **Quyết định:** chấp thuận lựa chọn trong phạm vi có thẩm quyền.
4. **Thực hiện và kiểm chứng:** triển khai, kiểm tra và theo dõi kết quả.

Một người có thể làm nhiều việc, nhưng không nên ngầm hiểu rằng người viết tài liệu được quyền chấp thuận mọi nội dung trong tài liệu đó.

| Loại quyết định | Người hoặc cơ chế cần xác nhận thẩm quyền | Các vai trò hỗ trợ thường gặp |
|---|---|---|
| Ngưỡng tiền, chứng từ bắt buộc, cấp được phép duyệt. | Chủ quy trình hoặc người có thẩm quyền ban hành chính sách. | BA làm rõ; PO xem tác động sản phẩm; SA đánh giá khả năng thực thi; PM theo dõi tác động kế hoạch. |
| Thứ tự thực hiện các khả năng của sản phẩm. | PO hoặc cơ chế quản trị sản phẩm được giao quyền. | BA cung cấp phân tích giá trị; SA nêu phụ thuộc kỹ thuật; PM cung cấp giới hạn nguồn lực và lịch. |
| Điều chỉnh cam kết mốc bàn giao hoặc ngân sách dự án. | PM trong phạm vi ủy quyền, hoặc nhà tài trợ/ban quản trị theo mức thay đổi. | PO và BA làm rõ tác động phạm vi; SA và nhóm phát triển cung cấp ước lượng, phụ thuộc. |
| Cách tích hợp và xử lý lỗi giữa các hệ thống. | Vai trò kỹ thuật được giao quyền theo tổ chức. | SA phân tích phương án; BA xác minh ý nghĩa nghiệp vụ; PO cân nhắc ưu tiên; PM điều phối phụ thuộc. |
| Chấp nhận kết quả nghiệm thu nghiệp vụ. | Người đại diện nghiệp vụ được chỉ định trong kế hoạch nghiệm thu. | BA chuẩn bị tiêu chí và bằng chứng; các vai trò khác xử lý sai lệch thuộc phạm vi mình. |

Bảng là ví dụ để nhóm thảo luận phân quyền, không tự động cấp quyền cho chức danh nào. Nếu dùng ma trận RACI, cần viết rõ từng hoạt động hoặc quyết định trước khi gán người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người được thông báo. Việc điền chữ cái vào bảng không thay thế trao đổi về quyền hạn thực tế.

Câu hỏi hữu ích trong cuộc họp là: “Ai xác nhận nội dung này, người đó dựa trên quyền hạn nào và quyết định sẽ được ghi nhận ở đâu?”. Câu hỏi “việc này có phải việc của BA không?” thường chưa đủ để giải quyết vấn đề.

## 3. Cùng phân tích tình huống duyệt phiếu

Dữ liệu dưới đây là giả lập, dùng để minh họa phối hợp vai trò. Số tiền tính bằng đồng Việt Nam.

- Trước tiên kiểm tra số tiền là **số nguyên dương**.
- Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
- Nếu số tiền hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng**, trưởng bộ phận duyệt.
- Nếu số tiền hợp lệ, đủ chứng từ và **từ 20.000.000 đồng**, giám đốc duyệt.
- Đo thời gian chờ và tỷ lệ sai cấp để đánh giá thay đổi.

“Chuyển đến cấp duyệt” không có nghĩa là “tự động chấp thuận khoản chi”. Đây là hai hành vi khác nhau và phải được diễn đạt rõ ngay khi thống nhất phạm vi.

### 3.1. Khi nhận câu nói “hãy tự động hóa duyệt phiếu”

**BA** làm rõ người sử dụng đang gặp vấn đề gì, cách tiếp nhận hiện tại, chứng từ nào cần có, quy tắc ở ranh giới 20 triệu đồng và tiêu chí xác định phiếu bị phân sai. BA ghi các điểm chưa có thẩm quyền xác nhận thay vì tự điền chính sách.

**PO** xác định mục tiêu cải tiến và thứ tự ưu tiên. Nếu nhóm chỉ có nguồn lực cho một phần, PO cân nhắc khả năng nào cần trước và kiểm tra phần được đưa vào sử dụng có tạo thành một luồng nghiệp vụ trọn vẹn hay không.

**PM** xác định các đầu việc và phụ thuộc: thời gian chủ quy trình xác nhận quy tắc, lịch nhóm phát triển, môi trường kiểm thử, dữ liệu giả lập và người tham gia nghiệm thu. PM theo dõi rủi ro nếu một phụ thuộc chưa được giải quyết.

**SA** phân tích các trường đầu vào, nơi thực thi kiểm tra, dữ liệu chứng từ, kết quả phân luồng, cách lưu dấu vết và dữ liệu sự kiện để đo thời gian. SA cần bảo đảm hành vi đúng cả khi dữ liệu được gửi qua API, không chỉ khi nhập trên giao diện.

**Chủ quy trình** xác nhận ý nghĩa và thẩm quyền của các quy tắc. Nhóm phát triển thực hiện giải pháp; người kiểm thử kiểm tra các trường hợp; người dùng nghiệp vụ tham gia nghiệm thu theo phân công. Bốn vai trò trong bài không bao trùm mọi trách nhiệm của toàn bộ nhóm.

### 3.2. Khi gặp tình huống biên

| Tình huống | Nội dung BA cần làm rõ | Nội dung SA cần phân tích | Điều PO và PM cần cân nhắc |
|---|---|---|---|
| Số tiền bằng 0 hoặc có phần lẻ. | Đây là đầu vào không hợp lệ vì không phải số nguyên dương. Không tự làm tròn để cho qua. | Biểu diễn dữ liệu, kiểm tra ở nơi nhận yêu cầu, phản hồi lỗi và ngăn luồng đi tiếp. | Kiểm tra đầu vào là điều kiện của luồng được phát hành; kế hoạch phải bao gồm kiểm tra trường hợp lỗi. |
| Phiếu 25 triệu đồng thiếu chứng từ. | Phải trả lại bổ sung trước khi chọn cấp, dù số tiền thuộc ngưỡng giám đốc. | Trạng thái trả lại, dữ liệu chứng từ và điều kiện ngăn phát sinh phân công duyệt. | Không bỏ bước chứng từ để trình diễn luồng nhanh hơn; điều chỉnh phạm vi hoặc lịch qua đúng thẩm quyền nếu cần. |
| Phiếu đúng 20 triệu đồng, đủ chứng từ. | Thuộc giám đốc; cách diễn đạt là “từ 20 triệu”. | Điều kiện so sánh và kiểm tra hai giá trị sát ranh giới. | Bảo đảm tiêu chí chấp nhận phản ánh quy tắc, không chỉ minh họa trường hợp phổ biến. |
| Phiếu đúng cấp nhưng chờ quá lâu. | Làm rõ chậm ở đâu và cách định nghĩa thời gian chờ. | Dữ liệu thời điểm, trạng thái và khả năng theo dõi hàng đợi. | PO xem ưu tiên cải tiến tiếp theo; PM điều phối giải quyết phụ thuộc hoặc nguồn lực trong phạm vi dự án. |

Nếu SA phát hiện biểu mẫu đang cho phép số tiền thập phân, SA có thể đề xuất cách chặn dữ liệu. Việc xác định phần lẻ là không hợp lệ xuất phát từ quy tắc nghiệp vụ đã cho, không phải sở thích kỹ thuật. Nếu PO đề xuất đổi ngưỡng tiền, đó là đề nghị thay đổi chính sách cần đúng người xác nhận, không chỉ là thao tác sắp lại backlog.

### 3.3. Khi cần đo kết quả sau triển khai

Nhóm thống nhất trước cách đo, chẳng hạn:

```text
Thời gian chờ tại cấp duyệt =
    Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi duyệt

Tỷ lệ sai cấp =
    Số phiếu đủ điều kiện được phân lần đầu sai cấp
    / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
    × 100%
```

Phiếu đủ điều kiện phải có số tiền nguyên dương và đủ chứng từ. Nếu mẫu số bằng 0 thì chỉ số tỷ lệ chưa xác định. Phiếu bị phân sai rồi sửa lại vẫn được tính sai ở lần phân đầu tiên. Phiếu thiếu chứng từ lọt vào hàng duyệt là lỗi kiểm soát đầu vào cần theo dõi riêng.

- BA làm rõ định nghĩa, phạm vi, kỳ đo và cách giải thích kết quả với nghiệp vụ.
- SA xác định sự kiện, khóa liên kết phiếu, trường thời gian và cách phát hiện dữ liệu đo bị thiếu.
- PO dùng kết quả để đánh giá giá trị và quyết định ưu tiên cải tiến sản phẩm tiếp theo.
- PM theo dõi việc chuẩn bị và bàn giao khả năng đo lường; trách nhiệm vận hành sau dự án phải được giao rõ cho đơn vị tiếp nhận.

Không gọi “thời điểm có quyết định trừ thời điểm giao phiếu” là thời gian chờ nếu chưa tách phần xử lý. Với phiếu chưa bắt đầu được xem xét, cần báo riêng số lượng và tuổi hàng chờ, không gán thời gian chờ bằng 0. Khi đánh giá, phải xem cả khối lượng phiếu và năng lực người duyệt; việc triển khai chức năng không tự chứng minh thời gian chờ đã giảm.

## 4. BA và SA gặp nhau ở đâu?

BA thường làm rõ ý nghĩa nghiệp vụ; SA thường làm rõ cách hệ thống thể hiện và bảo vệ ý nghĩa đó. Hai người cần trao đổi trực tiếp ở các điểm như định danh giao dịch, chuyển trạng thái, lỗi tích hợp và đối soát.

### Ví dụ độc lập: hoàn tiền bị gửi trùng

Một đơn hàng có giá trị **900.000 đồng**. Có hai yêu cầu hoàn tiền hợp lệ:

| Mã yêu cầu nghiệp vụ | Số tiền | Tình trạng gửi |
|---|---:|---|
| R01 | 300.000 đồng | Gửi một lần. |
| R02 | 200.000 đồng | Gửi hai lần do yêu cầu thứ hai bị gửi trùng. |

Hai lần gửi R02 cùng đại diện cho **một** yêu cầu hoàn tiền. Giả sử cả R01 và R02 được thực hiện thành công, tổng tiền hoàn đúng là 500.000 đồng; phần giá trị đơn hàng chưa hoàn là 400.000 đồng. Không cộng hai lần 200.000 đồng chỉ vì hệ thống nhận hai thông điệp.

**BA** cần xác nhận hai lần gửi là cùng một yêu cầu, tổng tiền hoàn hợp lệ là bao nhiêu, khi nào coi là hoàn thành và người vận hành đối chiếu bằng bằng chứng nào. BA diễn đạt tiêu chí: gửi lại R02 không tạo thêm khoản hoàn.

**SA** phân tích cách truyền và lưu mã yêu cầu, cơ chế nhận diện yêu cầu đã xử lý, xử lý hai bản gửi đến gần như đồng thời, và cách tra cứu kết quả nếu bên gọi không nhận được phản hồi. Chỉ kiểm tra mã trên giao diện không bảo đảm an toàn cho các lần gửi qua API.

**PO** cân nhắc ưu tiên sửa lỗi theo tác động sản phẩm và khách hàng; **PM** điều phối phụ thuộc với hệ thống thanh toán, môi trường thử và lịch đối soát. Người phụ trách tài chính hoặc thanh toán xác nhận nghiệp vụ trong phạm vi được giao.

BA không cần thiết kế chi tiết khóa cơ sở dữ liệu để đưa ra yêu cầu không hoàn trùng. SA cũng không được thay yêu cầu đó bằng giả định “mỗi lần nhận thông điệp là một lần hoàn mới”.

### Ví dụ độc lập: sự kiện API giao hàng

Với một mã vận đơn, các sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Dữ liệu đối soát trong tình huống này dùng **mã vận đơn và mã sự kiện** để nhận diện bản ghi.

BA làm rõ ý nghĩa sự kiện, cách xác nhận trạng thái giao hàng và hành vi nghiệp vụ khi chưa đủ bằng chứng. SA phân tích cách nhận diện trùng theo cặp mã, giữ thời điểm sự kiện xảy ra tách khỏi thời điểm nhận, phát hiện trạng thái bất thường và đối soát dữ liệu bị thiếu. Không cập nhật trạng thái chỉ theo thứ tự thông điệp đến, cũng không tự bịa sự kiện bị thất lạc để hoàn tất luồng.

PO quyết định ưu tiên khả năng hiển thị và xử lý ngoại lệ dựa trên giá trị; PM điều phối trách nhiệm với đơn vị vận chuyển và các nhóm tích hợp. Ai có quyền sửa trạng thái nghiệp vụ vẫn cần được quy định riêng. Hai ví dụ ở mục này là hai bối cảnh độc lập, không cộng dữ liệu hoặc chỉ số của chúng vào bài duyệt phiếu.

## 5. Phối hợp bằng bằng chứng và quyết định được ghi nhận

Không nhất thiết mỗi vai trò phải có một tài liệu riêng. Một yêu cầu có thể được cùng chỉnh sửa, nhưng nhóm cần biết nội dung nào đã được xác nhận và nội dung nào còn là giả định.

Một bản ghi làm việc gọn có thể gồm:

```text
Vấn đề cần giải quyết:
Quy tắc hoặc dữ kiện đang áp dụng:
Điểm chưa rõ:
Các phương án và tác động:
Người có quyền quyết định:
Quyết định, lý do và ngày hiệu lực:
Yêu cầu, tiêu chí chấp nhận cần cập nhật:
Người thực hiện và phụ thuộc:
Cách đo kết quả sau sử dụng:
```

Ví dụ, nếu chủ quy trình xác nhận ngưỡng là “từ 20 triệu đồng”, BA cập nhật cách diễn đạt và ví dụ nghiệm thu; SA cập nhật điều kiện hệ thống; PO kiểm tra ảnh hưởng đến công việc sản phẩm; PM điều chỉnh kế hoạch nếu thay đổi tác động lịch. Không để một quyết định nằm trong tin nhắn mà chỉ một thành viên biết.

Nhóm cũng cần thống nhất cách xử lý bất đồng:

1. Nêu rõ bất đồng thuộc nghiệp vụ, giá trị, kế hoạch hay kỹ thuật.
2. Đưa dữ kiện và tác động của từng lựa chọn.
3. Chuyển đến đúng người được giao quyền, thay vì mặc định người có chức danh cao nhất trong cuộc họp quyết định.
4. Ghi quyết định, cập nhật nội dung liên quan và kiểm tra tác động đến nghiệm thu.

Khi chưa có quyết định về một thay đổi chính sách, không âm thầm sửa đặc tả để kịp tiến độ. PM có thể đưa rủi ro đến cấp phù hợp; PO có thể sắp lại công việc còn làm được; BA và SA tiếp tục làm rõ những phần không phụ thuộc quyết định đó.

## 6. Một người kiêm nhiều vai trò cần làm gì?

Một người vừa là BA vừa là PO có thể hiểu nhu cầu và sắp ưu tiên nhanh hơn. Tuy nhiên, người đó cũng có thể ưu tiên giải pháp mình vừa phân tích mà chưa kiểm tra đủ lựa chọn. Một người vừa là PM vừa là BA có thể hiểu tác động yêu cầu đến lịch, nhưng dễ giảm phạm vi phân tích để giữ mốc bàn giao.

Để làm việc rõ ràng khi kiêm nhiệm:

- Nói rõ đang phân tích một phương án hay đang quyết định trong quyền hạn được giao.
- Ghi giả định và bằng chứng, kể cả khi người viết và người quyết định là cùng một người.
- Nhờ đúng bên xác nhận quy tắc nghiệp vụ và các giới hạn không thuộc quyền mình.
- Dành thời gian cho từng trách nhiệm; việc kiêm nhiệm không làm khối lượng công việc tự giảm.
- Kiểm tra độc lập các điểm rủi ro cao theo cơ chế của tổ chức, chẳng hạn hoàn tiền, thẩm quyền duyệt và đối soát.

Không cần tạo thêm chức danh chỉ để đủ bốn cột. Cần bảo đảm bốn nhóm câu hỏi đã có người xử lý và quyết định không bị bỏ trống.

## 7. Bài thực hành: chia trách nhiệm mà vẫn giữ một luồng thống nhất

### Đề bài

Một nhóm có Lan là BA, Minh là PO, Hà là PM, Quang là SA. Chị Thu là chủ quy trình duyệt phiếu, được giao quyền xác nhận chính sách. Quyền về ngân sách và cam kết dự án thuộc cơ chế quản trị riêng; không mặc định tất cả thuộc Hà. Nhóm phát triển và người kiểm thử tham gia thực hiện, kiểm tra theo phân công.

Áp dụng nguyên vẹn quy tắc duyệt phiếu ở mục 3. Nhóm gặp các tình huống:

1. Có phiếu **20.000.000 đồng, đủ chứng từ**, nhưng hướng dẫn nháp ghi “trên 20 triệu đồng mới gửi giám đốc”.
2. Minh muốn đưa vào bản dùng thử việc chuyển phiếu **25.000.000 đồng thiếu chứng từ** đến giám đốc để tiết kiệm một bước.
3. Môi trường tích hợp chưa sẵn sàng; mốc trình diễn dự kiến còn ba ngày.
4. Chưa có thời điểm bắt đầu xem xét trong nhật ký, nhưng báo cáo đã đặt tên cột là “thời gian chờ”.
5. Ở một luồng thanh toán độc lập, đơn hàng **900.000 đồng** được hoàn R01 **300.000 đồng**, R02 **200.000 đồng**, trong đó R02 gửi trùng một lần. Một lập trình viên đề xuất cộng tất cả ba thông điệp.

Trả lời:

- Với mỗi tình huống, ai nên chủ động phân tích, ai cần phối hợp và ai có quyền xác nhận quyết định liên quan?
- Nội dung nào là quy tắc nghiệp vụ, nội dung nào là lựa chọn sản phẩm, nội dung nào là vấn đề kế hoạch hoặc hệ thống?
- Viết một tiêu chí chấp nhận cho tình huống 1, một tiêu chí cho tình huống 2 và một tiêu chí cho tình huống 5.
- Nêu hai việc cần làm để không dùng số liệu đo sai đánh giá giá trị sau thay đổi.

Hãy lập câu trả lời trước khi đọc phần đối chiếu.

### Tự đối chiếu

**Tình huống 1 — Sai cách diễn đạt điều kiện biên**

Lan chủ động chỉ ra mâu thuẫn và dùng phiếu đúng 20 triệu đồng để làm rõ. Chị Thu xác nhận chính sách trong quyền hạn được giao. Quang kiểm tra điều kiện xử lý; Minh và Hà xem tác động đến phạm vi, ưu tiên và kế hoạch nếu có.

Trong dữ kiện bài học, đáp án đúng đã rõ: từ 20 triệu đồng là giám đốc. Không lấy văn bản nháp để thay thế quy tắc. Tiêu chí chấp nhận có thể viết: “Với phiếu số tiền nguyên dương đúng 20.000.000 đồng và đủ chứng từ, khi phân cấp lần đầu, hệ thống chuyển đến giám đốc”.

**Tình huống 2 — Đề xuất sản phẩm tác động chính sách**

Minh có thể đề xuất một phương án, nhưng quyền ưu tiên sản phẩm không cho phép tự bỏ điều kiện chứng từ. Lan làm rõ tác động; chị Thu là người có quyền xem xét đề nghị thay đổi chính sách trong tình huống này. Quang phân tích tác động hệ thống; Hà điều phối tác động kế hoạch.

Theo quy tắc hiện hành của đề bài, phiếu phải được trả lại để bổ sung trước khi chọn cấp. Tiêu chí: “Với phiếu 25.000.000 đồng thiếu chứng từ, hệ thống trả lại để bổ sung và không phát sinh phân công cho cấp duyệt”. Không chuyển giám đốc trước rồi mới yêu cầu bổ sung.

**Tình huống 3 — Phụ thuộc và khả năng thực hiện**

Hà chủ động xác định chủ sở hữu môi trường, thời điểm có thể cung cấp và các lựa chọn kế hoạch. Quang cùng nhóm kỹ thuật làm rõ phần nào đang bị chặn; Lan xác định ảnh hưởng đến bằng chứng nghiệp vụ; Minh xem có thể thay đổi phạm vi trình diễn thế nào mà vẫn có ý nghĩa.

Nếu vượt quyền điều chỉnh của Hà, phải đưa lựa chọn và tác động đến đúng cấp quyết định. Mô phỏng tích hợp có thể phục vụ trình diễn nếu được ghi rõ giới hạn; không dùng kết quả mô phỏng để khẳng định tích hợp thật đã nghiệm thu.

**Tình huống 4 — Định nghĩa đo lường và dữ liệu chưa phù hợp**

Lan cùng nghiệp vụ thống nhất “chờ” bắt đầu và kết thúc ở đâu. Quang xác định sự kiện cần bổ sung, cách liên kết đúng phiếu và chất lượng thời gian. Minh xem khả năng đo có cần ưu tiên trước đợt đánh giá giá trị; Hà đưa đầu việc và phụ thuộc vào kế hoạch.

Hai việc cần làm là kiểm tra nguồn dữ liệu cho đúng hai mốc đo và công bố cách xử lý phiếu chưa bắt đầu được xem xét. Đồng thời cần xác định mẫu số tỷ lệ sai cấp chỉ gồm phiếu đủ điều kiện đã được phân lần đầu, không trộn phiếu không hợp lệ hoặc thiếu chứng từ.

**Tình huống 5 — Định danh nghiệp vụ và xử lý gửi trùng**

Lan làm rõ R02 gửi lại vẫn là cùng một yêu cầu hoàn. Quang cùng nhóm phát triển phân tích cơ chế chống thực hiện trùng và kiểm tra cả trường hợp gửi đồng thời. Người phụ trách nghiệp vụ thanh toán được chỉ định xác nhận quy tắc; Minh ưu tiên xử lý theo tác động và Hà điều phối phụ thuộc.

Tiêu chí: “Sau khi R01 300.000 đồng và R02 200.000 đồng thực hiện thành công, gửi lại R02 không tạo thêm khoản hoàn; tổng tiền hoàn là 500.000 đồng và phần giá trị đơn hàng chưa hoàn là 400.000 đồng”. Kết quả 700.000 đồng hoàn, còn 200.000 đồng là đã tính trùng R02.

Việc phối hợp đạt yêu cầu khi nhóm vừa xác định đúng hành vi, vừa chỉ rõ ai có quyền xác nhận và bằng chứng nào cần có. Một bảng phân công đẹp nhưng để lọt quy tắc sai, phép đo sai hoặc trách nhiệm chưa có người nhận vẫn chưa giải quyết được vấn đề.