# Xác định tác nhân, mục tiêu và ranh giới chức năng

Trước khi viết luồng chính hoặc ngoại lệ của một use case, BA cần biết **ai tương tác với đối tượng đang phân tích, họ muốn đạt điều gì và phần nào nằm trong trách nhiệm của đối tượng đó**. Nếu ranh giới chưa rõ, một hệ thống ngoài có thể bị vẽ như thành phần bên trong; một thao tác bấm nút có thể bị coi là mục tiêu; trách nhiệm giữa người và phần mềm có thể bị bỏ trống.

Trong chương Kịch bản và chức năng của module BUSINESS_ANALYSIS, bài này hướng dẫn đặt nền cho use case và kịch bản. Kết quả liên kết với khảo sát, BPMN, quy tắc DMN, dữ liệu, đặc tả và tiêu chí nghiệm thu. Tình huống phiếu đề nghị chi được dùng để phân biệt mục tiêu nghiệp vụ, hành vi giải pháp và các điều kiện trước chuyển duyệt.

Sau bài học, bạn có thể:

- Xác định tác nhân theo vai trò tương tác bên ngoài ranh giới.
- Phân biệt tác nhân chính, tác nhân hỗ trợ và bên liên quan không tương tác trực tiếp.
- Diễn đạt mục tiêu ở mức tạo kết quả có ý nghĩa, tránh nhầm với thao tác giao diện.
- Mô tả ranh giới cùng đầu vào, đầu ra và phụ thuộc.
- Kiểm tra phạm vi use case bằng các tình huống thông thường, không hợp lệ và đúng ngưỡng.

## 1. Chọn đối tượng đang được mô tả trước

Trong bài này, gọi **đối tượng** hoặc **chủ thể của use case** là hệ thống, dịch vụ hoặc khả năng được chọn để mô tả hành vi. Các tác nhân tương tác từ bên ngoài ranh giới đó.

Ví dụ, nếu đối tượng là “dịch vụ tiếp nhận và giao phiếu”, nguồn danh mục người giữ chức danh có thể là tác nhân hệ thống hỗ trợ. Nếu đối tượng được mở rộng bao gồm chính danh mục đó, cách mô hình hóa sẽ khác. Không có danh sách tác nhân đúng độc lập với ranh giới.

### Ranh giới cần nêu bằng trách nhiệm

Không chỉ vẽ một khung có tên. Cần trả lời:

- Đối tượng nhận yêu cầu hoặc sự kiện gì?
- Nó kiểm tra, quyết định, ghi nhận hoặc cung cấp kết quả nào?
- Điều gì con người hoặc hệ thống khác phải cung cấp/thực hiện?
- Điểm nào kết thúc trách nhiệm của chức năng trong phạm vi này?
- Dữ liệu hoặc sự kiện nào cần lấy từ ngoài để kiểm chứng kết quả?

Ranh giới chức năng không nhất thiết trùng một phòng ban hoặc một ứng dụng hiện tại. Nó là phạm vi được chọn để phân tích; cần làm rõ quan hệ với phạm vi triển khai thực tế.

## 2. Tác nhân là vai trò tương tác, không chỉ là danh sách người

### 2.1. Định nghĩa trong mô hình use case

**Tác nhân** là vai trò bên ngoài đối tượng, có tương tác với đối tượng để đạt mục tiêu hoặc hỗ trợ hành vi. Tác nhân có thể là con người, nhóm đóng vai trò xác định hoặc hệ thống bên ngoài.

Một người có thể đảm nhiệm nhiều vai trò tác nhân. Nhiều người có thể cùng đảm nhiệm một vai trò. Không cần tạo một tác nhân cho từng tên cá nhân nếu hành vi không khác nhau theo cá nhân.

| Khái niệm | Cách phân biệt |
|---|---|
| Tác nhân | Có tương tác qua ranh giới của đối tượng đang mô tả |
| Bên liên quan | Có quan hệ, lợi ích, trách nhiệm hoặc chịu tác động; có thể không tương tác trực tiếp |
| Vai trò tổ chức | Chức danh/trách nhiệm trong tổ chức; trở thành tác nhân nếu có tương tác phù hợp |
| Thành phần bên trong | Thuộc phạm vi đối tượng; không vẽ là tác nhân ngoài cho cùng ranh giới |

