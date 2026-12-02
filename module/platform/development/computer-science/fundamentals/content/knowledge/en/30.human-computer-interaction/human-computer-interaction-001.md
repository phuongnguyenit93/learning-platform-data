# Người dùng, nhiệm vụ, ngữ cảnh và mục tiêu của giao diện

Một ứng dụng có thể chạy đúng theo đặc tả kỹ thuật nhưng vẫn khiến người dùng thất bại: nút đặt lịch khó tìm, thông báo lỗi không giúp sửa sai, biểu mẫu yêu cầu thông tin mà người dùng không có sẵn, hoặc giao diện chỉ hoạt động tốt trên màn hình lớn. Để thiết kế một hệ thống thực sự hữu ích, chúng ta cần hiểu **ai sử dụng**, **họ cần hoàn thành việc gì**, **họ sử dụng trong hoàn cảnh nào** và **giao diện phải đạt được kết quả gì**.

Đó là trọng tâm của **tương tác người–máy (Human–Computer Interaction, HCI)**. Trong chương **Tương tác người và máy** thuộc `COMPUTER_SCIENCE_FUNDAMENTALS`, chủ đề này kết nối khoa học máy tính với con người: chương trình có thuật toán, cấu trúc dữ liệu và trạng thái nội bộ, còn người dùng có mục tiêu, giới hạn chú ý, kinh nghiệm, điều kiện thiết bị và kỳ vọng. Một giao diện tốt tạo cầu nối rõ ràng giữa **mục tiêu của con người** và **hành vi của chương trình**, đồng thời có thể kiểm tra được bằng dữ liệu và quan sát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt người dùng trực tiếp, nhóm người dùng khác nhau và những bên liên quan đến hệ thống.
2. Mô tả nhiệm vụ dựa trên kết quả người dùng muốn đạt, thay vì chỉ liệt kê màn hình hoặc nút bấm.
3. Phân tích ngữ cảnh sử dụng theo yếu tố vật lý, thiết bị, xã hội, tổ chức và thời điểm.
4. Chuyển thông tin về người dùng – nhiệm vụ – ngữ cảnh thành mục tiêu và yêu cầu giao diện.
5. Xây dựng kịch bản sử dụng, luồng nhiệm vụ và tiêu chí thành công có thể kiểm chứng.
6. Lựa chọn cách nghiên cứu và đánh giá giao diện phù hợp, đồng thời nhận biết các giả định chưa được xác minh.

## 2. Khung phân tích: ai – làm gì – ở đâu – để đạt điều gì?

Hãy bắt đầu từ ví dụ: một người muốn đặt lịch khám trực tuyến. Họ không có nhu cầu bản chất là «nhấn nút xanh» hay «điền năm ô nhập liệu»; họ cần **chọn được lịch khám phù hợp, biết rằng lịch đã được xác nhận và có thể đến đúng giờ**.

| Câu hỏi | Thành phần HCI | Ví dụ đặt lịch khám |
|---|---|---|
| **Ai?** | Người dùng (users) | Người tự đặt lịch, người đặt hộ, nhân viên hỗ trợ |
| **Làm gì?** | Nhiệm vụ (tasks) | Tìm bác sĩ hoặc chuyên khoa, chọn giờ, xác nhận lịch |
| **Ở hoàn cảnh nào?** | Ngữ cảnh sử dụng (context of use) | Điện thoại, kết nối không ổn định, đang di chuyển hoặc ở nhà |
| **Để đạt kết quả gì?** | Mục tiêu giao diện (interface goals) | Đặt đúng lịch, ít sai sót, dễ hiểu, tiếp cận được |

Các thành phần tác động qua lại. Người dùng hiểu công nghệ nhưng đang vội có thể cần cách thao tác khác với chính họ khi có nhiều thời gian. Một tác vụ đơn giản trên máy tính với bàn phím có thể khó hơn khi thực hiện trên màn hình nhỏ bằng một tay. Cùng một giao diện có thể thành công ở phòng thử nghiệm nhưng thất bại trong môi trường sử dụng thực.

Có thể biểu diễn khung tư duy:

~~~text
Người dùng ── nhu cầu, năng lực, kinh nghiệm ─┐
Nhiệm vụ   ── kết quả, bước, độ rủi ro ───────┼─> Yêu cầu thiết kế
Ngữ cảnh   ── nơi, lúc, thiết bị, ràng buộc ───┘          │
                                                       v
                                            Giao diện và hành vi hệ thống
                                                       │
                                                       v
                                             Đo hiệu quả thực tế
                                                       │
                                                       └──> Cải tiến
~~~

Không nên chọn giải pháp như «thêm chatbot» hay «dùng giao diện tối giản» trước khi xác định nhu cầu và cách đánh giá kết quả. Một công nghệ chỉ có giá trị khi phục vụ được nhiệm vụ trong ngữ cảnh cụ thể.

## 3. Người dùng: không có một người dùng trung bình

**Người dùng** là người trực tiếp hoặc gián tiếp thực hiện công việc nhờ hệ thống. Những người cùng sử dụng một sản phẩm có thể có mục tiêu, quyền hạn, kinh nghiệm, ngôn ngữ và nhu cầu hỗ trợ khác nhau.

### 3.1. Phân biệt nhóm người và bên liên quan

| Nhóm | Vai trò | Ví dụ trong hệ thống đặt lịch |
|---|---|---|
| Người dùng chính | Thường xuyên thực hiện nhiệm vụ trọng tâm | Người tự đặt lịch khám |
| Người dùng phụ | Sử dụng ít thường xuyên hoặc xử lý tác vụ hỗ trợ | Người thân đặt lịch hộ |
| Người dùng vận hành | Quản lý dữ liệu, sửa lỗi hoặc hỗ trợ quy trình | Nhân viên tiếp nhận xác nhận, chuyển lịch |
| Người chịu ảnh hưởng | Không trực tiếp dùng giao diện nhưng bị ảnh hưởng bởi kết quả | Bác sĩ có danh sách lịch hẹn |
| Bên liên quan khác | Có mục tiêu, nguồn lực hoặc trách nhiệm với hệ thống | Đơn vị vận hành, bộ phận an toàn dữ liệu |

Đây là những **vai trò trong tình huống**, không phải nhãn cố định cho một con người. Một người có thể vừa là bệnh nhân vừa đặt lịch hộ người thân. Giao diện cần phân biệt hành động «đặt cho bản thân» và «đặt cho người khác» nếu thông tin và quyền sử dụng khác nhau.

### 3.2. Các thuộc tính có thể làm thay đổi thiết kế

