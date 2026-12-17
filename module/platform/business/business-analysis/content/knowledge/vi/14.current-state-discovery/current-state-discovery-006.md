# Khảo sát biểu mẫu, công cụ, hệ thống và dữ liệu được sử dụng

Quy trình thực tế thường không nằm trọn trong một ứng dụng. Người dùng có thể nhận biểu mẫu, gửi chứng từ qua thư, cập nhật bảng tính cá nhân, giao việc ở hệ thống khác rồi trả lời bằng ảnh chụp màn hình. Nếu BA chỉ xem chức năng chính hoặc danh sách phần mềm, những bước nhập lại, đối chiếu và xử lý ngoài luồng có thể bị bỏ sót.

Khảo sát cần đi theo **công việc và hồ sơ cụ thể**, rồi xác định biểu mẫu, công cụ, hệ thống và dữ liệu tham gia ở từng điểm. Trong module BUSINESS_ANALYSIS, kết quả hỗ trợ BPMN hiện trạng, mô hình thông tin, quy tắc DMN, đặc tả giao tiếp, nghiệm thu, đối soát SQL và phân định trách nhiệm giữa các nguồn.

Sau bài học, bạn có thể:

- Lập danh mục tài sản thông tin và công cụ theo vai trò sử dụng thực tế.
- Phân biệt cấu trúc biểu mẫu, hành vi công cụ, quy tắc phải theo và dấu vết của trường hợp.
- Lần theo dữ liệu qua tạo, nhập lại, chuyển đổi, giao và tổng hợp.
- Xác định nguồn xác nhận kết quả theo từng câu hỏi, tránh chọn một “nguồn chuẩn” chung cho mọi việc.
- Ghi phát hiện có bằng chứng, giới hạn và câu hỏi tiếp theo.

## 1. Khảo sát để hiểu việc gì đang diễn ra

Một danh sách “ứng dụng phiếu, thư điện tử, bảng tính” mới cho biết các công cụ có mặt. BA cần biết:

- Ai sử dụng công cụ nào để đạt kết quả gì?
- Biểu mẫu nào được tạo, gửi, sửa hoặc chép lại?
- Dữ liệu xuất phát từ đâu và được hiểu thế nào?
- Công việc nào được thực hiện ngoài ứng dụng chính?
- Khi dữ liệu khác nhau, ai chọn giá trị hoặc kiểm tra nguồn?
- Sự kiện nào chứng minh đã tiếp nhận, giao hoặc xử lý?
- Có phiên bản, hồ sơ hoặc nhóm người dùng nào chưa được khảo sát không?

Không coi công cụ phụ là sai chỉ vì không nằm trong thiết kế chính thức. Nó có thể đáp ứng một nhu cầu thật hoặc là cách khắc phục một khoảng thiếu. Cần ghi hiện trạng và tác động trước khi đánh giá phương án.

Ngược lại, việc người dùng đã dùng một bảng tính không tự tạo quyền chia sẻ mọi dữ liệu hoặc biến công thức của nó thành quy tắc được chấp nhận. Nhu cầu, cách làm và thẩm quyền phải được tách rõ.

## 2. Chọn phạm vi và trường hợp để đi qua

Nêu mục tiêu, đối tượng, điểm đầu/cuối, kỳ và nhóm sử dụng. Ví dụ, khảo sát từ lần gửi phiếu đầu đến phản hồi hoặc giao cấp lần đầu, cùng nguồn cần để đo chờ. Chưa tự bao gồm thanh toán hoặc hạch toán.

Chọn trường hợp có liên quan:

| Loại trường hợp | Điều có thể phát hiện |
|---|---|
| Hồ sơ thuận lợi | Luồng phổ biến và công cụ dùng thường xuyên |
| Thiếu/sai đầu vào | Nơi kiểm tra, phản hồi và cách người dùng làm tiếp |
| Bị trả lại rồi gửi lại | Quan hệ mã, phiên bản và công việc làm lại |
| Chuyển sai hoặc cần sửa | Lịch sử, trách nhiệm và chỗ nguồn bị ghi đè |
| Còn đang chờ | Công việc chưa tạo kết quả cuối, dữ liệu còn mở |
| Nhiều kênh hoặc ca khác nhau | Khác biệt về công cụ, tiếp cận và hỗ trợ |

Mẫu có mục đích giúp hiểu cơ chế và nhu cầu, chưa tự đại diện tỷ lệ toàn tổ chức. Ghi cách chọn và phần chưa được bao phủ.

### Đi cùng người thực hiện

Có thể yêu cầu họ đi qua một hồ sơ được phép dùng: bắt đầu từ đâu, mở nguồn nào, đọc gì, nhập gì, gửi cho ai và biết kết quả bằng cách nào. Quan sát thao tác, đồng thời hỏi nghĩa của các trường và lý do chuyển công cụ.

Không yêu cầu sao chép dữ liệu không phục vụ câu hỏi. Có thể dùng hồ sơ đã che phần không cần hoặc bản giả lập để rà soát cấu trúc; phải phân biệt với bằng chứng về chất lượng dữ liệu thật.

## 3. Lập danh mục biểu mẫu, công cụ và nguồn

### 3.1. Thuộc tính cần giữ

| Thuộc tính | Nội dung |
|---|---|
| Mã/tên | Tham chiếu ổn định đến biểu mẫu, công cụ hoặc nguồn |
| Loại | Biểu mẫu trống, hồ sơ, thư, bảng tính, ứng dụng, thư mục, báo cáo, nhật ký… |
| Mục đích thực tế | Tác vụ hoặc quyết định mà người dùng đang thực hiện |
| Vai trò sử dụng | Ai tạo, nhập, xem, sửa, gửi, tổng hợp hoặc quản lý? |
| Bước quy trình | Công cụ tham gia điểm nào, trước/sau bàn giao nào? |
| Dữ liệu vào/ra | Đối tượng, trường, mã, tệp hoặc sự kiện nào? |
| Phiên bản/phạm vi | Bản nào, nhóm nào, kỳ nào; có nhiều bản cùng dùng không? |
| Nguồn/chủ sở hữu | Ai cung cấp, duy trì và có thể xác nhận nội dung? |
| Kiểm tra/tự động hóa | Điều gì công cụ thực hiện, điều gì người dùng tự kiểm tra? |
| Lịch sử và dấu vết | Có giữ sửa đổi, giao lại, thời điểm và người thực hiện không? |
| Giao tiếp | Chép tay, nhập tệp, gọi dịch vụ, nhận bản tin hay cách khác? |
| Khoảng chưa biết | Phần chưa có bằng chứng và ảnh hưởng quyết định |

Không cần mỗi công cụ một tài liệu dài. Có thể dùng bảng cùng liên kết tới mẫu, mô hình và ghi chú. Những nguồn chưa tiếp cận được phải có trạng thái, không tự suy ra nội dung từ tên.

### 3.2. Phân biệt tên chính thức và cách dùng thực tế

Một bảng tính có tên “theo dõi nội bộ” có thể đang là nguồn để báo cáo; một ứng dụng có tên “phê duyệt” có thể chỉ giao việc. Cần khảo sát hành vi và bằng chứng thay vì quyết định phạm vi từ tên sản phẩm.

Có thể có nhiều biểu mẫu cùng tên nhưng trường/đơn vị khác; một tệp được sửa không có số phiên bản; một bản xuất được lưu lại rồi dùng nhiều ngày. Những khác biệt này ảnh hưởng cách diễn giải dữ liệu và thời điểm.

## 4. Khảo sát biểu mẫu ở ba lớp

### 4.1. Cấu trúc nhìn thấy