Ví dụ, chủ quy trình có thể dùng báo cáo và là tác nhân của chức năng báo cáo. Nếu chỉ xác nhận quy tắc trong dự án nhưng không tương tác với chức năng tiếp nhận, họ là bên liên quan của use case đó, chưa tự là tác nhân.

### 2.2. Tác nhân chính và hỗ trợ

- **Tác nhân chính** có mục tiêu được use case phục vụ và thường khởi tạo hoặc là bên nhận kết quả chính.
- **Tác nhân hỗ trợ** cung cấp dịch vụ, dữ liệu hoặc kết quả mà đối tượng cần để đáp ứng mục tiêu.

Đây là cách phân vai trong mô tả use case của bài, không phải cấp bậc tổ chức. Giám đốc có thể là tác nhân chính của “quyết định duyệt”, nhưng không nhất thiết là tác nhân chính của “nộp phiếu”. Một hệ thống danh mục có thể hỗ trợ xác định người nhận, không có nghĩa nó quyết định thẩm quyền nghiệp vụ.

## 3. Tìm tác nhân bằng các tương tác cụ thể

Có thể hỏi:

- Ai gửi yêu cầu, dữ liệu hoặc sự kiện khởi đầu?
- Ai nhận phản hồi và dùng nó để làm việc tiếp?
- Ai cung cấp nguồn hoặc quyết định cần thiết từ ngoài?
- Ai tra cứu trạng thái, nhận việc hoặc xác nhận kết quả?
- Hệ thống nào trao đổi định danh, dữ liệu hoặc thông báo?
- Khi có lỗi hoặc chưa rõ kết quả, ai tương tác để xử lý?

Mỗi tác nhân dự kiến cần có ít nhất một tương tác có nghĩa. Nếu chỉ ghi một tên vì người đó có chức danh cao hoặc tham gia họp, cần kiểm tra lại.

### Không tự thêm tác nhân khi chưa có căn cứ

Một quy trình có tiền không tự chứng minh phải có ngân hàng trong ranh giới tiếp nhận/giao duyệt. Ngân hàng có thể liên quan phần thanh toán ngoài phạm vi. BA cần ghi điều cần khảo sát thay vì tự vẽ mọi bên có thể nghĩ tới.

Ngược lại, đừng bỏ người dùng gián tiếp nếu họ thực sự lấy kết quả từ đối tượng, chẳng hạn chức năng xuất dữ liệu cho người đối soát. Cần xác định phạm vi tương tác cụ thể.

## 4. Xác định mục tiêu ở mức tạo kết quả có ý nghĩa

### 4.1. Đi từ nhiệm vụ người dùng

Một mục tiêu thường diễn đạt bằng động từ và đối tượng: nộp phiếu để được tiếp nhận, biết phần cần bổ sung, nhận việc thuộc thẩm quyền hoặc tra cứu kết quả.

| Tên quá nhỏ hoặc mơ hồ | Hướng diễn đạt rõ hơn |
|---|---|
| Bấm nút gửi | Gửi phiếu để được kiểm tra và tiếp nhận kết quả xử lý |
| Nhập số tiền | Cung cấp dữ liệu cần cho việc tiếp nhận phiếu; thao tác nhập có thể là bước bên trong |
| Xử lý phiếu | Kiểm tra điều kiện, giao cấp hoặc quyết định duyệt — cần chọn nghĩa/phạm vi |
| Mở báo cáo | Xem chờ và sai cấp để nhận diện nơi cần kiểm tra |
| Cập nhật bảng | Cần hỏi ai nhận giá trị và kết quả nghiệp vụ nào; có thể là tác vụ bên trong |

Mức mục tiêu phụ thuộc câu hỏi và ranh giới. Không có quy tắc mỗi màn hình phải tương ứng một use case hoặc mỗi bước nghiệp vụ phải là một use case độc lập.

