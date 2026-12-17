# Phân tích ràng buộc vận hành, môi trường và hỗ trợ người dùng

Một giải pháp không được sử dụng trong điều kiện trống. Người dùng làm theo ca, dùng các kênh và thiết bị khác nhau, phụ thuộc nguồn dữ liệu, cần được hỗ trợ và phải tiếp tục công việc khi một phần chưa sẵn sàng. Nếu đặc tả chỉ có chức năng trong điều kiện thuận lợi, nhóm có thể triển khai đúng màn hình nhưng chưa có cách vận hành dùng được.

BA cần làm rõ **điều kiện sử dụng, giới hạn đã được xác nhận, trách nhiệm và cách hỗ trợ**. Trong module BUSINESS_ANALYSIS, các nội dung này liên kết với khảo sát, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị sau thay đổi. Mục tiêu là đưa các điều kiện thực tế vào yêu cầu ở mức có căn cứ, không tạo một danh sách kỹ thuật chung cho mọi hệ thống.

Sau bài học, bạn có thể:

- Phân biệt ràng buộc đã xác lập, hạn chế hiện trạng và giả định vận hành.
- Khảo sát môi trường theo tác vụ, nhóm sử dụng, thời gian và nguồn phụ thuộc.
- Đặc tả hỗ trợ theo tình huống, thông tin, trách nhiệm và điểm bàn giao.
- Xác định điều kiện dùng cách thay thế mà vẫn giữ đúng quy tắc nghiệp vụ.
- Viết ca nghiệm thu vận hành và điều kiện sẵn sàng trước khi mở phạm vi sử dụng.

## 1. Ràng buộc vận hành là gì?

Trong bài này, ràng buộc vận hành là giới hạn hoặc điều kiện đã được xác nhận đối với cách đưa giải pháp vào sử dụng và duy trì công việc. Nó có thể liên quan đến cửa sổ phục vụ, kênh, môi trường, nguồn lực, dữ liệu hoặc trách nhiệm hỗ trợ.

Không phải mọi điều được kể về hiện trạng đều là ràng buộc tương lai:

| Phát biểu | Cách hiểu cần kiểm tra |
|---|---|
| Hiện chỉ có người hỗ trợ vào ca A | Hạn chế hiện tại nếu có bằng chứng; chưa tự quyết định giải pháp chỉ được dùng ca A |
| Đợt đầu được xác nhận chỉ dùng trên nhóm thiết bị đã chọn | Ràng buộc phạm vi/môi trường của đợt, cần nguồn và tiêu chí |
| Mạng chắc luôn tốt | Giả định chưa kiểm chứng nếu không có điều kiện/bằng chứng |
| Phải dùng hệ thống danh mục hiện có | Ràng buộc lựa chọn nếu có quyết định đúng thẩm quyền |
| Nguồn danh mục hiện có chắc luôn đúng | Giả định chất lượng, không suy ra từ quyết định dùng nguồn |
| Người dùng muốn được hỗ trợ nhanh | Nhu cầu cần làm rõ tác vụ, thời điểm, kênh và mức chấp nhận |

BA không tự bỏ ràng buộc đã được giao. Nếu bằng chứng cho thấy khó đáp ứng, nêu tác động và lựa chọn cụ thể để đúng vai trò quyết định xem xét. Đồng thời, không biến một sở thích hoặc cách làm cũ thành giới hạn bắt buộc khi chưa có căn cứ.

## 2. Khảo sát môi trường theo công việc

### 2.1. Các chiều cần tìm hiểu

| Chiều bối cảnh | Câu hỏi |
|---|---|
| Người và ca làm việc | Vai trò nào dùng tác vụ nào, khi nào; có nhóm ít trùng lịch hỗ trợ không? |
| Thiết bị/kênh | Người dùng thực tế tiếp cận qua cách nào; điều kiện nào đã được cam kết hỗ trợ? |
| Khả năng tiếp cận | Có nhu cầu tương tác hoặc điều kiện làm việc nào ảnh hưởng việc đọc, nhập và làm tiếp? |
| Kết nối | Tác vụ cần kết nối ở bước nào; gián đoạn/độ trễ ảnh hưởng trạng thái ra sao? |
| Nguồn phụ thuộc | Danh mục, chứng từ, định danh, đối tác hoặc hệ thống nào cung cấp đầu vào? |
| Khối lượng | Có cao điểm, đợt dồn hoặc dữ liệu lớn nào có bằng chứng? |
| Thời điểm vận hành | Cửa sổ sử dụng, bảo trì, chuyển đổi và khoảng cần theo dõi là gì? |
| Công cụ và quy trình hiện có | Phần nào được giữ, phần nào cần thay đổi và ai sở hữu? |
| Hỗ trợ | Người dùng tìm trợ giúp thế nào, ai nhận và khi nào chuyển tiếp? |