Ghi nhãn trường, lựa chọn, đơn vị, hướng dẫn, vùng tệp đính kèm, giá trị mặc định và phần ký/xác nhận nếu có. Nêu rõ đang xem mẫu trống, hồ sơ đã điền hay ảnh chụp của một phiên bản.

Một dấu sao cạnh trường cho biết có chỉ dẫn bắt buộc, chưa chứng minh công cụ chặn thiếu. Một ô “người duyệt” có tên chưa chứng minh đã giao hoặc đã quyết định duyệt.

### 4.2. Nghĩa và nguồn dữ liệu

Với trường quan trọng, hỏi:

- Đối tượng và ý nghĩa là gì, khác trường gần nghĩa ở đâu?
- Đơn vị, kiểu/biểu diễn, mã và phạm vi duy nhất ra sao?
- Ai nhập, nguồn nào xác nhận và khi nào được sửa?
- Giá trị thiếu/0/chưa biết/không áp dụng được phân biệt thế nào?
- Giá trị hiện tại hay tại thời điểm một hành động?
- Trường nhập, nhận từ nguồn khác hay tính ra?

Kết quả có thể đi vào glossary và từ điển dữ liệu. Chỉ cần mức chi tiết phục vụ câu hỏi và phần thực hiện tiếp theo, không tự chọn mọi cấu trúc cột vật lý.

### 4.3. Hành vi khi sử dụng

Quan sát hoặc kiểm tra với ca phù hợp: nhập sai/thiếu thì gì xảy ra, hệ thống kiểm tra ở đâu, người dùng có thể bỏ qua không, phản hồi có nghĩa gì và kết quả phía sau được ghi nhận ra sao.

Không biến một lần thao tác thành khẳng định mọi kênh đều cùng kiểm tra. Nếu có nhập tệp, tích hợp hoặc thao tác ngoài màn hình, cần khảo sát phạm vi tương ứng trước khi kết luận đầu vào luôn hợp lệ.

## 5. Khảo sát công cụ và hệ thống theo trách nhiệm

| Góc khảo sát | Câu hỏi |
|---|---|
| Đối tượng quản lý | Một dòng là phiếu, lượt, bản tin hay giao dịch? |
| Quyền hành động | Ai được xem/sửa/gửi/giao, trong phạm vi và trạng thái nào? |
| Quy tắc | Kiểm tra do công cụ thực hiện hay người dùng tự làm? |
| Giao tiếp | Dữ liệu đi qua ranh giới bằng cách nào, có mã liên hệ không? |
| Lịch sử | Có biết giá trị cũ và tại thời điểm quyết định không? |
| Kết quả | Nguồn nào xác nhận đã nhận, giao, bắt đầu hoặc hoàn tất? |
| Sai lệch | Khi khác dữ liệu hoặc thiếu phản hồi, ai đối soát và làm gì? |
| Vận hành | Ca, thiết bị/kênh, hỗ trợ và phụ thuộc ảnh hưởng tác vụ ra sao? |

Hệ thống tự động hóa không có nghĩa mọi quy tắc đã được thực thi. Công cụ thủ công cũng không tự sai; cần bằng chứng về kết quả và công sức. Đánh giá hiện trạng trước khi đề xuất thay công cụ.

### Không nhầm quyền công cụ với thẩm quyền nghiệp vụ

Được sửa ô hoặc chuyển việc chưa tự có quyền thay quy tắc hay duyệt thay. Một tài khoản quản trị không tự là cấp phê duyệt. Khi phát hiện người dùng làm khác, ghi nguồn và tác động, tìm đúng vai trò xác nhận thay vì hợp thức hóa theo cách công cụ đang cho phép.

## 6. Lần theo dòng dữ liệu qua nhiều công cụ

Một sơ đồ có thể ghi:

```text
Biểu mẫu người đề nghị
  → Tiếp nhận kiểm tra cùng nguồn chứng từ
      → Ứng dụng giao việc và nhật ký sự kiện
          → Bảng theo dõi hoặc báo cáo
      → Phản hồi người đề nghị qua kênh đang sử dụng
```