### 4.2. Tránh trộn mục tiêu người dùng và mục tiêu kinh doanh

“Giảm sai cấp” là kết quả kinh doanh cần đo, không tự mô tả một tương tác. “Nộp phiếu và nhận kết quả tiếp nhận” là mục tiêu có thể được một use case phục vụ. Use case đóng góp vào mục tiêu kinh doanh qua hành vi và quy tắc, nhưng không tự chứng minh mức cải thiện sau triển khai.

### 4.3. Phân rã vừa đủ

Nếu một mục tiêu chứa toàn bộ nộp, duyệt, thanh toán và hạch toán, nó có thể quá rộng để viết một kịch bản người dùng rõ. Nếu chỉ là “bấm xác nhận”, nó có thể quá nhỏ để thấy giá trị. Có thể dùng bức tranh tổng quan rồi phân rã theo kết quả và trách nhiệm.

Không chia nhỏ làm mất điều kiện bắt buộc giữa các phần. Use case chọn cấp không được giả định mọi đầu vào đã hợp lệ nếu ranh giới kiểm tra chưa được xác nhận.

## 5. Tình huống giả lập phiếu đề nghị chi

### 5.1. Quy tắc nghiệp vụ bắt buộc

Dùng đúng dữ kiện:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại, chưa chọn cấp. Không làm tròn ngầm giá trị có phần thập phân.

Bài chưa cho danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ chức danh hoặc ủy quyền. Các điểm đó phải được làm rõ nếu ảnh hưởng phạm vi và chi tiết. Các vai trò/hệ thống bổ sung trong ví dụ dưới đây là giả định phân tích, không phải dữ kiện có sẵn của mọi tổ chức.

### 5.2. Hai lựa chọn ranh giới dẫn tới tác nhân khác nhau

| Lựa chọn | Đối tượng đang mô tả | Tác nhân dự kiến cần xác nhận | Phần bên trong hoặc ngoài |
|---|---|---|---|
| A | Khả năng tiếp nhận, kiểm tra và trả kết quả xác định cấp | Người đề nghị; người kiểm tra hồ sơ nếu họ nhập kết quả qua ranh giới; nguồn danh mục nếu được gọi từ ngoài | Kiểm tra tiền và áp dụng ngưỡng ở trong; quyết định duyệt chưa tự thuộc phạm vi |
| B | Khả năng rộng hơn gồm tiếp nhận, giao việc và người duyệt bắt đầu xử lý | Người đề nghị, người kiểm tra nếu có, người nhận việc; nguồn vai trò và hệ thống trao đổi nếu ngoài | Cần làm rõ giao, nguồn người nhận và sự kiện bắt đầu; vẫn chưa tự bao gồm thanh toán |

Không có lựa chọn nào đúng cho mọi nhiệm vụ. Phải chọn theo mục tiêu và cam kết. Với A, không nên vẽ trưởng bộ phận/giám đốc như tác nhân tương tác nếu chức năng chỉ trả tên cấp và họ chưa nhận hoặc dùng gì qua ranh giới. Họ vẫn là bên liên quan với quy tắc.

Với B, khi người duyệt nhận và mở công việc, tương tác đó là căn cứ để họ trở thành tác nhân. Cần tách chức năng nhận việc/bắt đầu với mục tiêu quyết định duyệt nếu phần quyết định chưa được đặc tả.

## 6. Ví dụ hồ sơ use case ở mức xác định ban đầu

Giả sử nhóm chọn ranh giới A: đối tượng tiếp nhận dữ kiện, kiểm tra và trả kết quả tiếp nhận/cấp; việc giao người cụ thể còn cần quyết định. Mẫu này làm rõ mục tiêu và phạm vi, chưa là đặc tả đầy đủ.