- **Kiến thức và kinh nghiệm:** người mới có thể cần hướng dẫn, người dùng thành thạo có thể muốn thao tác nhanh và ít lặp lại.
- **Mục tiêu và động cơ:** một người muốn tìm giờ gần nhất; người khác ưu tiên đúng bác sĩ đã khám trước đó.
- **Ngôn ngữ và thuật ngữ:** từ nội bộ như «phân hệ tiếp nhận» có thể khó hiểu hơn «Đặt lịch khám».
- **Năng lực và cách tương tác:** người dùng có thể sử dụng bàn phím, trình đọc màn hình, phóng to chữ, điều khiển giọng nói hoặc tương tác chạm.
- **Khả năng tập trung và trí nhớ làm việc:** tiếng ồn, thông báo và áp lực thời gian ảnh hưởng đến việc đọc hiểu và ra quyết định.
- **Điều kiện kinh tế, kết nối và thiết bị:** không phải ai cũng có điện thoại đời mới, mạng ổn định hay gói dữ liệu không giới hạn.
- **Mối quan tâm về quyền riêng tư và mức độ tin tưởng:** người dùng có thể không muốn nhập thông tin nhạy cảm ở nơi công cộng.

Không được suy diễn nhu cầu chỉ từ độ tuổi, nghề nghiệp hoặc tình trạng của một nhóm. Hai người cùng độ tuổi có thể sử dụng công nghệ rất khác nhau. **Nghiên cứu hành vi và rào cản thực tế** đáng tin cậy hơn các khuôn mẫu xã hội.

### 3.3. Phân nhóm theo sự khác biệt có ý nghĩa

Một phân khúc có ích là nhóm có **mục tiêu, hành vi hoặc ràng buộc tác động đến cách thiết kế**. Ví dụ:

| Phân nhóm theo tình huống | Khác biệt quan trọng | Hệ quả cần xem xét |
|---|---|---|
| Tự đặt lịch lần đầu | Chưa biết thuật ngữ và quy trình | Giải thích bước hiện tại, cách đổi lịch, kết quả cuối |
| Đặt lịch lặp lại | Đã biết thông tin và có lịch sử | Gợi ý thông tin đã xác thực, giảm thao tác nhập lại |
| Đặt hộ người khác | Dữ liệu người được khám khác người thao tác | Xác nhận danh tính/người được đặt, kiểm tra quyền phù hợp |
| Dùng trình đọc màn hình | Đọc thông tin tuần tự qua cấu trúc ngữ nghĩa | Nhãn rõ, thứ tự focus hợp lý, thông báo trạng thái truy cập được |

Một nhóm có thể chồng lấn với nhóm khác: người đặt hộ cũng có thể là người dùng mới và sử dụng công nghệ hỗ trợ. Vì vậy, thiết kế cần kiểm tra các **tổ hợp tình huống quan trọng**, không giả định mỗi người chỉ thuộc đúng một nhóm.

## 4. Nhiệm vụ: mô tả kết quả trước khi liệt kê thao tác

**Nhiệm vụ (task)** là công việc người dùng cần thực hiện để đạt một kết quả. **Hành động giao diện** như nhấn nút, kéo thả hay nhập văn bản là cách hệ thống hiện thực hóa nhiệm vụ, không phải mục tiêu tự thân.

Ví dụ:

- **Mục tiêu người dùng:** đặt được lịch gặp bác sĩ phù hợp vào thời gian có thể đến.
- **Nhiệm vụ:** xem lựa chọn, chọn lịch, cung cấp thông tin cần thiết, xác nhận.
- **Hành động giao diện:** chạm bộ lọc, chọn khung giờ, điền biểu mẫu, nhấn nút.
- **Kết quả thành công:** một lịch hẹn hợp lệ được lưu, người dùng nhận mã và thông tin xác nhận chính xác.

Nếu chỉ ghi yêu cầu «màn hình có nút Gửi», ta chưa biết liệu người dùng có đạt mục tiêu hay chưa. Ngược lại, từ nhiệm vụ rõ ràng có thể thiết kế nhiều giao diện tương đương và kiểm thử cách nào hiệu quả hơn.

### 4.1. Những thuộc tính cần khảo sát cho mỗi nhiệm vụ

| Thuộc tính | Câu hỏi nên hỏi |
|---|---|
| Mục tiêu | Người dùng coi điều gì là hoàn thành? |
| Tần suất | Thực hiện hằng ngày, thỉnh thoảng hay một lần? |
| Mức độ quan trọng | Thất bại gây bất tiện, tốn tiền hay hậu quả nghiêm trọng? |
| Điều kiện đầu vào | Cần có dữ liệu, giấy tờ hoặc quyền truy cập nào trước khi bắt đầu? |
| Trình tự và phụ thuộc | Bước nào bắt buộc trước, bước nào có thể linh hoạt? |
| Khả năng gián đoạn | Người dùng có thể bị cuộc gọi, mất mạng hoặc phải chuyển thiết bị không? |
| Lỗi thường gặp | Nhập sai, chọn nhầm, hiểu nhầm, dữ liệu hết hạn? |
| Cách phục hồi | Có sửa, hủy, làm lại hoặc xác minh trạng thái không? |
| Kết quả và phản hồi | Người dùng biết chắc thành công bằng cách nào? |

Tần suất và độ rủi ro thường ảnh hưởng đến thiết kế: tác vụ thường xuyên cần tốc độ và khả năng thao tác lặp; tác vụ hiếm nhưng rủi ro cao cần giải thích, xác nhận và khả năng kiểm tra lại thông tin.

### 4.2. Phân rã nhiệm vụ (task analysis)

Phân tích nhiệm vụ có thể bắt đầu từ một mục tiêu lớn rồi tách thành các nhiệm vụ con. Đây là mô hình khái niệm để hiểu công việc; không đồng nhất với cấu trúc menu của ứng dụng.

~~~text
Mục tiêu: Có một lịch khám đã được xác nhận
  1. Xác định nhu cầu khám
     1.1. Chọn chuyên khoa hoặc bác sĩ phù hợp
     1.2. Kiểm tra địa điểm, chi phí/thông tin cần biết
  2. Tìm thời gian khả dụng
     2.1. Xem khung giờ còn trống
     2.2. Chọn giờ có thể đến
  3. Cung cấp thông tin hợp lệ
     3.1. Xác định người sẽ được khám
     3.2. Kiểm tra thông tin liên hệ
  4. Xác nhận và kiểm tra kết quả
     4.1. Xem lại lịch đã chọn
     4.2. Xác nhận
     4.3. Nhận và lưu thông tin lịch hẹn
~~~

**Trường hợp khác thường:** khung giờ vừa được người khác đặt, kết nối đứt khi xác nhận, người dùng muốn đổi lịch hoặc thông tin được nhập cho người khác. Mô hình nhiệm vụ tốt cần ghi cả các nhánh này thay vì chỉ mô tả «happy path».

### 4.3. Tác vụ thực tế khác tác vụ trong bản thiết kế

Một quy trình có vẻ hợp lý trên giấy có thể không phản ánh thực tế. Người dùng có thể:

- Hỏi người thân trước khi chốt giờ.
- Chụp ảnh thông tin để xem sau.
- Bắt đầu trên điện thoại rồi tiếp tục ở máy tính.
- Tạm dừng giữa chừng vì cần tìm giấy tờ.
- Thao tác lại sau khi không chắc yêu cầu vừa rồi đã được gửi hay chưa.

