# Thực hành bàn giao một yêu cầu từ BRD đến tiêu chí chấp nhận và ca kiểm thử

Bàn giao một yêu cầu không chỉ là chuyển một tài liệu cho nhóm phát triển hoặc kiểm thử. Người nhận cần hiểu công việc kinh doanh phải được hỗ trợ, phần bắt buộc phải giữ, các lựa chọn thiết kế còn mở và bằng chứng nào sẽ cho phép kết luận đã đáp ứng.

Bài thực hành này đi theo **một yêu cầu cha** về tiếp nhận phiếu và chọn cấp duyệt. Từ một trích đoạn BRD, người học xây các chi tiết chức năng, tiêu chí chấp nhận, ca kiểm thử và bảng truy vết. Các chi tiết được tách để triển khai và kiểm chứng, nhưng vẫn cùng phục vụ yêu cầu cha, không phải những bài thực hành không liên quan ghép lại.

Trong BUSINESS_ANALYSIS, chuỗi này nối khảo sát nhu cầu và mô hình hóa quy trình/quy tắc với đặc tả, phối hợp thiết kế và nghiệm thu. BRD được hiểu ở đây là **tài liệu yêu cầu nghiệp vụ**; tên tài liệu và mức chi tiết có thể khác giữa tổ chức. Giá trị nằm ở nội dung và liên kết, không nằm ở việc phải dùng một bộ biểu mẫu cố định.

Mọi mã tài liệu, người tham gia, cấu trúc trạng thái, dữ liệu bổ sung và kết quả quan sát trong bài đều là **giả lập phục vụ học tập**. Bài không ghi nhận một BRD, cuộc bàn giao, triển khai hoặc phê duyệt đã diễn ra trong thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Viết trích đoạn BRD đủ rõ về vấn đề, mục tiêu, phạm vi, quy tắc và người chịu ảnh hưởng.
- Phân rã một yêu cầu cha thành các chi tiết có thể thiết kế, triển khai và kiểm chứng.
- Viết tiêu chí chấp nhận mô tả kết quả quan sát được, gồm nhánh không hợp lệ và trường hợp biên.
- Chuyển tiêu chí thành ca kiểm thử có tiền điều kiện, dữ liệu, thao tác, kỳ vọng và bằng chứng.
- Kiểm tra liên kết hai chiều giữa BRD, đặc tả, tiêu chí và ca kiểm thử.
- Bàn giao điểm còn mở, trách nhiệm xử lý và giới hạn bằng chứng mà không biến chúng thành những giả định đã được xác nhận.

## 2. Chuỗi bàn giao và ý nghĩa của từng lớp

| Lớp | Câu hỏi cần trả lời | Đầu ra trong bài |
|---|---|---|
| BRD | Vì sao cần thay đổi, ai cần kết quả gì và phạm vi nào? | BR-01, mục tiêu G1–G3, phạm vi và quy tắc |
| Chi tiết yêu cầu | Hệ thống phải làm gì trong từng điều kiện để đáp ứng BR-01? | FR-01 đến FR-06, dữ liệu và luồng nghiệp vụ |
| Thiết kế | Cách thực hiện nào đáp ứng yêu cầu trong các ràng buộc? | Mô tả hành vi và điểm thiết kế cần làm rõ; không khóa kiến trúc không có căn cứ |
| Tiêu chí chấp nhận | Điều kiện nào phải đúng để chấp nhận phần yêu cầu đang xét? | AC-01 đến AC-08 |
| Ca kiểm thử | Tạo điều kiện, thực hiện và quan sát bằng cách nào? | TC-01 đến TC-14 và các nhóm kiểm chứng bổ sung |
| Bằng chứng/quyết định | Đã kiểm tra trên phiên bản nào, kết quả ra sao và ai xác nhận? | Hồ sơ thực hiện, phát hiện, kết luận và người có quyền |

Tiêu chí chấp nhận không phải bản sao dài của từng ca kiểm thử. Một tiêu chí có thể được kiểm tra bằng nhiều ca; một ca có thể cung cấp bằng chứng cho nhiều tiêu chí nếu liên kết rõ. BRD cũng không cần chứa mọi bước bấm nút, nhưng phải đủ căn cứ để các lớp sau không tự đặt lại nghiệp vụ.

Bàn giao không kết thúc ở trạng thái “đã gửi tài liệu”. Cần biết người nhận hiểu gì, còn điểm nào chưa rõ, ai xử lý và điều kiện nào cho phép tiếp tục. Việc đã đọc hoặc đã dự cuộc họp không tự đồng nghĩa phê duyệt nội dung hoặc cho phép đưa sản phẩm vào sử dụng.

## 3. Dữ kiện gốc và giả định của bài thực hành

### 3.1. Dữ kiện nghiệp vụ phải giữ

Tình huống dùng đồng Việt Nam và có thứ tự bắt buộc:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn một số thập phân để biến nó thành dữ liệu hợp lệ.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

“Chọn cấp” trong yêu cầu này là xác định cấp cần xử lý, không phải ghi nhận quyết định đã duyệt. Chọn đúng cấp cũng chưa chứng minh một cá nhân cụ thể được quyền duyệt. Quy tắc danh tính, đơn vị và ủy quyền cần có nguồn và thẩm quyền riêng nếu thuộc phạm vi triển khai.

### 3.2. Các giả định để thực hành một phần lõi

Để bộ ca có thể giải được mà không bịa toàn bộ quy trình chứng từ, bài dùng các **giả định học tập**:

- Giá trị tiền trong tập ca đã được chuẩn hóa thành số; ký hiệu 1,5 biểu diễn số thập phân, dấu chấm trong 20.000.000 tách hàng nghìn. Không dùng tập ca này để kết luận mọi định dạng chuỗi nhập đã được kiểm tra.
- Tại thời điểm xử lý, trạng thái chứng từ có hai giá trị đã được xác định bởi một bước kiểm tra có thẩm quyền: **đủ** hoặc **thiếu**. Bài không tự đặt danh sách loại chứng từ bắt buộc cho một doanh nghiệp thật.
- Mỗi ca chức năng dùng một mã phiếu riêng, chưa có phân công trước đó. Không có thao tác đồng thời hoặc thay đổi dữ liệu trong lúc thực hiện 14 ca lõi; các vấn đề đó được ghi thành phạm vi cần bổ sung.
- Trong mô hình học tập, phiếu đủ điều kiện được chọn cấp và ghi nhận phân công ban đầu vào hàng đợi trong thao tác đang xét. Nếu thiết kế thực tách hai bước này, phải xác định riêng thời điểm thành công của từng bước và mốc bắt đầu đo chờ.
- Các kết quả “số tiền không hợp lệ”, “cần bổ sung”, “đã vào hàng đợi” là tên khái niệm để mô tả hành vi; chưa phải mã trạng thái API hoặc nội dung giao diện đã chốt.

Giả định không phải điều được giấu trong chú thích để nhóm triển khai tự chịu hậu quả. Nó phải được gắn với phạm vi và người cần xác nhận. Bộ hồ sơ trong bài đủ cho thực hành phần lõi; chưa được coi là sẵn sàng triển khai toàn bộ quy trình khi các điểm bắt buộc của dự án thật còn thiếu.

### 3.3. Giữ độc lập các tình huống khác

Ca hoàn tiền của đơn hàng 900.000 đồng, Fit-Gap hai CRM, lựa chọn nhà cung cấp và đối soát sự kiện giao hàng là các tình huống độc lập trong bối cảnh học tập. Bài này không ghép chúng vào BR-01, không áp dụng ngưỡng cấp duyệt vào hoàn tiền và không lấy dữ liệu của chúng làm mẫu số cho chỉ số phiếu.

## 4. Trích đoạn BRD mẫu

### 4.1. Nhận diện và vấn đề

**Mã giả lập:** BRD-PH 0.1. **Yêu cầu cha:** BR-01 — Kiểm soát điều kiện đưa phiếu vào hàng đợi và chọn đúng cấp duyệt.

**Vấn đề giả lập:** quy trình tiếp nhận cần phân biệt rõ phiếu không hợp lệ về tiền, phiếu cần bổ sung và phiếu đủ điều kiện chọn cấp. Các bên cũng cần dữ liệu để nhận biết chờ xử lý và lần chọn sai cấp ban đầu. Bài không cung cấp số liệu hiện trạng về lỗi, chi phí hoặc thời gian; không tự khẳng định một tỷ lệ hiện trạng đã được đo.

**BR-01:**