Không cần mọi chiều đều thành yêu cầu. Chọn phần ảnh hưởng tới mục tiêu, tác vụ hoặc quyết định, giữ câu hỏi chưa có dữ kiện thay vì tự điền tham số.

### 2.2. Đi qua nhiệm vụ trong điều kiện thực tế

Có thể phỏng vấn theo hồ sơ, quan sát, xem hướng dẫn và thử nhiệm vụ trên môi trường phù hợp. Hãy phân biệt:

- Điều quan sát được trong một trường hợp.
- Lời kể về điều thường xảy ra.
- Dữ liệu cho biết mức độ hoặc tần suất.
- Giả thuyết về nguyên nhân.
- Quyết định môi trường/phạm vi sẽ được hỗ trợ.

Nếu chỉ thử trên máy của nhóm dự án, chưa thể kết luận các điều kiện người dùng khác đều phù hợp. Nếu chỉ một ca được khảo sát, nêu giới hạn trước khi chốt hỗ trợ cho ca khác.

## 3. Xác định ranh giới trách nhiệm vận hành

Một bản đồ gọn có thể cho biết:

```text
Người dùng gặp tình huống
  → Kênh hỗ trợ/nguồn hướng dẫn phù hợp
      → Vai trò tiếp nhận và phân loại
          → Đầu mối nghiệp vụ, dữ liệu, kỹ thuật hoặc đối tác
              → Xác nhận kết quả và phản hồi người dùng
```

Đây là khung câu hỏi, không phải quy trình đã có hiệu lực. Cần xác nhận vai trò, thông tin bàn giao và quyền hành động thực tế.

### Mỗi điểm bàn giao cần trả lời

- Ai nhận và ai xác nhận đã tiếp nhận phần việc?
- Cần mã, trạng thái, thời điểm và bằng chứng nào?
- Người nhận được phép làm gì; điều gì cần thẩm quyền khác?
- Khi nào chuyển tiếp hoặc cần quyết định?
- Người dùng biết tình trạng và kết quả bằng cách nào?
- Ai đóng trường hợp và dựa trên kết quả nào?

“Nhóm khác xử lý” chưa đủ để vận hành. Một trách nhiệm phải gắn với đầu ra, điều kiện chấp nhận và đầu mối phù hợp. Không tự giao cho nhóm vắng mặt hoặc mặc định BA làm thay mọi phần chưa có chủ.

## 4. Đặc tả hỗ trợ người dùng theo tình huống

### 4.1. Tách các loại yêu cầu hỗ trợ

| Loại | Ví dụ | Thông tin cần làm rõ |
|---|---|---|
| Hướng dẫn công việc | Không biết phải bổ sung chứng từ nào | Nguồn hướng dẫn, danh mục, trách nhiệm giải thích |
| Tra cứu trạng thái | Không biết phiếu đã gửi/giao chưa | Mã, nguồn trạng thái, mốc và cách trả lời khi chưa xác định |
| Sửa dữ liệu nghiệp vụ | Số tiền hoặc bộ phận đang sai | Ai được sửa, ở trạng thái nào, ảnh hưởng kiểm tra/cấp ra sao? |
| Sai lệch dữ liệu | Báo cáo khác nhật ký | Định nghĩa, khóa, nguồn và người đối soát |
| Lỗi kỹ thuật | Nguồn không phản hồi hoặc thao tác không hoàn tất | Dấu vết, phạm vi, trạng thái chưa biết và đầu mối xử lý |
| Đề nghị mới | Muốn thêm kênh hoặc khả năng | Nhu cầu, tác động và cách xem xét phạm vi |

