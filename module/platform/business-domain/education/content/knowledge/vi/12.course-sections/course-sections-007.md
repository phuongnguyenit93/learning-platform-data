# Phân bổ chỗ theo nhóm đối tượng được ưu tiên

> **Trọng tâm bài học:** Phân tích cách dành chỉ tiêu, xét hàng chờ và giải phóng chỗ của lớp học phần theo nhóm ưu tiên tại một cơ sở đào tạo cụ thể. **Nguyên tắc cốt lõi:** Ưu tiên không thay thế điều kiện được học; mọi quyết định phải dùng đúng chương trình áp dụng cho khóa, phiên bản chính sách và tổng chỗ đã xác nhận cộng chỗ đang giữ.

## Mục tiêu học tập

- Phân biệt mở quyền sớm, xếp thứ tự xét, chỉ tiêu dành riêng và quyền giữ chỗ cho cá nhân.
- Xác định nhóm hiệu lực bằng căn cứ học vụ, chương trình áp dụng và thời điểm hiệu lực của quyết định.
- Tính chỗ chưa bị chiếm và chỗ được phép cấp cho từng nhóm trước, sau mốc giải phóng.
- Thiết kế luồng xét hàng chờ bảo đảm đúng thứ tự, không cấp trùng và không trả một chỗ hai lần.
- Kiểm chứng các nhánh trùng lịch, học lại, phúc khảo, công nhận tín chỉ và tranh suất cuối bằng kết quả nghiệp vụ cụ thể.

## 1. Phân bổ chỗ giải quyết vấn đề gì?

Khi một lớp học phần không đủ chỗ cho tất cả người muốn học, cơ sở đào tạo phải quyết định **ai được tham gia xét chỗ, ai được xét trước, bao nhiêu chỗ được dành cho từng nhóm và khi nào chỗ chưa dùng được chuyển cho người khác**.

Đây không chỉ là việc thêm nhãn “ưu tiên” vào hồ sơ sinh viên. Một chính sách có thể hợp lý trên giấy nhưng tạo ra lớp còn trống trong khi hàng chờ rất dài; hoặc cấp cùng một chỗ cuối cho hai người khi đăng ký đồng thời. Sai sót còn có thể làm sinh viên sắp tốt nghiệp không học được môn bắt buộc, hoặc cho người chưa đủ điều kiện học vụ chiếm chỗ của người đủ điều kiện.

Phân tích nghiệp vụ cần trả lời được ba câu hỏi độc lập:

1. **Đủ điều kiện học không?** Kiểm tra chương trình áp dụng, điều kiện tiên quyết, lịch học và các hạn chế được chính sách quy định.
2. **Thuộc nhóm phân bổ nào?** Xác định bằng bằng chứng có hiệu lực, không chỉ từ lời khai hoặc năm nhập học.
3. **Hiện có chỗ được phép cấp cho nhóm đó không?** Xét sức chứa, chỉ tiêu nhóm, thời điểm mở quyền và các chỗ đang được giữ.

Ưu tiên chỉ ảnh hưởng câu hỏi thứ hai và thứ ba. Nó không mặc nhiên miễn các điều kiện ở câu hỏi thứ nhất.

Sau bài này, người học cần mô tả được một cơ chế phân bổ chỗ có thể kiểm chứng: không vượt sức chứa, không tính một người hai lần, xử lý được danh sách chờ và giải thích được từng quyết định cấp hoặc từ chối chỗ.

## 2. Xác định đúng đối tượng được phân bổ

| Khái niệm | Ý nghĩa trong bài toán | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị học thuật, có mã, số tín chỉ và yêu cầu trong chương trình | Một học phần có thể mở nhiều lớp học phần |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có lịch, giảng viên và sức chứa | Chỉ tiêu của lớp này không tự động dùng cho lớp khác |
| Kỳ học | Khoảng thời gian tổ chức đào tạo và đăng ký theo lịch của cơ sở | Đợt đăng ký trong kỳ không phải một kỳ học mới |
| Chương trình áp dụng cho khóa | Căn cứ xác định môn bắt buộc, tiên quyết, tương đương và yêu cầu hoàn thành của người học | Cùng mã học phần không bảo đảm mọi khóa có cùng điều kiện |
| Lần đăng ký | Bản ghi nghiệp vụ của một yêu cầu đăng ký, có mã và lịch sử trạng thái | Gửi lại cùng yêu cầu do mất mạng không tạo thêm quyền chiếm chỗ |
| Lần học lại | Việc học lại theo điều kiện và cách tính của chính sách học vụ áp dụng | Không đồng nhất với mọi lần đăng ký bị hủy hoặc gửi lại |
| Lần thi | Một cơ hội dự thi được tổ chức, gắn với quy định thi và đánh giá | Đăng ký thi lại không mặc nhiên là đăng ký học lại hoặc được chiếm chỗ học |

Một người có thể có nhiều lần đăng ký trong lịch sử nhưng tại một thời điểm chỉ được chiếm số chỗ mà chính sách cho phép. Với mô hình mỗi sinh viên học một lớp cho một học phần trong kỳ, một lần đăng ký còn hiệu lực chỉ chiếm **một chỗ**, dù người đó thuộc nhiều nhóm ưu tiên.

Nếu học phần có lớp lý thuyết kèm nhóm thực hành bắt buộc, cần chỉ rõ đơn vị cấp chỗ: cấp cả tổ hợp hay cấp từng thành phần. Không được báo đăng ký thành công khi đã cấp chỗ lý thuyết nhưng không còn nhóm thực hành phù hợp. Tương tự, hai mã lớp dùng chung một phòng hoặc cùng một lớp giảng dạy phải tham chiếu đúng quỹ sức chứa chung, không tạo hai sức chứa độc lập trên giao diện.

## 3. Phân biệt các cách ưu tiên

Không nên dùng chung từ “ưu tiên” cho những cơ chế có kết quả khác nhau.

| Cơ chế | Cách vận hành | Hệ quả cần làm rõ |
|---|---|---|
| Mở quyền đăng ký sớm | Nhóm ưu tiên được gửi yêu cầu trước nhóm khác | Không bảo đảm có chỗ khi cửa sổ của họ kết thúc |
| Xếp thứ tự xét | Khi xét các yêu cầu đang chờ, nhóm cao hơn được xét trước | Có thể làm nhóm thấp phải chờ lâu; phải xác định cách xử lý yêu cầu đã được xác nhận |
| Giữ chỉ tiêu theo nhóm | Một phần sức chứa được dành riêng cho một nhóm trong một khoảng thời gian | Có thể còn chỗ dành riêng nhưng người nhóm khác chưa được lấy |
| Chỉ tiêu tối thiểu được bảo vệ | Chính sách bảo vệ một mức chỗ cho nhóm, phần vượt mức có thể lấy từ quỹ chung | Không đồng nghĩa giới hạn tổng số người của nhóm bằng mức bảo vệ |
| Giới hạn tối đa theo nhóm | Nhóm không được chiếm quá một mức đã quy định | Khác với mức tối thiểu dành riêng; có thể ngăn sử dụng chỗ dù lớp còn trống |
| Quỹ chung sau mốc giải phóng | Chỗ dành riêng chưa dùng được mở cho các đối tượng đủ điều kiện | Phải nêu cách gộp hàng chờ, thứ tự xét và nguồn chỗ khi có người hủy |

Có thể kết hợp các cơ chế, nhưng phải xác định rõ thứ tự áp dụng. Ví dụ, nếu nhóm sắp tốt nghiệp vừa được đăng ký sớm vừa có chỉ tiêu riêng, cần biết họ có được dùng quỹ chung khi chỉ tiêu riêng hết hay không.

**Giữ chỗ cho nhóm** và **giữ chỗ cho một người** cũng khác nhau:

- Giữ cho nhóm: chưa có người cụ thể chiếm chỗ; người ngoài nhóm có thể chưa được phép lấy.
- Giữ cho người: đã có một lời mời hoặc thao tác đăng ký giữ một chỗ cho người cụ thể đến hạn xác nhận. Chỗ này phải được tính vào sức chứa đang sử dụng.