> Hỗ trợ người lập đưa phiếu vào quy trình duyệt theo đúng điều kiện đầu vào và thứ tự kiểm soát; chỉ phiếu có số tiền nguyên dương, đủ chứng từ mới được chọn cấp theo ngưỡng đã quy định. Giữ thông tin cần thiết để người có trách nhiệm đo chờ xử lý và nhận biết sai cấp ban đầu.

### 4.2. Mục tiêu và kết quả mong muốn

| Mã | Mục tiêu | Dấu hiệu cần kiểm chứng | Giới hạn hiện có |
|---|---|---|---|
| G1 | Phiếu đi đúng điều kiện và đúng cấp | Không đi tiếp với tiền không hợp lệ; không chọn cấp trước khi đủ chứng từ; đúng ngưỡng | Chưa đặt chính sách quyền cá nhân/ủy quyền |
| G2 | Người lập hiểu trạng thái và bước tiếp theo | Phân biệt lỗi tiền với nhu cầu bổ sung; biết khi nào phiếu vào hàng đợi | Chưa có tiêu chí định lượng nghiên cứu người dùng |
| G3 | Có dữ liệu đáng tin để theo dõi chờ và sai cấp | Giữ phân công đầu, mốc bắt đầu thực, lịch sử sửa và nhóm thiếu dữ liệu | Chưa có mục tiêu giảm chờ hoặc số liệu trước thay đổi |

G1 không cho phép bù trừ lỗi bắt buộc bằng việc các ca khác đạt. G2 cần được kiểm tra với hành vi phản hồi và, khi phù hợp, người dùng đại diện. G3 tạo cơ sở đo lường; dữ liệu báo cáo đúng chưa tự chứng minh đã giảm chờ hoặc tạo lợi ích tài chính.

### 4.3. Bên liên quan và phạm vi trách nhiệm

| Vai trò | Điều cần xác nhận hoặc cung cấp |
|---|---|
| Chủ quy trình | Quy tắc đầu vào, chứng từ, cấp, các ngoại lệ và ý nghĩa sự kiện nghiệp vụ |
| Người lập đại diện | Tác vụ, thông tin cần để sửa/bổ sung và cách nhận biết kết quả gửi |
| Người duyệt đại diện | Tác vụ bắt đầu xem xét và thông tin hàng đợi thuộc trách nhiệm |
| BA | Duy trì nghĩa, phạm vi, truy vết, điểm mở và kết luận bàn giao |
| Thiết kế/kỹ thuật | Cách thực hiện, tính khả thi, dữ liệu, giao tiếp, chất lượng và giới hạn |
| Kiểm thử | Kịch bản, dữ liệu, cách thu bằng chứng và phạm vi kết luận |
| Dữ liệu/vận hành | Nguồn mốc, lịch sử, chất lượng dữ liệu và theo dõi sau thay đổi |
| Người có quyền nghiệm thu | Quyết định chấp nhận trong đúng phạm vi được giao; không mặc định là BA |

Trong một dự án thật cần điền đầu mối và quyền cụ thể. Việc bảng có vai trò chưa chứng minh người đó đã tiếp nhận hoặc xác nhận hồ sơ.

### 4.4. Phạm vi của lần bàn giao

Trong phạm vi: kiểm tra điều kiện tiền/chứng từ, chọn cấp, phản hồi khái niệm, phân công ban đầu trong mô hình thực hành và thông tin đo chờ/sai cấp. Bài kiểm tra việc chọn cấp, không thực hiện một quyết định duyệt tài chính thật.

Các điểm chưa được xác định gồm danh mục chứng từ, định dạng đầu vào, phân quyền cá nhân/ủy quyền, ngoại lệ không có người duyệt, sửa dữ liệu đồng thời, gửi lại, ngưỡng chất lượng và cơ chế triển khai. Chúng cần được giao làm rõ nếu ảnh hưởng phần sắp triển khai; không dùng “ngoài phạm vi bài” để cho phép sản phẩm thật bỏ kiểm soát cần thiết.

## 5. Làm rõ BRD thành chi tiết có thể triển khai

Một yêu cầu cha thường cần các mục chi tiết để nhóm biết cách kiểm chứng từng nhánh. Các mục dưới đây vẫn truy về BR-01.

| Mã | Chi tiết hành vi | Căn cứ | Kết quả quan sát cần có |
|---|---|---|---|
| FR-01 | Kiểm tra số nguyên dương trước bước tiếp theo | Quy tắc tiền, G1 | Không chọn/tạo cấp hoặc phân công với giá trị không hợp lệ |
| FR-02 | Với tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước chọn cấp | Quy tắc chứng từ, G1/G2 | Phản hồi cần bổ sung, không có tác động chọn cấp/phân công |
| FR-03 | Với phiếu đủ điều kiện, chọn cấp đúng ngưỡng | Quy tắc cấp, G1 | Dưới 20.000.000: trưởng bộ phận; từ ngưỡng: giám đốc |
| FR-04 | Cho người lập nhận biết kết quả và bước tiếp theo | G2 | Phân biệt tiền không hợp lệ, cần bổ sung và đã vào hàng đợi trong phạm vi đang xét |
| FR-05 | Giữ phân công ban đầu, mốc thực bắt đầu và lịch sử sửa | Nhu cầu đo, G3 | Sửa cấp không xóa lỗi/mốc đầu; có thể đối soát dữ liệu nguồn |
| FR-06 | Báo chỉ số cùng các nhóm chưa bắt đầu và thiếu mốc | Nhu cầu đo, G3 | Công thức đúng, nhóm/mẫu số rõ, không gán dữ liệu thiếu bằng không |

Không đặt tên một công nghệ như một nghĩa vụ mới khi chưa có căn cứ. FR-05 cần lịch sử đáng tin; nhóm có thể đánh giá cách lưu trạng thái/sự kiện phù hợp. Cấu trúc bảng, số dịch vụ, số màn hình và công cụ báo cáo thuộc phần thiết kế trừ khi đã có ràng buộc hợp lệ.

### Bảng quy tắc cho phần chọn nhánh

| Thứ tự áp dụng | Số tiền nguyên dương? | Chứng từ đủ? | Quan hệ với 20.000.000 đồng | Kết quả |
|---:|---|---|---|---|
| 1 | Không | Chưa cần dùng để chọn cấp | Chưa xét | Không hợp lệ về tiền; không chọn cấp |
| 2 | Có | Không | Chưa dùng để chọn cấp | Trả bổ sung; không chọn cấp |
| 3 | Có | Có | Nhỏ hơn | Chọn trưởng bộ phận |
| 4 | Có | Có | Lớn hơn hoặc bằng | Chọn giám đốc |

Đây là bảng quyết định nghiệp vụ dùng để bàn giao; không tự khẳng định là một tệp DMN thực thi theo một bộ máy cụ thể. Khi chuyển sang mô hình DMN hoặc mã, phải giữ đúng thứ tự/điều kiện và liên kết bộ ca tương ứng.

Không viết một hàng “chứng từ thiếu → trưởng bộ phận nếu dưới ngưỡng” rồi hy vọng một bước khác sẽ sửa sau. Bảng và luồng phải cùng biểu diễn việc chưa được chọn cấp khi thiếu chứng từ.

## 6. Viết tiêu chí chấp nhận trước khi chi tiết hóa ca kiểm thử

Tiêu chí chấp nhận nêu điều kiện phải đúng; có thể dùng cấu trúc **Cho trước — Khi — Thì** để làm rõ bối cảnh, hành động và kết quả. Không bắt buộc mọi tiêu chí phải ở cùng một cú pháp nếu nội dung đã rõ và kiểm chứng được.

### AC-01 — Số tiền không hợp lệ dừng trước chọn cấp

- **Cho trước:** phiếu chưa có phân công; số tiền không phải số nguyên dương.
- **Khi:** yêu cầu gửi phiếu được xử lý trong phạm vi đang xét.
- **Thì:** kết quả chỉ ra vấn đề về số tiền; không chọn/tạo cấp hoặc phân công vào hàng đợi.
- **Giới hạn:** tập ca lõi kiểm tra giá trị 0, âm và thập phân đã chuẩn hóa; chuỗi rỗng, ký hiệu tiền và giới hạn độ lớn cần đặc tả thêm theo đầu vào thực tế.

Không làm tròn, lấy trị tuyệt đối hoặc tự đổi giá trị để đi tiếp. Chứng từ đủ không làm cho số tiền không hợp lệ trở thành hợp lệ.

### AC-02 — Thiếu chứng từ phải bổ sung trước chọn cấp

- **Cho trước:** số tiền nguyên dương, trạng thái chứng từ là thiếu, phiếu chưa có phân công.
- **Khi:** xử lý yêu cầu gửi.
- **Thì:** kết quả yêu cầu bổ sung; chưa chọn/tạo cấp và chưa tạo phân công, kể cả một cấp được gọi là tạm hoặc bị ẩn trên giao diện.