Đây là khung giả lập để đặt câu hỏi, không chứng minh một tổ chức có đúng các nguồn này. Cần đánh dấu từng đường là chép tay, truyền tệp hay giao tiếp khác, cùng trường/mã và nguồn xác nhận.

### Bảng luân chuyển có thể kiểm tra

| Nguồn → đích | Dữ liệu | Cách chuyển | Phép đổi/kiểm tra | Bằng chứng và câu hỏi |
|---|---|---|---|---|
| Biểu mẫu → kiểm tra | Mã, tiền, chứng từ | Theo cách đang vận hành | Đơn vị, số nguyên dương và đủ hồ sơ | Kênh nào giữ đúng mã, nơi nào kiểm tra? |
| Kiểm tra → giao việc | Phiếu đủ điều kiện, cấp/người nhận | Cần xác nhận | Ngưỡng và nguồn vai trò | Có giữ dữ kiện tại lúc giao không? |
| Giao việc → theo dõi | Cấp thực tế, mốc và trạng thái | Cần xác nhận | Đơn vị dòng, giao đầu/giao lại | Có ghi đè lịch sử hoặc nhân dòng không? |
| Nguồn kết quả → người hỏi | Trạng thái và việc tiếp theo | Kênh hỗ trợ thực tế | Nghĩa kết quả và phạm vi dữ liệu | Người hỏi có biết phải làm gì, nguồn có đáng tin không? |

Mỗi đường cần đủ định danh để nối đúng đối tượng. Không nối theo tên tệp hoặc họ tên nếu chưa có quy tắc và tính duy nhất phù hợp.

### Nguồn chuẩn phải gắn với câu hỏi

Biểu mẫu có thể là nguồn cho dữ kiện người gửi; nhật ký giao cho cấp được giao đầu; nguồn phân công cho người giữ vai trò; quy tắc có hiệu lực cho cấp chuẩn. Không chọn một ứng dụng làm chuẩn mọi trường khi nó không giữ đủ nghĩa hoặc lịch sử.

Khi hai nguồn khác nhau, kiểm tra đơn vị, thời điểm, phiên bản, phép chuyển và phạm vi. Không tự lấy giá trị mới nhất hoặc giá trị từ người có chức danh cao hơn để ghi đè mọi nguồn.

## 7. Quy tắc phiếu đề nghị chi để đối chiếu hiện trạng

Dùng dữ kiện giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để chuyển tiếp.

Danh mục chứng từ, người kiểm tra, nguồn người giữ chức danh, cách gửi lại và ủy quyền chưa được cung cấp. Các nguồn bổ sung ở thực hành là giả lập, không tự xác nhận mọi chi tiết đó.

### Mẫu quan sát khác quy tắc phải theo

Nếu thấy số tiền 20 triệu đủ chứng từ được giao trưởng bộ phận, ghi hành vi đó trong hiện trạng và đối chiếu là sai cấp. Không sửa sơ đồ như thể việc giao đúng đã xảy ra; cũng không thay quy tắc theo tên người đang hiện trong công cụ.

Một biểu mẫu ghi tên giám đốc khi thiếu hồ sơ cần tìm hiểu nghĩa của ô và nhật ký. Chỉ từ chữ trên biểu mẫu chưa đủ khẳng định đã có hành động chọn/giao cấp. Nếu sau đó nguồn xác nhận hành động, mới mô tả vi phạm ở mức tương ứng.

## 8. Thực hành: đi qua một hồ sơ ở bốn nguồn

### Đề bài và bối cảnh giả lập

Phạm vi khảo sát là từ nhận dữ kiện phiếu đến trả kết quả hoặc giao cấp lần đầu, cùng nguồn cần cho đo chờ. Có bốn nguồn:

| Mã nguồn | Nội dung/cách dùng quan sát được |
|---|---|
| F01 — Biểu mẫu | Có mã phiếu, số tiền, vùng tệp và ô “người duyệt”. Chủ nguồn xác nhận số tiền của mẫu tính bằng đồng; chưa xác nhận ô “người duyệt” là đề xuất, cấp chuẩn hay đã giao |
| M01 — Kênh phản hồi | Người tiếp nhận gửi lý do bổ sung và ảnh chụp kết quả. Một số ảnh chỉ có tên tệp, chưa xác nhận đủ mã/phiên bản để nối hồ sơ |
| S01 — Ứng dụng giao việc | Có nhật ký giao đầu, giao lại và bắt đầu, liên hệ theo mã phiếu/lượt. Bản trích bài đã xác nhận đủ các sự kiện được nêu dưới đây |
| T01 — Bảng theo dõi | Mỗi phiếu một dòng; ô người/cấp nhận bị cập nhật sang giá trị hiện tại khi chuyển lại, không giữ lịch sử trong chính bảng đó |

Kỳ quan sát đến **10:30 cùng ngày**, các mốc cùng múi giờ. Nguồn hồ sơ kiểm tra của bài cung cấp kết quả chứng từ tại thời điểm liên quan. Mỗi mã phiếu dưới đây là một hồ sơ, không có dòng trùng trong tập tổng hợp.

| Phiếu | Tiền/chứng từ đã xác nhận | F01/T01 hiện thấy | Nhật ký S01 và trạng thái tại 10:30 |
|---|---|---|---|
| P01 | 19.000.000 đồng, đủ | Trưởng bộ phận | Giao đầu trưởng bộ phận 09:00; bắt đầu lượt đầu 09:15 |
| P02 | 20.000.000 đồng, đủ | Hiện là giám đốc trong T01 | Giao đầu trưởng bộ phận 09:05; bắt đầu lượt đó 09:25; giao lại giám đốc 09:40 |
| P03 | 0 đồng | Chưa có cấp | Nguồn xác nhận chưa giao; có phản hồi tiền không hợp lệ |
| P04 | 25.000.000 đồng, thiếu | Ô “người duyệt” F01 có chữ giám đốc | Nguồn xác nhận chưa có lượt giao; phản hồi yêu cầu bổ sung |
| P05 | 18.000.000 đồng, đủ | Trưởng bộ phận | Giao đầu 09:30; nguồn xác nhận đến 10:30 vẫn chưa bắt đầu |

Chưa có thời điểm bắt đầu ở cấp giám đốc sau khi P02 giao lại; chưa có nguyên nhân sai cấp hoặc toàn bộ quy tắc sửa/gửi lại. Không tự thêm dữ kiện đó.

Hãy thực hiện:

1. Lập danh mục bốn nguồn với mục đích, người dùng, đơn vị, phiên bản/lịch sử và phần chưa biết.
2. Vẽ luồng dữ liệu tổng quan, ghi nơi cần mã liên hệ và cách chuyển chưa xác nhận.
3. Xác định nguồn phù hợp để trả lời: số tiền, cấp chuẩn, cấp giao đầu, cấp hiện tại, trạng thái đã bắt đầu và lý do bổ sung.
4. Nêu P02/P04 chứng minh điều gì và chưa thể kết luận điều gì từ từng nguồn.
5. Tính chỉ số chờ lượt đầu và sai cấp theo định nghĩa phần đối chiếu; báo riêng P05.
6. Nêu ít nhất sáu câu hỏi khảo sát tiếp, gồm công cụ phụ, biểu mẫu, nguồn dữ liệu và trách nhiệm.
7. Viết ba phát hiện có bằng chứng, phạm vi và hành động tiếp theo, tránh đề xuất thay hệ thống khi chưa phân tích phương án.

## 9. Tự đối chiếu: danh mục và nguồn bằng chứng

