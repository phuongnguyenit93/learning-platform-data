# Kết hợp cải tiến quy trình, tổ chức, dữ liệu và công nghệ

Một đề nghị “làm hệ thống duyệt tự động” có thể bắt nguồn từ nhiều vấn đề khác nhau: kiểm tra hồ sơ chưa rõ, việc chuyển qua nhiều đầu mối, dữ liệu không đủ để chọn cấp hoặc người duyệt chưa nhận được việc. Nếu chỉ chọn công cụ trước, nhóm có thể tự động hóa đúng một bước nhưng giữ nguyên nguyên nhân khiến toàn trình chờ lâu.

Trong khám phá giải pháp, BA cần kết hợp bốn hướng: **quy trình**, **tổ chức**, **dữ liệu** và **công nghệ**. Mỗi hướng giải quyết một phần; giá trị đến từ việc chúng hỗ trợ cùng một kết quả và hoạt động nhất quán.

Bài học dùng quy trình duyệt phiếu đề nghị chi. Các quan sát, vai trò, gói phương án và số liệu là dữ liệu giả lập để thực hành. Chưa có giải pháp được triển khai hoặc kết quả vận hành thật được xác nhận.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân loại vấn đề theo bốn hướng mà không ép một vấn đề vào duy nhất một nhóm.
- Phân biệt quan sát, giả thuyết nguyên nhân và lựa chọn giải pháp.
- Xây gói thay đổi liên kết hoạt động, trách nhiệm, dữ liệu và công cụ.
- Chọn phạm vi tối thiểu có thể tạo kết quả hữu ích.
- Nhận diện phụ thuộc và rủi ro khi chỉ thay một lớp.
- Giữ điều kiện đầu vào và thẩm quyền khi cải tiến.
- Lập kế hoạch thử nghiệm và đo kết quả theo cùng định nghĩa.
- Chuyển kết quả khám phá thành yêu cầu và việc cần xác nhận.

## 2. Bốn hướng cải tiến trả lời những câu hỏi khác nhau

| Hướng | Câu hỏi chính | Ví dụ thay đổi |
|---|---|---|
| Quy trình | Việc nào cần làm, theo thứ tự nào, khi nào bàn giao? | Kiểm tra điều kiện trước chọn cấp; làm rõ vòng bổ sung |
| Tổ chức | Ai thực hiện, phối hợp và có quyền quyết định? | Xác định vai trò nhận việc, đầu mối xử lý sai phân công |
| Dữ liệu | Cần thông tin gì, nguồn nào, của phiên bản nào? | Kết quả kiểm tra, số tiền xác thực, cấp đầu và dấu thời gian |
| Công nghệ | Công cụ hỗ trợ hoặc thực hiện phần nào? | Kiểm tra định dạng, áp dụng quy tắc, tạo việc và theo dõi |

Ranh giới dùng để phân tích, không phải bốn dự án luôn phải tách riêng. Một thay đổi “hiển thị việc tiếp theo và nơi nhận” cần:

- Quy trình xác định việc tiếp theo.
- Tổ chức xác định người/vai trò nhận.
- Dữ liệu lưu trạng thái và phân công.
- Công cụ trình bày thông tin cho người dùng.

Nếu thiếu một phần, một màn hình trạng thái mới có thể vẫn chỉ ghi “đang xử lý” mà không giúp ai hành động.

### 2.1. Không bắt buộc mọi phương án phải thay cả bốn hướng ở cùng mức

Có thể giữ công cụ hiện có nhưng thay cách kiểm tra, trách nhiệm và dữ liệu. Cũng có thể cần nâng năng lực công nghệ vì cách hiện tại không bảo đảm điều kiện hoặc khối lượng.

BA cần biết phần nào thay, phần nào được kế thừa và giả định nào làm phần kế thừa vẫn phù hợp. Không điền một mục “đào tạo” hoặc “dashboard” cho đủ bốn ô nếu chưa có mục đích cụ thể.

## 3. Căn cứ của tình huống duyệt chi

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp chưa phải chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, cơ chế ủy quyền hoặc chính sách tự duyệt.

Không đạt mục tiêu nhanh bằng cách bỏ kiểm tra chứng từ, làm tròn số tiền hoặc đổi người có thẩm quyền mà chưa có căn cứ.

### 3.2. Giả định tổ chức để khảo sát phương án

- Người đề nghị lập, sửa và bổ sung.
- Kế toán tiếp nhận kiểm tra đầu vào và điều phối.
- Cấp phù hợp thực tế xem xét, quyết định.
- Hệ thống có thể hỗ trợ một phần kiểm tra, định tuyến và ghi nhận.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Phạm vi từ gửi phiếu lần đầu đến quyết định về phiếu, chưa gồm thanh toán.
- Mỗi phiếu có mã; gửi lại là một phiên bản, không tạo một phiếu mới.

Đây là giả định học tập. Trách nhiệm cụ thể cần được tổ chức xác nhận nếu áp dụng thật.

Danh mục chứng từ chưa được cung cấp, nên dùng kết quả đủ/thiếu đã cho. Một phương án cần xác nhận danh mục là việc khám phá tiếp, không phải quyền tự đặt loại tài liệu bắt buộc.

## 4. Từ quan sát đến giả thuyết nguyên nhân

Các quan sát giả lập:

| Mã | Quan sát | Giả thuyết cần kiểm chứng | Căn cứ cần thêm |
|---|---|---|---|
| O1 | Một phiếu đủ điều kiện đúng 20 triệu bị phân công trưởng bộ phận | Cách diễn đạt hoặc áp dụng biên có thể sai | Dữ liệu, quy tắc/cấu hình, đầu ra và phân công đầu |
| O2 | Phiếu thiếu chứng từ đã vào phân công | Kiểm tra trước chọn cấp có thể chưa được giữ | Chuỗi kiểm tra/chọn/phân công cùng phiên bản |
| O3 | Một yêu cầu bổ sung chỉ ghi “thiếu hồ sơ” | Phản hồi có thể không giúp người dùng biết phải sửa gì | Nội dung yêu cầu, bản gửi lại và cách hiểu của người dùng |
| O4 | Không rõ ai theo dõi khi phân công sai | Trách nhiệm điều phối có thể chưa rõ | Cách tiếp nhận và giải quyết các ca chuyển sai |
| O5 | Báo cáo chỉ thấy cấp hiện tại | Cách khai thác có thể che sai lần đầu | Nguồn lịch sử, quyền truy cập và cách tính |
| O6 | Có phiếu đã phân công nhưng chưa bắt đầu | Có thể có tắc nghẽn tại cách nhận việc hoặc nguồn lực | Số lượng đến, lịch khả dụng, cơ cấu việc và hàng đợi |

Quan sát chưa tự chứng minh nguyên nhân. O6 không đủ để kết luận cần thêm người. O3 chưa chứng minh mọi lần bổ sung đều do thông báo mơ hồ. O5 chưa chứng minh dữ liệu lịch sử đã bị xóa khỏi mọi nguồn.

Cùng một hiện tượng có thể liên quan nhiều hướng. Sai cấp có thể do dữ liệu, điều kiện ngưỡng, thao tác hoặc ánh xạ vai trò. Cần lần theo bằng chứng trước khi chọn giải pháp.

### 4.1. Viết câu hỏi khám phá trung lập

Thay vì hỏi “cần phần mềm nào để tự động chuyển phiếu?”, có thể hỏi:

> Điều gì khiến phiếu chưa đến đúng nơi hoặc chưa được bắt đầu, và thay đổi nào có thể giảm điều đó trong khi giữ điều kiện duyệt?

Câu hỏi không phủ nhận công nghệ. Nó giữ cơ hội so sánh nhiều phương án có cùng kết quả cần đạt.

## 5. Xác định kết quả chung và điều kiện chất lượng

Kết quả định hướng:

> Người đề nghị nhận được quyết định từ đúng cấp, với việc bổ sung và trách nhiệm tiếp theo rõ ràng, trong một hành trình có thể theo dõi và đo lường.

Có thể tách các kết quả hỗ trợ:

| Kết quả | Dấu hiệu cần quan sát |
|---|---|
| Đầu vào được xử lý đúng | Số tiền không hợp lệ chưa chọn cấp; hồ sơ thiếu đi bổ sung |
| Đúng cấp lần đầu | Cấp đầu khớp số tiền và điều kiện |
| Bổ sung có thể thực hiện | Người đề nghị hiểu phần cần bổ sung và cách gửi lại |
| Trách nhiệm rõ | Biết vai trò phải làm tiếp và đầu mối khi chưa có nơi nhận |
| Chờ và tồn đọng được nhìn thấy | Có dấu thời gian, trạng thái và dữ liệu thiếu được báo riêng |
| Có quyết định hợp lệ | Kết quả do cấp phù hợp thực hiện, không chỉ có nhãn phân công |

Bài chưa đặt mục tiêu số phút hoặc mức giảm phần trăm được tổ chức xác nhận. Những chỉ tiêu thử nghiệm cần được đề xuất có nhãn và xem xét từ dữ liệu nền.

Không nhầm đầu ra dự án với kết quả:

- Có biểu mẫu mới chưa chứng minh ít thiếu chứng từ.
- Có dashboard chưa chứng minh giảm chờ.
- Tự động phân công chưa chứng minh đúng cấp hoặc đúng thẩm quyền.
- Tổ chức một buổi đào tạo chưa chứng minh cách làm đã thay đổi.

Cần quan sát hành vi và kết quả liên quan sau khi áp dụng.

## 6. Hướng quy trình: sửa trình tự và bàn giao

### 6.1. Luồng đề xuất giữ kiểm soát

Sơ đồ chữ sau chỉ minh họa logic, không phải bản BPMN đầy đủ:

```text
Gửi phiếu
  -> Kiểm tra số tiền
     -> Không hợp lệ: phản hồi sửa, gửi lại
     -> Hợp lệ: kiểm tra chứng từ
        -> Thiếu/chưa rõ: bổ sung hoặc làm rõ, gửi kiểm tra lại
        -> Đủ: xác định cấp
           -> Dưới 20 triệu: trưởng bộ phận
           -> Từ 20 triệu: giám đốc
        -> Phân công
        -> Cấp phù hợp xem xét và quyết định
        -> Cung cấp kết quả
```

Thay đổi quy trình không chỉ là xóa bước. Có thể làm rõ đầu vào/đầu ra, chuyển kiểm tra về đúng điểm, giảm bàn giao do sai nơi nhận hoặc cải thiện vòng gửi lại.

### 6.2. Làm rõ việc bổ sung

Một yêu cầu bổ sung có thể ghi:

- Mã phiếu và lần gửi.
- Phần đang thiếu theo tiêu chí đã được xác nhận.
- Việc người đề nghị cần làm.
- Cách gửi lại và giữ liên kết với phiếu.
- Vai trò tiếp nhận kiểm tra lại.