Quan sát những tình huống này giúp phát hiện nhu cầu **lưu tiến độ**, **cung cấp trạng thái rõ ràng** hoặc **xác nhận thao tác duy nhất**. Đây là những yêu cầu dễ bị bỏ sót nếu chỉ liệt kê màn hình.

## 5. Ngữ cảnh sử dụng: giao diện hoạt động trong đời sống thực

**Ngữ cảnh sử dụng (context of use)** bao gồm người dùng, nhiệm vụ, trang thiết bị và môi trường vật lý – xã hội – tổ chức mà việc tương tác diễn ra. Ngữ cảnh không chỉ là kích thước màn hình.

### 5.1. Năm nhóm yếu tố quan trọng

| Yếu tố ngữ cảnh | Ví dụ | Tác động có thể có |
|---|---|---|
| **Vật lý** | Ngoài trời chói sáng, phòng chờ đông, tay đang bận | Cần độ tương phản đủ tốt, mục tiêu chạm dễ thao tác, đọc nhanh |
| **Kỹ thuật** | Màn hình nhỏ, mạng chập chờn, thiết bị cũ, trình đọc màn hình | Cần hiển thị tiến trình, tối ưu tải, hỗ trợ công nghệ hỗ trợ |
| **Thời gian** | Người dùng vội hoặc bị ngắt quãng | Giảm bước thừa, bảo toàn dữ liệu, xử lý tiếp tục |
| **Xã hội và riêng tư** | Sử dụng cạnh người lạ; đặt hộ người thân | Hạn chế lộ thông tin, phân biệt tài khoản và người hưởng dịch vụ |
| **Tổ chức và quy trình** | Quy định xác minh, lịch do nhân viên duyệt, giờ làm việc | Nội dung thông báo và điều kiện hoàn thành phải khớp quy trình thật |

Ví dụ, một nút có kích thước tốt vẫn có thể khó sử dụng nếu việc nhấn sẽ thực hiện một thao tác tài chính không thể thu hồi. Khi đó cần xem xét bước xác nhận hoặc khả năng hoàn tác, không chỉ xử lý bố cục.

### 5.2. Bối cảnh làm thay đổi định nghĩa của «dễ dùng»

Cùng là tìm thông tin, trải nghiệm trên máy tính ở bàn làm việc khác với trải nghiệm trên điện thoại trong lúc di chuyển. Trong ngữ cảnh thứ hai, người dùng dễ bị gián đoạn, có thể dùng một tay, mạng không ổn định và khó nhớ nội dung màn hình trước. Hệ quả có thể là:

- Cho biết người dùng đang ở bước nào và còn những gì cần làm.
- Không bắt nhập lại toàn bộ nếu mất kết nối ngắn hạn.
- Tránh buộc người dùng ghi nhớ mã hoặc giá trị từ màn hình trước.
- Thông báo đã nhận yêu cầu hay chưa, nhất là với thao tác tạo dữ liệu.
- Cho phép xem lại thông tin trước khi xác nhận tác vụ có rủi ro.

Đây là các giả thuyết thiết kế hợp lý dựa trên ngữ cảnh; cần quan sát và thử nghiệm để xác định mức ưu tiên thực tế.

### 5.3. Khả năng tiếp cận là một phần của ngữ cảnh

Người dùng có thể tương tác bằng bàn phím, thao tác chạm, chuột, công nghệ đọc màn hình hoặc phóng to nội dung. Ngoài những nhu cầu hỗ trợ dài hạn, ai cũng có thể gặp **giới hạn tạm thời**: tay bị thương, màn hình dưới nắng, kết nối chậm hoặc môi trường ồn.

Thiết kế có tính tiếp cận không chỉ là bổ sung một chế độ đặc biệt. Ngay từ yêu cầu cơ bản, cần suy nghĩ về:

- Nội dung và nhãn có nghĩa khi đọc bằng trình đọc màn hình.
- Điều khiển bằng bàn phím và chỉ báo vị trí focus.
- Thông tin quan trọng không chỉ được biểu thị bằng màu sắc.
- Tương phản, phóng to chữ và bố cục khi kích thước hiển thị thay đổi.
- Thông báo lỗi giải thích cách sửa; thời hạn thao tác phù hợp ngữ cảnh.
- Hạn chế chuyển động gây mất tập trung, hỗ trợ tùy chọn giảm chuyển động khi cần.

Với sản phẩm web, các hướng dẫn như **WCAG** cung cấp tiêu chí kiểm chứng khả năng tiếp cận. Tuy nhiên, đạt một danh sách tiêu chí kỹ thuật vẫn cần được bổ sung bằng thử nghiệm nhiệm vụ với người sử dụng công nghệ hỗ trợ.

## 6. Mục tiêu giao diện: từ «đẹp» đến giá trị kiểm chứng được

Một **mục tiêu giao diện** diễn tả chất lượng mà hệ thống cần hỗ trợ khi người dùng thực hiện nhiệm vụ trong ngữ cảnh xác định. Không nên chỉ ghi «hiện đại», «thân thiện» hoặc «dễ dùng» nếu chưa nêu cách kiểm tra.

Trong HCI, **usability (tính khả dụng)** thường được phân tích theo:

1. **Effectiveness (hiệu lực):** người dùng đạt mục tiêu chính xác và đầy đủ đến mức nào.
2. **Efficiency (hiệu suất sử dụng):** họ cần bao nhiêu thời gian, công sức hoặc tài nguyên để đạt kết quả.
3. **Satisfaction (sự hài lòng):** cảm nhận, mức độ thoải mái và sự chấp nhận của người dùng trong ngữ cảnh đó.

Ba khía cạnh này gắn với cách nhìn về usability trong **ISO 9241-11**. Bên cạnh đó, tùy sản phẩm còn cần xem xét khả năng học, khả năng ghi nhớ, phòng tránh và phục hồi lỗi, khả năng tiếp cận, tính đáng tin cậy, bảo mật và quyền riêng tư.

| Mục tiêu | Câu hỏi kiểm tra | Ví dụ chỉ số |
|---|---|---|
| Hoàn thành đúng | Người dùng có đặt đúng bác sĩ, giờ và người được khám? | Tỷ lệ hoàn thành nhiệm vụ chính xác |
| Làm nhanh và ít nỗ lực | Cần bao lâu và bao nhiêu thao tác có ý nghĩa? | Thời gian hoàn thành, số lần quay lại sửa |
| Hiểu được trạng thái | Người dùng có biết hồ sơ đang chờ hay đã xác nhận? | Tỷ lệ trả lời đúng câu hỏi trạng thái |
| Phòng tránh lỗi | Có bao nhiêu lần chọn nhầm hoặc nhập sai? | Số lỗi nghiêm trọng trên mỗi nhiệm vụ |
| Phục hồi được | Người dùng có sửa lỗi mà không bắt đầu lại? | Tỷ lệ phục hồi thành công |
| Tiếp cận được | Các cách tương tác cần thiết có thực hiện được nhiệm vụ? | Hoàn thành bằng bàn phím/trình đọc màn hình |
| Tin cậy và an toàn | Người dùng có hiểu dữ liệu nào được gửi, chia sẻ? | Tỷ lệ hiểu đúng xác nhận/quyền dữ liệu |
| Hài lòng | Trải nghiệm được đánh giá ra sao, vì sao? | Câu hỏi sau tác vụ và nhận xét định tính |