Không gộp mọi trường hợp vào một câu “liên hệ quản trị”. Người hỗ trợ cần biết điều gì họ có thể giải thích hoặc xử lý và điều gì phải chuyển đúng vai trò.

### 4.2. Hướng dẫn lâu dài khác sẵn sàng chuyển đổi

Khả năng tra cứu hướng dẫn trong vận hành có thể là yêu cầu của giải pháp. Đào tạo để người tiếp nhận sẵn sàng khi áp dụng cách mới có thể là yêu cầu chuyển đổi. Một buổi đào tạo là hoạt động, chưa tự chứng minh người tham gia làm đúng các tình huống cốt lõi.

Cần xác định nội dung, nhóm, cách tiếp cận và bằng chứng. Không chỉ đếm số người dự hoặc số trang hướng dẫn.

### 4.3. Phản hồi đầu khác giải quyết đúng

Một kênh có thể trả lời nhanh nhưng chỉ nhắc lại số sai hoặc yêu cầu người dùng hỏi nơi khác. Nếu cần đo hỗ trợ, tách thời gian tiếp nhận/phản hồi đầu với thời gian xác nhận kết quả đúng, phạm vi trường hợp và trạng thái còn mở.

Bài chưa đặt mục tiêu thời gian hỗ trợ. Mức đó phải được thống nhất theo tác động và điều kiện thực tế, không lấy một con số mẫu làm cam kết.

## 5. Làm rõ hành vi khi điều kiện không thuận lợi

### 5.1. Phân biệt chưa biết, chưa có và lỗi

| Tình huống | Không được tự suy ra | Câu hỏi cần xác nhận |
|---|---|---|
| Nguồn vai trò không trả lời | Không có người nhận phù hợp | Trạng thái, thử lại/đối soát và trách nhiệm là gì? |
| Thiếu mốc bắt đầu xử lý | Thời gian chờ bằng 0 | Phiếu còn chờ hay dữ liệu thiếu; nguồn khác ở đâu? |
| Không thấy phản hồi giao dịch | Giao dịch chắc thất bại | Nguồn nào xác nhận trước khi gửi/ghi lại? |
| Không mở được chứng từ | Phiếu không có chứng từ hoặc mặc định đủ | Lỗi tiếp cận hay thiếu nghiệp vụ; ai đánh giá? |
| Người đúng thẩm quyền vắng | Người bất kỳ được thay | Có cơ chế ủy quyền có hiệu lực không? |

Một trạng thái trung thực về phần chưa xác định có thể cần thiết để tránh hành động sai. Hành vi cụ thể phải được quyết định, không tự đặt mọi tình huống thành “thất bại” hay “thành công”.

### 5.2. Cách vận hành thay thế phải giữ bất biến

Nếu có nhu cầu xử lý thủ công hoặc qua kênh khác, cần xác nhận:

- Điều kiện kích hoạt và phạm vi tác vụ.
- Vai trò được phép, dữ liệu nguồn và kết quả cần giữ.
- Định danh để không xử lý hai nơi hoặc gộp nhầm đối tượng.
- Cách ghi dấu vết, đối soát và cập nhật khi quay lại cách chính.
- Ai chấp nhận kết quả và khi nào kết thúc cách thay thế.

“Làm thủ công khi lỗi” chưa đủ. Không được dùng cách thay thế để bỏ quy tắc chứng từ, duyệt sai cấp hoặc ghi tiền hai lần.

### 5.3. Môi trường thử cần phản ánh điều kiện kiểm chứng

Dữ liệu giả lập có thể kiểm tra số 0, đúng ngưỡng hoặc gửi lại. Nó không tự chứng minh mạng, nguồn dữ liệu và công cụ thực tế luôn đáp ứng. Khi nghiệm thu môi trường, nêu thiết bị/kênh, dữ liệu, nguồn phụ thuộc và giới hạn phép thử.

Không tự sao mọi dữ liệu thật sang môi trường thử chỉ vì muốn giống hiện trạng. Cần phân tích mục đích, phạm vi và nguồn quyết định sử dụng dữ liệu phù hợp.

## 6. Tình huống giả lập phiếu đề nghị chi

### 6.1. Quy tắc bắt buộc