| Thuộc tính | Nội dung |
|---|---|
| Mã | UC-INTAKE-01 |
| Tên | Gửi phiếu và nhận kết quả tiếp nhận |
| Tác nhân chính | Người đề nghị chi, trong giả định họ gửi trực tiếp vào đối tượng |
| Mục tiêu | Biết phiếu chưa đạt điều kiện nào hoặc đã đủ để chuyển sang bước giao cấp |
| Khởi đầu | Người đề nghị gửi dữ liệu phiếu theo giao tiếp được xác nhận |
| Kết quả chính | Số tiền hợp lệ, chứng từ đủ, cấp duyệt được xác định theo ngưỡng |
| Kết quả nhánh | Chưa đủ điều kiện vì tiền sai; hoặc trả lại bổ sung chứng từ trước chọn cấp |
| Tác nhân hỗ trợ dự kiến | Vai trò/cơ chế cung cấp kết quả kiểm tra chứng từ nếu ở ngoài đối tượng; phải xác nhận cách tương tác |
| Quy tắc | Số nguyên dương trước, chứng từ sau, phân cấp cuối |
| Ngoài mô tả hiện tại | Quyết định chấp thuận/từ chối, thanh toán, hạch toán, hành vi gửi lại chưa được chọn |
| Phụ thuộc/câu hỏi | Danh mục, nguồn kiểm tra chứng từ, phản hồi, quyền và cách giao tiếp |

Không nên ghi điều kiện trước là “phiếu có số tiền hợp lệ và đủ chứng từ” nếu mục tiêu của use case bao gồm kiểm tra và phản hồi dữ liệu sai/thiếu. Cách ghi đó làm các nhánh cần xử lý biến mất khỏi phạm vi.

### Luồng logic để kiểm tra mục tiêu

```text
Người đề nghị gửi dữ liệu phiếu
  → Đối tượng kiểm tra số tiền
      Sai điều kiện: trả kết quả chưa đủ điều kiện, chưa chọn cấp
      Hợp lệ: đánh giá chứng từ theo cách được xác nhận
          Thiếu: trả lại bổ sung, chưa chọn cấp
          Đủ: xác định trưởng bộ phận dưới 20 triệu
               hoặc giám đốc từ 20 triệu
  → Cung cấp kết quả trong phạm vi giao tiếp
```

Đây là diễn giải logic, không phải sơ đồ UML hoặc BPMN chuẩn. Nó giúp kiểm tra ranh giới và kết quả; chi tiết thao tác, phản hồi và ngoại lệ còn cần đặc tả theo nguồn.

## 7. Dùng bảng tác nhân–mục tiêu để tìm khoảng thiếu

| Tác nhân dự kiến | Mục tiêu/tương tác | Có thuộc ranh giới A không? | Câu hỏi còn mở |
|---|---|---|---|
| Người đề nghị | Gửi phiếu, nhận thông tin chưa đạt/đủ điều kiện | Có theo giả định mẫu | Kênh, dữ liệu, phản hồi và sửa/gửi lại ra sao? |
| Người kiểm tra hồ sơ | Cung cấp kết quả đủ/thiếu nếu không tự động trong đối tượng | Chưa xác định | Có vai trò này không, tương tác ở đâu, theo danh mục nào? |
| Trưởng bộ phận | Nhận và quyết định duyệt dưới ngưỡng | Chưa thuộc phần tương tác được chọn ở A | Đợt nào bao gồm giao và quyết định? |
| Giám đốc | Nhận và quyết định duyệt từ ngưỡng | Tương tự trưởng bộ phận | Có nguồn vai trò/hiệu lực nào cần làm rõ? |
| Chủ quy trình | Xác nhận quy tắc của sáng kiến | Bên liên quan, chưa tự là tác nhân vận hành của UC này | Có tương tác báo cáo/tra cứu ở use case khác không? |
| Hệ thống danh mục vai trò | Trả người nhận cụ thể | Chưa thuộc nếu A chỉ xác định cấp | Nếu thêm giao, nguồn ở ngoài hay trong và cung cấp gì? |
| Nhóm báo cáo | Nhận dữ liệu để đo | Cần chọn ranh giới/giao tiếp riêng | Dữ liệu từ A hay từ bước giao/bắt đầu bên ngoài? |