Không có một chỉ số duy nhất đại diện toàn bộ chất lượng. Thời gian hoàn thành thấp nhưng tỷ lệ chọn nhầm cao không phải thành công; số lượt nhấn ít nhưng người dùng không hiểu trạng thái cũng có vấn đề.

### 6.1. Phân biệt mục tiêu người dùng, mục tiêu tổ chức và mục tiêu kỹ thuật

Ba loại mục tiêu có liên hệ nhưng không trùng nhau:

- **Mục tiêu người dùng:** đặt được một lịch khám phù hợp và rõ ràng.
- **Mục tiêu tổ chức:** giảm công việc xác minh thủ công hoặc giảm tỷ lệ không đến khám.
- **Mục tiêu kỹ thuật:** phản hồi trong giới hạn độ trễ, bảo đảm khả dụng và bảo vệ dữ liệu.

Thiết kế cần cân bằng và làm rõ xung đột. Ví dụ, giảm số bước có thể giúp tốc độ nhưng nếu bỏ màn hình xác nhận ở thao tác có rủi ro, tỷ lệ sai có thể tăng. Thêm nhiều trường dữ liệu có thể phục vụ vận hành nhưng làm người dùng không hoàn thành nhiệm vụ.

**Trải nghiệm người dùng (UX)** rộng hơn usability ở một màn hình: nó có thể bao gồm kỳ vọng trước khi dùng, cảm nhận trong quá trình sử dụng, niềm tin và hậu quả sau khi hoàn tất. Một biểu mẫu dùng được vẫn tạo trải nghiệm kém nếu lịch đặt thành công nhưng thông tin đến nơi khám mơ hồ.

### 6.2. Viết mục tiêu có phạm vi và ngưỡng đo

Thay vì:

> «Giao diện đặt lịch phải đơn giản, trực quan và nhanh.»

Hãy dùng một phát biểu có thể kiểm tra:

> «Trong bài kiểm thử với người tự đặt lịch lần đầu trên điện thoại, ít nhất 9/10 người tham gia hoàn thành việc đặt đúng ngày, giờ và người được khám mà không cần trợ giúp; thời gian trung vị không quá 4 phút. Khi máy chủ không xác nhận được, giao diện không được hiển thị nhầm là đã đặt lịch thành công.»

Các ngưỡng **9/10** và **4 phút** ở đây là **mục tiêu giả định để minh họa cách viết**, không phải tiêu chuẩn phổ quát hay kết quả đo thực tế. Khi triển khai, cần xác định độ khó nhiệm vụ, cách chọn mẫu, dữ liệu gốc và giới hạn kinh doanh để chọn ngưỡng hợp lý.

## 7. Nghiên cứu nhu cầu: quan sát trước khi khẳng định

Giả định của nhóm thiết kế rất dễ khác với hành vi thật. Nghiên cứu người dùng giúp tìm hiểu **vì sao** họ hành động, khó khăn xuất hiện ở đâu, và điều kiện nào làm thay đổi kết quả.

| Phương pháp | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Phỏng vấn | Cần biết mục tiêu, cách hiểu, kinh nghiệm và động cơ | Điều người tham gia kể có thể khác hành vi thực tế |
| Quan sát tại ngữ cảnh sử dụng | Cần hiểu thao tác, gián đoạn, công cụ phụ và môi trường | Cần sự đồng ý và hạn chế ghi dữ liệu nhạy cảm |
| Phân tích nhiệm vụ | Cần mô tả các bước, điều kiện, rẽ nhánh và lỗi | Kiểm tra mô hình với người làm việc thực tế |
| Nhật ký sử dụng (diary study) | Hành vi kéo dài theo ngày/tuần, khó quan sát một lần | Kết quả phụ thuộc mức độ ghi chép và duy trì |
| Khảo sát | Cần đánh giá phân bố ý kiến hay nhu cầu trên mẫu lớn hơn | Câu hỏi dẫn dắt và mẫu lệch có thể làm kết quả sai |
| Phân tích dữ liệu sản phẩm | Cần thấy hành vi tổng hợp và điểm rời luồng | Không tự giải thích được động cơ hoặc trải nghiệm bên trong |
| Kiểm thử khả dụng | Cần biết người dùng có thực hiện được tác vụ trên mẫu giao diện hay không | Nhiệm vụ và điều kiện thử phải giống thực tế ở mức đủ dùng |

### 7.1. Hỏi về trải nghiệm cụ thể thay vì nhận ý kiến chung

Một số câu hỏi hữu ích:

- «Lần gần nhất bạn đặt lịch khám diễn ra như thế nào, từ lúc bắt đầu đến khi nhận xác nhận?»
- «Bạn cần biết những gì trước khi quyết định chọn một giờ?»
- «Có lúc nào bạn không chắc thao tác đã thành công hay chưa? Bạn đã làm gì?»
- «Trong tình huống mất mạng giữa chừng, bạn thường thử lại hay liên hệ trực tiếp?»
- «Bạn đã dùng những thông tin hoặc công cụ nào bên ngoài ứng dụng?»

Hạn chế câu hỏi dẫn dắt như «Bạn có thích một nút đặt lịch lớn màu xanh không?». Câu trả lời thích/không thích chưa cho biết giải pháp ấy có giúp hoàn thành nhiệm vụ hay không.

### 7.2. Phân biệt dữ liệu, diễn giải và giả thuyết

Ví dụ sau khi quan sát:

- **Quan sát:** 4 trong 6 người tham gia quay lại màn hình chọn giờ để đọc lại địa điểm khám.
- **Diễn giải khả dĩ:** người dùng cần kiểm tra đồng thời thời gian và địa điểm trước xác nhận.
- **Giả thuyết thiết kế:** hiển thị địa điểm ngay trên màn hình tóm tắt có thể giảm việc quay lại.
- **Cách kiểm tra:** so sánh tỷ lệ quay lại và tỷ lệ chọn sai địa điểm trong bài thử tiếp theo.

Sáu người tham gia có thể giúp phát hiện vấn đề nhưng không đủ để suy ra một tỷ lệ chính xác cho toàn bộ người dùng. Cần ghi rõ kích thước mẫu, nguồn tuyển chọn và bối cảnh khi báo cáo.

Khi nghiên cứu, thu thập **tối thiểu dữ liệu cần thiết**, bảo vệ thông tin nhận dạng và thông tin nhạy cảm, xin đồng ý phù hợp và cho phép người tham gia dừng thử nghiệm. Trong lĩnh vực khám chữa bệnh, tránh lưu dữ liệu bệnh án thật vào bản thử nghiệm hoặc bản ghi màn hình nếu không có cơ sở và biện pháp bảo vệ tương ứng.