Dùng đúng các dữ kiện:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để chuyển tiếp.

Danh mục chứng từ, người kiểm tra, nguồn người giữ vai trò, quyền sửa/gửi lại, ủy quyền và thời hạn xử lý chưa được cung cấp. Cần làm rõ theo phạm vi thực tế; không tự gán cho nhóm hỗ trợ quyền quyết định những phần đó.

### 6.2. Câu hỏi môi trường và vận hành

| Tác vụ | Điều kiện cần khảo sát | Kết quả cần kiểm chứng |
|---|---|---|
| Gửi phiếu | Kênh, thiết bị, đầu vào và cách biết đã nhận | Dữ liệu sai được nhận diện; không hiểu nhầm chưa rõ kết quả là chưa gửi |
| Bổ sung hồ sơ | Danh mục, kênh nhận phản hồi, ca làm việc | Người đề nghị biết việc cần làm; chưa chọn cấp khi thiếu |
| Giao đúng vai trò | Nguồn, bộ phận/hiệu lực nếu có, trạng thái nguồn lỗi | Không chọn người dự phòng chưa có quy tắc |
| Hỏi hỗ trợ | Kênh và giờ phục vụ phù hợp, mã/trạng thái được xem | Nhận được câu trả lời theo nguồn hoặc được chuyển đúng đầu mối |
| Đo và đối soát | Khóa phiếu/lượt, nguồn dấu thời gian | Tính được đại lượng đúng hoặc báo rõ phần chưa đo được |

Các hàng là câu hỏi, chưa kết luận đã có vấn đề. Có thể dùng bảng này để lập kế hoạch khảo sát hoặc chuẩn bị kịch bản nghiệm thu.

### 6.3. Phép đo phải có chủ nguồn và trách nhiệm

Định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; giao lại hoặc bản ghi trùng không tạo phiếu mới.

Người hiểu dữ liệu kiểm tra nguồn, nhưng chủ chỉ số cần xác nhận ý nghĩa và phạm vi. Nếu không có mốc bắt đầu, báo chưa tính được chờ; không lấy thời điểm kết thúc, cập nhật cuối hoặc phản hồi hỗ trợ thay thế im lặng. SQL chỉ hỗ trợ khi nghĩa và khóa đủ rõ.

Hỗ trợ người dùng có thể cần xem tuổi chờ của phiếu còn mở, nhưng quyền xem dữ liệu và cách giải thích phải được xác nhận. Không lấy trung bình của các phiếu đã bắt đầu để bảo đảm một phiếu cụ thể sẽ được xử lý trong đúng khoảng đó.

## 7. Thực hành: lập yêu cầu vận hành cho hai ca

### Đề bài

Dữ kiện bổ sung sau là **giả lập riêng cho bài**, không mô tả tổ chức thật. Quy tắc nghiệp vụ vẫn là phần 6.

- Người đề nghị có ca A và ca B. Ca B ít trùng giờ làm việc của nhóm dự án.
- Đợt đầu đã được xác nhận dùng cổng nội bộ trên nhóm trình duyệt/thiết bị do tổ chức lựa chọn; danh mục cụ thể cần được ghi trước kiểm thử. Chưa có cam kết kênh ngoại tuyến hoặc thiết bị khác.
- Hỗ trợ hiện có đầu mối vào ca A. Chưa có quyết định hỗ trợ cho ca B hoặc cách xử lý ngoài khoảng đó.
- Cổng dùng nguồn danh mục vai trò hiện có theo quyết định của đợt; chưa xác nhận hành vi khi nguồn không phản hồi.
- Danh mục chứng từ có hai bản khác nhau, chưa chọn nguồn chính.
- Nhật ký có thời điểm giao; mốc bắt đầu xử lý chưa được kiểm tra.

Các đề nghị xuất hiện:

| Mã | Đề nghị |
|---|---|
| P1 | Chỉ thử với người thành thạo ca A rồi coi đủ mọi người trong phạm vi |
| P2 | Nếu nguồn vai trò lỗi, gửi giám đốc mặc định |
| P3 | Ca B chụp chứng từ gửi qua một kênh khác; chưa làm rõ người nhận, mục đích, vòng đời và cách nối lại phiếu |
| P4 | Người hỗ trợ có thể tự sửa số tiền và quyết định duyệt thay để giảm thời gian |
| P5 | Đào tạo một buổi, đếm số tham dự là đủ xác nhận sẵn sàng |
| P6 | Dùng thời điểm trả lời hỗ trợ làm mốc bắt đầu xử lý để có báo cáo chờ |
| P7 | Xác định nguồn danh mục, phạm vi môi trường, cách hỏi hỗ trợ và các điều chưa có quyết định trước khi mở đợt |

Hãy thực hiện:

1. Phân loại điều đã xác nhận, hạn chế hiện tại và giả định/câu hỏi mở trong bối cảnh.
2. Đánh giá P1–P7 theo tác động và quy tắc; không tự gán nghĩa vụ hoặc cơ chế chưa được cho.
3. Lập một bảng tối thiểu cho tác vụ, điều kiện môi trường, đầu mối/trách nhiệm và bằng chứng cần có.
4. Viết ba yêu cầu dự thảo có tình huống, kết quả và trạng thái rõ.
5. Nêu điều cần quyết định về ca B, nguồn vai trò và chứng từ; chuẩn bị các lựa chọn thay vì tự chốt.
6. Thiết kế ca kiểm tra cho 0 đồng, đúng 20 triệu đủ hồ sơ và 25 triệu thiếu hồ sơ trong môi trường được chọn.
7. Nêu điều kiện sẵn sàng cùng phần có thể bàn giao khi còn câu hỏi mở.

### Tự đối chiếu: phân loại và đánh giá

Ràng buộc đã xác nhận là môi trường/kênh của đợt và việc dùng nguồn vai trò hiện có. Danh mục môi trường cụ thể còn cần ghi để kiểm thử. Đầu mối hỗ trợ ca A là hiện trạng, chưa tự chứng minh chỉ ca A cần hỗ trợ hoặc đủ cho ca B. Hành vi nguồn lỗi, hỗ trợ ca B, danh mục chứng từ và mốc bắt đầu còn là câu hỏi.

| Đề nghị | Đánh giá |
|---|---|
| P1 | Mẫu chưa phản ánh các điều kiện ca B/người ít dùng; chưa đủ kết luận cho mọi nhóm |
| P2 | Tự tạo cấp/người dự phòng; có thể giao sai dưới ngưỡng hoặc bỏ trạng thái chưa biết |
| P3 | Có thể chứa nhu cầu tiếp cận hợp lệ nhưng kênh mới chưa được chấp nhận; cần phạm vi dữ liệu, định danh và trách nhiệm |
| P4 | Trộn hỗ trợ, quyền sửa và thẩm quyền duyệt; chưa có căn cứ cấp quyền, không được dùng để bỏ quy tắc |
| P5 | Hoàn thành hoạt động chưa chứng minh làm đúng; cần tình huống và bằng chứng sẵn sàng |
| P6 | Mốc khác nghĩa, làm sai chỉ số chờ; phải tìm nguồn đúng hoặc báo chưa tính được |
| P7 | Hướng phân tích có căn cứ; phải có kết quả cụ thể và vai trò xác nhận, không chỉ lập danh sách |

Không cần khẳng định mọi hình thức gửi qua kênh khác đều không được phép theo một chính sách chưa có. Điểm của P3 là chưa đủ thông tin để coi phương án đã được chấp thuận và nối đúng với quy trình.

### Tự đối chiếu: bảng yêu cầu vận hành

| Tác vụ | Điều kiện cần xác nhận | Trách nhiệm cần làm rõ | Bằng chứng |
|---|---|---|---|
| Gửi và đọc phản hồi | Nhóm thiết bị/trình duyệt đã chọn, điều kiện ca liên quan | Chủ môi trường, người dùng, nhóm thực hiện | Danh mục, thử nhiệm vụ và kết quả trong phạm vi |
| Đánh giá/bổ sung hồ sơ | Danh mục chính, phiên bản, cách trả lý do | Chủ danh mục, người kiểm tra, đầu mối hỗ trợ | Các mục đủ/thiếu và trường hợp được đi qua |
| Xác định/giao vai trò | Nguồn, hiệu lực, lỗi/không có/nhiều kết quả | Chủ quy trình/quy tắc, chủ nguồn, vận hành | Hành vi được xác nhận và ca kiểm tra đúng/bị chặn |
| Hỏi hỗ trợ | Khoảng phục vụ, kênh, thông tin cần cung cấp, chuyển tiếp | Vai trò nhận, xử lý, phản hồi và chấp nhận kết quả | Kịch bản từ hỏi đến kết quả, phần ngoài giờ rõ |
| Đo chờ/sai cấp | Đơn vị, khóa, mốc, phạm vi và dữ liệu thiếu | Chủ chỉ số, dữ liệu, chủ nguồn | Phép tính tái lập hoặc khoảng thiếu được báo |