Một danh mục đạt yêu cầu có thể ghi F01 là cấu trúc/dữ kiện người gửi, M01 là phản hồi theo trường hợp, S01 là lịch sử sự kiện trong phạm vi trích, T01 là góc nhìn hiện tại đã bị ghi đè khi chuyển. Cần thêm chủ nguồn, vai trò, phiên bản và cách chuyển khi có thông tin; mục chưa biết giữ trạng thái câu hỏi.

Luồng tổng quan nên thể hiện tiếp nhận dùng F01 và dữ kiện chứng từ; phản hồi qua M01; giao qua S01; cập nhật/tổng hợp T01. Cách chuyển cụ thể chưa được đề cho phải ghi cần xác nhận, không tự vẽ một API tự động nếu có thể đang chép tay.

| Câu hỏi | Nguồn/căn cứ phù hợp | Giới hạn |
|---|---|---|
| Số tiền của mẫu | F01 cùng xác nhận đơn vị và hồ sơ đã cung cấp | Chưa chứng minh mọi phiên bản/kênh đều cùng đơn vị |
| Cấp chuẩn | Quy tắc và dữ kiện tiền/chứng từ đúng thời điểm | Không lấy cấp thực tế làm chuẩn |
| Cấp giao đầu | S01 và khóa phiếu/lượt | T01 hiện tại có thể đã đổi sau chuyển lại |
| Cấp/người hiện tại trong bảng theo dõi | T01 tại mốc xem | Không tự bằng lịch sử hoặc kết quả quyết định duyệt |
| Lượt đã bắt đầu | Sự kiện bắt đầu của S01 theo nghĩa đã xác nhận | Thiếu sự kiện ở nguồn chưa đầy đủ sẽ cần kiểm tra; bài đã xác nhận trạng thái P05 |
| Lý do bổ sung | Nội dung phản hồi/hồ sơ và nguồn đánh giá | Ảnh không có mã/phiên bản chưa chắc nối đúng hồ sơ |

Không có một nguồn tự đủ cho tất cả câu hỏi. Cần liên hệ theo định danh, nghĩa và thời điểm; việc một nguồn tiện truy cập không làm nó có lịch sử chưa từng lưu.

### P02 và P04

P02 hiện ở giám đốc trong T01 không bác bỏ việc giao đầu sai cho trưởng bộ phận. S01 xác nhận lịch sử và mốc. Với tiền đúng 20 triệu, đủ hồ sơ, cấp chuẩn là giám đốc; cần ghi sai cấp giao đầu rồi khảo sát nguyên nhân. Chưa có dữ liệu để đo chờ đến khi giám đốc bắt đầu.

P04 có chữ giám đốc trên F01 nhưng S01 xác nhận chưa có lượt giao. Chưa biết ô F01 mang nghĩa gì, nên chưa được nói đã có hành động chọn cấp hoặc đã chuyển duyệt chỉ từ chữ đó. Cần xác nhận ô và hành vi tạo nó; nếu đó thực sự là kết quả chọn cấp khi còn thiếu, phải ghi vi phạm thứ tự. Hiện có căn cứ phiếu thiếu hồ sơ và đang được yêu cầu bổ sung, chưa được coi đủ điều kiện giao.

## 10. Tự đối chiếu: phép đo giữ đúng nghĩa

Định nghĩa làm việc:

- **Chờ lượt giao đầu:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại mốc quan sát.
- **Tỷ lệ sai cấp giao đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu khác cấp chuẩn, chia tổng phiếu hợp lệ, đủ chứng từ đã giao đầu trong cùng tập, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; giao lại hoặc bản ghi trùng không tạo phiếu mới.

Tập đủ điều kiện đã giao là P01, P02 và P05; P02 sai cấp nên:

```text
Tỷ lệ sai cấp giao đầu = 1 / 3 × 100% ≈ 33,33%

P01 chờ lượt đầu = 09:15 − 09:00 = 15 phút
P02 chờ lượt đầu = 09:25 − 09:05 = 20 phút
Trung bình nhóm đã bắt đầu = (15 + 20) / 2 = 17,5 phút

P05 tuổi chờ tại 10:30 = 10:30 − 09:30 = 60 phút
```

P05 thuộc mẫu số sai cấp vì đã giao và biết cấp thực tế/chuẩn, nhưng chưa có chờ hoàn tất. Báo riêng một lượt đang chờ ít nhất 60 phút; không điền 0 hoặc coi 10:30 là mốc bắt đầu. P03/P04 chưa đủ điều kiện và chưa giao, không thuộc tập đo này.

Dùng T01 hiện tại thay S01 có thể làm P02 trông đúng cấp từ đầu và đánh giá sai hiện trạng. Một truy vấn SQL chạy được trên T01 chưa giải quyết được dữ kiện lịch sử đã mất. Cần nguồn sự kiện phù hợp và khóa nối không nhân số dòng.

Các số chỉ mô tả mẫu giả lập, chưa chứng minh mức chờ hoặc sai cấp cả kỳ. Chưa có nguyên nhân để khẳng định việc thay công cụ chắc chắn giảm các con số đó.

## 11. Tự đối chiếu: phát hiện và câu hỏi tiếp theo

Ba phát hiện mẫu:

| Phát hiện có phạm vi | Bằng chứng | Việc tiếp theo |
|---|---|---|
| T01 không giữ đủ lịch sử để tái lập giao đầu P02 | Ô hiện tại là giám đốc, S01 có giao đầu trưởng bộ phận rồi giao lại | Xác định nguồn báo cáo, đơn vị và quy tắc lấy giao đầu; kiểm tra các nơi dùng T01 |
| Ô “người duyệt” F01 chưa rõ nghĩa để kết luận hành động của P04 | F01 có giám đốc nhưng nguồn xác nhận chưa giao | Xác nhận định nghĩa, người/cơ chế tạo ô và thời điểm; không tự coi là đã duyệt |
| M01 có ảnh thiếu quan hệ mã/phiên bản được xác nhận | Dữ kiện mô tả cách phản hồi của bài | Đi qua một phản hồi, kiểm tra cách người dùng nối đúng hồ sơ và quyết định đầu ra cần gì |

Không viết “T01 sai mọi số liệu”, “F01 đã duyệt trái phép” hoặc “M01 luôn mất hồ sơ” khi bằng chứng chưa hỗ trợ. Mỗi nguồn có thể vẫn phù hợp một mục đích khác; cần chỉ ra giới hạn cụ thể.

Các câu hỏi tiếp theo có thể là:

- Có bao nhiêu phiên bản F01, đơn vị và trường nào khác giữa chúng?
- Tiền được kiểm tra ở đâu, có kênh nhập khác cho phép bỏ bước không?
- “Đủ chứng từ” theo danh mục/phiên bản nào, ai xác nhận?
- Ô người duyệt là đề xuất, cấp chuẩn, người nhận hay người đã quyết định?
- Từ S01 sang T01 là chép tay hay giao tiếp; có lỗi, chậm hoặc bản ghi trùng không?
- Mỗi lần gửi lại, giao lại có mã nào để giữ quan hệ với phiếu?
- Nguồn sự kiện đã bao phủ phiếu còn chờ và các ca khác không?
- Ai giải thích trạng thái, ai sửa nguồn, ai có quyền thay quy tắc và ai chấp nhận dữ liệu báo cáo?
- Có bảng tính, thư mục hoặc kênh phụ nào của ca/đơn vị chưa được xem không?
- Người dùng cần dữ liệu nào trong báo cáo và có cần tệp gốc không?

Ưu tiên câu hỏi có khả năng làm thay đổi cách hiểu, quyết định hoặc phạm vi. Không cần thu thập mọi tệp và mọi trường để chứng minh đã khảo sát kỹ.