Không mô tả “ưu tiên tuyệt đối” nếu thực tế chỉ là ưu tiên một khung giờ. Cũng không diễn giải “dành 10 chỗ” thành “chắc chắn 10 sinh viên sẽ học”: có thể không có đủ người đạt điều kiện hoặc chấp nhận lời mời.

## 4. Bộ chính sách minh họa có phạm vi cụ thể

Toàn bộ tên cơ sở, mã chương trình, quy định và số liệu dưới đây là **giả định phục vụ học tập**, không đại diện cho quy chế của một trường có thật.

### 4.1. Cơ sở, chương trình và lớp học phần

Cơ sở đào tạo An Hòa áp dụng chính sách đăng ký **AH-REG-2026.2** cho kỳ học **HK2-2026-2027**.

Lớp **CSDL201-HK2-01** tổ chức học phần **CSDL201 – Cơ sở dữ liệu**, có sức chứa được phê duyệt là **40 sinh viên**. Trong ví dụ, mỗi lần đăng ký được xác nhận chiếm một chỗ; không có lớp thực hành đi kèm cần cấp riêng.

Hai chương trình cùng có người đăng ký lớp này:

| Chương trình áp dụng | Điều kiện tiên quyết minh họa của CSDL201 | Căn cứ xác định yêu cầu hoàn thành |
|---|---|---|
| CT-KTPM-2023, phiên bản 1.2 | Đã đạt LT101 hoặc có quyết định công nhận tương đương hợp lệ | Danh mục và yêu cầu hoàn thành áp dụng cho khóa 2023 |
| CT-KTPM-2024, phiên bản 2.0 | Đã đạt CTDL102 hoặc có quyết định công nhận tương đương hợp lệ | Danh mục và yêu cầu hoàn thành áp dụng cho khóa 2024 |

Phiên bản chương trình không thay thế phiên bản chính sách đăng ký. Khi giải thích một quyết định, cần biết **cả chương trình áp dụng cho sinh viên lẫn chính sách phân bổ áp dụng cho kỳ và lớp**.

Ví dụ:

- Lan thuộc khóa 2023, đã đạt LT101, còn thiếu CSDL201 bắt buộc và có xác nhận đủ tiêu chí xét nhóm sắp tốt nghiệp. Lan có thể được xét nhóm ưu tiên sau khi các kiểm tra khác đều đạt.
- Minh thuộc khóa 2024, đã đạt LT101 nhưng chưa đạt CTDL102 và chưa có công nhận tương đương. Minh chưa đủ điều kiện theo chương trình của mình. Không dùng điều kiện của Lan để cho Minh vào lớp.
- Một quyết định công nhận tín chỉ chỉ có tác dụng sau khi được phê duyệt, có hiệu lực và được ánh xạ đúng yêu cầu. Nó có thể đáp ứng tiên quyết hoặc đáp ứng chính CSDL201. Hai trường hợp dẫn đến kết quả khác nhau, không chỉ là “đã có tín chỉ”.

### 4.2. Nhóm hiệu lực và chỉ tiêu đợt A

AH-REG-2026.2 định nghĩa:

| Mã nhóm | Điều kiện xác định nhóm trong ví dụ | Chỉ tiêu riêng đợt A |
|---|---|---:|
| G1 | Có xác nhận thuộc diện dự kiến hoàn thành chương trình trong kỳ; CSDL201 còn thiếu và là yêu cầu bắt buộc theo chương trình áp dụng | 16 |
| G2 | Có kết quả học trước đã chốt là chưa đạt CSDL201; cần học lại theo chương trình và chính sách học vụ áp dụng; không thuộc G1 | 8 |
| G0 | Người đủ điều kiện còn lại, không thuộc G1 hoặc G2 | 16 |
| **Tổng** |  | **40** |

Quy tắc phân nhóm là **G1 trước, sau đó G2, cuối cùng G0**. Người vừa sắp tốt nghiệp vừa phải học lại được ghi nhận cả hai căn cứ nhưng nhóm hiệu lực là G1. Người đó không được lấy đồng thời một chỗ G1 và một chỗ G2.

Chính sách minh họa cố ý chọn cách chia ngăn trong đợt A:

- Mỗi người chỉ được xét ở ngăn của nhóm hiệu lực.
- Không tự chuyển sang ngăn khác trong đợt A, kể cả ngăn đó còn chỗ.
- Các yêu cầu đủ điều kiện trong cùng ngăn được xếp theo thứ tự tiếp nhận hợp lệ.
- Nếu ngăn đã hết chỗ, người học vào hàng chờ tương ứng.
- “Học cải thiện” không thuộc G2 trong phiên bản này. Nếu cơ sở muốn ưu tiên nhóm đó, phải có định nghĩa và chính sách khác, không tự suy từ nhãn học lại.

Cách chia ngăn này chấp nhận đánh đổi: có thể còn chỗ G1 trong khi G0 phải chờ. Đó là hệ quả có chủ đích của thời gian bảo vệ nhóm G1, không phải lỗi tính tổng chỗ.

Các cơ sở chọn cách cho nhóm ưu tiên dùng thêm quỹ chung sẽ có kết quả khác. Khi đó phải bổ sung rõ thứ tự tiêu thụ quỹ, cách ghi nhận nguồn chỗ và cách tránh dùng quỹ chung không cần thiết. Không đem cách vận hành đó ghép vào số liệu của ví dụ này.

### 4.3. Mốc B và quỹ chung

Tại mốc B được công bố trong AH-REG-2026.2:

1. Các chỗ dành riêng chưa bị chiếm được chuyển sang quỹ chung.
2. Các chỗ đang được giữ cho một người chưa hết hạn vẫn bị chiếm, không được giải phóng lần nữa.
3. Các hàng chờ được gộp theo thời điểm tiếp nhận hợp lệ ban đầu; nếu bằng nhau, dùng số thứ tự tiếp nhận duy nhất.
4. Từ mốc B không còn ưu tiên G1 trước G2 trong quỹ chung của ví dụ này.
5. Chỗ được trả lại do hủy hoặc hết hạn giữ sau mốc B trở về quỹ chung, không tái khóa cho nhóm cũ.
6. Không thu hồi đăng ký đã xác nhận chỉ vì về sau có người thuộc nhóm cao hơn xuất hiện.

Mốc B, thời hạn xác nhận và cách phân nhóm phải được công bố trước đợt đăng ký. Đổi chúng giữa đợt mà không quy định xử lý chuyển tiếp sẽ làm hai người có tình huống giống nhau nhận kết quả khác nhau.

## 5. Xác định nhóm bằng bằng chứng nào?

Nhóm ưu tiên không nên được suy ra từ một thuộc tính đơn lẻ như năm nhập học.

### 5.1. Nhóm dự kiến hoàn thành chương trình

Để xác định một người thuộc G1, cần đối chiếu ít nhất:

- Chương trình và phiên bản đang thực sự áp dụng cho người học.
- CSDL201 có còn là yêu cầu phải hoàn thành hay đã được công nhận, thay thế hoặc miễn theo quyết định hợp lệ.
- Trạng thái xét dự kiến hoàn thành chương trình trong kỳ, theo định nghĩa của cơ sở.
- Thời điểm chốt và người hoặc bộ phận có thẩm quyền xác nhận.

“Sinh viên năm cuối” không tự động có nghĩa là “được ưu tiên cho mọi học phần”. Một người có thể đã đủ tín chỉ ở nhóm tự chọn, đang muốn học thêm, hoặc không thuộc kỳ dự kiến hoàn thành mà chính sách ưu tiên bảo vệ.

### 5.2. Nhóm học lại

Cần phân biệt:

- Đã có kết quả học phần chốt là chưa đạt và thuộc diện phải học lại.
- Chỉ có một lần thi chưa đạt nhưng còn lần thi khác theo quy định.
- Đang chờ chốt điểm hoặc phúc khảo.
- Đã đạt nhưng muốn cải thiện điểm.
- Đã hủy một yêu cầu đăng ký trước khi học.

Các tình huống này không mặc nhiên cùng thuộc G2. Trong ví dụ, G2 dựa vào kết quả đã chốt là chưa đạt và nhu cầu học lại được xác nhận. Một lần thi chưa đạt không đủ để tự kết luận phải chiếm một chỗ học lại.