Bảng có ô chưa rõ là kết quả phân tích hữu ích nếu nó dẫn tới câu hỏi đúng. Không thêm tác nhân và mũi tên để hình trông đầy đủ khi chưa có tương tác đã xác nhận.

### Kiểm tra với người đọc

Hỏi một người nghiệp vụ và một người thực hiện giải thích: tác nhân này gửi gì, nhận gì và mục tiêu nào được đáp ứng? Nếu câu trả lời chỉ là “có liên quan”, cần làm rõ trước khi viết luồng chi tiết.

## 8. Phạm vi phép đo có thể vượt một use case

Định nghĩa làm việc cho bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Một phiếu tính một lần cho chỉ số giao đầu tiên, không đếm giao lại/bản ghi trùng như phiếu mới.

Ranh giới A chỉ xác định cấp, chưa tự tạo sự kiện giao hay bắt đầu xử lý. Muốn đo hai chỉ số trên, phải xác định nguồn/giao tiếp từ các bước liên quan. Không được khẳng định use case đã cung cấp đủ dữ liệu chờ nếu mốc đó phát sinh ngoài và chưa có chủ nguồn.

Có thể giữ use case nhỏ và phân tích giao tiếp dữ liệu, hoặc mở phạm vi theo quyết định phù hợp. Nhu cầu đo không tự buộc phải gom mọi bước vào một use case lớn.

SQL giúp đối soát khi có mã phiếu, cấp chuẩn/thực tế, đơn vị lượt và mốc đủ rõ. Truy vấn không thay quyết định về ranh giới hoặc nghĩa sự kiện.

## 9. Thực hành: sửa danh sách tác nhân và chức năng

### Đề bài

Dùng dữ kiện phiếu chi ở phần 5. Nhóm chọn đối tượng A: tiếp nhận dữ kiện, kiểm tra điều kiện và trả kết quả xác định cấp. Chưa cam kết giao người cụ thể hoặc quyết định duyệt. Bài giả định người đề nghị gửi trực tiếp, còn cách xác nhận chứng từ chưa được quyết định.

Bản nháp ghi:

| Mục | Nội dung |
|---|---|
| D1 | Tác nhân: mọi nhân viên, giám đốc, cơ sở dữ liệu nội bộ và ngân hàng |
| D2 | Các use case: bấm gửi, nhập số tiền, xử lý tất cả, chuyển tiền |
| D3 | Điều kiện trước: phiếu hợp lệ và đủ chứng từ |
| D4 | Mục tiêu: giám đốc nhận mọi phiếu để không cần phân cấp |
| D5 | Kết thúc: “thành công” khi màn hình hiện tên một cấp duyệt, kể cả phiếu thiếu hồ sơ |
| D6 | Chủ quy trình chắc chắn là tác nhân chính vì có chức vụ cao nhất trong buổi họp |
| D7 | Nhóm báo cáo tự tìm sự kiện giao và bắt đầu xử lý ở đâu cũng được |

Hãy thực hiện:

1. Nêu vấn đề D1–D7 theo ranh giới và dữ kiện.
2. Lập bảng tác nhân dự kiến, tương tác, mục tiêu và trạng thái xác nhận.
3. Viết tên, tác nhân chính, khởi đầu và các kết quả của UC-INTAKE-01.
4. Phân loại phần cần khảo sát, phần ngoài cam kết và phần trái quy tắc.
5. Xác định kết quả các ca: 0 đồng; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ.
6. Nêu bằng chứng và quyết định cần có nếu muốn mở từ A sang giao người cụ thể hoặc theo dõi bắt đầu xử lý.

### Tự đối chiếu: nhận diện vấn đề

D1 trộn bên liên quan, vai trò quá rộng, thành phần trong và bên ngoài chưa có tương tác; ngân hàng chưa thuộc ranh giới A. Cơ sở dữ liệu nội bộ không là tác nhân ngoài của cùng đối tượng theo giả định.