## 8. Từ nghiên cứu đến persona, kịch bản và công việc cần hoàn thành

Thông tin nghiên cứu thường nhiều và rời rạc. Các mô hình như persona, kịch bản và bản đồ hành trình giúp nhóm thiết kế giữ trọng tâm trên tình huống sử dụng.

**Persona** là hình mẫu tổng hợp đại diện cho một nhóm nhu cầu/hành vi có bằng chứng; nó không phải một người thật và không nên được tạo chỉ bằng suy đoán.

Ví dụ persona **minh họa, chưa được xác thực**:

| Thuộc tính | Nội dung |
|---|---|
| Vai trò | Người dùng tự đặt lịch khám lần đầu |
| Mục tiêu | Biết chắc bác sĩ, địa điểm và thời gian khám phù hợp |
| Rào cản | Không quen thuật ngữ chuyên khoa; khó biết lịch đã xác nhận hay chỉ đang chờ |
| Ngữ cảnh | Điện thoại, có thể đang di chuyển và bị gián đoạn |
| Hỗ trợ cần thiết | Từ ngữ rõ ràng, tóm tắt lịch, thông báo trạng thái và cách sửa thông tin |

Persona không nên được hiểu là «mọi người mới đều như vậy». Để tránh thiết kế theo giả định hẹp, cần bổ sung dữ liệu và tình huống trái với persona ban đầu.

**Kịch bản (scenario)** kể một tình huống có mục tiêu, ngữ cảnh và kết quả:

> «Minh cần đặt lịch cho mẹ vào buổi sáng. Minh đang dùng điện thoại tại nơi làm việc và chỉ có vài phút. Minh cần biết mình đang nhập thông tin cho ai, chọn được giờ còn trống và kiểm tra lại tên người được khám trước khi xác nhận.»

**Jobs to be done** mô tả «công việc» người dùng muốn hệ thống giúp hoàn thành, chẳng hạn:

> «Khi cần sắp xếp lịch khám giữa lịch làm việc bận rộn, tôi muốn nhìn thấy ngay các khung giờ có thể đến và nhận xác nhận rõ ràng, để chủ động lên kế hoạch mà không phải gọi điện kiểm tra.»

Ba cách mô tả bổ sung cho nhau:

- Persona: **ai** có kiểu nhu cầu và rào cản nào.
- Scenario: **điều gì diễn ra** trong hoàn cảnh cụ thể.
- Job to be done: **tiến bộ/kết quả** người dùng đang cố đạt.

Không phải dự án nào cũng cần tạo đủ ba tài liệu; chỉ tạo công cụ mô hình hóa thực sự hỗ trợ ra quyết định.

## 9. Luồng nhiệm vụ và trạng thái hệ thống

Một **task flow** mô tả những bước chính người dùng trải qua để đạt mục tiêu. Khi chuyển từ nhu cầu sang thiết kế, cần mô tả rõ trạng thái hệ thống và ngoại lệ, vì cùng một nút «Xác nhận» có thể dẫn đến nhiều kết quả.

~~~mermaid
flowchart TD
    A["Bắt đầu: cần đặt lịch khám"] --> B["Chọn bác sĩ/chuyên khoa"]
    B --> C["Xem giờ còn trống"]
    C --> D["Chọn khung giờ và người được khám"]
    D --> E["Kiểm tra tóm tắt"]
    E --> F{"Thông tin đúng?"}
    F -->|"Chưa đúng"| D
    F -->|"Đúng"| G["Gửi yêu cầu đặt lịch"]
    G --> H{"Kết quả xử lý?"}
    H -->|"Đã xác nhận"| I["Hiển thị mã lịch, giờ, địa điểm"]
    H -->|"Hết chỗ / lỗi hợp lệ"| J["Giải thích, cho chọn giờ khác"]
    J --> C
    H -->|"Chưa rõ kết quả / timeout"| K["Tra cứu trạng thái yêu cầu"]
    K --> L{"Đã có kết quả?"}
    L -->|"Đã xác nhận"| I
    L -->|"Chưa thể xác định"| M["Thông báo rõ và cách tiếp tục an toàn"]
~~~

Sơ đồ bộc lộ hai yêu cầu quan trọng:

1. Hết chỗ là một **trường hợp nghiệp vụ** cần được giải thích để người dùng chọn phương án khác.
2. Timeout phía máy khách **không chứng minh** rằng hệ thống chưa ghi lịch. Gửi lại yêu cầu tạo lịch một cách mù quáng có thể làm trùng lịch; cần tra cứu trạng thái hoặc dùng cơ chế định danh yêu cầu phù hợp.

Đây là điểm nối HCI với khoa học máy tính: cách thiết kế giao diện phụ thuộc vào **máy trạng thái**, **giao dịch dữ liệu**, **tính nhất quán** và **xử lý lỗi** bên dưới. Một thông báo «Thành công» phải dựa trên trạng thái thực sự được xác nhận, không chỉ dựa vào việc người dùng đã nhấn nút.

### 9.1. Chuyển yêu cầu người dùng thành mô hình trạng thái

Ví dụ mô hình dữ liệu đơn giản cho một yêu cầu đặt lịch:

~~~json
{
  "requestId": "req_example_001",
  "patientDisplayName": "Nguyen A",
  "doctorId": "doctor_12",
  "slotId": "slot_2027_03_04_0900",
  "status": "pending"
}
~~~

Các trạng thái có thể gồm `draft`, `pending`, `confirmed`, `rejected`, `cancelled` theo quy trình thực tế. Giao diện phải diễn giải từng trạng thái bằng ngôn ngữ người dùng hiểu, ví dụ «Đang chờ xác nhận» thay cho «Pending». Tên và cấu trúc trường là minh họa, không phải chuẩn chung.

Một hành động của người dùng có thể cần:

- **Kiểm tra đầu vào:** dữ liệu hợp lệ trước khi gửi.
- **Xác nhận của máy chủ:** biết thao tác có được lưu thành công không.
- **Phản hồi tiến trình:** tránh người dùng bấm nhiều lần vì không thấy gì xảy ra.
- **Phục hồi khi lỗi:** giữ dữ liệu đã nhập, cung cấp cách sửa hoặc liên hệ hỗ trợ.
- **Trạng thái sau tác vụ:** người dùng có mã xác nhận, địa điểm, thời gian, cách đổi/hủy.

Đối với thao tác tạo hay thanh toán, cơ chế chống xử lý trùng và logic phục hồi cần được giải quyết ở **phía hệ thống**, không chỉ bằng cách vô hiệu hóa nút trên giao diện.

## 10. Biến thông tin người dùng, nhiệm vụ và ngữ cảnh thành yêu cầu thiết kế

Một yêu cầu tốt có thể truy ngược về bằng chứng hoặc giả thuyết, chỉ ra tình huống áp dụng và có cách xác minh.