Nếu phúc khảo làm thay đổi kết quả hoặc một quyết định công nhận tín chỉ mới có hiệu lực, hệ thống cần cập nhật sự kiện đó và áp dụng quy tắc thay đổi nhóm. Không sửa lịch sử để tạo cảm giác quyết định mới đã tồn tại từ đầu.

### 5.3. Thời điểm có hiệu lực

AH-REG-2026.2 giả định việc phân nhóm ban đầu dùng hồ sơ được xác nhận tại thời điểm mở đợt A. Các thay đổi được phê duyệt sau đó phải đi theo cơ chế điều chỉnh:

- Đơn vị có thẩm quyền xác nhận lại căn cứ.
- Chuyển hàng chờ nếu chính sách cho phép; không để một người chờ đồng thời ở hai nhóm.
- Dùng thời điểm tiếp nhận hợp lệ vào nhóm mới làm khóa xếp hàng của nhóm đó, không tự ghi lùi.
- Không tự động hủy chỗ đã xác nhận của người khác để bù quyền ưu tiên mới.
- Nếu thay đổi làm mất điều kiện học, xử lý theo thủ tục thu hồi hoặc điều chỉnh đăng ký được chính sách quy định, có thông báo và lưu căn cứ.

Cần phân biệt **mất điều kiện ưu tiên** với **mất điều kiện được học**. Chỉ mất nhãn ưu tiên chưa chắc làm mất quyền tiếp tục học khi đã có chỗ; ngược lại, không còn đủ tiên quyết có thể cần xử lý học vụ riêng.

## 6. Điều kiện được học phải được kiểm tra trước và khi cấp chỗ

Một hàng chờ hợp lệ hôm qua chưa bảo đảm người đứng đầu vẫn hợp lệ hôm nay. Trong lúc chờ, họ có thể đăng ký lớp khác bị trùng lịch, có kết quả phúc khảo mới hoặc được công nhận tín chỉ cho chính học phần đang chờ.

| Kiểm tra | Căn cứ cần đối chiếu | Kết quả nếu không đạt trong ví dụ |
|---|---|---|
| Thuộc phạm vi được đăng ký | Cơ sở, chương trình, kỳ, đợt và đối tượng lớp phục vụ | Không đưa vào xét chỗ của lớp này |
| Tiên quyết hoặc điều kiện đi kèm | Chương trình áp dụng, kết quả đã có hiệu lực, quyết định tương đương | Không dùng ưu tiên để bỏ qua điều kiện |
| CSDL201 còn cần học | Yêu cầu chương trình và quyết định công nhận cho chính học phần | Chuyển xử lý theo nhu cầu thực tế; không giữ chỗ vô ích |
| Trùng lịch | Các buổi học liên quan của lớp và các đăng ký còn hiệu lực | Không cấp chỗ trong ca này; ghi rõ buổi xung đột |
| Đăng ký trùng học phần | Các lần đăng ký hoặc giữ chỗ đang hiệu lực trong cùng kỳ | Không tạo thêm một chỗ do gửi lại hoặc chọn nhiều lớp |
| Khối lượng học và trạng thái học vụ | Quy định có hiệu lực cho cơ sở và người học | Áp dụng đúng mức và ngoại lệ đã được duyệt |
| Hạn chế khác | Chỉ những hạn chế được AH-REG-2026.2 viện dẫn rõ | Không tự thêm chặn nợ học phí hoặc điều kiện khác nếu chính sách chưa quy định |

“Trùng lịch” phải xét theo các buổi thực tế cần tham gia, kể cả lịch theo tuần xen kẽ và ngày ngoại lệ nếu có, không chỉ so tên thứ hoặc nhãn ca học.

Ngoại lệ tiên quyết hoặc trùng lịch, nếu cơ sở cho phép, phải có quyết định riêng đúng thẩm quyền và phạm vi. Mã nhóm G1 không phải một quyết định ngoại lệ.

Nếu có cơ chế đổi lớp, cần giữ nguyên đăng ký cũ cho tới khi việc nhận chỗ mới và trả chỗ cũ được chốt cùng một nghiệp vụ. Không yêu cầu sinh viên tự hủy lớp cũ trước rồi mới thử tranh chỗ mới, trừ khi đó là quy tắc được công bố và người học chấp nhận.

## 7. Vòng đời cấp chỗ và danh sách chờ

### 7.1. Các trạng thái có ý nghĩa khác nhau

| Trạng thái nghiệp vụ | Đã chiếm chỗ? | Điều cần lưu |
|---|---|---|
| Đã tiếp nhận, đang kiểm tra | Chưa | Mã yêu cầu, thời điểm tiếp nhận, kết quả kiểm tra |
| Không đủ điều kiện | Chưa | Điều kiện không đạt và phiên bản căn cứ |
| Đang chờ | Chưa | Nhóm, hàng chờ, khóa xếp thứ tự |
| Tạm chưa đủ điều kiện khi xét chỗ | Chưa | Nguyên nhân, điều kiện để xét lại, cách xử lý thứ tự |
| Đã mời, đang giữ chỗ | Có | Nguồn chỗ, hạn xác nhận, mã lời mời |
| Đã xác nhận đăng ký | Có | Lần đăng ký còn hiệu lực và căn cứ quyết định |
| Từ chối lời mời hoặc hết hạn | Không còn | Thời điểm kết thúc và sự kiện trả chỗ |
| Đã hủy hoặc chuyển lớp hoàn tất | Không còn ở lớp cũ | Lý do, thời điểm và liên kết nghiệp vụ điều chỉnh |

Trong ví dụ, người được mời có **12 giờ kể từ lúc phát hành lời mời**, theo giờ UTC+07:00, để xác nhận. Thời hạn này là giả định của AH-REG-2026.2, không phải chuẩn chung cho mọi trường.

AH-REG-2026.2 trong bài chọn thời điểm chốt xác nhận tại hệ thống làm căn cứ: phải sớm hơn thời điểm hết hạn; đúng bằng hoặc sau hạn không còn hợp lệ. Khi hết hạn và xác nhận cạnh tranh nhau, chỉ một kết quả cuối được chốt theo quy tắc này; thời điểm bấm trên thiết bị người học không thay thế thời điểm chốt.

Khi người học xác nhận, bản ghi chuyển từ “đang giữ” sang “đã xác nhận”; không cộng thêm một chỗ thứ hai. Khi lời mời hết hạn, phải chốt hết hạn và trả đúng một chỗ, không trả lại nhiều lần do tác vụ chạy lặp.

### 7.2. Trình tự xét một chỗ từ danh sách chờ

1. Xác định chỗ thuộc ngăn nào hoặc quỹ chung nào tại thời điểm xét.
2. Chọn ứng viên đầu theo quy tắc xếp hàng có hiệu lực.
3. Kiểm tra lại điều kiện học và tình trạng đăng ký trùng.
4. Nếu đủ điều kiện, ghi nhận lời mời và giữ một chỗ như một quyết định thống nhất.
5. Nếu không đủ điều kiện, lưu lý do rồi xét người tiếp theo; không để một hồ sơ lỗi chặn cả hàng.
6. Khi nhận phản hồi hoặc đến hạn, chốt xác nhận, từ chối hoặc hết hạn.
7. Chỗ trả lại được phân tiếp theo chính sách tại thời điểm trả chỗ.

```mermaid
flowchart TD
    A["Chỗ được mở hoặc được trả lại"] --> B["Xác định ngăn hoặc quỹ theo thời điểm"]
    B --> C["Chọn đầu hàng đúng chính sách"]
    C --> D{"Còn đủ điều kiện học?"}
    D -->|Không| E["Ghi lý do; tạm loại khỏi tập đang xét"]
    E --> C
    D -->|Có| F{"Chốt được một chỗ hợp lệ?"}
    F -->|Không| G["Giữ trạng thái chờ; đọc kết quả mới"]
    F -->|Có| H["Phát hành lời mời; tính một chỗ đang giữ"]
    H --> I{"Kết quả lời mời đã chốt?"}
    I -->|Xác nhận trong hạn| J["Chuyển chỗ giữ sang đăng ký xác nhận"]
    I -->|Từ chối hoặc hết hạn| K["Trả đúng một chỗ về quỹ phù hợp"]
    I -->|Chưa có kết quả| L["Tiếp tục giữ nguyên lời mời còn hạn"]
    L --> I
    K --> B
```