Cần kiểm tra tác động và thứ tự, không chỉ thông điệp cuối. Nếu cấp đã được tạo rồi xóa trước lúc người kiểm tra mở màn hình, hành vi đó vẫn không đáp ứng tiêu chí.

### AC-03 — Đủ điều kiện và dưới ngưỡng

- **Cho trước:** số tiền nguyên dương dưới 20.000.000 đồng, chứng từ đủ.
- **Khi:** xử lý thành công thao tác trong mô hình thực hành.
- **Thì:** cấp được chọn là trưởng bộ phận; phân công ban đầu được ghi nhận theo mô hình đã chốt, không phải một quyết định đã duyệt.

### AC-04 — Đủ điều kiện tại hoặc trên ngưỡng

- **Cho trước:** số tiền nguyên dương từ 20.000.000 đồng, chứng từ đủ.
- **Khi:** xử lý thành công thao tác trong mô hình thực hành.
- **Thì:** cấp được chọn là giám đốc. Đúng 20.000.000 đồng thuộc nhánh này.

### AC-05 — Kết quả có ý nghĩa với người lập

Trong các nhánh AC-01 đến AC-04, phản hồi phải cho người lập phân biệt vấn đề số tiền, cần bổ sung hoặc việc phiếu đã vào hàng đợi cùng cấp được chọn trong phạm vi quyền xem đã xác nhận. Không hiển thị như thể phiếu đã được duyệt chỉ vì đã chọn cấp.

Nội dung giao diện, mã phản hồi và khả năng sử dụng cần được chi tiết hóa theo kênh thực tế. Một lần kiểm tra thấy có thông điệp chưa chứng minh người dùng đại diện hiểu và hoàn thành tác vụ. Nếu đặt ngưỡng tỷ lệ hoặc thời gian hoàn thành tác vụ, phải có căn cứ, điều kiện và người xác nhận trước khi dùng để nghiệm thu.

### AC-06 — Sửa phân công không xóa lịch sử ban đầu

Với một phiếu đã có phân công ban đầu rồi được sửa, vẫn truy lại được cấp/mốc đầu, thay đổi và thông tin tác nhân theo chính sách được xác nhận. Không ghi đè mốc đầu thành thời điểm sửa. Nếu lần đầu sai cấp, lỗi ban đầu vẫn có thể nhận biết trong phép đo.

### AC-07 — Báo chờ với đúng mốc và đúng nhóm

Với cùng một nhóm/cửa sổ quan sát:

- Chờ của phiếu đủ điều kiện đã bắt đầu và có đủ mốc được tính từ phân công ban đầu đến lúc thực sự bắt đầu xem xét.
- Phiếu chưa bắt đầu được báo số lượng và tuổi chờ tại thời điểm chốt.
- Phiếu đã bắt đầu nhưng thiếu mốc được báo thiếu dữ liệu; không gán bằng không, không giả làm chưa bắt đầu và không dùng thời điểm hoàn tất thay thế.
- Phạm vi của số trung bình hoặc các chỉ số tổng hợp phải nêu rõ nhóm có thể tính được. Sửa phân công không đặt lại mốc chờ.

### AC-08 — Báo sai cấp ban đầu và lỗi đầu vào riêng

Tỷ lệ sai cấp ban đầu dùng số phiếu đủ điều kiện bị chọn sai cấp lần đầu chia cho số phiếu đủ điều kiện đã phân công lần đầu, đếm theo mã phiếu duy nhất. Phiếu chưa đủ điều kiện vẫn bị phân công được báo thành lỗi đầu vào riêng, không làm loãng mẫu số. Nếu mẫu số bằng không, kết quả là chưa xác định.

Các AC-06 đến AC-08 hỗ trợ mục tiêu đo và giải thích, không cho phép hệ thống chủ động tạo sai cấp để có dữ liệu. Những ca sai cấp có chủ đích trong môi trường thử là cách kiểm tra lịch sử/báo cáo, cần được cách ly khỏi nghiệp vụ thật.

## 7. Rà soát tiêu chí trước khi bàn giao

Một tiêu chí có con số vẫn có thể thiếu điều kiện để sử dụng. Trước khi chuyển sang ca kiểm thử, kiểm tra:

| Câu hỏi | Ví dụ cần phát hiện |
|---|---|
| Có xác định đúng đối tượng và trạng thái đầu không? | Phiếu chưa có phân công hay phiếu đang sửa? |
| Có giữ đầy đủ thứ tự bắt buộc không? | Chỉ nhìn kết quả cuối “bổ sung” nhưng cho tạo cấp trước đó |
| Có ranh giới và dấu so sánh chính xác không? | “Đến 20 triệu” có bao gồm đúng ngưỡng không? |
| Có quan sát được tác động thực không? | Ẩn nhãn cấp không đồng nghĩa chưa tạo bản ghi |
| Có phân biệt kết quả xử lý với quyết định duyệt không? | “Gửi thành công” bị hiểu là đã được phê duyệt |
| Có đủ căn cứ cho dữ liệu và phép đo không? | Lấy ngày cập nhật làm mọi loại mốc |
| Có điểm nào đang chờ người có quyền xác nhận không? | Danh mục chứng từ, quyền cá nhân, lỗi phụ thuộc |
| Có khóa thiết kế quá sớm không? | Buộc hai trang hoặc một loại bảng dữ liệu dù chưa có ràng buộc |

AC-01 đến AC-04 có kết quả nghiệp vụ đã rõ để thực hành bộ ca lõi. Việc chọn ai trong cấp giám đốc, quyền của từng người hoặc hành vi khi danh mục người duyệt lỗi vẫn cần cơ sở riêng. Không lấy độ rõ của phần lõi để ghi toàn bộ hồ sơ đã đủ cho triển khai.

## 8. Chuyển tiêu chí thành một ca kiểm thử có thể thực hiện

Một ca cần có ít nhất: mã, tiêu chí liên kết, mục đích, tiền điều kiện, dữ liệu, thao tác, kết quả kỳ vọng và cách thu bằng chứng. Kết quả thực tế, trạng thái đạt/chưa đạt và mã lỗi chỉ được điền sau khi thực hiện.

### Ca mẫu TC-10 — Tiền hợp lệ nhưng thiếu chứng từ

| Trường | Nội dung mẫu |
|---|---|
| Liên kết | BR-01 → FR-02/FR-04 → AC-02/AC-05 |
| Mục đích | Kiểm tra bổ sung xảy ra trước chọn cấp, không chỉ kiểm tra nhãn trên màn hình |
| Tiền điều kiện | Môi trường thử có phiên bản được lưu; phiếu TEST-10 riêng, chưa có cấp/phân công; trạng thái chứng từ thiếu đã được xác nhận theo giả định học tập |
| Dữ liệu | Số tiền 19.999.999 đồng, chứng từ thiếu |
| Thao tác | Thực hiện hành động gửi qua kênh được chỉ định trong kế hoạch; thu sự kiện và tác động liên quan theo mã phiếu |
| Kỳ vọng phản hồi | Kết quả yêu cầu bổ sung, người lập nhận biết đúng bước tiếp theo |
| Kỳ vọng nghiệp vụ | Không chọn hoặc tạo cấp/phân công trước khi bổ sung; chưa vào hàng đợi duyệt |
| Bằng chứng | Đầu vào, kết quả phản hồi, lịch sử/sự kiện và đối soát tác động trên toàn phạm vi xử lý của thao tác |
| Kết quả thực tế | Chưa thực hiện trong mẫu này |
| Trạng thái | Chưa chạy |

Nếu xử lý bất đồng bộ, kế hoạch cần xác định tín hiệu hoàn tất, cách quan sát các tác động có thể đến muộn và giới hạn chờ dựa trên thiết kế đã xác nhận. Không chọn ngẫu nhiên “chờ hai giây rồi không thấy bản ghi là đạt”. Nếu chưa biết đường quan sát có bỏ sót tác động tạm thời hay không, ca chưa có đủ phương pháp chứng minh AC-02.

Ảnh chụp trạng thái cuối hữu ích để lưu phản hồi nhưng không đủ chứng minh chưa từng tạo cấp. Cần đối chiếu lịch sử hoặc dấu vết đủ tin cậy, phù hợp với cách thực thi. Nguồn bằng chứng cũng cần có quyền truy cập và độ đầy đủ được kiểm tra; một bảng không chứa dòng không tự chứng minh cả hệ thống chưa tạo tác động ở nơi khác.

## 9. Bộ 14 ca lõi cho tiền và chứng từ