Không tự ghi một danh mục chứng từ mới. Cần nguồn xác nhận trước khi chuyển thành yêu cầu bắt buộc.

Nếu một lần kiểm tra lại cần thiết để xác nhận bản mới, không bỏ nó chỉ để giảm số vòng trong báo cáo. Có thể cải thiện đầu vào và phản hồi để giảm lỗi phát sinh, trong khi vẫn giữ kiểm soát sau sửa.

### 6.3. Kiểm tra song song phải có căn cứ

Một ý tưởng cho số tiền, chứng từ và chọn cấp chạy cùng lúc có thể trông nhanh hơn. Nó trái thứ tự của tình huống nếu tạo cấp trước khi chứng từ đủ.

Chỉ song song hóa những công việc thực sự độc lập và được phép. Một sơ đồ ít bước hơn chưa chứng minh toàn trình tốt hơn.

## 7. Hướng tổ chức: rõ việc, quyền và điều phối

### 7.1. Bảng trách nhiệm đề xuất

| Công việc | Trách nhiệm thực hiện trong giả định | Phần cần xác nhận |
|---|---|---|
| Sửa/bổ sung | Người đề nghị | Cách nhận phản hồi và gửi lại |
| Xác nhận đầu vào | Kế toán tiếp nhận | Tiêu chí và nguồn dữ liệu |
| Chọn/phân công | Con người hoặc hệ thống theo phương án | Ai theo dõi khi chưa có nơi nhận |
| Xem xét/quyết định | Trưởng bộ phận hoặc giám đốc theo ngưỡng | Ánh xạ vai trò đến người thực tế |
| Xử lý phân công sai | Đầu mối được giao | Quyền sửa, cách giữ lịch sử và nơi báo vấn đề |
| Theo dõi kết quả toàn trình | Chủ quy trình/vai trò được giao | Chỉ số, hành động và việc xem lại |

Trách nhiệm điều phối không tự là quyền ra quyết định. Người phát hiện một phiếu chờ lâu không được tự duyệt thay chỉ vì đang theo dõi.

Một người có thể giữ nhiều trách nhiệm nếu tổ chức xác nhận. Bài không tự thêm quy tắc cấm tự duyệt hoặc một ma trận phân tách nhiệm vụ chưa được cung cấp.

### 7.2. Thay đổi tổ chức không luôn là thêm nhân sự

Có thể cần:

- Một hàng đợi rõ thay vì gửi cho nhiều đầu mối không xác định.
- Quy ước nơi nhận và cách trả sai cấp.
- Lịch hoặc cách nhận việc được khảo sát, thống nhất.
- Hướng dẫn áp dụng ngưỡng và phản hồi hồ sơ.
- Một đầu mối giải quyết chỗ chưa rõ trách nhiệm.

Thêm người chỉ có căn cứ khi hiểu tải, lịch khả dụng và công việc cần năng lực nào. Hai người thực hiện cùng vai trò cũng cần đủ thẩm quyền; không biến một nguồn lực thành “cấp duyệt thay thế” bằng giả định kỹ thuật.

### 7.3. Hỗ trợ người dùng bằng công việc thực tế

Đào tạo nên dùng ca 0 đồng, số thập phân, đúng 20 triệu và thiếu chứng từ. Quan sát người tham gia có tự lần theo đúng đường, biết việc tiếp theo và giải thích được kết quả hay không.

Cần kiểm tra cả công cụ có hỗ trợ cách làm mới. Hướng dẫn người dùng làm đúng không tự chặn một cơ chế đang cho phép chọn cấp trước chứng từ.

## 8. Hướng dữ liệu: tạo một nền dùng chung

### 8.1. Nghĩa của trường phải thống nhất

| Thông tin | Cần phân biệt |
|---|---|
| Số tiền đầu vào | Giá trị gốc, có thể không hợp lệ |
| Số tiền đã xác thực | Chỉ có sau xác nhận nguyên dương |
| Chứng từ | Bộ hồ sơ khác kết quả đủ/thiếu/chưa xác nhận |
| Phiên bản | Bản dữ liệu mà kết quả kiểm tra áp dụng |
| Cấp theo quy tắc | Vai trò phải nhận khi đủ điều kiện |
| Cấp phân công đầu | Nơi thực tế đã nhận lần đầu |
| Người quyết định | Người/vai trò thực tế tại sự kiện |
| Mốc thời gian | Phân công, bắt đầu, hoàn tất có nghĩa riêng |

Một cờ “hợp lệ” chung dễ bị dùng vừa cho số tiền, vừa cho toàn bộ đầu vào. Có thể đặt tên rõ như amountCheckStatus và readinessStatus để tránh nhầm, theo quy ước của nhóm.

### 8.2. Không tự tạo thêm nguồn dữ liệu nếu nguồn phù hợp đã có

Nếu lịch sử đã có ở nguồn đáng tin cậy nhưng báo cáo chưa khai thác được, phương án có thể là xác nhận truy xuất và cách tính. Chưa cần kết luận phải xây một kho mới.

Nếu nguồn chỉ giữ giá trị hiện tại, cần phân tích khả năng lưu snapshot hoặc sự kiện phiên bản. Cách lưu cụ thể tùy giải pháp, nhưng phải giải thích được lần đầu và lần sửa.

Một bảng dữ liệu mới không tự giải quyết định nghĩa. Nếu vẫn dùng số tiền hiện tại để đánh giá phân công cũ, báo cáo có thể sai dù công nghệ đã đổi.