| Bằng chứng / giả thuyết | Vấn đề cần giải quyết | Yêu cầu giao diện | Cách kiểm tra |
|---|---|---|---|
| Người dùng phải so sánh giờ và địa điểm | Dễ chọn sai địa điểm | Hiển thị giờ, bác sĩ, địa điểm trong một tóm tắt trước xác nhận | Quan sát lỗi chọn sai trong tác vụ |
| Người dùng có thể mất kết nối | Không biết yêu cầu đã được lưu | Phân biệt đang gửi, đã xác nhận, chưa rõ kết quả | Kiểm thử mô phỏng timeout sau xử lý |
| Người dùng có thể đặt hộ | Có nguy cơ nhầm thông tin cá nhân | Hiển thị rõ tên người được khám; xác minh quyền hợp lệ | Bài thử đặt hộ, kiểm tra sai danh tính |
| Người dùng dùng bàn phím | Khó tiếp cận thành phần chỉ hỗ trợ chạm | Thứ tự focus, điều khiển và nhãn đúng ngữ nghĩa | Kiểm thử hoàn thành chỉ với bàn phím |
| Người dùng có thể bị gián đoạn | Phải nhập lại dữ liệu | Lưu tiến độ an toàn trong thời hạn phù hợp | Kiểm thử tải lại/tiếp tục tác vụ |

### 10.1. Ví dụ một yêu cầu kiểm chứng được

**Yêu cầu:** «Khi người dùng gửi lịch hẹn, hệ thống phải hiển thị trạng thái đang xử lý, chỉ thông báo xác nhận khi có kết quả xác thực từ máy chủ và cung cấp cơ chế tra cứu nếu yêu cầu bị timeout.»

**Kiểm chứng:** gây lỗi mất phản hồi sau khi máy chủ đã tạo lịch; giao diện không hiển thị thất bại chắc chắn khi kết quả còn chưa rõ, không tự tạo lịch thứ hai và hướng dẫn người dùng kiểm tra trạng thái.

Yêu cầu trên kết nối mục tiêu «biết chắc lịch đã đặt» với **thiết kế tương tác** và **tính đúng đắn của trạng thái phía máy chủ**.

### 10.2. Ví dụ từ mục tiêu khả năng tiếp cận đến cấu trúc HTML

Với giao diện web, một ô nhập nên có nhãn liên kết tường minh và thông báo lỗi có thể được công nghệ hỗ trợ đọc. Đoạn mã rút gọn:

~~~html
<label for="appointment-date">Ngày khám</label>
<input
  id="appointment-date"
  name="appointment-date"
  type="date"
  required
  aria-describedby="date-help"
/>
<p id="date-help">Chọn ngày còn nhận lịch.</p>
~~~

Ví dụ này minh họa **liên hệ giữa nhãn và trường nhập**; nó chưa đủ làm một biểu mẫu hoàn chỉnh. Trong sản phẩm thực, cần bổ sung kiểm tra dữ liệu, thông báo lỗi có liên kết đến trường sai, hỗ trợ bàn phím, quản lý focus và cách thông báo kết quả xác nhận. Tính hữu dụng của kiểu nhập ngày cũng cần thử trên thiết bị và với nhóm người dùng mục tiêu.

## 11. Đo lường: biết giao diện có đạt mục tiêu hay không

Một thiết kế có thể được đánh giá qua **quan sát định tính** (người dùng lúng túng ở đâu, vì sao) và **dữ liệu định lượng** (bao nhiêu người hoàn thành, mất bao lâu). Hai loại dữ liệu trả lời các câu hỏi khác nhau.

### 11.1. Xác định nhiệm vụ, mẫu thử và cách tính

Giả sử thử nghiệm nhiệm vụ «đặt lịch cho người thân trên điện thoại» với 12 người tham gia. Định nghĩa:

- **Hoàn thành đúng:** tạo được đúng một lịch hẹn cho đúng người, bác sĩ, ngày và giờ.
- **Tự hoàn thành:** không cần người điều phối gợi ý vị trí hay bước tiếp theo.
- **Thời gian:** tính từ khi bắt đầu nhiệm vụ đến khi người dùng nhận ra kết quả đã xác nhận.
- **Lỗi nghiêm trọng:** tạo sai người được khám, sai giờ hoặc thực hiện trùng mà người dùng không phát hiện.

Ví dụ giả định có 9/12 người tự hoàn thành đúng:

\[
\text{Tỷ lệ hoàn thành đúng} = \frac{9}{12}\times 100\% = 75\%.
\]

Con số **75% chỉ minh họa cách tính**, không phải dữ liệu nghiên cứu hay ngưỡng chất lượng mặc định. Với mẫu 12 người, tỷ lệ quan sát có mức bất định cao và không nên dùng một mình để suy ra kết quả toàn bộ khách hàng.

### 11.2. Các chỉ số đi cùng nhau

| Chỉ số | Điều nó giúp phát hiện | Giới hạn cần nhớ |
|---|---|---|
| Tỷ lệ hoàn thành đúng | Nhiệm vụ có đạt mục tiêu hay không | Phải xác định «đúng» từ trước |
| Thời gian hoàn thành | Mức nỗ lực, tốc độ | Nhanh nhưng sai không phải tốt |
| Tỷ lệ lỗi và lỗi nghiêm trọng | Điểm dễ nhầm, nguy cơ hậu quả | Không nên đánh đồng mọi lỗi |
| Tỷ lệ cần trợ giúp | Nơi giao diện thiếu tự giải thích | Người điều phối phải có quy tắc hỗ trợ nhất quán |
| Số lần quay lại, sửa dữ liệu | Vướng mắc của luồng hoặc thiếu thông tin | Có thể là hành vi kiểm tra hợp lý, cần xem ngữ cảnh |
| Nhận xét sau nhiệm vụ | Cảm nhận, mức tin tưởng và nguyên nhân khó khăn | Người dùng có thể đánh giá tốt dù vừa thao tác sai |
| Tỷ lệ bỏ dở trong dữ liệu sản phẩm | Điểm rời luồng thực tế | Không biết lý do nếu thiếu nghiên cứu bổ sung |

Không nên dùng riêng **tỷ lệ nhấn nút** hoặc **số lượt xem trang** để khẳng định người dùng thành công. Người dùng có thể nhấn nhiều vì giao diện khó hiểu; tỷ lệ chuyển đổi cũng có thể thay đổi do giá, nguồn truy cập hoặc dịch vụ phía sau.

### 11.3. Viết tiêu chí chấp nhận có điều kiện

Một ví dụ mục tiêu trước thử nghiệm, được đánh dấu là **giả định**:

| Mục tiêu | Ngữ cảnh kiểm thử | Ngưỡng mục tiêu minh họa |
|---|---|---|
| Đặt đúng lịch, tự hoàn thành | Người mới, điện thoại phổ biến | Ít nhất 10/12 người |
| Không tạo lịch trùng khi mất phản hồi | Giả lập mạng lỗi sau xử lý | 0 lịch trùng trong các trường hợp thử |
| Đọc được trạng thái xác nhận | Sau khi gửi thành công/chờ xác nhận | Tất cả người thử phân biệt đúng hai trạng thái |
| Hoàn thành bằng bàn phím | Người dùng điều khiển không cần chuột | Mọi bước cốt lõi đều thực hiện được |