Sơ đồ mô tả quyết định nghiệp vụ, không quy định công nghệ triển khai. Nhánh chốt không thành công không được gửi lời mời thành công; khi xét lại vẫn phải bảo đảm người được chọn đúng hàng, không để yêu cầu mới vượt người đã chờ.

AH-REG-2026.2 chọn cách xử lý người tạm không đủ điều kiện như sau: tạm loại khỏi tập đang xét, thông báo lý do; nếu người học khắc phục và yêu cầu xét lại, họ nhận thời điểm vào hàng lại mới. Chính sách khác có thể bảo lưu thứ tự cũ, nhưng phải nêu rõ để tránh cách hiểu rằng người bị bỏ qua sẽ tự động được lấy chỗ tiếp theo.

Không cần gửi toàn bộ hồ sơ học vụ của người khác để giải thích vị trí chờ. Người học cần biết trạng thái của mình, lý do đang bị chặn, cách khắc phục và hạn phản hồi.

### 7.3. Một người trong nhiều nhóm hoặc nhiều hàng

Trong cơ chế minh họa, mỗi người chỉ có một nhóm hiệu lực và một vị trí chờ cho CSDL201 trong kỳ. Không tạo thêm cơ hội nhận chỗ chỉ vì người đó thỏa nhiều tiêu chí.

Nếu cơ sở cho phép chờ nhiều lớp của cùng học phần, phải có quy tắc liên kết: khi xác nhận một lớp, các lời mời và yêu cầu chờ khác được đóng hoặc điều chỉnh theo chính sách. Không để lời mời ở lớp khác tiếp tục giữ một chỗ mà người học không còn được phép dùng.

## 8. Sản phẩm mẫu: Kiểm chứng phân bổ lớp 40 chỗ

**Kịch bản đầu-cuối:** Phòng đào tạo An Hòa cần nghiệm thu quy tắc phân bổ lớp CSDL201-HK2-01, từ chia ngăn đợt A, mở quỹ chung tại mốc B đến xử lý phản hồi hàng chờ. Đầu vào là AH-REG-2026.2, hai chương trình ở mục 4.1, sức chứa 40 và hồ sơ W01–W08. Đầu ra là bảng kết quả cấp chỗ dưới đây cùng bộ tiêu chí chấp nhận ở mục 8.3; không phải một chính sách áp dụng cho mọi trường.

### 8.1. Cuối đợt A, trước mốc B

Giả sử chưa có lời mời đang giữ chỗ:

| Ngăn | Chỉ tiêu | Đã xác nhận | Đang giữ cho cá nhân | Chỗ chưa dùng |
|---|---:|---:|---:|---:|
| G1 | 16 | 11 | 0 | 5 |
| G2 | 8 | 8 | 0 | 0 |
| G0 | 16 | 16 | 0 | 0 |
| **Tổng** | **40** | **35** | **0** | **5** |

Có tám người đang chờ ở G0, theo thứ tự W01 đến W08. Không có người chờ ở G1 và G2.

Trước mốc B:

- Lớp có năm chỗ vật lý chưa bị chiếm.
- G0 không có chỗ được phép cấp.
- Do đó, thông báo “còn 5 chỗ, ai cũng đăng ký được” là sai.
- Thông báo phù hợp là “5 chỗ đang dành riêng cho G1 đến mốc B; yêu cầu G0 đang chờ”.

Tại mốc B, năm chỗ G1 chưa dùng được mở cho quỹ chung. Không thay đổi 35 đăng ký đã xác nhận.

### 8.2. Xét hàng chờ sau mốc B

Khi xét lại, W03 đã có đăng ký khác trùng lịch. Những người còn lại đạt kiểm tra học vụ tại thời điểm tương ứng.

Đợt mời đầu tiên sử dụng năm chỗ cho W01, W02, W04, W05 và W06. W03 bị tạm loại khỏi tập đang xét, không giữ chỗ.

Trong nhánh số liệu này, năm lời mời ban đầu được phát hành cùng thời điểm. W02 và W06 từ chối trước hạn, W04 chưa phản hồi và vẫn còn hạn; tình huống W04 hết hạn được xét riêng sau bảng, không cộng dồn vào ảnh chụp hiện tại.

| Người chờ | Kết quả xử lý | Ảnh hưởng lên chỗ |
|---|---|---|
| W01 | Nhận lời và xác nhận | Một chỗ chuyển từ giữ sang xác nhận |
| W02 | Từ chối lời mời | Trả một chỗ về quỹ chung |
| W03 | Trùng lịch khi xét lại | Không được giữ chỗ; nhận lý do và cách vào hàng lại |
| W04 | Chưa phản hồi, vẫn trong hạn 12 giờ | Tiếp tục giữ một chỗ |
| W05 | Nhận lời và xác nhận | Một chỗ chuyển từ giữ sang xác nhận |
| W06 | Từ chối lời mời trước hạn | Trả một chỗ về quỹ chung |
| W07 | Được mời vào chỗ trả lại và xác nhận | Một chỗ được xác nhận |
| W08 | Được mời vào chỗ trả lại và xác nhận | Một chỗ được xác nhận |

Hai chỗ W02 và W06 trả lại được cấp tiếp cho W07 và W08. Không tính việc W02 từng được mời thành một chỗ đang sử dụng sau khi đã từ chối.

Kết quả tại thời điểm cuối bảng:

- Đã xác nhận: 35 ban đầu + W01 + W05 + W07 + W08 = **39**.
- Đang giữ: W04 = **1**.
- Chỗ tự do có thể cấp thêm ngay: 40 − 39 − 1 = **0**.

Lớp chưa có 40 người xác nhận nhưng đã hết chỗ có thể cấp. Nếu chỉ đếm danh sách đã xác nhận, hệ thống có thể cấp nhầm chỗ của W04 cho người thứ 41.

Nếu W04 hết hạn và chưa có người thay thế, lớp sẽ có 39 người xác nhận, không còn chỗ đang giữ và có một chỗ tự do. Nếu W04 xác nhận hợp lệ trước hạn, lớp có 40 người xác nhận và không còn chỗ tự do.

### 8.3. Bộ tiêu chí chấp nhận hoàn chỉnh

Mỗi dòng là một ca độc lập, trừ dòng có nói rõ tiếp nối. Các số R, H và F lần lượt là đã xác nhận, đang giữ và chưa bị chiếm.

| Mã | Given: dữ kiện | When: hành động | Then: đầu ra phải nghiệm thu |
|---|---|---|---|
| AC-01 | Trước B; G1 còn 5, G0 kín; một yêu cầu G0 đủ điều kiện | Xét yêu cầu | Vào hàng G0, không giữ chỗ G1; thông báo đúng ngăn đang bảo vệ |
| AC-02 | R = 35, H = 0; G1 có 5 chỗ chưa dùng | Đến mốc B | Chuyển đúng 5 chỗ sang quỹ chung; C vẫn 40, R vẫn 35; ghi sự kiện chuyển quỹ |
| AC-03 | Sau AC-02; W03 đầu hàng tại lượt xét nhưng trùng lịch | Xét W03 | Không tăng H; lưu buổi xung đột, thông báo cách vào hàng lại rồi xét người kế tiếp |
| AC-04 | Các phản hồi W01–W08 như bảng 8.2 đã chốt | Đối soát cuối nhánh | R = 39, H = 1, F = 0; W04 giữ chỗ duy nhất còn lại; không mời thêm |
| AC-05 | R = 39, H = 1 của W04; lời mời còn hạn và điều kiện vẫn hợp lệ | Chốt xác nhận W04 trong hạn | R = 40, H = 0, F = 0; chỉ một lần đăng ký chiếm chỗ, tổng R + H không đổi |
| AC-06 | Xuất phát độc lập từ R = 39, H = 1 của W04 | Chốt hết hạn W04, rồi nhận lại cùng sự kiện hết hạn | R = 39, H = 0, F = 1 trước cấp tiếp; sự kiện lặp không tạo thêm chỗ |
| AC-07 | W04 đã hết hạn, chỗ cũ đã được cấp lại hợp lệ | Nhận xác nhận muộn của W04 | Không khôi phục chỗ cũ; trả lý do hết hạn và thủ tục xin xét lại, giữ lịch sử lời mời |