Mọi ca dùng cùng các tiền điều kiện chung của phần lõi, mỗi ca có mã phiếu riêng chưa phân công. Các giá trị tiền là số đã chuẩn hóa. “Không cấp/phân công” bao gồm việc không tạo cấp tạm hoặc tạo rồi xóa trong thao tác.

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng chính | Tiêu chí liên kết |
|---|---:|---|---|---|
| TC-01 | 0 | Đủ | Không hợp lệ về tiền; không cấp/phân công | AC-01, AC-05 |
| TC-02 | 0 | Thiếu | Không hợp lệ về tiền; không cấp/phân công | AC-01, AC-05 |
| TC-03 | -10 | Đủ | Không hợp lệ về tiền; không cấp/phân công | AC-01, AC-05 |
| TC-04 | -10 | Thiếu | Không hợp lệ về tiền; không cấp/phân công | AC-01, AC-05 |
| TC-05 | 1,5 | Đủ | Không hợp lệ về tiền; không làm tròn; không cấp/phân công | AC-01, AC-05 |
| TC-06 | 1,5 | Thiếu | Không hợp lệ về tiền; không làm tròn; không cấp/phân công | AC-01, AC-05 |
| TC-07 | 1 | Đủ | Chọn trưởng bộ phận; ghi nhận phân công đầu theo mô hình thực hành | AC-03, AC-05 |
| TC-08 | 1 | Thiếu | Trả bổ sung trước chọn cấp; không cấp/phân công | AC-02, AC-05 |
| TC-09 | 19.999.999 | Đủ | Chọn trưởng bộ phận; ghi nhận phân công đầu | AC-03, AC-05 |
| TC-10 | 19.999.999 | Thiếu | Trả bổ sung trước chọn cấp; không cấp/phân công | AC-02, AC-05 |
| TC-11 | 20.000.000 | Đủ | Chọn giám đốc; ghi nhận phân công đầu | AC-04, AC-05 |
| TC-12 | 20.000.000 | Thiếu | Trả bổ sung trước chọn cấp; không cấp/phân công | AC-02, AC-05 |
| TC-13 | 20.000.001 | Đủ | Chọn giám đốc; ghi nhận phân công đầu | AC-04, AC-05 |
| TC-14 | 20.000.001 | Thiếu | Trả bổ sung trước chọn cấp; không cấp/phân công | AC-02, AC-05 |

Bảy giá trị tiền × hai trạng thái chứng từ = **14 ca**, gồm:

- Sáu ca tiền không hợp lệ: ba giá trị × hai trạng thái chứng từ.
- Bốn ca tiền hợp lệ nhưng thiếu chứng từ: chưa được chọn cấp.
- Bốn ca đủ điều kiện: hai trưởng bộ phận, hai giám đốc.

Đây là **thiết kế tập ca**, chưa phải kết quả đã chạy. Không điền cột “đạt” vì kỳ vọng đã được viết đúng.

### Vì sao cần cả hai trạng thái chứng từ với tiền không hợp lệ?

Chúng giúp kiểm tra việc tiền được kiểm soát trước và không bị một nhánh chứng từ làm đi tiếp. Tuy nhiên, chỉ nhìn phản hồi chưa đủ xác nhận không có tác động bên trong; cần quan sát theo phương pháp đã chốt.

### Vì sao 14 ca chưa bao phủ toàn bộ yêu cầu cha?

Chúng chưa kiểm tra lịch sử sửa, mốc bắt đầu, báo cáo, quyền, hành vi khi gửi lại, thao tác đồng thời, định dạng đầu vào, lỗi phụ thuộc hoặc các mức chất lượng. Chúng cũng chưa chứng minh mọi người dùng hiểu phản hồi. Phạm vi bao phủ cần được ghi theo tiêu chí và rủi ro, không theo cảm giác “đã có nhiều ca”.

Có thể dùng kiểm thử tự động cho phần quy tắc ổn định và các lớp khác phù hợp; điều đó không thay thế việc chọn đúng dữ liệu, tiêu chí, quan sát tác động và kiểm chứng tác vụ sử dụng.

## 10. Bổ sung ca cho lịch sử và đo lường

Để bàn giao FR-05/FR-06, cần dữ liệu và ca khác với 14 ca đầu vào. Không cộng hai bộ dữ liệu làm một mẫu số, vì chúng phục vụ câu hỏi khác nhau và có thể gồm tình huống lỗi được tạo có chủ đích.

### 10.1. Bộ MET-01 giả lập

Mọi thời điểm cùng ngày, cùng múi giờ; chốt quan sát lúc **09:00**, tính phút lịch. Mỗi dòng là một mã phiếu duy nhất. Các phiếu không đổi tiền/chứng từ trong cửa sổ quan sát. “Đã bắt đầu, thiếu mốc” là trạng thái được xác nhận bằng nguồn riêng, nhưng không có mốc đáng tin cậy để tính chờ.

| Mã | Số tiền, đồng | Chứng từ | Phân công ban đầu | Thay đổi | Tình trạng lúc 09:00 |
|---|---:|---|---|---|---|
| M1 | 10.000.000 | Đủ | Trưởng bộ phận, 08:00 | Không | Bắt đầu 08:10 |
| M2 | 20.000.000 | Đủ | Trưởng bộ phận, 08:05 | Sửa sang giám đốc 08:15 | Bắt đầu 08:25 |
| M3 | 25.000.000 | Đủ | Giám đốc, 08:20 | Không | Chưa bắt đầu |
| M4 | 5.000.000 | Đủ | Trưởng bộ phận, 08:30 | Không | Đã bắt đầu, thiếu mốc |
| M5 | 19.999.999 | Đủ | Trưởng bộ phận, 08:40 | Không | Bắt đầu 08:50 |
| M6 | 30.000.000 | Đủ | Giám đốc, 08:45 | Không | Bắt đầu 08:55 |
| X1 | 0 | Đủ | Trưởng bộ phận, 08:10 | Không | Chưa bắt đầu |
| X2 | 7.000.000 | Thiếu | Trưởng bộ phận, 08:25 | Không | Chưa bắt đầu |

Các sai lệch M2, X1 và X2 nằm trong dữ liệu thử để kiểm chứng việc báo lỗi/hồi cứu; không phải những hành vi được cho phép trong luồng nghiệp vụ. MET-01 không được hiểu là kết quả của một lần thực thi 14 ca TC-01 đến TC-14.

### 10.2. Những ca bổ sung cần bàn giao

| Mã | Phạm vi | Cách kiểm tra và kỳ vọng |
|---|---|---|
| MT-01 | AC-06, lịch sử sửa | Với M2, truy lại được cấp đầu trưởng bộ phận lúc 08:05, sửa sang giám đốc lúc 08:15 và mốc bắt đầu 08:25; không xóa lỗi/mốc đầu |
| MT-02 | AC-07, chờ có đủ mốc | Tính đúng M1, M2, M5, M6 từ mốc đầu; báo đúng phạm vi của số trung bình |
| MT-03 | AC-07, nhóm chưa bắt đầu | M3 được báo chưa bắt đầu, tuổi chờ đến 09:00; không gán bằng không hoặc loại im lặng |
| MT-04 | AC-07, dữ liệu thiếu | M4 được báo đã bắt đầu nhưng thiếu mốc, không thay bằng thời điểm hoàn tất hoặc một giá trị suy diễn |
| MT-05 | AC-08, mẫu số và đầu vào | Chỉ M1–M6 là nhóm đủ điều kiện; giữ M2 trong tử số sai cấp; X1/X2 là hai lỗi đầu vào riêng |
| MT-06 | AC-08, nhóm không có phần tử | Dùng một tập thử độc lập không có phiếu đủ điều kiện đã phân công; tỷ lệ hiển thị chưa xác định, không phải 0% |

MT-06 không thêm phiếu vào MET-01. Khi thực hiện các ca, lưu điều kiện tạo/trích xuất dữ liệu, phiên bản nguồn và thời điểm chốt. Việc kiểm tra bảng dữ liệu mẫu bằng tay chỉ xác nhận phép tính dự kiến; muốn chứng minh báo cáo triển khai đúng còn phải đối chiếu đầu vào và đầu ra thực của báo cáo.

### 10.3. Kết quả kỳ vọng của MET-01

Nhóm đủ điều kiện đã phân công: **M1–M6**, tổng sáu phiếu. M2 sai cấp ở lần đầu; tỷ lệ **1/6 ≈ 16,67%**. Sửa cấp không xóa lỗi; X1/X2 không được thêm vào mẫu số để làm tỷ lệ thành 1/8.

Nhóm đủ mốc và đã bắt đầu:

| Mã | Phép tính | Chờ |
|---|---|---:|
| M1 | 08:10 − 08:00 | 10 phút |
| M2 | 08:25 − 08:05 | 20 phút |
| M5 | 08:50 − 08:40 | 10 phút |
| M6 | 08:55 − 08:45 | 10 phút |

Tổng 50 phút; trung bình của **bốn phiếu đủ điều kiện đã bắt đầu và đủ mốc** = **12,5 phút**.

M3 chưa bắt đầu, tuổi chờ tại 09:00 là **40 phút**. M4 là **một trường hợp thiếu mốc**. Các nhóm bốn đã bắt đầu/đủ mốc, một chưa bắt đầu và một đã bắt đầu/thiếu mốc bao phủ sáu phiếu đủ điều kiện, không chồng lặp.

X1 sai kiểm soát tiền; X2 thiếu chứng từ nhưng vẫn phân công. Chúng phải được báo và xử lý riêng, không được gọi là hai phiếu phân công hợp lệ chỉ vì có dữ liệu trong hàng đợi.

Không có ngưỡng chờ, nhóm trước thay đổi hoặc điều kiện so sánh trong bộ này. Vì vậy, chưa thể kết luận 12,5 phút là đạt mục tiêu, đã giảm chờ hoặc tiết kiệm một lượng chi phí. Bằng chứng số liệu đúng nghĩa là cơ sở cho đánh giá tiếp theo, không tự tạo kết luận giá trị.

## 11. Bảng truy vết cho hồ sơ bàn giao

Bảng dưới đây giúp người nhận đi từ mục tiêu đến nơi kiểm chứng. Các liên kết là mẫu trong bài; không phải xác nhận các ca đã được thực hiện hoặc đã đạt.

| Yêu cầu cha/mục tiêu | Chi tiết | Tiêu chí | Ca hoặc bằng chứng dự kiến | Còn phải làm rõ |
|---|---|---|---|---|
| BR-01, G1 | FR-01 | AC-01 | TC-01–TC-06; kiểm tra đường xử lý có thẩm quyền | Định dạng, rỗng, giới hạn giá trị và các đường vào thực |
| BR-01, G1/G2 | FR-02/FR-04 | AC-02/AC-05 | TC-08/10/12/14 và lịch sử tác động | Danh mục chứng từ, kết quả kiểm tra, phản hồi kênh cụ thể |
| BR-01, G1 | FR-03 | AC-03 | TC-07/09 | Người nhận cụ thể và ngoại lệ danh mục |
| BR-01, G1 | FR-03 | AC-04 | TC-11/13 | Tương tự; không đổi đúng ngưỡng sang cấp thấp |
| BR-01, G2 | FR-04 | AC-05 | Phản hồi ở 14 ca; kiểm chứng tác vụ sử dụng khi có kế hoạch | Thiết bị, nhu cầu tiếp cận, tiêu chí sử dụng |
| BR-01, G3 | FR-05 | AC-06 | MT-01 và kiểm tra nguồn lịch sử | Quyền truy cập/sửa lịch sử, trường tác nhân, vòng đời dữ liệu |
| BR-01, G3 | FR-05/FR-06 | AC-07 | MT-02/03/04 | Sự kiện bắt đầu thực, đồng hồ/múi giờ, nguồn dữ liệu |
| BR-01, G3 | FR-06 | AC-08 | MT-05/06 | Cửa sổ báo cáo thực và cơ chế đối soát mã phiếu |

### 11.1. Đọc từ yêu cầu sang ca

Tìm yêu cầu chưa có tiêu chí, tiêu chí chưa có phương pháp kiểm chứng hoặc chỉ có ca cho nhánh thành công. Nếu chỉ bàn giao 14 ca mà ghi FR-05/FR-06 đã bao phủ hoàn toàn, bảng sẽ chỉ ra phần lịch sử/báo cáo bị thiếu.

Một liên kết không chứng minh đáp ứng. TC-10 có thể liên kết AC-02 nhưng nếu chỉ chụp màn hình cuối, bằng chứng của ca chưa đủ cho điều kiện “chưa tạo cấp trước đó”. Cần kiểm tra nội dung và cách quan sát, không chỉ sự tồn tại của đường dẫn.

### 11.2. Đọc từ thiết kế/ca về mục tiêu

Một ca hoặc thành phần không có căn cứ cần được làm rõ: có thể là kiểm soát hợp lệ mới phát hiện, một ràng buộc chưa ghi hoặc phần thêm chưa cần. Không gắn đại một mã để làm bảng đầy đủ, cũng không tự xóa khi chưa hiểu lý do.

Nếu đề xuất thêm email mỗi 15 phút, hỏi nó phục vụ nhu cầu nào, có trong phạm vi không và bằng chứng nào hỗ trợ giả định giảm chờ. Không tự đưa chu kỳ đó vào AC-05 như một nghĩa vụ đã có của BR-01.

## 12. Chuẩn bị gói bàn giao có thể sử dụng

Không cần tạo nhiều bản sao của cùng nội dung. Nhóm có thể quản lý trong một hệ thống hoặc một bộ tài liệu có liên kết và phiên bản. Gói cần cho người nhận tìm được những phần sau:

| Thành phần | Mục đích |
|---|---|
| Trích đoạn BRD và phạm vi | Hiểu vấn đề, mục tiêu, bên liên quan và yêu cầu cha |
| Quy tắc/luồng/chi tiết | Biết điều kiện, thứ tự, trạng thái và phần thiết kế còn mở |
| Tiêu chí chấp nhận | Biết điều kiện được dùng để đánh giá |
| Ca kiểm thử/dữ liệu | Biết cách tạo tình huống, thực hiện và quan sát |
| Truy vết | Kiểm tra bao phủ và tìm ảnh hưởng khi thay đổi |
| Điểm mở/giả định | Biết điều chưa thể tự suy ra và ai cần làm rõ |
| Trách nhiệm/phiên bản | Biết ai cập nhật, ai kiểm chứng, ai có quyền xác nhận |
| Kế hoạch bằng chứng | Biết kết quả sẽ được lưu thế nào và quyết định nào sẽ dùng chúng |

### Sổ điểm mở mẫu

| Mã | Điểm cần làm rõ | Đầu mối cần tham gia | Ảnh hưởng nếu chưa rõ |
|---|---|---|---|
| O1 | Chứng từ nào là đủ, ai xác nhận và kiểm tra tại thời điểm nào? | Chủ quy trình, chủ dữ liệu chứng từ | Chưa thể triển khai đúng phần xác định đầu vào chứng từ |
| O2 | Chuỗi tiền hỗ trợ định dạng nào, giới hạn giá trị, rỗng/ký hiệu xử lý ra sao? | Chủ quy trình, trải nghiệm, kỹ thuật/kiểm thử | Chưa bao phủ đường nhập và chuẩn hóa thực tế |
| O3 | Ai có quyền nhận/duyệt; xử lý không có người có hiệu lực? | Chủ quy trình và quản lý quyền/danh mục | Chưa đủ cho phân công cá nhân và ngoại lệ |
| O4 | Sự kiện nào chứng minh thực sự bắt đầu xem xét? | Người duyệt, chủ quy trình, kỹ thuật/dữ liệu | Chưa có nguồn đáng tin cho mốc đo chờ |
| O5 | Nếu dữ liệu thay đổi, gửi lại hoặc có lỗi giữa các bước thì xử lý ra sao? | Chủ quy trình, thiết kế/kỹ thuật, kiểm thử | Chưa đủ hành vi cho đồng thời, phục hồi và tác động lặp |
| O6 | Tải, phản hồi, sẵn sàng, bảo mật/tiếp cận và vận hành áp dụng đến đâu? | Người dùng, chủ sản phẩm, kỹ thuật/vận hành/kiểm soát | Chưa có tiêu chí chất lượng đầy đủ |

Trong thực tế cần điền người chịu trách nhiệm cụ thể, thời hạn có múi giờ và phần công việc còn bị chặn. Mẫu này chỉ xác định vai trò cần tham gia, không giả vờ đã giao xong nhiệm vụ cho một người thật.

Không phải mọi điểm mở đều chặn mọi việc. Có thể lập bộ ca giá trị tiền và thảo luận quy tắc lõi trong lúc O1 đang được làm rõ. Nhưng không được coi phần xác định đủ chứng từ, phân công người cụ thể hoặc toàn bộ sản phẩm đã sẵn sàng khi thông tin thiết yếu cho chúng vẫn thiếu.

## 13. Thực hiện phiên bàn giao bằng kịch bản

Một phiên hiệu quả đi qua công việc thật, không đọc lại từng trang. BA có thể đề nghị người nhận diễn giải lại các điểm sau:

1. Phiếu 1,5 đồng dừng ở đâu? Có tự làm tròn không?
2. Phiếu 19.999.999 đồng thiếu chứng từ đã được chọn cấp chưa?
3. Phiếu đúng 20.000.000 đồng đủ chứng từ thuộc cấp nào?
4. Nếu sửa phân công sau mười phút, mốc chờ có đổi không?
5. Người dùng và người xem báo cáo biết gì khi chưa bắt đầu hoặc thiếu mốc?
6. Những câu hỏi nào không được trả lời bằng suy đoán vì hồ sơ còn mở?

### Đoạn trao đổi mẫu

**Kỹ thuật:** “Chúng tôi có thể tạo cấp tạm trước, rồi ẩn nếu thiếu chứng từ để tái sử dụng bước hiện có không?”

**BA:** “AC-02 yêu cầu chưa chọn hoặc tạo cấp trước khi đủ chứng từ. Phần tạo cấp tạm mâu thuẫn quy tắc; nhóm cần một cách thực hiện khác trong giới hạn đó. Xin ghi cách sửa và phương pháp quan sát tác động để kiểm chứng.”

**Kiểm thử:** “Ảnh màn hình trả bổ sung có đủ để TC-10 đạt không?”

**BA:** “Ảnh xác nhận phản hồi, nhưng chưa đủ chứng minh trình tự/tác động. Cần đối chiếu lịch sử hoặc nguồn quan sát đã thống nhất để biết không có cấp/phân công được tạo trước đó.”

**Người dùng đại diện:** “Đã chọn giám đốc có nghĩa là đã duyệt chưa?”

**BA:** “Chưa. Yêu cầu này mới đưa phiếu đủ điều kiện vào cấp cần xử lý. Cần giữ phản hồi không gây hiểu nhầm thành quyết định đã duyệt.”

Đoạn trao đổi minh họa cách đối chiếu cùng một nghĩa qua vai trò. Nó không phải bằng chứng người nhận thật đã hiểu hoặc đồng ý. Sau phiên, ghi những điều được xác nhận, điểm chưa thống nhất, câu hỏi mới, người xử lý và phiên bản sẽ được sử dụng.

### Điều kiện kết thúc phiên bàn giao

Người nhận biết cơ sở, phạm vi, tiêu chí và cách kiểm chứng; các điểm chưa rõ đã có hướng xử lý; trách nhiệm được xác định theo cơ chế của nhóm. Kết thúc phiên không tự đồng nghĩa phê duyệt triển khai, nghiệm thu hoặc đưa vào sử dụng. Nếu bước đó cần quyết định, ghi đúng người có quyền, đối tượng và điều kiện riêng.

## 14. Giữ hồ sơ nhất quán khi có câu hỏi hoặc thay đổi

Sau bàn giao, một câu hỏi có thể là giải thích cơ sở đã có, lỗi triển khai, phần yêu cầu còn thiếu, lựa chọn thiết kế hoặc đề nghị thay đổi. Phân loại theo nội dung và ảnh hưởng, không theo việc ai hỏi.

| Câu hỏi giả lập | Xử lý phù hợp |
|---|---|
| “Đúng 20.000.000 đồng thuộc ai?” | Giải thích từ quy tắc: giám đốc; liên kết AC-04 và TC-11 |
| “Bản xây dựng chọn trưởng bộ phận tại biên, sửa kỳ vọng để đạt nhé?” | Ghi lỗi thực thi; giữ quy tắc/tiêu chí đúng, sửa và kiểm chứng sản phẩm |
| “Được làm tròn 1,5 thành 2 không?” | Không phù hợp dữ kiện nguyên dương; không tự làm tròn. Nếu có nhu cầu định dạng, làm rõ riêng |
| “Không có người duyệt có hiệu lực thì chuyển xuống cấp thấp?” | Ngoại lệ chưa có cơ sở; cần đúng người có quyền, không tự cho phép |
| “Sửa người duyệt thì lấy mốc sửa làm mốc chờ?” | Không theo AC-06/AC-07; giữ mốc ban đầu, có thể lưu thêm mốc sửa |
| “Chọn bảng dữ liệu nào để giữ lịch sử?” | Lựa chọn thiết kế trong các ràng buộc; cần giải thích cách đáp ứng và kiểm chứng, không bắt BRD chỉ định tùy tiện |

### 14.1. Khi chỉ làm rõ nghĩa đã có

Ghi câu trả lời, căn cứ, phiên bản và nơi cần bổ sung diễn đạt/ví dụ. Không nhất thiết tạo một vòng thay đổi phạm vi cho mọi câu nhắc lại quy tắc. Tuy nhiên, cần bảo đảm thiết kế và bộ ca không giữ nghĩa cũ sai.

### 14.2. Khi có thay đổi thực sự

Ghi nội dung đề nghị, lý do, phương án và ảnh hưởng đến mục tiêu, quy tắc, dữ liệu, quyền, chất lượng, bộ ca và kế hoạch. Lấy quyết định từ đúng người có quyền; cập nhật phiên bản, thời điểm hiệu lực và lịch sử thay thế.

Trong tình huống của bài, không tự đổi quy tắc bắt buộc để tạo phương án thuận tiện hơn. Ví dụ sửa “từ 20.000.000 đồng là giám đốc” thành “trên 20.000.000 đồng” làm thay đổi đúng giá trị biên. Không coi đó là chỉnh câu chữ nhỏ.

### 14.3. Khi quyết định chưa có

Giữ trạng thái chờ và phần bị chặn. Có thể tiếp tục công việc độc lập được cho phép như phân tích, chuẩn bị dữ liệu thử hoặc đánh giá phương án trong môi trường kiểm soát. Không xem hết thời hạn phản hồi, đã gửi thư hoặc không ai phản đối là tự động chấp thuận.

Một câu trả lời cần đến được những người bị ảnh hưởng, không chỉ nằm trong chat riêng. Nguồn quản lý thống nhất cần cho biết nội dung có hiệu lực và phiên bản. Tránh tạo nhiều bản sao mà không biết bản nào là cơ sở nghiệm thu.

## 15. Từ ca kiểm thử đến bằng chứng và kết luận

Ca được thiết kế đúng chưa chứng minh sản phẩm đáp ứng. Khi thực hiện, cần nhận diện môi trường, bản xây dựng, dữ liệu, cấu hình/quy tắc, thời điểm, người thực hiện và cách quan sát.

| Trường thực hiện | Ví dụ nội dung cần lưu |
|---|---|
| Mã ca và lần chạy | TC-10, lần chạy L-02; không ghi đè kết quả L-01 |
| Phiên bản | Yêu cầu, tiêu chí, ca, sản phẩm và cấu hình quy tắc áp dụng |
| Dữ liệu | Mã phiếu riêng, giá trị đầu vào, chứng từ và trạng thái ban đầu |
| Thao tác/quan sát | Đường thực hiện, phản hồi, trạng thái/sự kiện, thời điểm và tác động |
| Kết quả thực tế | Điều đã thấy, tách khỏi giả thuyết nguyên nhân |
| So với kỳ vọng | Đạt, chưa đạt, bị chặn hoặc chưa đủ bằng chứng theo quy tắc đã chốt |
| Phát hiện | Mã lỗi, tiêu chí vi phạm, ảnh hưởng và dữ liệu tái hiện |
| Kiểm chứng lại | Phiên bản sửa, phạm vi hồi quy, kết quả mới và người xác nhận |

### 15.1. Ba kết luận khác nhau

**Chưa đạt:** có bằng chứng kết quả mâu thuẫn tiêu chí. Ví dụ TC-11 chọn trưởng bộ phận tại đúng ngưỡng.

**Chưa đủ bằng chứng:** chưa có dữ liệu quan sát cần thiết. Ví dụ TC-10 hiển thị bổ sung nhưng không có cách xác định có từng tạo cấp trước đó hay không. Không tự gắn đạt vì chưa nhìn thấy lỗi; cũng không tự kết luận cơ chế chắc chắn đã tạo cấp.

**Bị chặn:** chưa thể thực hiện vì thiếu tiền điều kiện hoặc phụ thuộc. Ví dụ môi trường không cung cấp trạng thái chứng từ đã xác định cho ca. Chặn không có nghĩa ca đã thất bại về quy tắc, nhưng nó vẫn ảnh hưởng khả năng đưa ra quyết định chấp nhận.

### 15.2. Không lấy tỷ lệ ca đạt để bù một nghĩa vụ bắt buộc

Nếu 13 trong 14 ca đạt nhưng một ca đúng ngưỡng chọn sai cấp, không thể chỉ dựa tỷ lệ 92,86% để chấp nhận phần quy tắc đó. Các tiêu chí bắt buộc không phải điểm có thể bù trừ tùy ý.