### 8.3. Dữ liệu phục vụ cả xử lý và học sau thay đổi

Giữ:

- Mã phiếu và lần gửi.
- Kết quả kiểm tra theo đúng bản.
- Cấp đầu và các lần sửa.
- Thời điểm thực tế.
- Lý do trả bổ sung và căn cứ khi cần.
- Nguồn/phiên bản logic đã áp dụng.

Mục đích là trả lời câu hỏi nghiệp vụ cụ thể. Quyền truy cập, mức chi tiết và vòng đời dữ liệu cần được xác nhận, không tự đặt thời hạn lưu hoặc chép mọi tài liệu vào log.

## 9. Hướng công nghệ: chọn năng lực cần hỗ trợ

### 9.1. Những phần có thể được hỗ trợ

| Năng lực | Hỗ trợ dự kiến | Điều kiện |
|---|---|---|
| Kiểm tra số tiền | Chặn 0, âm, thập phân trước bước tiếp | Hợp đồng kiểu/định dạng rõ; không làm tròn |
| Xác nhận chứng từ | Hiển thị hồ sơ, tiêu chí và kết quả | Tiêu chí được nghiệp vụ xác nhận |
| Chọn cấp | Áp dụng hai nhánh ngưỡng nhất quán | Chỉ sau đủ điều kiện |
| Phân công | Tạo công việc cho đúng vai trò | Ánh xạ, quyền và cơ chế lặp được làm rõ |
| Phản hồi/gửi lại | Giữ cùng phiếu và phiên bản | Người dùng hiểu cách đáp ứng |
| Theo dõi | Hiển thị nơi nhận, trạng thái và mốc | Dữ liệu có nghĩa, đủ và cập nhật |
| Báo cáo | Tính lại chờ, sai cấp và tồn đọng | Đúng tập áp dụng, không che dữ liệu thiếu |

Có thể triển khai bằng cấu hình công cụ hiện có, thay cách dùng hoặc phát triển thêm. Bài chưa chọn sản phẩm, nhà cung cấp hay một kiến trúc bắt buộc.

Nếu dùng DMN, logic chọn cấp có thể được quản lý riêng và liên kết với BPMN/hợp đồng. Điều đó giúp rõ nội dung nhưng chưa tự bảo đảm dữ liệu, nơi gọi hoặc hành vi phân công đúng.

### 9.2. Tự động hóa có thể làm đường sai chạy nhanh hơn

Nếu hệ thống chọn giám đốc ngay khi thấy 20 triệu, rồi mới kiểm tra chứng từ, nó chưa giữ thứ tự bắt buộc.

Nếu chỉ chặn giao diện mà đường API vẫn tạo cấp trên dữ liệu không hợp lệ, phạm vi kiểm soát chưa đủ. Cần xác định những đường thật sự có thể tạo tác động.

Nếu output mô hình đúng nhưng ánh xạ người nhận sai, sửa bảng ngưỡng không phải hành động duy nhất. Cần kiểm tra cả phần sử dụng kết quả.

### 9.3. Phát hiện khác phòng ngừa

Một dashboard cho biết phiếu sai cấp giúp quan sát. Nó chưa ngăn lần phân công sai.

Một cảnh báo chờ lâu cần nơi nhận và hành động được xác nhận. Nó chưa tự tạo thêm năng lực duyệt hoặc quyền chuyển cấp. Bài chưa có thời hạn nhắc việc, không tự đặt.

## 10. Ghép các thay đổi thành một phương án

Thay vì bốn danh sách rời rạc, lập một chuỗi cơ chế:

| Vấn đề mục tiêu | Quy trình | Tổ chức | Dữ liệu | Công nghệ |
|---|---|---|---|---|
| Sai cấp đầu | Chỉ phân công sau đủ điều kiện | Rõ nơi sửa và người nhận | Tiền/chứng từ đúng bản, giữ cấp đầu | Áp dụng ngưỡng và ánh xạ vai trò |
| Bổ sung nhiều lần | Phản hồi và gửi lại có cấu trúc | Người gửi/nhận biết việc cần làm | Nội dung thiếu, phiên bản, kết quả kiểm tra | Biểu mẫu và lịch sử phản hồi |
| Không rõ trách nhiệm | Đầu ra bước trước nêu việc tiếp | Có nơi nhận và đầu mối khi chưa rõ | Trạng thái, vai trò, sự kiện bàn giao | Góc nhìn việc cần làm |
| Không đo được chờ | Phân biệt vào hàng đợi/bắt đầu | Người hoặc cơ chế ghi mốc được giao | Hai mốc và trạng thái dữ liệu thiếu | Ghi nhận, truy xuất và báo cáo |

Một dòng thể hiện thay đổi được hỗ trợ ra sao. Ví dụ, chỉ tạo báo cáo mà chưa định nghĩa mốc bắt đầu thì không khép được vấn đề đo chờ.

### 10.1. Gói A — chuẩn hóa cách làm trên công cụ hiện có

Phạm vi đề xuất:

- Luồng kiểm tra và trả bổ sung rõ.
- Vai trò nhận/điều phối được xác nhận.
- Mẫu phản hồi, trạng thái và cách giữ lịch sử thống nhất.
- Khai thác cấu hình hoặc khả năng ghi nhận hiện có sau khi xác minh phù hợp.

Cần kiểm chứng rằng công cụ và cách làm thật sự giữ điều kiện **trước chọn cấp**, không chỉ phát hiện sai sau đó.