## 12. Các ví dụ độc lập về đơn vị nguồn

Trong hoàn tiền giả lập, đơn 900.000 đồng có hai khoản 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Một nhật ký ba lần nhận không có cùng đơn vị với sổ giao dịch thành công. Nếu nguồn đã đối soát đầy đủ xác nhận đúng hai giao dịch, không có khoản/điều chỉnh khác, tiền hoàn là 500.000 đồng và phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng.

BA cần khảo sát nguồn báo cáo lấy từ đâu, trạng thái nào xác nhận tiền và phép nối có nhân giao dịch theo lần nhận không. Không kết luận đã chuyển tiền ba lần chỉ từ bảng tiếp nhận hoặc thay `SUM(DISTINCT amount)` làm cách loại trùng theo tiền.

Trong API giao hàng, cần mã vận đơn–mã sự kiện và phân biệt thời điểm nghiệp vụ với nhận. Cùng số dòng nguồn/đích chưa chứng minh đủ sự kiện vì bản tin trùng có thể che khóa chưa nhận. Nhật ký đến sai thứ tự cũng không tự là thứ tự xảy ra nghiệp vụ. Khảo sát phải giữ các nguồn và cách chuyển trước khi đề xuất sửa trạng thái hoặc thông báo.

Các bộ dữ liệu độc lập không cộng vào chỉ số phiếu chi. Chúng nhắc rằng danh mục công cụ phải đi cùng **nghĩa và đơn vị dữ liệu**, không chỉ tên ứng dụng.

## 13. Bàn giao bức tranh công cụ và dữ liệu hiện trạng

Một gói kết quả có thể gồm:

- Danh mục biểu mẫu, công cụ, hệ thống và nguồn cùng vai trò/mục đích.
- Bản đồ luồng dữ liệu gắn bước quy trình, loại chuyển và mã liên hệ.
- Từ điển hoặc bảng trường trọng yếu với đơn vị, trạng thái và nguồn.
- Bằng chứng các trường hợp, gồm nhánh thiếu/sai/làm lại/còn mở.
- Phát hiện có nguồn, phạm vi và phần chưa biết.
- Câu hỏi, trách nhiệm cần xác nhận và lựa chọn phân tích tiếp.

Không cần tự tạo thiết kế tương lai hoặc khuyến nghị thay hệ thống nếu nhiệm vụ mới khảo sát. Có thể ghi nhu cầu và giả thuyết cải thiện, giữ trạng thái để bước phân tích phương án có căn cứ.

### Tự kiểm tra

- Đã đi theo công việc thực tế, gồm công cụ phụ và người dùng gián tiếp chưa?
- Biểu mẫu, hành vi công cụ, quy tắc và dấu vết có được tách rõ không?
- Mỗi nguồn có đơn vị, phiên bản, người sở hữu và mục đích không?
- Các trường tiền, mã, cấp/người và thời điểm có định nghĩa đủ không?
- Có nơi nhập lại, đổi đơn vị/mã, ghi đè hoặc tổng hợp chưa được ghi nhận không?
- Nguồn phù hợp từng câu hỏi đã rõ, tránh một nguồn chuẩn cho mọi nghĩa không?
- Nhánh dữ liệu sai/thiếu và đang chờ có xuất hiện trong bức tranh không?
- Kết luận có vượt mẫu, nguồn hoặc trạng thái bằng chứng không?
- Phát hiện có dẫn tới câu hỏi và trách nhiệm xử lý cụ thể không?

Khảo sát công cụ và dữ liệu dùng được giúp BA hiểu cách hồ sơ thật sự di chuyển, được diễn giải và tạo kết quả. Bức tranh đó là căn cứ để mô hình hóa hiện trạng, kiểm chứng sai lệch và đặc tả thay đổi mà không bỏ những công việc đang nằm ngoài ứng dụng chính.