Các ngưỡng này nên được điều chỉnh theo mức rủi ro và dữ liệu thực tế. Với vấn đề bảo mật, an toàn hoặc tác động tài chính nghiêm trọng, một tỷ lệ trung bình tốt không bù được lỗi nghiêm trọng chưa được xử lý.

## 12. Một quy trình thiết kế lấy con người làm trung tâm

Quy trình dưới đây giúp giữ liên hệ giữa khám phá nhu cầu và đánh giá kết quả:

~~~mermaid
flowchart LR
    A["Hiểu người dùng và ngữ cảnh"] --> B["Mô tả nhiệm vụ thực"]
    B --> C["Xác định mục tiêu, yêu cầu"]
    C --> D["Phác thảo giao diện / prototype"]
    D --> E["Thử với người dùng và đo"]
    E --> F{"Đạt mục tiêu?"}
    F -->|"Chưa"| A
    F -->|"Đạt trong phạm vi thử"| G["Triển khai, theo dõi thực tế"]
    G --> A
~~~

### Bước 1 — Xác định phạm vi và những điều chưa biết

Nêu rõ tác vụ cốt lõi, nhóm người dùng liên quan, rủi ro của sai sót, ràng buộc kỹ thuật và các giả định chưa có bằng chứng. Ví dụ: «Người dùng có thể đọc tóm tắt lịch trước khi xác nhận» là một giả định cần kiểm chứng nếu luồng hiện tại chỉ có một nút gửi.

### Bước 2 — Thu thập bằng chứng

Quan sát hoặc phỏng vấn trong tình huống phù hợp. Chú ý các trường hợp ít gặp nhưng rủi ro cao: mất mạng, nhầm người được khám, cần đổi lịch, sử dụng công nghệ hỗ trợ.

### Bước 3 — Lập nhiệm vụ và tiêu chí thành công

Định nghĩa mục tiêu người dùng, điều kiện bắt đầu, các bước chính, ngoại lệ, trạng thái cuối và thước đo. Đừng biến phương án giao diện đầu tiên thành định nghĩa của nhiệm vụ.

### Bước 4 — Tạo bản phác thảo hoặc prototype

Có thể dùng phác thảo giấy, luồng đơn giản hoặc prototype tương tác. Mức độ chi tiết chỉ cần đủ để giải đáp câu hỏi đang kiểm chứng. Trước khi viết nhiều mã, nên kiểm tra nhãn, thứ tự bước, thông tin xác nhận và cách sửa sai.

### Bước 5 — Kiểm thử với nhiệm vụ cụ thể

Đưa cho người tham gia **mục tiêu**, tránh chỉ cách thực hiện. Ví dụ: «Hãy đặt lịch vào sáng thứ Sáu cho người thân của bạn theo dữ liệu giả định này», không phải «Hãy nhấn nút Đặt lịch ở góc trên». Quan sát điểm dừng, cách hiểu thông báo và kết quả cuối.

### Bước 6 — Cải tiến và đo lại

Ưu tiên các vấn đề cản trở hoàn thành hoặc gây hậu quả nghiêm trọng. Thử lại trên các nhóm và ngữ cảnh quan trọng, sau đó theo dõi dữ liệu khi triển khai thật. Hành vi có thể thay đổi theo thời gian, khối lượng dữ liệu và thiết bị mới.

**Lưu ý về nghiên cứu:** một vài buổi kiểm thử thường giúp phát hiện lỗi cụ thể; không có một con số người tham gia cố định bảo đảm tìm được mọi vấn đề. Cần chọn cỡ mẫu và phương pháp theo mục tiêu khám phá hay ước lượng định lượng.

## 13. Các đánh đổi phải được diễn giải rõ

Không thể tối đa hóa mọi mục tiêu cùng lúc; quyết định tốt là quyết định gắn với nhiệm vụ và hậu quả thực tế.

| Đánh đổi | Câu hỏi cần giải quyết | Hướng cân nhắc |
|---|---|---|
| Tốc độ và xác nhận | Bỏ bước xác nhận có tăng lỗi nghiêm trọng? | Chỉ thêm xác nhận khi rủi ro đủ lớn; cho phép sửa trước gửi |
| Cung cấp thông tin và quá tải nhận thức | Cần hiện bao nhiêu thông tin cùng lúc? | Ưu tiên thông tin quyết định, mở rộng chi tiết khi cần |
| Cá nhân hóa và riêng tư | Lưu những gì để tiết kiệm thao tác? | Thu thập tối thiểu; minh bạch và có kiểm soát |
| Tự động hóa và quyền chủ động | Hệ thống có nên tự chọn bác sĩ/giờ? | Gợi ý có giải thích, cho người dùng kiểm tra và đổi |
| Đơn giản hóa và khả năng phục hồi | Luồng nhanh có bỏ qua tình huống lỗi? | Đường đi chính gọn nhưng ngoại lệ vẫn phải được xử lý |
| Tiêu chuẩn chung và ngữ cảnh đặc thù | Một giao diện có đáp ứng mọi nhóm không? | Dùng nguyên tắc chung, thử nghiệm nhóm và ngữ cảnh quan trọng |

Ví dụ, tự động chọn «khung giờ sớm nhất» có thể tiết kiệm thao tác, nhưng chọn sai địa điểm hoặc thời gian không thể đến sẽ gây hậu quả. Giải pháp có thể là **đề xuất rõ lý do** và để người dùng xác nhận, thay vì ngầm quyết định.

## 14. Những sai lầm thường gặp khi xác định mục tiêu giao diện

| Sai lầm | Vì sao gây vấn đề | Cách làm tốt hơn |
|---|---|---|
| Thiết kế theo sở thích của người làm sản phẩm | Không đại diện mọi người dùng và tình huống | Thu thập bằng chứng từ các nhóm mục tiêu |
| Gọi người dùng là «tất cả mọi người» | Không thể ưu tiên nhu cầu và xung đột | Xác định vai trò, nhiệm vụ và tình huống cụ thể |
| Mô tả nhiệm vụ bằng nút và màn hình | Trộn mục tiêu với một cách triển khai | Bắt đầu bằng kết quả người dùng cần |
| Chỉ khảo sát happy path | Không có cơ chế sửa lỗi hoặc phục hồi | Ghi trường hợp gián đoạn và thất bại |
| Dựa vào độ tuổi để đoán năng lực | Tạo khuôn mẫu sai, bỏ sót nhu cầu | Hỏi về kinh nghiệm, hành vi và công cụ thực tế |
| Chỉ kiểm tra giao diện trên máy của nhóm phát triển | Bỏ qua mạng, thiết bị và điều kiện đời thực | Chọn ngữ cảnh thử nghiệm sát thực tế |
| Đặt mục tiêu «dễ dùng» không có thước đo | Khó biết thay đổi có cải thiện hay không | Định nghĩa nhiệm vụ, cách đo và ngưỡng hợp lý |
| Dùng một chỉ số chuyển đổi để đánh giá tất cả | Có thể bỏ qua sai sót hoặc trải nghiệm kém | Kết hợp hiệu lực, hiệu suất, lỗi và phản hồi định tính |
| Xem accessibility là bước làm cuối | Khó sửa cấu trúc tương tác khi đã xây xong | Đưa tiêu chí tiếp cận vào yêu cầu từ đầu |
| Nhầm số lần click với kết quả | Có thể giảm click nhưng tăng nhầm lẫn | Đo hoàn thành đúng và mức nỗ lực thực tế |