**Ba quyết định thiết kế và lý do:**

1. **Tách điều kiện học khỏi nhóm ưu tiên:** Cho phép chỉ rõ vì sao một người G1 vẫn bị chặn do tiên quyết của khóa mình, thay vì cấp chỗ rồi mới phát hiện sai học vụ.
2. **Theo dõi cả nguồn quỹ và quyền giữ cá nhân:** Giúp phân biệt năm chỗ chưa dùng của G1 với một chỗ W04 đã giữ; chỉ phần chưa bị chiếm được chuyển tại mốc B.
3. **Chốt một kết quả cuối cho mỗi lời mời:** Xác nhận, hết hạn và xử lý lặp phải quy về cùng lịch sử quyết định; nhờ vậy AC-05 và AC-06 không thể đồng thời làm thay đổi sức chứa cho cùng lời mời.

Nhánh ngoại lệ W03 cho thấy thứ tự chờ không thay thế điều kiện học. Nếu khắc phục trùng lịch rồi xin xét lại, W03 nhận thời điểm vào hàng mới theo AH-REG-2026.2, không tự lấy chỗ đang giữ của W04. Khi triển khai tại cơ sở thật, cần thay bộ chính sách minh họa bằng văn bản được phê duyệt của cơ sở đó trước khi nghiệm thu.

## 9. Tranh suất cuối: đúng sức chứa chưa đủ để đúng ưu tiên

Giả sử sau khi W04 hết hạn còn đúng một chỗ. W09 và W10 đều đủ điều kiện, cùng gửi yêu cầu gần như đồng thời.

Một kết quả hợp lệ phải bảo đảm:

- Chỉ một người nhận được quyền giữ chỗ cuối.
- Người còn lại nhận trạng thái chờ, không nhận thông báo thành công giả.
- Thứ tự thắng tuân theo chính sách xét, không chỉ do tiến trình nào ghi dữ liệu nhanh hơn.
- Việc gửi lại cùng yêu cầu không giúp một người chiếm hai chỗ hoặc tạo thứ tự tiếp nhận mới.

AH-REG-2026.2 dùng khóa thứ tự gồm thời điểm tiếp nhận hợp lệ và số thứ tự tiếp nhận duy nhất. Khi có hàng chờ, yêu cầu mới phải vào hàng, không được đi vòng để lấy chỗ vừa mở trước người đã chờ.

Hai kiểm tra riêng đều cần thiết:

1. **Kiểm tra công bằng:** ứng viên được chọn đúng theo hàng chờ, phạm vi và chính sách.
2. **Kiểm tra không cấp trùng:** việc chốt quyền giữ chỗ phải bảo đảm không có ứng viên khác đồng thời lấy cùng chỗ.

Một thao tác chốt không cấp trùng có thể giữ lớp không vượt 40 nhưng vẫn chọn sai người nếu bỏ qua hàng chờ. Ngược lại, chọn đúng W09 rồi cấp chỗ bằng hai thao tác rời rạc có thể vẫn khiến W10 lấy trùng chỗ.

Số chỗ hiển thị trên màn hình chỉ là ảnh chụp tại thời điểm đọc. Kết quả cuối phải dựa trên quyết định cấp chỗ đã được chốt, không dựa vào việc người học từng nhìn thấy “còn 1 chỗ”.

## 10. Những điều kiện luôn phải giữ đúng

Gọi:

- **C**: sức chứa được phê duyệt của lớp.
- **R**: số chỗ thuộc các đăng ký đang xác nhận.
- **H**: số chỗ đang được giữ cho cá nhân.
- **F**: số chỗ chưa bị chiếm.

Trong mô hình mỗi người một chỗ của bài:

```text
R + H <= C
F = C - R - H
```

F là tổng chỗ chưa bị chiếm, **không phải** số chỗ mà mọi nhóm đều có thể lấy. Trước mốc B còn phải áp dụng giới hạn ngăn. Trong từng ngăn của đợt A:

```text
Số đã xác nhận của ngăn + số đang giữ của ngăn <= chỉ tiêu ngăn
16 + 8 + 16 = 40
```

Các điều kiện khác cần kiểm chứng:

- Một lần đăng ký không đồng thời ở hai trạng thái cùng chiếm chỗ.
- Một người thuộc hai nhóm không làm tăng tổng sức chứa hoặc tạo hai quyền nhận chỗ.
- Chỗ đã chuyển sang quỹ chung không đồng thời còn được báo là chỗ chưa dùng của ngăn cũ.
- Không xóa lịch sử khi chuyển nhóm, hủy đăng ký hoặc hết hạn lời mời.
- Không giải phóng một chỗ hai lần khi nhận trùng phản hồi hoặc xử lý lại cùng sự kiện.
- Không cấp mới dựa trên chính sách không còn áp dụng, trừ khi có quy tắc chuyển tiếp rõ ràng.
- Người chờ không bị coi là đã đăng ký thành công, đã có danh sách học chính thức hoặc đã chắc chắn phát sinh học phí, nếu chưa đạt trạng thái mà chính sách tương ứng quy định.

Nếu sức chứa được phê duyệt giảm xuống thấp hơn R + H, không được chỉ sửa con số để tạo vẻ hợp lệ. Phải tạm dừng cấp mới và xử lý phương án như đổi phòng, mở thêm lớp, điều chỉnh lời mời hoặc chuyển lớp theo thẩm quyền. Không tự đẩy người đã xác nhận ra khỏi lớp vì họ thuộc nhóm thấp hơn.

## 11. Các thay đổi giữa đợt cần xử lý thế nào?

| Sự kiện | Hướng xử lý cần được chính sách xác định | Điều không được tự suy |
|---|---|---|
| Một người G1 hủy sau mốc B | Trả chỗ vào quỹ chung theo AH-REG-2026.2 | Tái dành chỗ đó cho G1 dù chính sách đã giải phóng |
| Tăng sức chứa được phê duyệt | Xác định chỗ tăng thuộc ngăn hay quỹ chung theo thời điểm và phiên bản quyết định | Giữ nguyên tỷ lệ cũ hoặc dành hết cho một nhóm mà không có căn cứ |
| Đổi lịch lớp sau khi đã xác nhận | Xác định lại xung đột, thông báo và xử lý quyền chọn lớp theo chính sách | Hủy thầm đăng ký vì sinh viên bỗng bị trùng lịch |
| Phúc khảo đổi kết quả từ chưa đạt sang đạt | Đánh giá lại nhu cầu học lại, nhóm và điều kiện đăng ký | Giữ G2 mãi hoặc tự hủy chỗ mà chưa áp dụng thủ tục |
| Công nhận tín chỉ cho tiên quyết | Dùng quyết định đúng phạm vi và ngày hiệu lực để kiểm tra lại | Chấp nhận một hồ sơ đang chờ duyệt như quyết định đã có hiệu lực |
| Công nhận tín chỉ cho CSDL201 | Kiểm tra người học còn cần học, được phép học cải thiện hoặc phải điều chỉnh đăng ký không | Đánh đồng với công nhận tiên quyết |
| Đổi chính sách giữa đợt | Ghi phiên bản mới và quy tắc chuyển tiếp, xác định các quyết định bị ảnh hưởng | Tính lại mọi thứ và sửa lịch sử theo quy tắc mới |
| Có yêu cầu ngoại lệ từ đơn vị chuyên môn | Kiểm tra thẩm quyền, phạm vi, thời hạn và ảnh hưởng sức chứa | Cho ngoại lệ vượt chỗ mà không có phê duyệt sức chứa tương ứng |

Nếu nhiều cơ sở hoặc đơn vị cùng dùng hệ thống, tên nhóm giống nhau chưa đủ để dùng chung chính sách. “Sắp tốt nghiệp” ở cơ sở A có thể được xác nhận theo tiêu chí khác cơ sở B. Mỗi quyết định phải gắn với đúng cơ sở, phạm vi áp dụng và phiên bản chính sách.