D2 trộn thao tác quá nhỏ, tên quá rộng và khả năng chuyển tiền ngoài cam kết. D3 loại mất các đầu vào mà chức năng cần kiểm tra. D4 trái phân cấp vì phiếu đủ điều kiện dưới ngưỡng thuộc trưởng bộ phận. D5 coi có tên cấp là thành công dù điều kiện chưa đạt; nó có thể hợp thức hóa chọn cấp quá sớm.

D6 dùng cấp bậc thay mục tiêu/tương tác. D7 bỏ trống trách nhiệm và nguồn dữ liệu; sự kiện phải có định nghĩa, khóa, phạm vi và chủ nguồn, không chọn tùy ý.

### Tự đối chiếu: tác nhân và hồ sơ use case

Có thể giữ người đề nghị là tác nhân chính theo giả định họ trực tiếp gửi/nhận kết quả. Người/cơ chế kiểm tra chứng từ là câu hỏi về ranh giới và tương tác cần làm rõ. Hai cấp duyệt là bên liên quan với quy tắc nhưng chưa tự là tác nhân tương tác của A khi chưa giao hoặc quyết định trong phạm vi. Nguồn vai trò, nhóm báo cáo có thể liên quan giao tiếp khác cần chọn rõ.

Tên phù hợp là “Gửi phiếu và nhận kết quả tiếp nhận”. Khởi đầu là gửi dữ liệu trong giao tiếp đã xác nhận; không yêu cầu dữ liệu đã hợp lệ trước khi bắt đầu. Kết quả gồm chưa đủ điều kiện do tiền, trả lại bổ sung hồ sơ trước chọn cấp hoặc xác định đúng cấp khi đủ điều kiện.

Không tự quy định người kiểm tra hay cách gửi lại. Có thể dùng hồ sơ mẫu ở phần 6 với các câu hỏi được giữ rõ.

### Tự đối chiếu: ca và mở phạm vi

| Ca | Kết quả |
|---|---|
| 0 đồng | Không phải số nguyên dương; chưa chuyển duyệt |
| 19.999.999 đồng, đủ chứng từ | Cấp trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Cấp giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung, chưa chọn cấp |

Nếu mở sang giao người cụ thể, cần nguồn danh mục, quan hệ bộ phận/hiệu lực, định danh người nhận và cách xử lý không có/nhiều kết quả; trách nhiệm phải được xác nhận. Nếu theo dõi bắt đầu, cần tương tác hoặc nguồn sự kiện đúng nghĩa, khóa nối với lượt giao, dấu thời gian và phần dữ liệu đang mở.

Đó có thể là phụ thuộc hoặc một phần phạm vi mở rộng tùy quyết định. Cần trình mục tiêu, tác động lên hành vi, dữ liệu, nghiệm thu và cam kết để người có thẩm quyền chọn; không tự mở chỉ vì sơ đồ đã thêm một tác nhân.

## 10. Kiểm tra trước khi viết kịch bản chi tiết

- Đối tượng và trách nhiệm trong ranh giới có được nêu rõ không?
- Mỗi tác nhân có tương tác cụ thể qua ranh giới không?
- Tác nhân chính được chọn theo mục tiêu, tránh theo chức danh không?
- Bên liên quan không tương tác trực tiếp có được nhận diện mà không vẽ nhầm không?
- Mục tiêu có tạo kết quả có ý nghĩa, tránh chỉ là thao tác hoặc quá rộng không?
- Điều kiện trước có vô tình loại các ca chức năng phải kiểm tra không?
- Các kết quả chặn/trả lại/đủ điều kiện có đúng quy tắc và thứ tự không?
- Giao người cụ thể, quyết định duyệt và thanh toán có bị gộp không có căn cứ không?
- Dữ liệu đo và giao tiếp ngoài ranh giới có chủ nguồn cùng câu hỏi cần xác nhận không?

Tác nhân, mục tiêu và ranh giới rõ giúp BA viết luồng chính, nhánh và ngoại lệ nhất quán. Các kịch bản sau đó có thể tập trung vào hành vi cần đáp ứng, với đúng trách nhiệm và bằng chứng, thay vì phải đoán đối tượng đang chịu trách nhiệm đến đâu.