Giả thuyết giá trị là giảm lỗi do cách hiểu và bàn giao chưa rõ. Chưa có dữ liệu khẳng định đủ cho mọi mức khối lượng.

### 10.2. Gói B — hỗ trợ luồng, quy tắc và dữ liệu bằng hệ thống

Phạm vi đề xuất:

- Giữ các thay đổi quy trình và trách nhiệm của gói A.
- Thêm hoặc cấu hình kiểm tra đầu vào.
- Chọn cấp theo logic rõ sau đủ điều kiện.
- Phân công, lịch sử và góc nhìn hàng đợi có liên kết.
- Kiểm chứng tích hợp và hướng dẫn hỗ trợ.

Phụ thuộc gồm tiêu chí chứng từ, ánh xạ vai trò, nguồn dữ liệu, cơ chế phiên bản và khả năng triển khai. Chưa có cơ sở tự xếp gói này nhanh hơn hoặc rẻ hơn A.

### 10.3. Gói C — tăng quan sát trước một phần thay đổi

Có thể thực hiện một bước khám phá ngắn để:

- Xác nhận dữ liệu nguồn.
- Giữ cấp đầu và các mốc.
- Đo theo cùng định nghĩa.
- Quan sát nơi tắc và trách nhiệm thực tế.

Gói này tạo bằng chứng để quyết định tiếp, chưa tự xử lý mọi kiểm soát sai đã biết. Nếu có lỗi số tiền hoặc chứng từ được chứng minh, cần cách xử lý phù hợp trong thời gian đó; không gọi việc chỉ đo là đã đáp ứng toàn bộ quy tắc.

Các gói là phạm vi để so sánh, có thể kết hợp hoặc chia lại. Chúng không phải ba hồ sơ nhà cung cấp hoặc hai phương án CRM của một bài Fit-Gap khác.

## 11. Đánh giá phụ thuộc và phạm vi tối thiểu hữu ích

Một số phụ thuộc:

```text
Tiêu chí chứng từ được xác nhận
  -> Phản hồi bổ sung rõ
  -> Nội dung hướng dẫn và hỗ trợ giao diện

Vai trò và thẩm quyền được xác nhận
  -> Ánh xạ phân công
  -> Góc nhìn nơi nhận và xử lý bất thường

Định nghĩa sự kiện và dữ liệu
  -> Ghi nhận đúng
  -> Báo cáo chờ/sai cấp
  -> Đánh giá lợi ích sau thay đổi
```

Đây là sơ đồ quan hệ phụ thuộc, không phải BPMN.

Không cần chờ một hệ thống dữ liệu lớn mới có thể bắt đầu ghi các mốc tối thiểu. Nhưng cũng không xây dashboard rồi tự bù những mốc chưa có bằng số 0.

Một phạm vi nhỏ hữu ích phải có đường đi đầy đủ cho nhóm trường hợp đã chọn, kể cả đầu vào chưa đạt và cách hỗ trợ. “Chỉ có màn hình gửi” chưa đủ nếu việc nhận, bổ sung và quyết định sau đó chưa rõ.

### 11.1. Chia nhỏ không đồng nghĩa tạm bỏ điều kiện

Một giai đoạn có thể chỉ áp dụng cho một nhóm phiếu được xác nhận. Cần nói:

- Nhóm nào được bao phủ.
- Nhóm ngoài giai đoạn tiếp tục được xử lý bằng cơ chế nào.
- Những điều kiện bắt buộc được giữ ra sao.
- Khi nào xem lại và mở rộng.
- Dữ liệu nào cho thấy cách làm hoạt động.

Không triển khai một nhánh tự động cho phiếu đủ chứng từ nhưng để đường khác vẫn chọn cấp sớm rồi gọi toàn bộ quy trình đã được cải tiến.

## 12. Chuyển phương án thành giả thuyết thử nghiệm

Một hồ sơ giả thuyết có thể gồm:

| Thành phần | Ví dụ |
|---|---|
| Quan sát | Có phiếu bị trả lại nhiều lần với phản hồi đầu mơ hồ |
| Giả thuyết | Nội dung phản hồi cụ thể và bản gửi lại có liên kết giúp người đề nghị sửa đúng hơn |
| Thay đổi | Mẫu phản hồi, trách nhiệm xác nhận, dữ liệu phiên bản, nơi gửi lại |
| Hành vi kỳ vọng | Người dùng biết việc cần làm và bản nào đang được xử lý |
| Chỉ số | Phiếu bị trả, số lượt theo phiếu, cách hiểu và tồn đọng |
| Điều kiện giữ | Không bỏ kiểm tra chứng từ hoặc kiểm tra số tiền |
| Dữ liệu cần | Yêu cầu bổ sung, bản đáp ứng và kết quả kiểm tra |
| Giới hạn | Số liệu có thể thay đổi theo cơ cấu hồ sơ và lịch nguồn lực |

Nếu thay cả bốn hướng cùng lúc, một pilot có thể đánh giá gói tích hợp có phù hợp không, nhưng khó quy toàn bộ lợi ích cho riêng một thành phần.

Muốn xác định đóng góp của từng phần, cần thiết kế so sánh phù hợp với quy mô, khả năng triển khai và rủi ro. Không thay từng phần bằng cách bỏ kiểm soát bắt buộc.

### 12.1. Kết hợp cách kiểm chứng

- Walkthrough: vai trò, điều kiện và bàn giao có rõ không?
- Prototype: người dùng hiểu phản hồi và tìm đúng việc không?
- Kiểm tra hành vi: có chặn đầu vào và phân công đúng không?
- Quan sát/pilot: chờ, sai cấp và tồn đọng thay đổi ra sao?