## 12. Dữ liệu tối thiểu để giải thích một quyết định cấp chỗ

Không cần lưu tràn lan thông tin cá nhân. Cần đủ dữ liệu để trả lời: **tại sao người này được chỗ này ở thời điểm này?**

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Bối cảnh lớp | Cơ sở đào tạo, kỳ học, mã học phần, mã lớp, quỹ sức chứa nếu dùng chung |
| Sức chứa | Mức được phê duyệt, thời điểm hiệu lực, quyết định điều chỉnh nếu có |
| Chính sách phân bổ | Mã phiên bản, cửa sổ đăng ký, mốc giải phóng, định nghĩa nhóm, cách xếp hàng |
| Hồ sơ áp dụng | Mã sinh viên, khóa, chương trình và phiên bản áp dụng |
| Căn cứ nhóm | Nhóm hiệu lực, các điều kiện đã xác nhận, tham chiếu quyết định hoặc bản ghi xác nhận |
| Điều kiện học | Kết quả kiểm tra tiên quyết, trùng lịch, đăng ký trùng và các hạn chế liên quan |
| Yêu cầu và hàng chờ | Mã yêu cầu, thời điểm tiếp nhận hợp lệ, số thứ tự duy nhất, lịch sử vào hoặc rời hàng |
| Quyền giữ chỗ | Nguồn chỗ, mã lời mời, thời điểm phát hành và hết hạn |
| Kết quả | Được giữ, xác nhận, từ chối, hết hạn, hủy hoặc chuyển; thời điểm và lý do |
| Can thiệp ngoại lệ | Người có thẩm quyền, quyết định và phạm vi ngoại lệ, trước và sau điều chỉnh |

Nếu nhóm ưu tiên liên quan dữ liệu nhạy cảm, bộ phận cấp chỗ thường chỉ cần biết kết quả xác nhận và tham chiếu căn cứ được phép truy cập, không cần thấy toàn bộ tài liệu chứng minh. Không đưa danh sách tình trạng riêng tư của người khác lên màn hình hàng chờ.

Một câu giải thích đúng trọng tâm:

> Yêu cầu của bạn đủ điều kiện học. Trong đợt A, chỉ tiêu G0 của lớp đã hết. Năm chỗ chưa dùng hiện thuộc G1 và chỉ được mở chung tại mốc B theo AH-REG-2026.2. Yêu cầu của bạn đang ở hàng chờ G0.

Sau mốc B, nếu bị chặn do trùng lịch, phải giải thích bằng xung đột lịch hiện tại, không tiếp tục dùng thông báo “hết chỉ tiêu nhóm” đã không còn phù hợp.

## 13. Các tình huống cần kiểm chứng khi đặc tả

Bảng dưới dùng đúng chính sách giả định AH-REG-2026.2, không thay thế kiểm thử cho quy chế của cơ sở khác.

| Tình huống | Kết quả nghiệp vụ mong đợi |
|---|---|
| Người thuộc cả diện sắp tốt nghiệp và học lại | Nhóm hiệu lực G1; chỉ một yêu cầu và tối đa một chỗ còn hiệu lực |
| Người G1 chưa đạt tiên quyết theo chương trình áp dụng | Không cấp chỗ chỉ vì ưu tiên; trả lý do điều kiện chưa đạt |
| Người khóa 2024 đáp ứng tiên quyết của khóa 2023 nhưng không đáp ứng của mình | Không lấy nhầm phiên bản chương trình để chấp nhận |
| G0 hết chỗ, G1 còn năm chỗ trước mốc B | G0 tiếp tục chờ; báo rõ chỗ đang dành riêng |
| Đến mốc B với năm chỗ riêng chưa dùng | Chuyển đúng năm chỗ chưa bị chiếm sang quỹ chung; không tăng C |
| Có một lời mời còn hạn trong phần chỉ tiêu chưa xác nhận | Chỗ đang giữ không bị chuyển để cấp thêm cho người khác |
| Người đầu hàng chờ bị trùng lịch khi xét lại | Không giữ chỗ; ghi lý do và xét người tiếp theo theo quy tắc |
| Hai người tranh một chỗ cuối | Đúng một quyền giữ chỗ; người thắng đúng thứ tự xét |
| Trình duyệt gửi lại cùng yêu cầu sau khi chờ lâu | Trả lại kết quả của cùng yêu cầu; không thêm chỗ hoặc cơ hội xếp hàng |
| Người nhận lời mời xác nhận | Chuyển H sang R, tổng R + H không đổi |
| Xác nhận đến sau khi lời mời đã hết hạn và chỗ đã cấp lại | Không khôi phục chỗ cũ; áp dụng thủ tục xin xét lại |
| Từ chối hoặc hết hạn bị xử lý lặp | Chỉ trả một chỗ |
| Người G1 hủy sau mốc B | Chỗ vào quỹ chung, không mở lại ngăn ưu tiên cũ |
| Có người ưu tiên cao xuất hiện khi lớp đã kín | Không tự thu hồi chỗ của người đã xác nhận |
| Kết quả phúc khảo hoặc công nhận tín chỉ có hiệu lực mới | Kiểm tra lại đúng nội dung bị ảnh hưởng, lưu cả căn cứ cũ và sự kiện mới |
| Sức chứa giảm xuống dưới R + H | Dừng cấp mới và chuyển xử lý theo thẩm quyền; không giả vờ thỏa điều kiện |

Cần kiểm chứng cả trường hợp xác nhận và hết hạn đến gần nhau. Chỉ được có một kết quả cuối cùng của lời mời. Việc ai đã bấm trước trên màn hình không đủ để kết luận nếu phản hồi chưa được hệ thống chốt trong hạn theo quy tắc đã công bố.

## 14. Theo dõi hiệu quả mà không làm sai bản chất

Các chỉ số hữu ích nên tách biệt:

- **Số người đã xác nhận:** phản ánh danh sách đăng ký có hiệu lực.
- **Số chỗ đang giữ:** phản ánh công suất tạm bị chiếm, chưa thành xác nhận.
- **Số chỗ chưa bị chiếm nhưng còn bảo vệ theo nhóm:** phản ánh mức đánh đổi của chính sách ưu tiên.
- **Số người đủ điều kiện đang chờ:** không trộn với người chưa đủ tiên quyết hoặc tạm bị chặn.
- **Số lời mời hết hạn hoặc bị từ chối:** giúp nhận ra thời hạn hoặc cơ chế thông báo chưa phù hợp.
- **Số chỗ được chuyển sang quỹ chung và được sử dụng sau đó:** đánh giá thời điểm giải phóng có quá muộn không.
- **Nhu cầu chưa đáp ứng của từng nhóm:** dùng người hoặc yêu cầu nghiệp vụ duy nhất, không đếm số lần bấm đăng ký.
- **Số ngoại lệ và quyết định điều chỉnh:** giúp phát hiện chính sách quá cứng hoặc định nghĩa nhóm chưa đúng.

Ví dụ, lớp có 35 người xác nhận và năm chỗ G1 được bảo vệ không nên được mô tả đơn giản là “thiếu nhu cầu”. Nếu G0 có hàng chờ dài, vấn đề có thể nằm ở thời điểm giải phóng chỉ tiêu, không phải không có người muốn học.