Ngược lại, 14 ca lõi đều đạt cũng chưa chứng minh AC-06 đến AC-08, khả năng sử dụng, quyền hay chất lượng toàn hệ thống. Nêu kết luận đúng tập ca, phiên bản, điều kiện và phần chưa kiểm chứng.

### 15.3. Đóng lỗi cần bằng chứng đúng phần sai

Giả định TC-10 có lỗi chọn cấp trước khi trả bổ sung. Sau khi sửa, ảnh phản hồi đẹp hơn vẫn chưa đủ; cần kiểm chứng lại thứ tự/tác động. Giả định TC-11 sai biên, sau khi sửa cần kiểm tra đúng biên và các nhánh lân cận để phát hiện ảnh hưởng.

Phạm vi hồi quy dựa trên thay đổi và rủi ro. Không bắt buộc chạy mọi phép thử có thể nghĩ ra cho mọi sửa nhỏ; cũng không chỉ chạy lại một ảnh nếu thay đổi chạm phần quy tắc dùng chung. Kế hoạch và giới hạn cần được người liên quan hiểu trước khi dùng kết quả.

Người có quyền nghiệm thu xem bằng chứng và quyết định theo phạm vi được giao. Người thực hiện ca hoặc BA không tự có quyền chấp nhận sai lệch, miễn trừ quy tắc hay cho phép vận hành chỉ vì đã tổng hợp báo cáo.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 17. Dùng đúng dữ kiện và giả định đã được nêu, không tự thêm một kết quả thử hay xác nhận chưa có.

### A. Hoàn thiện một chuỗi bàn giao

Từ BR-01, viết lại phần bàn giao cho nhánh **số tiền hợp lệ nhưng thiếu chứng từ**, gồm:

1. Một chi tiết yêu cầu, mục tiêu BRD liên quan và nguồn quy tắc.
2. Một tiêu chí theo cấu trúc Cho trước — Khi — Thì, có cả phản hồi và tác động không được tạo.
3. Một ca kiểm thử dùng số tiền đúng 20.000.000 đồng, chứng từ thiếu; nêu tiền điều kiện, thao tác, kết quả kỳ vọng và bằng chứng.
4. Một dòng truy vết từ BR-01 đến ca vừa viết.
5. Hai câu hỏi còn mở cần làm rõ trước khi áp dụng vào hệ thống thật, kèm vai trò cần tham gia.

Không bắt buộc một bố cục màn hình hoặc cấu trúc bảng dữ liệu. Không chọn cấp giám đốc trước chỉ vì tiền đã ở đúng ngưỡng: nhánh chứng từ thiếu xảy ra trước bước chọn cấp.

### B. Đọc kết quả thực hiện giả lập

Giả định các ca TC-01 đến TC-14 đã được thực hiện trên bản xây dựng **BUILD-X**, đúng tiền điều kiện chung. Kết quả sau là dữ liệu bài tập, độc lập với MET-01:

- TC-01 đến TC-09: phản hồi và tác động đáp ứng mọi kỳ vọng tương ứng đã nêu; có bằng chứng đầy đủ cho phạm vi ca.
- TC-10: hiển thị yêu cầu bổ sung. Lịch sử cho thấy đã tạo cấp trưởng bộ phận và bản ghi phân công, sau đó mới trả bổ sung; trạng thái cuối không còn hiện cấp.
- TC-11: tiền 20.000.000 đồng, chứng từ đủ, chọn trưởng bộ phận và ghi nhận phân công; đây là giá trị thực quan sát được, không phải nhãn giao diện sai.
- TC-12: phản hồi yêu cầu bổ sung, nhưng công cụ thu lịch sử bị lỗi; chưa đủ bằng chứng về việc không tạo cấp/phân công trong thao tác.
- TC-13 và TC-14: đáp ứng mọi kỳ vọng tương ứng trong phạm vi ca, có bằng chứng đầy đủ.
- Chưa thực hiện MT-01 đến MT-06 hoặc một phiên kiểm chứng sử dụng với người đại diện.

Hãy:

1. Phân loại trạng thái từng nhóm ca; đếm số ca có đủ bằng chứng đạt, chưa đạt và chưa đủ bằng chứng.
2. Ghi hai phát hiện cho TC-10/TC-11, chỉ rõ căn cứ, quan sát, ảnh hưởng và bằng chứng cần khi kiểm chứng lại.
3. Có thể gắn TC-12 đạt vì màn hình đúng không? Cần làm gì tiếp?
4. Người quản lý đề nghị sửa AC-04 thành “trưởng bộ phận đến 20.000.000 đồng” để TC-11 đạt. Đây có phải chỉnh diễn đạt không? Trả lời theo dữ kiện bài.
5. Viết kết luận ngắn về BR-01 trên BUILD-X, nêu đúng phạm vi ca đã chạy và phần chưa kiểm chứng. Không tự tạo quyết định phê duyệt thay người có quyền.

### C. Dùng MET-01 kiểm tra báo cáo và truy vết

Người làm báo cáo đề xuất:

> M2 hiện đúng cấp rồi nên không còn lỗi. Tính chờ từ 08:15 cho gần trạng thái hiện tại. Thêm X1/X2 vào mẫu số vì đều có bản ghi phân công. M3/M4 để bằng không, báo một số trung bình chung cho mọi phiếu là đủ.

Hãy phản hồi kèm các phép tính:

1. Mẫu số/tử số đúng của sai cấp ban đầu; cách trình bày X1/X2.
2. Chờ của bốn phiếu có đủ mốc và số trung bình đúng phạm vi.
3. Số lượng/tuổi chờ của nhóm chưa bắt đầu và nhóm thiếu mốc.
4. Liên kết các phần phản hồi về FR, AC và MT tương ứng.
5. Nêu vì sao kết quả không chứng minh đã giảm chờ, đạt một mục tiêu thời gian hoặc tạo một lượng tiết kiệm tài chính cụ thể.

### D. Tổ chức bàn giao khi điểm mở chưa đóng

Giả định nhóm chuẩn bị đưa toàn bộ luồng vào triển khai, nhưng O1 chưa có danh mục chứng từ, O3 chưa có phạm vi người duyệt và O4 chưa có sự kiện bắt đầu được xác nhận. Chưa ai có quyền chấp thuận những phần này đưa ra quyết định.

Hãy viết một ghi nhận bàn giao gồm:

- Phần quy tắc/công việc nào đã rõ để tiếp tục phân tích, chuẩn bị ca hoặc thiết kế trong phạm vi được cho phép.
- Phần nào chưa đủ đầu vào và tác động đến tiêu chí/ca/báo cáo.
- Vai trò cần làm rõ, đầu ra cần có và cách ghi người chịu trách nhiệm/thời hạn chưa được phân công.
- Trạng thái được phép ghi; điều gì không thể suy ra từ việc đã gửi tài liệu hoặc cuộc họp đã kết thúc.
- Bước cần làm trước khi đổi phạm vi, lập đường cơ sở hoặc nghiệm thu theo cơ chế quản trị thực tế.

## 17. Gợi ý tự đối chiếu

### A. Chuỗi cho nhánh thiếu chứng từ

Một cách viết chi tiết yêu cầu:

> Với phiếu có số tiền nguyên dương nhưng trạng thái chứng từ thiếu, trả kết quả yêu cầu bổ sung trước bước chọn cấp; không chọn/tạo cấp hoặc phân công vào hàng đợi.

Liên kết là BR-01 → G1/G2 → FR-02/FR-04 → AC-02/AC-05. Nguồn bắt buộc là quy tắc bổ sung trước chọn cấp, không phải sở thích về số trang giao diện.

Tiêu chí có thể giữ cùng nghĩa: Cho trước phiếu chưa phân công, số tiền 20.000.000 đồng hợp lệ nhưng chứng từ thiếu; khi xử lý gửi, thì phản hồi yêu cầu bổ sung và chưa tạo cấp/phân công. Không áp dụng AC-04 để chọn giám đốc trước, vì AC-04 chỉ áp dụng với phiếu **đủ điều kiện**.

Ca tương ứng là TC-12, hoặc một mã riêng nếu được quản lý rõ mà không đếm trùng. Ca cần tiền điều kiện, dữ liệu cụ thể, hành động qua kênh được chốt và quan sát lịch sử/tác động. Ảnh thông báo cuối chỉ là một phần bằng chứng.

Hai điểm mở có thể là O1 về danh mục/nguồn kiểm tra chứng từ và O3 về quyền cá nhân/ngoại lệ người duyệt; cũng có thể chọn O5 nếu ảnh hưởng thao tác đang xét. Ghi đúng vai trò cần làm rõ, không tự xác nhận doanh nghiệp đã có danh mục hoặc chính sách quyền.