Một lần người dùng bấm qua prototype chưa chứng minh hiệu quả vận hành. Thời gian giả lập trong walkthrough không phải thời gian chờ thực tế.

## 13. Đo kết quả của gói tích hợp

### 13.1. Quy ước của bài

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

Cần thêm số hoàn thành và phiếu còn mở nếu muốn đánh giá toàn trình. Một nhóm đã bắt đầu nhanh hơn chưa chứng minh mọi phiếu được phục vụ tốt hơn.

### 13.2. Dữ liệu nền giả lập B0

Cohort có sáu mã phiếu gửi lần đầu trong khoảng **[08:00, 09:30)** của một ngày, chốt lúc **10:00**. Mọi thời điểm theo giờ lịch. Gửi lại giữ cùng mã phiếu.

| Phiếu | Số tiền, đồng | Chứng từ tại phân công | Cấp đầu | Phân công | Bắt đầu | Hoàn tất quyết định |
|---|---:|---|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | 09:20 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 | 09:50 |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 | 10:20 |
| P04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu | Chưa có |
| P05 | 20.000.000 | Thiếu | Giám đốc | 09:25 | Chưa bắt đầu | Chưa có |
| P06 | 0 | Chưa kiểm tra | Chưa có | Chưa có | Chưa có | Chưa có |

P02 sửa sang giám đốc 09:15; chưa ai thực tế xem xét trước 09:25. P06 đã bị trả sửa số tiền, chưa gửi lại tại chốt. Tất cả các mã đều thuộc cohort đã nêu, không có phiếu từ kỳ khác.

Chọn cấp và phân công P05 đã có khi hồ sơ thiếu là một sai lệch, không được coi đúng chỉ vì tên cấp phù hợp ngưỡng sau khi đủ điều kiện.

Trong phạm vi bài, hoàn thành là quyết định đã được ghi nhận của cấp phù hợp; chưa gồm thanh toán. Tỷ lệ hoàn thành tại chốt dùng toàn bộ sáu phiếu, kể cả đang sửa/bổ sung.

### 13.3. Pilot giả lập P1

Pilot diễn ra ngày khác, cùng cách chọn cohort sáu phiếu và mốc chốt, cùng định nghĩa. Đây là dữ liệu tóm tắt độc lập, không phải cập nhật thêm thời gian cho các phiếu B0:

- Bốn phiếu đủ điều kiện đã phân công, không có sai cấp lần đầu.
- Ba phiếu đã bắt đầu có đủ mốc, chờ 5, 10, 15 phút.
- Một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng đợi 70 phút tại chốt.
- Ba trong sáu phiếu đã hoàn tất quyết định.
- Hai phiếu chưa đủ điều kiện chưa được chọn hoặc phân công cấp.
- Không có trường hợp thiếu mốc trong bộ dữ liệu tóm tắt này.

Khi so sánh, cần kiểm tra cơ cấu trường hợp, lịch đến, mức khó, khối lượng và nguồn lực. Cùng định nghĩa giúp tính lại, chưa chứng minh hai nhóm hoàn toàn tương đương.

## 14. Đọc pilot để điều chỉnh cả gói

Kết quả tính từ dữ liệu:

| Chỉ số | B0 | P1 |
|---|---:|---:|
| Sai cấp trong nhóm đủ điều kiện đã phân công | 1/4 = 25% | 0/4 = 0% |
| Chờ trung bình trên nhóm đã bắt đầu đủ mốc | 20 phút trên 3 phiếu | 10 phút trên 3 phiếu |
| Phiếu đủ điều kiện chưa bắt đầu | 1 | 1 |
| Tuổi hàng đợi của phiếu đó | 40 phút | 70 phút |
| Hoàn thành cohort tại chốt | 2/6 ≈ 33,33% | 3/6 = 50% |
| Phiếu chưa đủ điều kiện bị chọn/phân công | 1 | 0 |

Có dấu hiệu tích cực về kiểm soát và nhóm đã được bắt đầu. Đồng thời, một phiếu còn chờ lâu hơn tại chốt. Cần khảo sát cách nhận việc, lịch và đặc điểm phiếu đó trước khi kết luận nguyên nhân.

0/4 sai cấp chưa chứng minh sai cấp đã bị loại bỏ bền vững. Mẫu nhỏ chưa đủ để quy toàn bộ chênh lệch cho gói cải tiến.

Một điều chỉnh tiếp có thể hướng vào trách nhiệm nhận việc và góc nhìn hàng đợi, thay vì chỉ sửa tiếp bảng ngưỡng. Đó là giả thuyết cần kiểm chứng, không phải kết luận đã thiếu người.

Không thay quyền duyệt hoặc tự đặt SLA để giải quyết phiếu chờ. Cần mục tiêu, lịch và cơ chế điều phối được xác nhận nếu muốn đánh giá quá hạn.

## 15. Chuẩn bị thay đổi để vận hành

| Nội dung | Việc cần hoàn thành |
|---|---|
| Quy trình | Đường đủ/thiếu/không hợp lệ và gửi lại có nơi tiếp tục |
| Tổ chức | Người thực hiện, nhận việc, điều phối và xác nhận quy tắc rõ |
| Dữ liệu | Trường, đơn vị, phiên bản, lịch sử và mốc có nguồn |
| Công nghệ | Hành vi, mapping, điều kiện và lỗi được kiểm chứng |
| Hướng dẫn | Người dùng biết việc tiếp theo trên các ca thực tế |
| Chuyển đổi | Phiếu đang mở được tiếp tục có căn cứ, không reset lịch sử |
| Hỗ trợ | Biết tra cứu gì và chuyển vấn đề đến ai |
| Theo dõi | Chỉ số và phần thiếu dữ liệu được báo đúng phạm vi |