Không tối ưu tỷ lệ lấp đầy bằng cách bỏ qua mục tiêu bảo vệ nhóm đã được cơ sở phê duyệt. Ngược lại, không duy trì chỗ trống sau mốc giải phóng chỉ vì hệ thống chưa đóng ngăn cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy F = 5 thì mở ngay cho G0 dù chưa tới B | Chỉ nhìn tổng chỗ, bỏ qua quyền dùng ngăn; phá bảo vệ G1 | Sai: mọi người đều lấy 5 chỗ. Đúng: trước B chỉ G1 được xét vào phần riêng còn lại; G0 chờ |
| Một người vừa sắp tốt nghiệp vừa học lại được xếp hai hàng và giữ hai chỗ | Cộng căn cứ ưu tiên thay vì xác định nhóm hiệu lực; chiếm chỗ của người khác | Lưu cả căn cứ nhưng gán một nhóm G1 theo thứ tự chính sách; liên kết yêu cầu cùng học phần, kỳ và người học |
| Cho người khóa 2024 đã đạt LT101 vào lớp vì có nhãn G1 | Lấy nhầm tiên quyết khóa 2023 hoặc dùng ưu tiên để miễn điều kiện | Đối chiếu CT-KTPM-2024 v2.0: phải đạt CTDL102 hoặc có quyết định tương đương hiệu lực; trả lý do nếu chưa đạt |
| Chỉ đếm 39 người xác nhận rồi mời thêm khi W04 vẫn giữ chỗ | Bỏ H khỏi kiểm tra sức chứa; lớp có thể có 41 quyền nhận chỗ | Kiểm tra R + H trước khi chốt; xác nhận chuyển H sang R, không cộng thêm một quyền |
| Sau B, người G1 hủy thì trả chỗ về ngăn G1 cũ | Dùng nguồn lịch sử để suy quyền hiện tại; hàng chung bị bỏ qua | Giữ nguồn cũ để truy vết nhưng ghi sự kiện trả chỗ vào quỹ chung theo thời điểm hủy và AH-REG-2026.2 |
| Xử lý hết hạn lặp làm tăng hai chỗ trống, hoặc xác nhận muộn khôi phục chỗ đã cấp lại | Không có kết quả cuối nhất quán của lời mời; có thể cấp trùng suất cuối | Nhận diện mã lời mời và sự kiện đã chốt; lần lặp trả lại kết quả cũ, xác nhận sau hết hạn bị từ chối theo thủ tục công bố |

## Bài thực hành

Các bài độc lập, không nối số dư giữa các bài; đều dùng cơ sở An Hòa, lớp CSDL201-HK2-01, HK2-2026-2027 và AH-REG-2026.2, trừ dữ kiện thay đổi được nêu rõ. Chương trình cho khóa 2023 là CT-KTPM-2023 v1.2, cho khóa 2024 là CT-KTPM-2024 v2.0.

1. **Phân nhóm có căn cứ.** Đầu đợt A có ba hồ sơ: Hạnh khóa 2023 đã đạt LT101, còn thiếu CSDL201 bắt buộc, được xác nhận dự kiến hoàn thành trong kỳ và có kết quả CSDL201 trước đây chưa đạt; Bảo khóa 2024 đã đạt LT101 nhưng chưa đạt CTDL102, chưa có tương đương, còn thiếu CSDL201 và có xác nhận dự kiến hoàn thành; Chi khóa 2024 đã đạt CTDL102, kết quả CSDL201 đã chốt chưa đạt và cần học lại, không có xác nhận dự kiến hoàn thành. Cả ba không trùng lịch, không đăng ký trùng và đạt các điều kiện khác. **Đầu ra:** bảng ba dòng tách điều kiện học, căn cứ nhóm, nhóm hiệu lực nếu được đưa vào xét và số chỗ tối đa; giải thích tại sao Bảo không được miễn tiên quyết.
2. **Đối soát qua mốc giải phóng.** Một nhánh độc lập trước B có C = 40; ngăn G1 có R = 12, H = 2; G2 có R = 7, H = 1; G0 có R = 14, H = 1. Chỉ tiêu vẫn là 16/8/16, mọi lời mời đều còn hạn. Không có phản hồi hay đăng ký mới trong lúc chuyển mốc. **Đầu ra:** bảng chỗ chưa dùng theo ngăn, tổng R/H/F, số chỗ G0 có thể được cấp trước B, số chỗ chuyển sang quỹ chung và tổng R/H/F ngay sau B.
3. **Xét lại hồ sơ đã thay đổi.** Sau B, một nhánh có R = 38, H = 1 và ba người chờ lần lượt Mai, Nam, Duy. Mai khóa 2024 mới đạt LT101, chưa đạt CTDL102; hồ sơ công nhận tương đương CTDL102 đang chờ duyệt dù Mai có căn cứ G1. Nam khóa 2023 đã đạt LT101; kết quả phúc khảo CSDL201 mới được chốt là đạt trước lượt xét, không được học cải thiện trong nhánh này. Duy khóa 2024 có quyết định tương đương CTDL102 đã duyệt và có hiệu lực trước lượt xét, vẫn thiếu CSDL201 bắt buộc. Không ai trùng lịch hay đăng ký trùng, các điều kiện khác đạt. **Đầu ra:** quyết định cho từng người, người nhận lời mời, R/H/F sau khi mời nhưng chưa xác nhận, và các căn cứ cần lưu để giải thích quyết định.
4. **Đặc tả tranh suất cuối và phản hồi lặp.** Sau B, nhánh mới có C = 40, R = 39, H = 0. W09 và W10 đều đủ điều kiện, cùng thời điểm tiếp nhận hợp lệ nhưng số thứ tự lần lượt 009 và 010. W11 thuộc G1 gửi sau, muốn lấy thẳng chỗ còn lại. **Đầu ra:** bốn tiêu chí Given–When–Then cho: chọn người thắng; W11 đi vòng hàng; gửi lại yêu cầu W09; xác nhận và hết hạn của lời mời W09 đến sát nhau. Nêu số R/H/F sau khi giữ chỗ và hai kết quả cuối có thể xảy ra của lời mời; không cộng hai kết quả vào cùng một nhánh.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Bảng kết quả:

   | Hồ sơ | Điều kiện học | Căn cứ nhóm và nhóm hiệu lực khi xét | Chỗ tối đa đang được phép chiếm |
   |---|---|---|---:|
   | Hạnh | Đạt tiên quyết của khóa 2023 và các kiểm tra khác | Có cả căn cứ G1 và học lại; nhóm hiệu lực G1 | 1, nếu ngăn G1 có chỗ |
   | Bảo | Chưa đạt tiên quyết khóa 2024 | Có căn cứ ưu tiên nhưng chưa được đưa vào xét chỗ; không tự gán suất G1 | 0 khi điều kiện chưa đạt |
   | Chi | Đạt tiên quyết khóa 2024 và các kiểm tra khác | G2 vì cần học lại đã được xác nhận, không thuộc G1 | 1, nếu ngăn G2 có chỗ |

   Bảo phải có CTDL102 hoặc tương đương hợp lệ theo chương trình của mình; LT101 chỉ đủ cho chương trình khóa 2023. Hạnh không có thêm suất G2 vì một người chỉ có một nhóm hiệu lực và tối đa một quyền giữ hoặc xác nhận còn hiệu lực trong phạm vi bài.
2. G1 còn 16 − 12 − 2 = 2 chỗ; G2 còn 8 − 7 − 1 = 0; G0 còn 16 − 14 − 1 = 1. Tổng R = 33, H = 4, F = 3. Trước B, G0 chỉ có thể được cấp một chỗ trong ngăn mình. Tại B chuyển ba chỗ chưa bị chiếm sang quỹ chung; ngay sau chuyển vẫn R = 33, H = 4, F = 3 vì chuyển quyền sử dụng quỹ không tạo thêm sức chứa hoặc hủy bốn lời mời còn hạn.
3. Mai không nhận chỗ: hồ sơ đang chờ duyệt chưa đáp ứng CTDL102 theo CT-KTPM-2024 v2.0, nhãn G1 không miễn điều kiện. Nam không nhận chỗ: phúc khảo CSDL201 đã có hiệu lực làm mất nhu cầu học lại và nhánh này không cho học cải thiện. Duy nhận một lời mời vì tương đương áp dụng cho tiên quyết đã hiệu lực, không phải công nhận chính CSDL201. Sau mời: R = 38, H = 2, F = 0. Lưu kết quả xét từng người, chương trình áp dụng, mã và thời điểm hiệu lực quyết định tương đương/phúc khảo, khóa hàng chờ, nguồn quỹ chung và mã/hạn lời mời Duy. Mai, Nam không giữ chỗ; thông báo lý do và hướng xử lý phù hợp thay vì im lặng bỏ qua.
4. Bốn tiêu chí mẫu:

   | Mã | Given | When | Then |
   |---|---|---|---|
   | TH4-01 | W09/W10 đủ điều kiện, cùng thời điểm, 009 đứng trước 010; còn một chỗ | Chốt chọn và giữ chỗ | Chỉ W09 được giữ; W10 chờ; R = 39, H = 1, F = 0 |
   | TH4-02 | Đã qua B và có W09/W10 chờ hợp lệ trước W11 | W11 gửi yêu cầu lấy trực tiếp | W11 vào hàng sau theo khóa tiếp nhận; nhãn G1 không giúp vượt hàng chung |
   | TH4-03 | Yêu cầu W09 đã tạo lời mời còn hiệu lực | Nhận lại cùng mã yêu cầu | Trả cùng kết quả/lời mời; không tăng H hoặc tạo thứ tự mới |
   | TH4-04 | Một lời mời W09 đang giữ chỗ | Xác nhận và hết hạn được xét sát nhau | Chốt đúng một kết quả theo thời điểm ghi nhận hợp lệ và quy tắc hạn công bố; kết quả còn lại không làm thay đổi chỗ |

   Ở TH4-04, nếu xác nhận hợp lệ trong hạn được chốt thì R = 40, H = 0, F = 0. Nếu hết hạn được chốt mà không có xác nhận hợp lệ trong hạn thì, trước khi mời người tiếp theo, R = 39, H = 0, F = 1; xác nhận muộn không lấy lại chỗ cũ. Theo mục 7.1, thời điểm chốt xác nhận phải sớm hơn hạn; đúng bằng hạn không được nhận, không suy từ giờ bấm trên máy người học. Hai nhánh không thể cùng có hiệu lực cho một lời mời.