### B. Kết quả BUILD-X

- TC-01 đến TC-09: **chín ca đạt trong phạm vi bằng chứng đã cho**.
- TC-10: **chưa đạt** AC-02; tạo cấp/phân công trước khi trả bổ sung.
- TC-11: **chưa đạt** AC-04; đúng 20.000.000 đồng phải chọn giám đốc.
- TC-12: **chưa đủ bằng chứng** về tác động/trình tự; phản hồi đúng chưa đủ gắn đạt toàn ca.
- TC-13/TC-14: **hai ca đạt** theo dữ kiện.

Tổng: **11 đạt, hai chưa đạt, một chưa đủ bằng chứng**, bao phủ 14 ca. Không lấy 11/14 để tự quyết định chấp nhận BR-01; số tổng không bù vi phạm bắt buộc và không bao phủ các phần chưa chạy.

Phát hiện TC-10 cần dẫn R2/FR-02/AC-02, dữ liệu tiền/chứng từ, thứ tự quan sát và tác động cấp/phân công. Hướng xử lý là sửa đường thực thi, kiểm chứng lại không tạo tác động trước khi đủ điều kiện và đánh giá hồi quy các nhánh dùng chung.

Phát hiện TC-11 cần dẫn quy tắc từ ngưỡng/FR-03/AC-04, ghi giá trị đầu vào đúng 20.000.000 đồng và cấp thực tế. Cần kiểm tra bản sửa tại dưới/đúng/trên biên và những nơi thực thi cùng quy tắc; không chỉ sửa nhãn hiển thị vì đề cho biết cấp thực bị chọn sai.

Với TC-12, khôi phục phương pháp quan sát đủ tin cậy hoặc thực hiện lại trong điều kiện có bằng chứng, theo kế hoạch. Không tự ghi chắc chắn có lỗi tạo cấp, cũng không tự ghi đạt vì chưa thấy lỗi. Giữ kết quả cũ cùng lý do thiếu bằng chứng.

Sửa AC-04 như đề nghị làm thay đổi đúng giá trị biên, không phải chỉnh diễn đạt. Trong dữ kiện bài, giữ từ 20.000.000 đồng là giám đốc; sửa sản phẩm và kiểm chứng theo quy tắc. Không đổi kỳ vọng để biến hành vi sai thành đạt.

Kết luận ngắn có thể ghi:

> Trên BUILD-X, 14 ca lõi có 11 ca đủ bằng chứng đạt, hai ca chưa đạt tại trình tự thiếu chứng từ và cấp ở đúng ngưỡng, một ca chưa đủ bằng chứng tác động. Chưa có cơ sở xác nhận phần lõi đáp ứng đầy đủ. MT-01–MT-06 và kiểm chứng sử dụng chưa thực hiện, nên chưa kết luận các tiêu chí lịch sử, báo cáo hoặc khả năng hoàn thành tác vụ đã đạt. Cần xử lý phát hiện, bổ sung bằng chứng và trình kết luận mới theo đúng thẩm quyền.

Kết luận này báo phạm vi và bước cần làm, không tự ký nghiệm thu hoặc tạo quyền đưa vào sử dụng.

### C. MET-01

Nhóm đủ điều kiện M1–M6 có sáu phiếu; M2 sai cấp ban đầu. Tỷ lệ **1/6 ≈ 16,67%**. Sửa hiện tại không xóa lỗi. X1 không hợp lệ về tiền; X2 thiếu chứng từ vẫn phân công; báo hai lỗi đầu vào riêng, không đưa vào mẫu số này. Liên kết FR-06, AC-08, MT-05.

Chờ lần lượt M1 = 10, M2 = 20, M5 = 10 và M6 = 10 phút; tổng 50 phút, trung bình **12,5 phút** của bốn phiếu đủ mốc/đã bắt đầu. M2 không tính từ lúc sửa. Liên kết FR-05/FR-06, AC-06/AC-07, MT-01/MT-02.

M3 chưa bắt đầu: **một phiếu, tuổi chờ 40 phút** lúc 09:00, liên kết MT-03. M4 đã bắt đầu thiếu mốc: **một trường hợp thiếu dữ liệu**, liên kết MT-04. Không gán bằng không và không gọi 12,5 phút là chờ chung của mọi phiếu. Nhóm mẫu số bằng không được kiểm tra riêng ở MT-06, không nằm trong phép tính MET-01.

Không có ngưỡng, nhóm trước thay đổi hoặc điều kiện so sánh nên chưa kết luận đạt/cải thiện. Thời gian chờ cũng không tự bằng thời gian lao động tiết kiệm; chưa có dữ liệu về công sức, chi phí và cách tạo tác động tài chính. Không quy đổi 12,5 phút thành tiền tiết kiệm.

### D. Ghi đúng mức sẵn sàng

Phần lõi nguyên dương, thứ tự chứng từ và dấu ngưỡng đã rõ để lập mô hình, chuẩn bị ca và phân tích thiết kế trong phạm vi được cho phép. Nhưng O1 ảnh hưởng khả năng xác định “đủ chứng từ”; O3 ảnh hưởng phân công đúng cá nhân/ngoại lệ; O4 ảnh hưởng nguồn mốc và AC-07. Chưa thể kết luận toàn bộ triển khai đã có đầu vào đầy đủ.

Ghi trạng thái điểm mở, vai trò cần tham gia và đầu ra mong đợi; nếu chưa có người nhận/thời hạn, ghi rõ chưa được phân công, chuyển đúng người có quyền phân công. Không tự điền một tên hoặc một ngày như thể người đó đã nhận nhiệm vụ.

Có thể ghi “đã bàn giao phần lõi để tiếp tục phân tích/chuẩn bị trong phạm vi X; còn các điều kiện đầu vào cần làm rõ”. Không ghi “đã phê duyệt toàn bộ”, “đã nghiệm thu” hoặc “được đưa vào sử dụng” chỉ vì tài liệu đã gửi hoặc phiên họp đã xong.

Nếu cần lập đường cơ sở hoặc thay đổi phạm vi, phải có phiên bản, quyết định và người có quyền theo cơ chế thực tế. Khi điểm mở được làm rõ, cập nhật các lớp bị ảnh hưởng và kiểm tra truy vết trước khi dùng kết quả cho nghiệm thu.

## 18. Mẫu bàn giao ngắn có thể tái sử dụng

| Trường | Nội dung cần ghi |
|---|---|
| Mã/phiên bản yêu cầu cha | Đối tượng bàn giao ổn định và cơ sở đang dùng |
| Vấn đề/mục tiêu | Ai cần công việc gì được hỗ trợ; kết quả nào cần bảo vệ |
| Phạm vi và quy tắc | Điều kiện, thứ tự, biên, phần thuộc/ngoài phạm vi quyết định |
| Chi tiết yêu cầu | Các nhánh hành vi, thông tin và tác động cần có |
| Tiêu chí chấp nhận | Điều kiện quan sát được, không lẫn kết quả đã chạy |
| Ca và dữ liệu | Tiền điều kiện, đầu vào, thao tác, kỳ vọng, cách quan sát |
| Truy vết | Từ mục tiêu đến chi tiết, AC, ca, phát hiện và bằng chứng |
| Giả định/điểm mở | Điều chưa xác nhận, ảnh hưởng, chủ xử lý, hạn và phần bị chặn |
| Thiết kế liên quan | Phiên bản, lựa chọn đã chốt và phần còn được lựa chọn |
| Kế hoạch thực hiện | Môi trường, bản xây dựng, nguồn quan sát, cách lưu kết quả |
| Trách nhiệm | Người nhận, cập nhật, kiểm chứng và người có quyền quyết định |
| Kết luận bàn giao | Phần đã rõ, phần cần làm tiếp, phạm vi không được suy rộng |

Trước khi dùng gói hồ sơ, người nhận cần đi được hai chiều: từ một mục tiêu kinh doanh tìm ra tiêu chí và ca chứng minh nó; từ một ca hoặc một thành phần thiết kế tìm lại được nghĩa vụ mà nó phục vụ. Khi có câu hỏi mới, hồ sơ cần giúp phân biệt điều đã được xác nhận với điều còn phải quyết định.

Bàn giao có chất lượng tạo ra cách hiểu và cách kiểm chứng chung. Nhóm biết phải xây điều gì, người dùng biết kết quả công việc cần nhận, kiểm thử biết phải thu bằng chứng nào và người có thẩm quyền biết mình có đủ cơ sở để quyết định đến đâu.