BA liên kết vấn đề, phương án, yêu cầu và cách đo. Chủ thể nghiệp vụ xác nhận nội dung; nhóm triển khai hiện thực; vận hành cung cấp bằng chứng và phản hồi. Người có thẩm quyền của tổ chức quyết định phạm vi và thời điểm áp dụng.

Không tự yêu cầu một quy trình phê chuẩn nhiều cấp cố định. Cần cơ chế phù hợp với thay đổi cụ thể và trách nhiệm đã có.

## 16. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Phân tích bốn hướng

Chọn O1, O3 và O6.

Với mỗi quan sát:

1. Nêu phần đã biết và giả thuyết chưa được chứng minh.
2. Chọn ít nhất hai hướng cải tiến liên quan.
3. Nêu dữ liệu hoặc khảo sát tiếp theo.
4. Viết kết quả mong đợi và điều kiện phải giữ.
5. Nêu vì sao một thay đổi công cụ đơn lẻ có thể chưa đủ.

Không tự kết luận mọi ca chờ do thiếu người hoặc mọi ca bổ sung do người đề nghị.

### Bài 2. Xây một gói thay đổi

Chọn mục tiêu giảm sai cấp lần đầu:

1. Viết thay đổi quy trình.
2. Xác định trách nhiệm tổ chức cần rõ.
3. Liệt kê dữ liệu tối thiểu.
4. Nêu năng lực công nghệ có thể hỗ trợ.
5. Ghi phụ thuộc và phần chưa được xác nhận.
6. Viết ba ca kiểm chứng có số tiền ngay dưới/đúng ngưỡng và chứng từ thiếu.
7. Chọn một phạm vi tối thiểu vẫn giữ toàn bộ điều kiện cho nhóm được áp dụng.

### Bài 3. Đánh giá đề xuất

Đánh giá:

- A: Thêm dashboard, giữ cách tính chỉ dùng cấp cuối.
- B: Cho kiểm tra chứng từ và chọn cấp chạy cùng lúc để nhanh hơn.
- C: Chuẩn hóa phản hồi và phiên bản, thử bằng công cụ hiện có sau khi xác minh điều kiện được giữ.
- D: Thêm người vào nhóm duyệt bất kể thẩm quyền để cân tải.
- E: Ghi mốc bắt đầu thực tế và báo riêng trạng thái thiếu dữ liệu.
- F: Đào tạo xong thì kết luận lỗi kiểm soát đã hết.
- G: Đúng 20 triệu thiếu chứng từ được chọn giám đốc trước cho tiện.
- H: Bỏ kiểm tra lại sau bổ sung để giảm số vòng.

Nêu điều kiện cần hoặc vấn đề, không chỉ cho nhãn tốt/xấu.

### Bài 4. Tính và diễn giải B0/P1

Yêu cầu:

1. Tính sai cấp B0 và P1, giải thích mẫu số.
2. Tính chờ trung bình trên nhóm đủ mốc.
3. Tính hoàn thành cohort tại chốt.
4. Báo phiếu đủ điều kiện đang chờ và lỗi đầu vào.
5. Có thể kết luận gói cải tiến đã giải quyết toàn bộ kết quả không?
6. Nêu hai giả thuyết cần xem tiếp.
7. Giải thích vì sao không thêm P05 của B0 vào mẫu số sai cấp hoặc gán P04 chờ bằng 0.

### Bài 5. Chuẩn bị phép thử

Với gói đã chọn ở Bài 2:

1. Viết giả thuyết và hành vi kỳ vọng.
2. Chọn cách kiểm chứng: walkthrough, prototype, thực thi hoặc pilot.
3. Ghi số liệu nền và định nghĩa chỉ số.
4. Nêu yếu tố có thể làm nhóm trước/sau khác nhau.
5. Nêu bằng chứng cần trước khi mở rộng.
6. Viết một điều kiện xem lại phương án, không tự đặt ngưỡng SLA.

## 17. Tự đối chiếu

### Đối chiếu Bài 1

O1 có bằng chứng một phân công sai, chưa biết nguyên nhân gốc. Cần quy tắc/phiên bản, dữ liệu và nguồn tạo phân công. Có thể phối hợp quy trình, dữ liệu và công nghệ, kèm trách nhiệm xử lý khi sai.

O3 gợi vấn đề rõ nghĩa phản hồi. Cần nội dung yêu cầu, bản gửi lại và cách người dùng hiểu. Quy trình bổ sung, trách nhiệm xác nhận, dữ liệu phần thiếu và nơi gửi lại đều liên quan.

O6 chỉ cho thấy chưa bắt đầu. Cần tải, lịch, cách nhận việc và đặc điểm phiếu. Góc nhìn hàng đợi hỗ trợ quan sát; trách nhiệm và năng lực cần được xem riêng.

Kết quả phải gắn đúng điều kiện, thẩm quyền và bằng chứng. Thêm màn hình chưa tự tạo người nhận hoặc thời gian khả dụng.

### Đối chiếu Bài 2

Một gói phù hợp:

- Quy trình chỉ chọn cấp sau số tiền hợp lệ và chứng từ đủ.
- Tổ chức có nơi xác nhận đầu vào, ánh xạ vai trò và đầu mối sửa sai.
- Dữ liệu giữ số tiền đúng bản, chứng từ, cấp theo quy tắc, cấp đầu và lịch sử.
- Công nghệ hỗ trợ áp dụng < 20 triệu và >= 20 triệu, kiểm tra mapping và ghi nhận.

Ca 19.999.999 đồng đủ chứng từ đến trưởng bộ phận. Đúng 20 triệu đủ đến giám đốc. Đúng 20 triệu thiếu chứng từ chưa có cấp, đi bổ sung.

Phạm vi tối thiểu có thể chọn nhóm nghiệp vụ được xác nhận, nhưng đường ngoại lệ của nhóm đó phải đủ. Không chỉ làm đường thuận lợi rồi để phần còn lại tự xử lý không có căn cứ.

### Đối chiếu Bài 3

A tăng khả năng hiển thị nhưng giữ cách tính sai có thể tiếp tục che sai đầu. Cần định nghĩa và nguồn lịch sử.

B có thể tạo cấp trước đủ chứng từ, trái thứ tự. Không song song hóa các điều kiện có phụ thuộc như vậy.

C là hướng thử hợp lý nếu công cụ và cách làm thật sự giữ kiểm soát, có dữ liệu và trách nhiệm rõ. Chưa được coi là đã hoạt động chỉ từ mô tả đề xuất.

D không được tự tạo thẩm quyền cho nguồn lực mới. Cần đủ khả năng và quyền trong phạm vi.

E hỗ trợ đo đúng; vẫn cần người/cơ chế tạo dữ liệu và kiểm chứng.

F nhầm đầu ra đào tạo với hành vi đã được cải thiện. Cần quan sát áp dụng và kết quả.

G trái bổ sung trước chọn cấp. H có thể bỏ kiểm soát bản hiện tại, chưa có căn cứ. Cần giảm lỗi phát sinh và phản hồi tốt hơn, không làm số vòng đẹp bằng cách bỏ kiểm tra.

### Đối chiếu Bài 4

B0 có P01–P04 đủ điều kiện đã phân công. P02 sai đầu, nên **1/4 = 25%**. P1 là **0/4 = 0%** trong mẫu đã cho.

B0 chờ 10, 20, 30 phút, trung bình **20 phút**. P1 chờ 5, 10, 15 phút, trung bình **10 phút**. Cả hai đều dùng đúng ba phiếu có khoảng chờ kết thúc, không dùng tuổi đang chờ thay thế.

B0 hoàn thành P01/P02 tại chốt, **2/6 ≈ 33,33%**. P03 có mốc hoàn tất 10:20 sau chốt nên chưa được tính. P1 có **3/6 = 50%**.

P04 B0 đang chờ tuổi 40 phút; phiếu đủ điều kiện chưa bắt đầu của P1 có tuổi 70 phút. P05 B0 là lỗi chọn/phân công khi thiếu chứng từ. P06 đang sửa số tiền, chưa vào hàng đợi duyệt.

Có cải thiện được quan sát trong mẫu, chưa kết luận toàn bộ hành trình tốt lên. Cần xem phiếu còn chờ, cơ cấu đầu vào, lịch nguồn lực và cách nhận việc. Chưa có SLA hoặc bằng chứng quy nguyên nhân.

P05 chưa đủ điều kiện nên không thuộc mẫu số sai cấp đã định nghĩa. P04 chưa có khoảng chờ kết thúc; gán 0 là tạo dữ liệu giả.

### Đối chiếu Bài 5

Giả thuyết cần nối thay đổi với hành vi, chẳng hạn áp dụng ngưỡng sau kiểm tra và ánh xạ đúng làm giảm chuyển sai lần đầu.

Walkthrough kiểm tra logic/trách nhiệm, prototype kiểm tra cách hiểu, thực thi kiểm tra chặn/phân công, pilot quan sát kết quả vận hành. Phải ghi phạm vi từng kết luận.

Dữ liệu nền cần cùng đơn vị, miền, công thức và mốc chốt. Khối lượng, loại phiếu, mức thiếu hồ sơ, lịch và năng lực có thể làm hai nhóm khác nhau.

Trước mở rộng, cần bằng chứng giữ quy tắc, người dùng thực hiện được, dữ liệu đủ và các vấn đề còn lại có nơi xử lý. Một điều kiện xem lại có thể là xuất hiện phân công trên hồ sơ thiếu hoặc tồn đọng tăng cần điều tra; chưa cần tự đặt một SLA mới.

## 18. Chuyển khám phá thành hồ sơ giải pháp

Hồ sơ nên nối quan sát, giả thuyết, kết quả, gói thay đổi, phụ thuộc, yêu cầu và cách kiểm chứng. Phần chưa biết cần có người và việc làm rõ, thay vì được điền bằng một công cụ hoặc chính sách suy đoán.

Khi có thêm bằng chứng, có thể giữ, chia nhỏ hoặc đổi phương án. Thay đổi công nghệ có thể kéo theo dữ liệu và hướng dẫn; thay trách nhiệm có thể cần đổi luồng và nơi nhận; sửa quy trình có thể cần cấu hình hỗ trợ.

Kết hợp bốn hướng giúp giải pháp giải quyết một chuỗi hành vi có thể vận hành. Giá trị được đánh giá qua kết quả và điều kiện được giữ, không chỉ qua số tính năng, số bước bị xóa hoặc số người được đào tạo.