Người cụ thể và mốc chưa có phải được thống nhất, không điền thành cam kết giả. Bảng phát hiện khoảng thiếu có ích, nhưng không phải bằng chứng mọi điều kiện đã sẵn sàng.

### Tự đối chiếu: ba yêu cầu dự thảo

1. **Môi trường:** “Đợt đầu hỗ trợ các tác vụ đã chọn trên danh mục môi trường được xác nhận; ca nghiệm thu phải ghi môi trường, dữ liệu và nhóm sử dụng liên quan. Danh mục cụ thể còn chờ chốt nên chưa đủ gọi toàn bộ phạm vi môi trường đã kiểm chứng.”
2. **Hỗ trợ:** “Với các tình huống hỏi trạng thái hoặc bổ sung trong phạm vi, người dùng có kênh và đầu mối được xác nhận; phản hồi dùng nguồn đúng hoặc nêu phần chưa xác định và đường chuyển xử lý. Khoảng phục vụ, ca B, quyền xem và quyền hành động còn cần quyết định.”
3. **Nguồn vai trò:** “Khi chưa nhận được kết quả phù hợp từ nguồn, không coi đó là căn cứ để giao giám đốc mặc định. Trạng thái, trách nhiệm và hành vi chờ/thử lại/đối soát cần được xác nhận trước khi hoàn thiện phần giao.”

Các yêu cầu là bản làm rõ, chưa thay toàn bộ đặc tả. Không tự đặt thời gian hỗ trợ, số lần thử lại hoặc người dự phòng khi nguồn chưa được cung cấp.

### Tự đối chiếu: quyết định và lựa chọn

Với ca B, cần biết tác vụ và thời điểm cần hỗ trợ. Có thể xem các hướng như đầu mối theo ca, hướng dẫn/tra cứu phù hợp, chuyển tiếp có trạng thái rõ hoặc giới hạn phạm vi đợt theo quyết định; chưa đủ căn cứ chọn một hướng tối ưu.

Với nguồn vai trò, giữ ràng buộc dùng nguồn hiện có nhưng kiểm tra chất lượng, hiệu lực và các loại không có kết quả. Nếu không thể đáp ứng, trình tác động cùng lựa chọn cập nhật nguồn, điều chỉnh phạm vi hoặc thay đổi có thẩm quyền; không tự đổi nguồn hoặc tạo ủy quyền.

Với chứng từ, cần chọn chủ và nguồn danh mục, xác định phần khác nhau rồi thống nhất theo đúng thẩm quyền. Trong khi chờ, có thể mô hình hóa nhánh đủ/thiếu ở mức khái niệm, không tự coi có một tệp là đủ.

### Tự đối chiếu: nghiệm thu và sẵn sàng

Trong môi trường đã chọn, ca 0 đồng phải chưa chuyển duyệt; ca đúng 20 triệu đủ hồ sơ xác định giám đốc; ca 25 triệu thiếu hồ sơ trả lại trước chọn cấp. Kiểm tra cả kết quả nghiệp vụ và thông tin người dùng nhận, không chỉ giao diện mở được.

Có thể bàn giao logic đã biết, danh mục câu hỏi, phạm vi môi trường dự thảo và kịch bản thử. Để gọi phần thực hiện sẵn sàng, cần giải quyết hoặc có quyết định rõ về điều kiện cốt lõi ảnh hưởng hành vi, trách nhiệm và nghiệm thu. Phần chưa có nguồn mốc phải báo chưa đo được chờ theo định nghĩa, không tự dùng mốc hỗ trợ.