## 15. Bài tập vận dụng

### Bài 1 — Phân biệt người dùng, nhiệm vụ, ngữ cảnh và mục tiêu

Một sinh viên cần nộp bài trong hệ thống học trực tuyến bằng điện thoại khi kết nối mạng yếu. Sau khi nhấn «Nộp», màn hình đứng yên và sinh viên không biết bài đã được nhận hay chưa.

**Yêu cầu:** Điền bốn thành phần HCI và đề xuất hai thay đổi giao diện.

**Gợi ý đáp án:**

- Người dùng: sinh viên nộp bài; giảng viên là người nhận và có thể cần xem trạng thái.
- Nhiệm vụ: gửi đúng tệp bài làm và nhận xác nhận đã nộp trước hạn.
- Ngữ cảnh: điện thoại, mạng yếu, có thể gấp vì gần thời hạn.
- Mục tiêu: nhận biết chắc trạng thái, không nộp trùng hoặc mất dữ liệu.
- Thay đổi: hiển thị tiến trình/trạng thái gửi và phản hồi xác nhận từ máy chủ; cung cấp cách kiểm tra lịch sử nộp hoặc tiếp tục an toàn sau gián đoạn.

### Bài 2 — Viết lại mục tiêu mơ hồ

Đề bài ghi: «Ứng dụng thanh toán phải đẹp, ít bước và thân thiện».

**Yêu cầu:** Viết lại thành ít nhất hai tiêu chí có thể kiểm chứng.

**Gợi ý đáp án:** Định nghĩa nhiệm vụ thanh toán và nhóm người dùng thử nghiệm; đo tỷ lệ hoàn thành đúng và số lỗi nghiêm trọng. Bổ sung yêu cầu sau xác nhận: phải hiển thị trạng thái giao dịch chính xác khi mất phản hồi, tránh thực hiện trùng. Chọn ngưỡng phù hợp sau nghiên cứu, không dùng một số mặc định cho mọi sản phẩm.

### Bài 3 — Xác định nhiệm vụ thay vì thao tác

Nhóm thiết kế viết: «Nhiệm vụ của người dùng là mở menu, nhấn tab Lịch, chọn bộ lọc, rồi nhấn nút màu xanh».

**Yêu cầu:** Chỉ ra vấn đề và viết lại theo mục tiêu.

**Gợi ý đáp án:** Đây là chuỗi thao tác của giao diện hiện tại, chưa nêu giá trị cần đạt. Có thể viết: «Người dùng cần xem được các lịch hẹn sắp tới và nhận biết chính xác thời gian, địa điểm». Sau đó mới cân nhắc các cách tương tác để đạt mục tiêu đó.

### Bài 4 — Phân tích trường hợp ngoại lệ

Một hệ thống đặt vé cho phép người dùng nhấn «Mua» và hiện thông báo lỗi khi phản hồi từ máy chủ quá chậm. Sau đó có người bị mua trùng vé.

**Yêu cầu:** Giải thích vấn đề HCI và vấn đề hệ thống phía sau.

**Gợi ý đáp án:** Giao diện khiến người dùng hiểu sai trạng thái chưa xác định thành chắc chắn thất bại, nên họ thử lại. Phía hệ thống cần cơ chế xác minh giao dịch, định danh thao tác và xử lý trùng phù hợp. Giao diện phải phân biệt «đang xử lý», «đã xác nhận» và «chưa xác định», kèm cách tra cứu/tiếp tục an toàn.

### Bài 5 — Phác thảo kế hoạch nghiên cứu

Bạn thiết kế giao diện đăng ký môn học cho một trường. Nêu ba nhóm người liên quan, hai ngữ cảnh quan trọng, một phương pháp nghiên cứu và ba chỉ số đánh giá.

**Gợi ý đáp án:** Người trực tiếp là sinh viên; người quản lý môn và nhân viên học vụ cũng liên quan. Ngữ cảnh có thể là giờ mở đăng ký khi hệ thống đông người và sử dụng trên điện thoại. Quan sát buổi đăng ký thử hoặc phỏng vấn theo trải nghiệm gần nhất để phát hiện khó khăn. Đo tỷ lệ đăng ký đúng, tỷ lệ lỗi xung đột lịch và thời gian hoàn thành; bổ sung đánh giá khi hệ thống quá tải.

## 16. Câu hỏi tự kiểm tra

1. Vì sao một giao diện hoạt động đúng về mặt lập trình vẫn có thể không đáp ứng nhu cầu người dùng?
2. Sự khác nhau giữa **mục tiêu người dùng**, **nhiệm vụ** và **thao tác giao diện** là gì?
3. Một người dùng có thể đồng thời thuộc nhiều nhóm vai trò hoặc nhu cầu không?
4. Những yếu tố ngữ cảnh nào có thể khiến việc dùng trên điện thoại khác với máy tính ở văn phòng?
5. Nếu người dùng bấm xác nhận nhưng mất phản hồi, nên hiển thị và xử lý trạng thái như thế nào?
6. Vì sao tỷ lệ nhấn nút hoặc thời gian hoàn thành thấp không đủ để kết luận giao diện tốt?
7. Khi một mục tiêu về tốc độ xung đột với an toàn dữ liệu hoặc hạn chế lỗi nghiêm trọng, cần dựa vào đâu để ưu tiên?

## 17. Ghi nhớ

Thiết kế giao diện bắt đầu từ **người dùng có thật**, **nhiệm vụ có kết quả rõ ràng**, **ngữ cảnh sử dụng cụ thể** và **mục tiêu có thể đánh giá**. Quy trình đó giúp tránh biến những lựa chọn bố cục hay công nghệ thành mục tiêu tự thân. Trong khoa học máy tính, trạng thái chương trình, mạng, dữ liệu và các trường hợp lỗi đều ảnh hưởng trực tiếp đến việc người dùng có hiểu và hoàn thành công việc hay không.

Khi có thông tin về bốn thành phần này, nhóm phát triển có thể chuyển chúng thành yêu cầu, xây prototype, quan sát người dùng thực hiện nhiệm vụ và lặp lại thiết kế dựa trên bằng chứng. Một giao diện thành công khi người dùng **đạt đúng điều họ cần**, trong điều kiện họ thực sự gặp, với chi phí và rủi ro chấp nhận được.