</details>

## Câu hỏi tự kiểm tra

Dùng lớp CSDL201-HK2-01, sức chứa 40 và chính sách AH-REG-2026.2 trong bài. Tại thời điểm cuối mục 8.2 có 39 đăng ký xác nhận và một lời mời W04 còn hạn. Các câu 2 và 3 là **hai nhánh độc lập**, đều xuất phát từ thời điểm này.

1. Lớp còn chỗ tự do để cấp ngay không? Vì sao chưa đủ 40 người xác nhận mà vẫn có thể hết chỗ?
2. W04 hết hạn, chưa có người thay thế. Hãy tính số đã xác nhận, số đang giữ và số chỗ tự do.
3. Một người đã xác nhận từ ngăn G1 hủy đăng ký sau mốc B, W04 vẫn còn hạn. Tính lại các số và xác định chỗ vừa trả lại thuộc quỹ nào.
4. Một người vừa thuộc diện dự kiến hoàn thành chương trình vừa cần học lại CSDL201. Trong đợt A, họ thuộc nhóm nào và có thể chiếm bao nhiêu chỗ?
5. Một người thuộc khóa 2024 đã đạt LT101 nhưng chưa đạt CTDL102, chưa có quyết định tương đương, được xác nhận thuộc diện sắp tốt nghiệp. Có được cấp chỗ vì là G1 không?
6. Hai người đủ điều kiện cùng muốn lấy chỗ cuối, trong đó một người đã ở hàng chờ trước. Chỉ kiểm tra tổng số người nhỏ hơn 40 có đủ để ra quyết định đúng không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không còn chỗ tự do: 40 − 39 − 1 = 0. W04 chưa xác nhận nhưng đang chiếm một chỗ giữ.
2. Có 39 người xác nhận, 0 chỗ đang giữ và 1 chỗ tự do. Chỉ tính lại sau khi trạng thái hết hạn đã được chốt.
3. Có 38 người xác nhận, 1 chỗ đang giữ và 1 chỗ tự do. Chỗ trả lại vào quỹ chung vì đã qua mốc B, không được tự khóa lại cho G1.
4. Nhóm hiệu lực G1; tối đa một chỗ còn hiệu lực cho học phần trong kỳ theo chính sách minh họa. Không cộng chỉ tiêu G1 và G2 cho cùng người.
5. Không. Điều kiện tiên quyết của chương trình áp dụng chưa đạt; nhãn ưu tiên không tạo ngoại lệ.
6. Không. Phải chọn đúng thứ tự theo hàng chờ và chốt cấp đúng một chỗ; kiểm tra sức chứa đơn thuần không bảo đảm công bằng hoặc tránh cấp trùng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ cơ sở, kỳ học, lớp học phần, phiên bản chính sách phân bổ và chương trình áp dụng của từng khóa.
- [ ] Xác nhận định nghĩa G1/G2/G0, căn cứ có hiệu lực và thứ tự xử lý người thuộc nhiều nhóm; không suy nhóm chỉ từ năm nhập học.
- [ ] Phân biệt lần đăng ký, lần học lại và lần thi; thi lại chưa đủ căn cứ để cấp chỗ học lại.
- [ ] Kiểm tra đúng tiên quyết của từng chương trình, trùng lịch buổi thực tế và đăng ký trùng trước khi giữ chỗ.
- [ ] Đối soát tổng chỉ tiêu ngăn không vượt C, đồng thời R + H không vượt C và không vượt từng ngăn trước B.
- [ ] Chuyển tại B chỉ các chỗ chưa bị chiếm; lời mời còn hạn không bị giải phóng lần nữa; hàng chung dùng đúng khóa tiếp nhận.
- [ ] Kiểm chứng một người nhiều nhóm, hai người tranh suất cuối và yêu cầu gửi lại không tạo thêm chỗ hoặc cơ hội xếp hàng.
- [ ] Nghiệm thu đủ nhánh xác nhận, từ chối, hết hạn, phản hồi muộn và xử lý sự kiện lặp; một lời mời chỉ có một kết quả cuối.
- [ ] Kiểm chứng phúc khảo và công nhận tín chỉ đúng đối tượng, phạm vi, ngày hiệu lực; không coi hồ sơ chờ duyệt là quyết định hợp lệ.
- [ ] Lưu lịch sử nguồn quỹ, nhóm, phiên bản căn cứ, thẩm quyền ngoại lệ và lý do quyết định; thông báo người học chỉ chứa dữ liệu được phép xem.

## Kết luận

Phân bổ chỗ theo nhóm ưu tiên là sự phối hợp giữa **điều kiện được học, quyền dự xét theo nhóm, giới hạn sức chứa và thời điểm giải phóng chỗ**.

Một cơ chế đầy đủ phải giải thích được: người học thuộc nhóm nào, theo chương trình và chính sách phiên bản nào; đang sử dụng quỹ nào; vì sao được xét trước hoặc phải chờ; và một chỗ được trả lại sẽ đi đâu. Kết quả đúng không chỉ là lớp không vượt sức chứa, mà còn là quyết định có căn cứ, nhất quán, không cấp trùng và không làm mất quyền của người đã được xác nhận ngoài quy trình được phê duyệt.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu cách mô tả nghiệp vụ, không phải căn cứ áp dụng AH-REG-2026.2. Khi dùng ở cơ sở thật phải tra quy chế và phiên bản chính sách của chính cơ sở đó; đặc biệt không sao chép thời hạn giữ chỗ của trường khác vào ví dụ 12 giờ.

1. [Oracle PeopleSoft Campus Solutions 9.2.039, Student Records: Scheduling New Classes](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/scheduling-new-classes.html).
   Tra phần Reserve Cap để đối chiếu nhóm điều kiện dành chỗ, thứ tự xét nhóm và quan hệ giữa chỉ tiêu nhóm với sức chứa lớp; cách xét nhóm của sản phẩm không mặc nhiên là chính sách An Hòa.
2. [Stanford Student Services: Enrollment Components & Troubleshooting Tips](https://studentservices.stanford.edu/my-academics/enroll-classes/enrollment-troubleshooting).
   Tra reserved seats, waitlists và điều kiện đăng ký để phân biệt chỗ dành cho nhóm với chỗ thực sự mở cho người học; xem thêm cách đổi lớp có điều kiện thành công.
3. [University of California, Riverside, Office of the Registrar: Registration Error Library](https://registrar.ucr.edu/registration-error-library).
   Tra các tình huống reserved/full, waitlist, đăng ký trùng và thành phần lớp liên kết để thiết kế lý do từ chối; thời hạn phản hồi trong tài liệu là quy định riêng của UCR, không dùng thay hạn của An Hòa.