Nếu chưa xác định cách hỗ trợ một nhóm trong phạm vi, trình tác động và lựa chọn trước quyết định mở sử dụng. Không ghi nhóm đó đã được hỗ trợ chỉ vì đã có một buổi đào tạo hoặc đường liên kết hướng dẫn.

## 8. Ví dụ độc lập về hỗ trợ và kết quả giao dịch

Đơn giả lập 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Người hỗ trợ nhìn ba dòng nhận rồi kết luận đã hoàn 700.000 có thể đang dùng sai đơn vị. Cần phân biệt lần nhận, yêu cầu và giao dịch, theo đúng mã và trạng thái.

Nếu nguồn đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công, không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng, phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng. Nếu chỉ có nhật ký nhận, chưa đủ căn cứ xác nhận tiền đã chuyển.

Một kế hoạch hỗ trợ đúng phải cho người hỗ trợ biết nguồn nào xác nhận kết quả, khi nào chuyển đối soát và điều gì chưa được phép khẳng định. Phản hồi nhanh nhắc lại cùng báo cáo sai chưa giải quyết nhu cầu. Gửi lại cùng yêu cầu không tự tạo khoản mới chỉ vì hệ thống hoặc kênh hỗ trợ chưa có phản hồi.

Ví dụ này độc lập với phiếu chi, không cộng vào các chỉ số chờ/sai cấp. Nó cho thấy yêu cầu hỗ trợ cần gắn với dữ liệu và trách nhiệm thật, không chỉ một số liên hệ chung.

## 9. Liên kết với đặc tả và kế hoạch chuyển đổi

Các phát hiện vận hành có thể được thể hiện trong:

| Sản phẩm | Nội dung liên quan |
|---|---|
| BPMN hoặc quy trình | Vai trò, bàn giao, hỗ trợ và nhánh chưa đủ điều kiện |
| Quy tắc/DMN | Điều kiện, ngưỡng, ngoại lệ đã xác nhận |
| FRD/SRS hoặc nguồn đặc tả | Hành vi trong môi trường, phụ thuộc và kết quả khi chưa có thông tin |
| Glossary/dữ liệu | Nghĩa trạng thái, mã, sự kiện và nguồn |
| Backlog | Công việc khảo sát, thực hiện, kiểm chứng và phần bị chặn có liên kết |
| Nghiệm thu | Môi trường, nhóm/tác vụ, dữ liệu và bằng chứng |
| Chuyển đổi | Sẵn sàng con người, hướng dẫn, đầu mối và dữ liệu khi bắt đầu áp dụng |
| Đánh giá sau thay đổi | Chỉ số, phản hồi theo nhóm và công việc chuyển sang hỗ trợ |

Không cần sao chép mọi nội dung vào tất cả sản phẩm. Xác định nguồn chính và liên kết để thay đổi môi trường, vai trò hoặc phạm vi không làm các tài liệu nói khác nhau.

### Kiểm tra trước khi chốt

- Các tác vụ và nhóm sử dụng có được khảo sát trong điều kiện liên quan không?
- Ràng buộc đã có nguồn, phạm vi và người có quyền xem lại chưa?
- Hạn chế hiện tại và giả định có bị viết như quyết định tương lai không?
- Môi trường/kênh được hỗ trợ có đủ cụ thể để thử không?
- Hỗ trợ có tình huống, đầu mối, quyền hành động, dữ liệu và cách chuyển tiếp không?
- Trạng thái chưa biết có được tách khỏi thất bại/không có/đủ điều kiện không?
- Cách thay thế có giữ quy tắc, định danh và đối soát, tránh xử lý hai nơi không?
- Điều kiện sẵn sàng có bằng chứng, không chỉ số buổi đào tạo hoặc thông báo không?
- Phép đo có giữ đúng mốc, mẫu số và giới hạn dữ liệu không?

Phân tích vận hành giúp yêu cầu phản ánh nơi giải pháp thật sự được sử dụng. Khi môi trường, giới hạn, hỗ trợ và trách nhiệm rõ, nhóm có thể chuẩn bị phạm vi sử dụng và kiểm chứng kết quả mà không buộc người dùng tự xử lý những khoảng trống chưa được quyết định.