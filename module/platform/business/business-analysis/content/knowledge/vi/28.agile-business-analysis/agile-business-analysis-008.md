# Chuẩn bị phiên refinement và nhận diện thông tin còn thiếu

Một hạng mục có thể có tên rõ, một câu user story và nhiều trường đã điền nhưng vẫn chưa đủ để thực hiện. Nhóm có thể chưa biết dữ kiện đến từ đâu, điều kiện nào phải kiểm tra trước, “xong” được chứng minh bằng kết quả nào hoặc ai có quyền trả lời một câu hỏi nghiệp vụ. Nếu phiên refinement chỉ đọc lại nội dung rồi gán một số ước lượng, những khoảng trống đó sẽ đi theo vào lúc xây dựng và nghiệm thu.

Chuẩn bị tốt không có nghĩa BA phải tự giải hết mọi câu hỏi trước cuộc trao đổi. Cần làm rõ điều đã biết, đưa ra các ví dụ có thể kiểm tra, chỉ ra điều chưa biết và mời đúng nguồn chuyên môn. Kết quả là nhóm biết hạng mục có ý nghĩa gì, phần nào có thể tiếp tục, phần nào phải làm rõ trước một bước quyết định và bằng chứng nào sẽ trả lời được.

Bài dùng quy trình duyệt phiếu giả lập làm tình huống chính. Mã hạng mục, hợp đồng dữ liệu nháp, câu hỏi và diễn biến phiên trao đổi là thiết kế học tập. Chúng không khẳng định kiến trúc, quyền hạn, SLA, danh sách chứng từ hoặc lịch làm việc của một tổ chức thật.

## 1. Hiểu refinement như một hoạt động làm rõ liên tục

Trong Scrum, Product Backlog refinement là hoạt động liên tục để chia và làm rõ hạng mục, bổ sung thông tin như mô tả, thứ tự và kích thước. Nó không phải một sự kiện chính thức riêng có thời lượng bắt buộc trong Scrum Guide 2020. Product Owner giữ trách nhiệm quản lý Product Backlog hiệu quả; Developers thực hiện sizing cho công việc họ làm. [Scrum Guide 2020 — Product Backlog](https://scrumguides.org/scrum-guide.html#product-backlog)

Một phiên trao đổi được lên lịch là cách tổ chức hoạt động này. Nhóm cũng có thể làm rõ bằng trao đổi nhỏ, thử dữ liệu, xem mô hình hoặc đối soát nguồn khi cần. Không nên để một câu hỏi chặn công việc phải đợi đến phiên kế tiếp chỉ vì lịch chưa đến.

Refinement có thể bao gồm tạo, bỏ, chia, làm rõ hoặc xem lại thứ tự và ước lượng khi hiểu biết thay đổi. Nó không chỉ là cuộc họp đọc story. [Agile Alliance — Backlog Refinement](https://agilealliance.org/glossary/backlog-refinement/)

Bài dùng Scrum để giải thích một số trách nhiệm cụ thể; không coi mọi nhóm Agile đều có cùng sự kiện, biểu mẫu hoặc cơ cấu vai trò.

### Ba kết quả cần hướng tới

| Kết quả | Biểu hiện có thể kiểm tra |
|---|---|
| Hiểu chung về nhu cầu | Các bên mô tả được ai cần kết quả gì và vì sao |
| Hiểu rõ nghĩa vụ và giới hạn | Có quy tắc, phạm vi, ví dụ, bằng chứng và phần chưa có đáp án |
| Có bước tiếp phù hợp | Hạng mục được làm rõ/chia lại, hoặc có hoạt động trả lời câu hỏi trước bước phụ thuộc |

“Đã họp” không chứng minh ba kết quả này. “Đã ước lượng” cũng chưa chứng minh đầu vào ước lượng có cùng nghĩa.

Một phiên có thể kết thúc với kết luận cần làm rõ nguồn trước khi ước lượng. Đó là kết quả hữu ích nếu câu hỏi và việc tiếp theo cụ thể. Ngược lại, kết luận “cần nghiên cứu thêm” nhưng không biết điều gì chặn quyết định chưa giúp nhóm tiến lên.

## 2. Chốt những điều đã xác nhận trước khi tìm khoảng trống

Quy tắc của tình huống:

| Mã | Quy tắc đã được cung cấp |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ và đủ chứng từ, dưới 20.000.000 đồng, do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ và đủ chứng từ, từ 20.000.000 đồng, do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mục tiêu cải thiện, SLA, danh sách chứng từ hoặc cơ chế ủy quyền.

Không đưa câu “đúng 20 triệu thuộc ai?” vào danh sách chưa có đáp án như thể R4 chưa rõ. Có thể dùng câu hỏi đó để kiểm tra cách hiểu của nhóm; đáp án đã xác nhận là giám đốc khi phiếu hợp lệ và đủ chứng từ.

Ngược lại, đề chưa xác định nguồn nào xác nhận tình trạng chứng từ. Có quy tắc đủ/thiếu không có nghĩa đã có hợp đồng dữ liệu để nhóm triển khai.

### Tách bốn loại thông tin

| Loại | Ví dụ trong bài | Cách sử dụng |
|---|---|---|
| Quy tắc/dữ kiện đã xác nhận | Tiền phải nguyên dương trước bước tiếp | Căn cứ để viết kỳ vọng |
| Giả định | Một kênh có thể cung cấp trạng thái đủ/thiếu đáng tin cậy | Nêu rõ để kiểm chứng, chưa xem là nền đã có |
| Đề xuất | Ghi mã lượt đánh giá để đối soát đầu ra và công việc | Thảo luận cách đáp ứng, không viết như chính sách hiện hành |
| Câu hỏi còn mở | Khi nguồn chứng từ chưa xác minh được thì biểu diễn và xử lý thế nào? | Chọn nguồn trả lời và bước đang bị chặn |

Một câu trong tài liệu không tự trở thành sự thật chỉ vì được viết từ trước. Cần biết nó thuộc loại nào và căn cứ ở đâu.

### Đừng tự lấp chỗ trống bằng quyền hoặc chính sách

BA có thể hệ thống hóa câu hỏi, tìm nguồn và ghi kết quả. PO có thể cân nhắc giá trị, phạm vi và thứ tự sản phẩm. Nhóm thực hiện làm rõ dữ liệu, thiết kế, phụ thuộc và công sức. Không từ đó suy ra họ được tự đổi ngưỡng duyệt hoặc phê duyệt một phiếu tiền.

Với thông tin ngoài thẩm quyền nhóm, ghi vai trò cần xác nhận trong tổ chức thực tế. Không bịa tên người hay một cấp duyệt mới để đóng câu hỏi.

## 3. Chọn hạng mục và mục đích trước khi chuẩn bị tài liệu

Không cần phân tích mọi hạng mục sâu như nhau. Hãy chọn phần có liên hệ với mục tiêu và quyết định sắp cần, sau đó ghi câu hỏi cụ thể của phiên.

Ví dụ:

| Hạng mục giả lập | Mục đích refinement | Chưa phải mục đích |
|---|---|---|
| RB-01: nhận phiếu và tạo công việc đúng cấp | Làm rõ đầu-cuối, quy tắc, nguồn và điểm còn thiếu | Chọn ngay một giải pháp khi chưa biết thành phần hiện có |
| RB-02: tra căn cứ của một phiếu | Làm rõ người dùng, quyền, dữ kiện và kết quả truy nguyên | Mặc định mọi người được xem mọi phiếu |
| RB-03: báo cáo sai cấp và chờ | Chốt định nghĩa, tập dữ liệu và nguồn để xem có thể thực hiện không | Vẽ biểu đồ trước khi biết mẫu số |
| RB-04: nguồn chứng từ chưa xác minh | Làm rõ trạng thái và thẩm quyền trả lời | Tự coi đó là đủ hoặc thiếu để có đáp án |

Có thể đưa nhiều hạng mục liên quan vào một phiên nếu nguồn thông tin và mục đích phù hợp. Không cần giải mọi chi tiết của tất cả hạng mục trong cùng một cuộc trao đổi.

Một câu mục tiêu gọn:

> Sau phiên, nhóm có thể mô tả RB-01 theo các nhánh R1–R4, biết điểm kết thúc cần kiểm tra, xác định các câu hỏi nguồn dữ liệu đang chặn lựa chọn cách làm và quyết định phần thử cần thiết trước khi sizing.

Đây là mục tiêu học tập, chưa phải lịch cam kết. Không có một số phút hoặc số story tiêu chuẩn được đề cung cấp.

### Chuẩn bị đúng độ sâu

Với hạng mục còn xa hoặc lợi ích chưa rõ, có thể chỉ cần nhu cầu, phạm vi thô và câu hỏi quyết định. Với hạng mục sắp được thực hiện, cần đủ nghĩa về dữ liệu, kết quả và kiểm chứng để nhóm đánh giá công việc.

Không làm chi tiết mọi màn hình khi chưa xác minh nguồn dữ liệu hoặc điều kiện bắt buộc. Cũng không dùng “Agile sẽ làm rõ sau” để bỏ một câu hỏi có thể khiến kết quả sai ngay trong phạm vi đang nhận.


## 4. Chuẩn bị một gói thông tin gọn nhưng có căn cứ

Một gói đầu vào có thể gồm các phần sau. Đây là gợi ý tổ chức, không phải biểu mẫu bắt buộc của Agile.

| Phần | Nội dung tối thiểu | Vì sao cần |
|---|---|---|
| Nhu cầu | Người/bước nhận kết quả, vấn đề và giá trị dự kiến | Tránh bắt đầu bằng giải pháp đã khóa |
| Ranh giới | Điểm bắt đầu/kết thúc, kênh, đối tượng trong/ngoài phạm vi | Mọi người đang ước lượng và kiểm tra cùng việc |
| Quy tắc | Điều đã xác nhận, thứ tự và nguồn | Có cơ sở phán định đúng/sai |
| Dữ liệu | Trường, đơn vị, nghĩa trạng thái, định danh và ví dụ | Phát hiện các giá trị nhìn giống nhưng khác nghĩa |
| Luồng | Bước xử lý, thành phần và điểm tạo tác động | Thấy chỗ có thể bỏ qua điều kiện |
| Ví dụ | Ca thường, biên và tổ hợp ngoại lệ | Kiểm tra cách hiểu thay vì chỉ hỏi “đã rõ chưa?” |
| Bằng chứng | Đầu vào, kết quả, tác động và nơi đối soát | Tránh nghiệm thu chỉ bằng màn hình cuối |
| Khoảng trống | Câu hỏi, giả định, hệ quả và bước cần biết | Không giấu điều chưa chắc trong mô tả |
| Phụ thuộc | Nguồn, nhóm, khả năng nền, quyền hoặc việc mở đường | Tránh coi mọi thứ đã có |
| Kết quả mong muốn của phiên | Điều cần làm rõ, chia hoặc chọn bước xác minh | Giữ trao đổi đúng mục đích |

Có thể dùng một trang mô tả cùng bảng ví dụ và sơ đồ ngắn. Không cần tạo nhiều tài liệu trùng cùng nội dung; phải giữ nguồn chung và phiên bản để không có hai đáp án riêng.

### Ví dụ sơ đồ chỉ dùng phần đã biết

```mermaid
flowchart TD
    A[Nhận phiếu] --> B{Tiền là số nguyên dương?}
    B -- Không --> C[Dừng vì tiền không hợp lệ]
    B -- Có --> D{Chứng từ đã xác định đủ hay thiếu?}
    D -- Thiếu --> E[Trả lại bổ sung trước chọn cấp]
    D -- Đủ --> F{Tiền dưới 20 triệu?}
    F -- Có --> G[Trưởng bộ phận]
    F -- Không --> H[Giám đốc]
```

Sơ đồ mô tả trạng thái chứng từ đã biết. Nó chưa là thiết kế hoàn chỉnh cho trường hợp nguồn chưa xác minh, lỗi tích hợp, gửi lại hoặc sửa dữ kiện. Ghi những phần đó trong câu hỏi, không thêm một nhánh mặc định tự chọn cấp.

Không cần áp đặt cấu trúc chạy bên trong từng hệ thống đúng từng hình chữ nhật. Nghĩa vụ là thứ tự áp dụng quy tắc và tác động đúng; cách triển khai cần được nhóm làm rõ.

### Đối chiếu đầu vào thô với dữ kiện quyết định

Một payload nháp giả lập:

```json
{
  "requestId": "P-001",
  "amountVnd": 20000000,
  "documentState": "COMPLETE"
}
```

Tên trường và hai mã `COMPLETE`, `MISSING` là đề xuất để trao đổi. Chưa có giao diện thật được cung cấp.

Cần hỏi:

- Ai cung cấp tiền và đơn vị; có biến đổi trước khi đánh giá không?
- Trạng thái chứng từ có nghĩa đã xác minh hay chỉ là ô người gửi tự chọn?
- Trường thiếu, `null` và trạng thái chưa biết được biểu diễn thế nào?
- Mã phiếu khác mã mỗi lần đánh giá/gửi lại ra sao?
- Khi dữ kiện sửa, có giữ giá trị đã dùng ở lần trước không?

Không tự chấp nhận chuỗi “20.000.000” là cùng kiểu với giá trị số hoặc đổi `null` thành 0. Bộ chuyển đổi cần có hợp đồng và ca kiểm chứng.

## 5. Nhận diện thông tin thiếu theo câu hỏi mà nó đang chặn

Một danh sách “thiếu nguồn, thiếu API, thiếu quy trình” quá chung. Cần hỏi cụ thể chưa biết gì và hệ quả của việc đoán sai.

| Nhóm khoảng trống | Câu hỏi minh họa | Quyết định có thể bị ảnh hưởng |
|---|---|---|
| Nhu cầu | Ai cần tra căn cứ, để thực hiện nhiệm vụ nào? | Giá trị và phạm vi RB-02 |
| Quy tắc | Chưa xác minh chứng từ khác thiếu ra sao? | Kết quả được phép áp dụng |
| Dữ liệu | Đơn vị tiền sau ánh xạ và ý nghĩa trạng thái là gì? | Độ đúng của điều kiện |
| Luồng | Thành phần nào chọn cấp, nơi nào tạo công việc? | Phạm vi sửa và bằng chứng |
| Ngoại lệ | Mất phản hồi sau tạo công việc thì xác minh thế nào? | Tránh lặp tác động khi thử lại |
| Quyền | Ai xem được dữ kiện và ai có quyền sửa công việc sai? | Khả năng sử dụng, nghiệm thu và tác nghiệp |
| Nền tảng | Có lưu cấp đầu và mốc bắt đầu theo định danh không? | Khả năng báo cáo và lịch sử |
| Vận hành | Ai nhận hồ sơ chưa rõ, ai đối soát dữ liệu? | Khả năng tiếp tục xử lý |
| Chất lượng | Điều kiện chung và môi trường nào cần được đáp ứng? | Khối lượng công việc và căn cứ kết thúc |
| Giá trị | Giảm chờ hoặc làm lại được kỳ vọng từ cơ chế nào? | Chọn phạm vi và đo sau thay đổi |

Những nội dung này là hướng khảo sát, không có nghĩa mọi hạng mục phải xử lý toàn bộ nhóm trong một phiên.

### Dùng sổ câu hỏi

```text
Mã câu hỏi:
Phát biểu cần làm rõ:
Điều đã biết và nguồn:
Điều chưa biết:
Đây là dữ kiện, quy tắc, giả định, cách làm hay quyết định ưu tiên?
Nếu đoán sai sẽ ảnh hưởng gì?
Phạm vi/công việc bị chặn:
Vai trò hoặc nguồn có thể trả lời:
Bằng chứng hoặc cách xác minh:
Cần biết trước bước nào:
Trạng thái:
Câu trả lời, căn cứ, giới hạn và việc cần cập nhật:
```

Đề chưa cung cấp người phụ trách hay thời hạn, nên ví dụ chỉ ghi vai trò cần xác nhận và bước phụ thuộc. Không bịa một tên hoặc hạn phản hồi để đóng biểu mẫu.

Một câu trả lời chỉ được coi là đóng khi trả lời đúng nghĩa câu hỏi. Hỏi “đã chọn cấp trước chưa?” mà chỉ nhận ảnh “cần bổ sung” thì vẫn thiếu bằng chứng thứ tự.

### Bốn loại khoảng trống và cách phản ứng

| Loại | Ví dụ | Phản ứng hợp lý |
|---|---|---|
| Cần giải quyết trước khi thực hiện phần đang xét | Chưa rõ tình trạng chứng từ có đáng tin để chọn cấp không | Xác minh nguồn/hợp đồng hoặc đổi phạm vi thử |
| Có thể kiểm chứng bằng hoạt động giới hạn | Chưa biết mô hình và công việc ánh xạ đúng không | Thiết kế phép thử có đầu vào, đáp án và bằng chứng |
| Có thể trao đổi dần mà không đổi nghĩa vụ | Cách bố trí một trường thông tin phụ | Giữ lựa chọn mở, không chặn mọi công việc |
| Không thuộc phạm vi hiện tại nhưng ảnh hưởng bước sau | Kênh K2 được đề nghị sau K1 | Ghi ranh giới và phụ thuộc, không coi đã được bao phủ |

Không có quy tắc “còn một câu hỏi là mọi việc phải dừng”. Phải biết câu hỏi chặn phần nào. Nhưng một điều chưa rõ có thể làm sai thẩm quyền không được hạ thành chi tiết có thể đoán khi đang làm.

## 6. Dùng ví dụ để tìm khoảng trống trước khi sizing

Đưa cùng một đầu vào và yêu cầu các bên mô tả kết quả, điểm dừng cùng tác động. Những câu trả lời khác nhau thường làm lộ điều mà văn bản tổng quát chưa thể hiện.

| Mã | Tiền, đồng | Chứng từ | Kỳ vọng theo R1–R4 |
|---|---:|---|---|
| EX-01 | -1 | Thiếu | Dừng ở kiểm tra tiền, chưa chọn cấp |
| EX-02 | 0 | Đủ | Dừng ở kiểm tra tiền, chưa chọn cấp |
| EX-03 | 1 | Đủ | Trưởng bộ phận |
| EX-04 | 19.999.999 | Đủ | Trưởng bộ phận |
| EX-05 | 20.000.000 | Đủ | Giám đốc |
| EX-06 | 20.000.001 | Đủ | Giám đốc |
| EX-07 | 20.000.000,5 | Đủ | Dừng vì tiền không nguyên, chưa chọn cấp |
| EX-08 | 19.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp/công việc |
| EX-09 | 25.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp/công việc |

Đây là thiết kế ca, không phải kết quả chạy. Với JSON, số phần lẻ viết bằng dấu chấm; không có dấu phân cách hàng nghìn trong giá trị số.

EX-01 kiểm tra thứ tự khi hai vấn đề cùng có mặt. EX-05 kiểm tra dấu bằng tại ngưỡng. EX-07 kiểm tra tính nguyên độc lập với điều kiện dương.

Có thể hỏi thêm “bằng chứng nào chứng minh ca này?” để thấy phạm vi quan sát. Với EX-09, phản hồi cuối phù hợp chưa đủ; cần chứng minh chưa chọn giám đốc và chưa tạo công việc trước trả lại.

### Ca cần làm rõ không được tự có đáp án

Bổ sung một dòng `documentState = UNVERIFIED` chỉ là đề xuất cách biểu diễn. Chưa biết nguồn và hợp đồng xử lý thì ghi ca chặn do thiếu cơ sở phán định, thay vì tự điền “trưởng bộ phận”, “giám đốc” hoặc “thiếu chứng từ”.

Tương tự, gửi lại, sửa dữ liệu sau phân cấp và thay phiên bản khi có phiếu mở có thể cần câu hỏi riêng. Không tự đặt chính sách chỉ vì muốn bộ ca đầy đủ.

### Ví dụ gắn với nhiệm vụ

Không nhất thiết mỗi ví dụ thành một story riêng. Chúng có thể là tiêu chí của cùng một nhiệm vụ nhận phiếu. Nếu hạng mục quá rộng, tìm cách chia theo kết quả có ích, kênh hoặc nhóm có ranh giới rõ, vẫn giữ các điều kiện cần thiết của phần nhận.

Không chia “định tuyến trước, kiểm tra lỗi sau” nếu phần trước có thể tạo công việc từ dữ liệu không hợp lệ. Phạm vi nhỏ cần kết quả đúng, không chỉ ít nhánh.


## 7. Chọn người tham gia theo câu hỏi cần trả lời

Không cần mời mọi bên vào mọi cuộc trao đổi. Cần biết ai có thể cung cấp dữ kiện, xác nhận nghĩa vụ hoặc làm rõ cách thực hiện.

| Nguồn/nhóm cần có khi liên quan | Câu hỏi có thể giúp trả lời | Giới hạn |
|---|---|---|
| Người dùng/đại diện nhiệm vụ | Cần kết quả gì, dùng thế nào, điểm khó ở đâu? | Một ý kiến chưa đại diện mọi người hoặc mọi kênh |
| Nguồn xác nhận nghiệp vụ | Quy tắc chưa rõ hoặc thay đổi hợp lệ là gì? | Không suy từ chức danh một người bất kỳ |
| Nguồn dữ liệu | Trường có nghĩa gì, từ đâu, được xác minh thế nào? | Không tự có quyền đổi quy tắc hoặc duyệt phiếu |
| BA/người thực hiện phân tích | Nhu cầu, mô hình, câu hỏi, ví dụ và truy vết | Không tự chịu hết việc hoặc mọi quyền quyết định |
| Product Owner theo cách làm đã chọn | Giá trị, mục tiêu, phạm vi và thứ tự sản phẩm | Không tự có quyền duyệt giao dịch hoặc đổi thẩm quyền |
| Nhóm thực hiện | Thành phần, tích hợp, bằng chứng, phụ thuộc và sizing | Không tự đặt đáp án nghiệp vụ khi thiếu |
| Vận hành/hỗ trợ | Ai nhận vấn đề, xử lý tiếp và đối soát dữ liệu? | Cần xác nhận năng lực và quyền tác nghiệp |

Đây là khung chuẩn bị cho bài học, không phải phân công thực tế. Một người có thể đóng nhiều vai trò; cần biết họ đang xác nhận dưới trách nhiệm nào.

Nếu nguồn chuyên môn chưa tham gia được, có thể chuẩn bị câu hỏi để trao đổi riêng và ghi giới hạn của phiên. Không ghi “đã được nghiệp vụ chấp thuận” chỉ vì mọi người có mặt không phản đối.

### Cung cấp đầu vào trước phiên

Đưa cho người tham gia mục tiêu, hạng mục, ví dụ và các câu hỏi cần họ giúp trả lời. Phân biệt tài liệu cần đọc với phần tham khảo để không biến chuẩn bị thành một khối tài liệu không ai biết phải tìm gì.

Nếu có mô hình hoặc ảnh màn hình, chỉ rõ đang là hiện trạng, bản nháp hay đề xuất. Nếu có số liệu, nêu nguồn, mốc và cách xử lý thiếu. Không để người tham gia suy ra một bản vẽ đẹp là thiết kế đã được chọn.

## 8. Điều hành phiên quanh câu hỏi và bằng chứng

Một trình tự gợi ý, không có thời lượng bắt buộc:

| Phần trao đổi | Câu hỏi dẫn dắt | Đầu ra |
|---|---|---|
| Mục đích và ranh giới | Sau phiên cần biết/chọn gì, chưa quyết định gì? | Phạm vi cùng hiểu |
| Nhu cầu và quy tắc | Ai cần kết quả, căn cứ nào đã xác nhận? | Hạng mục đúng nghĩa |
| Đi qua ví dụ | Với đầu vào này, kết quả và tác động phải ra sao? | Ca, tiêu chí và mâu thuẫn được làm lộ |
| Xem dữ liệu/luồng | Giá trị đi từ đâu đến đâu, ai chịu trách nhiệm? | Ánh xạ, phụ thuộc và điểm cần thử |
| Xem kích thước/phạm vi | Có quá nhiều nhiệm vụ, có thể chia theo giá trị nào? | Đề xuất chia hoặc hoạt động mở đường |
| Chốt bước tiếp | Điều đã rõ, câu hỏi còn chặn gì, ai/nguồn nào cần trả lời? | Hạng mục cập nhật và hành động cụ thể |

Không để phiên trở thành buổi BA đọc tài liệu còn các bên chỉ nói “đã hiểu”. Có thể yêu cầu người tham gia diễn giải một ca hoặc chỉ ra dữ liệu cần quan sát. Mục tiêu là tìm khác biệt trước khi nó thành tác động sai.

Khi trao đổi chuyển sâu vào chi tiết thiết kế chỉ liên quan một số người, có thể ghi câu hỏi và tổ chức hoạt động tiếp phù hợp. Không bỏ quyết định quan trọng ra ngoài hồ sơ chung; cũng không giữ cả nhóm trong một cuộc thảo luận không liên quan đến mục đích của họ.

### Xử lý các dạng bất đồng

| Bất đồng | Cách làm rõ |
|---|---|
| Cấp đúng tại 20 triệu | Đối chiếu R4 đã có, không lấy đa số |
| Đã tạo công việc trước trả lại hay chưa | Đối soát bằng chứng theo phiếu/lần chạy |
| Chọn sửa mô hình hay ánh xạ | Giữ giả thuyết, thử đầu vào/kết quả thô/tác động để phân biệt |
| Cần kênh nào trước | Nêu giá trị, phạm vi, phụ thuộc và quyết định sản phẩm |
| Chưa biết chứng từ có đủ không | Xác minh nguồn/hợp đồng, không tự điền |
| Công sức khác nhau | Phân rã phần việc và giả định, không ép một số để kết thúc họp |

Giữ giọng mô tả sự việc, tránh biến “thiếu bằng chứng API” thành “đội kỹ thuật không chịu làm”. Một ý kiến về rủi ro có thể giúp tìm câu hỏi quan trọng, không cần bị xóa để tạo đồng thuận.

### Không sửa quy tắc để làm hạng mục dễ ước lượng

Nếu chưa đủ thông tin, có thể ghi phạm vi chưa rõ hoặc điều kiện của ước lượng. Không thêm mặc định cho trạng thái chưa biết, bỏ tiền phần lẻ hoặc đổi ngưỡng để nhanh chóng có con số.

Không có một định dạng sizing bắt buộc trong bài. Người làm công việc cần hiểu phạm vi và giới hạn; BA hỗ trợ cung cấp căn cứ, không hứa số ngày thay họ.

## 9. Kết thúc phiên bằng trạng thái có ý nghĩa

Không phải hạng mục nào cũng phải đạt cùng trạng thái ở cuối phiên.

| Trạng thái mô tả đề xuất | Ý nghĩa |
|---|---|
| Đã rõ hơn và đủ căn cứ cho bước tiếp đang xét | Có phạm vi, ví dụ và thông tin phù hợp với bước đó; giữ giới hạn |
| Cần chia lại | Có nhiều nhiệm vụ/nhánh giá trị cần tách hoặc kích thước chưa phù hợp |
| Cần làm rõ nghiệp vụ/dữ liệu | Có câu hỏi ảnh hưởng kết quả, nguồn hoặc quyền chưa được xác nhận |
| Cần thử tính khả thi | Có giả định kỹ thuật/tích hợp cần bằng chứng |
| Không còn phù hợp hoặc trùng | Ghi lý do, liên kết nhu cầu còn được giữ ở đâu |
| Tạm hoãn theo quyết định có căn cứ | Ghi nguyên nhân, phần ảnh hưởng và điều kiện xem lại |

Đây là từ vựng gợi ý cho học tập, không phải trạng thái công cụ hay cổng phê duyệt do Scrum quy định.

### Sẵn sàng cho bước nào?

“Đủ rõ để làm phép thử” khác “đủ căn cứ để áp dụng thật”. Một hạng mục có đáp án trên đầu vào chuẩn nhưng chưa biết kênh nhận có thể sẵn sàng cho thử mô hình, chưa đủ cho kết luận toàn luồng.

Một thỏa thuận về mức sẵn sàng có thể giúp nhóm, nhưng không tự là yêu cầu phổ quát rằng mọi ô tài liệu phải đầy và mọi chi tiết phải cố định. Cần kiểm tra thông tin thiếu có làm sai nghĩa vụ hoặc khiến phần việc không thể hiểu/kiểm chứng hay không.

Cũng không coi việc refinement hoàn tất là chứng minh chất lượng đã đạt, giá trị đã xảy ra hoặc có quyền phát hành. Các lớp kết luận này cần bằng chứng riêng.

### Giữ kết quả sau phiên

Cập nhật một nguồn chung gồm:

- Mô tả hạng mục và phạm vi đã làm rõ.
- Quy tắc/ví dụ/tiêu chí, cùng những điều không thay đổi.
- Sơ đồ hoặc ánh xạ nếu phiên đã làm rõ quan hệ.
- Câu hỏi còn mở, nguồn trả lời và bước phụ thuộc.
- Phép thử cần thực hiện, đầu ra và giới hạn.
- Thay đổi thứ tự/sizing nếu có căn cứ và đúng trách nhiệm.
- Ý kiến còn khác và quyết định chưa được xác nhận.

Không sao chép nhiều phiên bản tiêu chí vào các nơi rồi không biết nơi nào có hiệu lực. Không ghi câu hỏi đã đóng khi mới nhận lời hứa sẽ trả lời.

Một bản ghi gọn có thể là:

```text
Đã xác nhận:
Đã sửa trong hạng mục:
Ví dụ/kỳ vọng:
Còn chưa biết:
Bước nào bị chặn:
Nguồn/vai trò cần trả lời:
Bằng chứng cần thu:
Hoạt động có thể tiếp tục:
Quyết định đã có / đề xuất còn chờ:
Điều kiện xem lại:
```

## 10. Chuẩn bị thông tin đo thay vì chỉ chuẩn bị chức năng

Yêu cầu “đo thời gian chờ và sai cấp” cần nghĩa dữ liệu, không chỉ một trang báo cáo.

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã được xác minh.

Tử số:
  phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Cần nguồn giữ cấp đầu, dữ kiện tương ứng và lịch sử sau sửa. Báo riêng phiếu đủ điều kiện chưa rõ cấp; không tự coi họ đúng. Phiếu tiền sai/thiếu chứng từ nhưng bị chọn cấp là vi phạm cần báo riêng, không tùy tiện thêm vào mẫu số hoặc bỏ qua.

Nếu không có mẫu số đủ điều kiện, ghi chưa tính được theo tập quan sát; không báo 0% như bằng chứng không có lỗi.

Câu hỏi refinement: nguồn nào thực sự giữ cấp đầu sau khi công việc bị chuyển? Nếu chỉ có cấp hiện tại, không gọi chức năng đo lần đầu là đã đủ dữ liệu.

### Thời gian chờ

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Cần thống nhất mốc, định danh, ngày/múi giờ và nguồn xác nhận. Tách:

- Khoảng có đủ hai mốc.
- Tuổi chờ mở của phiếu xác nhận chưa bắt đầu tại mốc chốt.
- Mốc hoặc trạng thái bắt đầu chưa xác minh.
- Thời điểm mâu thuẫn cần đối soát.

Thiếu bản ghi bắt đầu không có nghĩa 0 hoặc chắc chắn đang chờ. Chờ của người nhận sai cấp không phải thời gian đến khi người có đúng thẩm quyền bắt đầu sau sửa; cần thêm mốc cho chỉ số sau.

Chưa có SLA nên không đặt số phút làm kết luận vi phạm. Phút chờ không tự là công sức lao động hoặc tiền tiết kiệm.

Những câu hỏi này có thể làm lộ công việc thu dữ liệu phải có từ đầu. Không để story báo cáo cho sau rồi phát hiện cấp đầu hoặc sự kiện bắt đầu đã không được lưu.


## 11. Thực hành: chuẩn bị refinement cho một story chưa đủ rõ

### 11.1. Gói đầu vào giả lập

Story nháp RB-01:

> Là người gửi, tôi muốn hệ thống tự chọn cấp duyệt và có báo cáo chờ để xử lý phiếu nhanh hơn.

Các ghi chú kèm theo:

| Mã | Ghi chú nháp |
|---|---|
| D1 | Số tiền chỉ cần lớn hơn 0 |
| D2 | Trưởng bộ phận duyệt đến 20 triệu, giám đốc duyệt trên 20 triệu |
| D3 | Lấy trạng thái chứng từ từ nguồn hiện tại; chưa có mô tả nguồn hay nghĩa trạng thái |
| D4 | Khi phản hồi cuối là cần bổ sung thì coi đã đúng, không cần xem công việc trước đó |
| D5 | Chỉ lưu cấp hiện tại; khi sửa thì báo cáo không cần nhớ cấp cũ |
| D6 | Nếu mốc bắt đầu trống thì chờ bằng 0 |
| D7 | Màn hình, API, công việc thực tế và quyền tra cứu chưa có ranh giới |
| D8 | Muốn nhóm đưa ước lượng ngay trong phiên, dù chưa rõ phần tích hợp |

Đây là ghi chú cố ý viết thiếu hoặc sai. Không phải quy tắc mới thay cho R1–R4.

Giả định có hai hạng mục liên quan:

- RB-02: tra căn cứ của một phiếu.
- RB-03: xem tỷ lệ sai cấp lần đầu và thời gian chờ của một tập.

Chưa có quyền truy cập, hợp đồng dữ liệu thật, cơ chế vận hành hoặc công sức được xác nhận.

### 11.2. Bộ dữ liệu dùng để tìm câu hỏi

Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Đây là dữ liệu học tập, không phải kết quả thực thi của một sản phẩm.

| Phiếu | Tiền, đồng | Chứng từ | Cấp/hành vi đã xác minh | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| Q01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| Q02 | 20.000.000 | Đủ | Trưởng bộ phận lần đầu; đã sửa sang giám đốc | 09:05 | 09:23 |
| Q03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| Q04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| Q05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| Q06 | 25.000.000 | Thiếu | Phản hồi cuối yêu cầu bổ sung; chưa có bằng chứng việc chọn cấp/công việc trước trả lại | — | — |
| Q07 | 20.000.000,5 | Đủ | Đã chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Tiền, chứng từ và cấp đầu của Q01–Q05 đã được xác minh. Chưa biết nguồn hệ thống sẽ cung cấp những trường đó qua giao diện nào.
- Cấp đầu Q05 rõ dù mốc bắt đầu chưa rõ.
- Q06 chưa đủ căn cứ nói đã hoặc chưa chọn cấp trước trả lại; không có vi phạm thứ tự được xác nhận chỉ từ phản hồi cuối.
- Q07 đã thực sự tạo công việc, không chỉ hiển thị nhãn.
- Chưa có mốc bắt đầu ở cấp đúng sau sửa Q02, phê duyệt cuối hoặc SLA.
- Dấu gạch không phải thời gian chờ bằng 0.
- Bộ dữ liệu không có cơ sở để suy rộng tỷ lệ toàn bộ vận hành hay tính lợi ích tiền.

### 11.3. Nhiệm vụ

Trước khi xem phần tự đối chiếu:

1. Viết mục đích phiên và kết quả muốn có cho RB-01–RB-03.
2. Phân loại D1–D8 thành sai quy tắc, sai định nghĩa, phạm vi chưa rõ hoặc thiếu bằng chứng.
3. Chuẩn bị gói đầu vào gọn với quy tắc, sơ đồ và ví dụ; không tự tạo danh sách chứng từ.
4. Lập sổ ít nhất sáu câu hỏi. Mỗi câu phải có hệ quả, nguồn có thể trả lời và bước cần biết trước.
5. Đề xuất những người/vai trò cần tham gia theo câu hỏi, không theo một danh sách chức danh cố định.
6. Tính chỉ số trên bộ dữ liệu và nêu phần chưa thể kết luận.
7. Chọn hoạt động có thể tiếp tục, hoạt động cần câu trả lời trước và phần còn có thể thương lượng dần.
8. Viết kết quả phiên ở dạng đề xuất, không giả vờ một cuộc họp đã diễn ra hoặc quyết định đã được phê duyệt.

## 12. Tự đối chiếu: sửa điều đã rõ, giữ câu hỏi đúng chỗ

### 12.1. Các ghi chú nháp

| Mã | Đối chiếu | Hành động |
|---|---|---|
| D1 | Thiếu tính nguyên và thứ tự kiểm tra | Sửa theo R1; dùng số 0, âm và phần lẻ |
| D2 | Sai điểm bằng 20 triệu | Sửa theo R3/R4; đúng ngưỡng là giám đốc khi đủ điều kiện |
| D3 | Chưa rõ nguồn và nghĩa dữ liệu | Không tự chọn một nguồn; lập câu hỏi và phép đối soát |
| D4 | Phản hồi cuối chưa đủ chứng minh R2 | Thêm điểm quan sát thứ tự và công việc |
| D5 | Không đáp ứng chỉ số cấp đầu | Giữ lịch sử hoặc nguồn có thể dựng lại; xác minh khả năng thực tế |
| D6 | Sai cách xử lý dữ liệu thiếu | Tách đã hoàn tất, đang mở xác nhận và chưa biết |
| D7 | Thiếu ranh giới | Chốt đầu vào, điểm kết thúc, kênh và quyền của từng hạng mục |
| D8 | Ép một con số khi phạm vi chưa chung | Làm rõ phần chặn, chọn phép thử hoặc ghi điều kiện trước sizing |

Không cần yêu cầu nghiệp vụ xác nhận lại mọi điều của R1–R4 chỉ vì ghi chú nháp viết sai. Cần sửa bản nháp về đúng căn cứ đã có. Nếu có một đề xuất thay quy tắc thật, đó là câu hỏi thay đổi riêng với thẩm quyền phù hợp, chưa xuất hiện ở đây.

### 12.2. Một mục đích phiên phù hợp

> Làm rõ RB-01 đến điểm tạo công việc và bằng chứng, sửa cách hiểu R1–R4, nhận diện nguồn/chuyển đổi còn thiếu, rồi xác định phạm vi có thể thử trước. Với RB-02/RB-03, làm rõ nhiệm vụ, quyền và dữ liệu cần có để chọn bước tiếp. Chưa cam kết lịch hoặc áp dụng thật trong phiên này.

Có thể chọn một phiên chỉ tập trung RB-01 nếu các mục báo cáo cần nguồn khác. Điều cần giữ là câu hỏi và kết quả, không phải số lượng hạng mục trong một phiên.

### 12.3. Ví dụ sổ câu hỏi có hệ quả

| Mã | Câu hỏi | Vì sao cần biết | Nguồn/vai trò cần xác nhận | Bằng chứng/bước tiếp |
|---|---|---|---|---|
| QG-01 | Kênh nào được nhận trong RB-01, điểm kết thúc là quyết định hay công việc thực tế? | Quyết định phạm vi và ca đầu-cuối | PO cùng người dùng và nhóm thực hiện | Thẻ phạm vi cùng sơ đồ luồng được làm rõ |
| QG-02 | Nguồn nào xác nhận đủ/thiếu và các mã có nghĩa gì? | Không thể chọn cấp từ một trạng thái chưa có căn cứ | Chủ dữ liệu/chuyên môn nghiệp vụ tương ứng | Từ điển, bản ghi mẫu và đối soát nguồn |
| QG-03 | Khi chưa xác minh được chứng từ, hợp đồng xử lý là gì? | Chưa có đáp án cho một trạng thái có thể đến | Vai trò có quyền làm rõ nghiệp vụ và nguồn | Quy tắc/giới hạn được xác nhận, ca tương ứng |
| QG-04 | Ở Q06, đã chọn cấp/tạo công việc trước trả lại chưa? | Chưa kết luận được R2 và điểm cần sửa | Nhóm giữ dấu vết/công việc | Đối soát theo mã phiếu/lần xử lý |
| QG-05 | Kết quả thô và công việc Q02 khác nhau từ bước nào? | Chọn cách sửa ngưỡng hay ánh xạ | Nhóm quyết định và tích hợp, BA hỗ trợ nghĩa dữ liệu | Đầu vào, phiên bản, kết quả và cấp thực tế |
| QG-06 | Nguồn có giữ cấp đầu sau sửa không, lấy thế nào? | RB-02/RB-03 cần lịch sử đúng nghĩa | Chủ dữ liệu và nhóm kỹ thuật | Mẫu truy xuất và dựng lại Q02 |
| QG-07 | Q05 đã bắt đầu chưa, nguồn nào xác nhận? | Không thể gán khoảng chờ hoặc tuổi mở | Nguồn vận hành/sự kiện | Bản ghi có định danh, thời điểm và mức xác minh |
| QG-08 | Ai được tra căn cứ và sửa tác động đã tạo? | Quyền và phạm vi nghiệm thu khác nhau | Vai trò có quyền theo cơ chế tổ chức | Phân công/phạm vi quyền được xác nhận |
| QG-09 | Những kiểm soát/môi trường nào cần để thử tác động mà không tạo việc thật? | Phép thử phải có ranh giới và bằng chứng | Nhóm thực hiện/vận hành liên quan | Kế hoạch thử cùng nguồn đối soát |

PO ở QG-01 tham gia quyết định phạm vi sản phẩm, không tự xác nhận mọi dữ kiện hoặc quyền tác nghiệp. BA có thể ghi và điều phối sổ, nhưng không trở thành nguồn sự thật cho mọi dòng.

QG-07 là câu hỏi về một phiếu trong dữ liệu học tập. Ngay cả khi đóng nó, vẫn phải xem nguồn tương lai có đủ dữ liệu không. Không từ việc tìm được một mốc suy ra mọi phiếu đã được quan sát đầy đủ.

Mỗi câu cần được gắn “cần biết trước bước nào” trong hồ sơ thực tế. Ví dụ, QG-02/QG-03 ảnh hưởng việc áp dụng từ nguồn thật; QG-04/QG-05 cần cho chẩn đoán phiên bản hiện có; QG-06/QG-07 ảnh hưởng phạm vi lịch sử/chỉ số. Không đặt cùng một hạn tùy ý cho tất cả.

### 12.4. Điều có thể tiếp tục và điều còn chặn

Có thể tiếp tục:

- Sửa mô tả và kỳ vọng theo R1–R4.
- Thiết kế các ca tiền, chứng từ và ngưỡng có đáp án.
- Tính chỉ số trên những phần dữ liệu đã xác minh, ghi giới hạn.
- Chuẩn bị phép đối soát Q02/Q06 và thử nguồn.
- Thảo luận cách chia RB-01 với những giả định được công bố.

Chưa có căn cứ để:

- Tự dùng “nguồn hiện tại” chưa rõ nghĩa làm dữ kiện chọn cấp.
- Chốt cách xử lý trạng thái chưa xác minh.
- Kết luận Q06 đã tuân thủ hoặc vi phạm thứ tự.
- Tuyên bố nguồn đã hỗ trợ đầy đủ lịch sử/chỉ số.
- Gán quyền xem mọi phiếu, quyền sửa công việc hoặc quyền áp dụng.
- Cam kết công sức/lịch của toàn bộ luồng khi phạm vi và tích hợp còn thiếu.

Một phép thử mô hình trên đầu vào chuẩn có thể được làm trước khi nguồn thật đã rõ, nếu ranh giới và môi trường phù hợp. Kết quả của nó chỉ trả lời quy tắc trên đầu vào đó, không đóng câu hỏi dữ liệu nguồn hoặc công việc thật.

Các lựa chọn bố cục báo cáo có thể trao đổi dần khi không làm đổi nghĩa chỉ số. Nhưng không được coi việc phân biệt dữ liệu thiếu với 0 là chi tiết giao diện có thể bỏ.

### 12.5. Chỉ số và giới hạn đúng

Tập mẫu số sai cấp gồm Q01–Q05, có năm phiếu hợp lệ, đủ chứng từ, cấp đầu đã xác minh. Q02 sai ở đúng 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  Q01 = 6 phút.
  Q02 = 18 phút.
  Q03 = 30 phút.

Trung bình = (6 + 18 + 30)/3 = 18 phút.
```

Q04 có tuổi chờ mở được xác nhận 40 phút tại mốc 10:00. Q05 chưa rõ bắt đầu, không gán 0 và không tự coi đang mở 30 phút. Q05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

Q06 thiếu chứng từ, Q07 tiền không nguyên không thuộc mẫu số này. Q07 có vi phạm R1 được xác nhận; Q06 còn thiếu bằng chứng về R2. Không gọi cả hai là lỗi sai cấp mới hoặc làm chúng biến mất khỏi báo cáo chất lượng.

Giữ lỗi lần đầu Q02 dù đã sửa. Khoảng 18 phút của Q02 thuộc người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu sau sửa. Chưa đủ dữ liệu cho chỉ số sau, phê duyệt cuối, SLA, lợi ích tiền hoặc mức cải thiện trước/sau.

### 12.6. Bản ghi kết quả phiên ở đúng mức

Vì đề không có một cuộc họp thực tế, dưới đây là **mẫu kết quả đề nghị**, không phải biên bản đã được các bên đồng ý:

> **Đã có căn cứ để sửa:** bản nháp về tính nguyên, dấu ngưỡng, bằng chứng thứ tự và dữ liệu thiếu.  
> **Phạm vi cần làm rõ:** kênh nhận, điểm kết thúc, quyền tra cứu và phần nguồn thật.  
> **Cần xác minh:** nguồn chứng từ, hành vi trước trả lại của Q06, dữ liệu/ánh xạ Q02 và lịch sử cấp đầu.  
> **Có thể tiếp tục:** ví dụ có đáp án, mô hình quy tắc và phép đối soát giới hạn với điều kiện thử rõ.  
> **Chưa chốt:** sizing toàn luồng, lịch, cách xử lý trạng thái chưa biết và áp dụng thật.  
> **Bước tiếp đề nghị:** gắn câu hỏi vào nguồn có thể trả lời, thu đúng bằng chứng rồi cập nhật phạm vi và ca trước quyết định đang bị phụ thuộc.

Một kết quả như vậy rõ hơn “story chưa ready” mà không có lý do, hoặc “đã refinement xong” dù các giả định quan trọng chưa được nhìn thấy.


## 13. Hai ví dụ độc lập về câu hỏi phải chuẩn bị trước

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện thành công đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng. Không coi bản gửi lại là yêu cầu mới để ra 700.000 đồng.

Trong refinement, cần phân biệt yêu cầu nghiệp vụ, lần truyền, phản hồi và bút toán. Những câu hỏi còn thiếu có thể là:

- Khóa nào nhận diện cùng yêu cầu và có được giữ khi gửi lại không?
- Nơi nào xác nhận đã tạo khoản hoàn?
- Khi không biết lần trước đã thực hiện chưa, nguồn nào có thể đối soát?
- Ai có quyền xử lý tác động sai, nếu được xác nhận?

Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Cũng không kết luận đã hoàn thừa chỉ từ ba bản nhận. Khóa và hợp đồng xử lý phải được xác nhận; bài không đặt chính sách hoàn hoặc quyền hủy/bù giao dịch.

Nếu một story chỉ có ca gửi lần đầu, những câu hỏi trên cho thấy phần chưa biết của nhiệm vụ đang nhận. Không để kiểm soát cần thiết sang một story tương lai trong khi phiên bản đầu vẫn có thể tạo khoản hoàn lặp.

### API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện.

Gói refinement cần làm rõ nghĩa của hai thời điểm sự kiện/nhận, phạm vi cặp khóa, quy tắc thứ tự và nguồn đối soát thiếu. Không mặc định bản nhận sau cùng là sự kiện nghiệp vụ mới nhất. Không có bản ghi chưa chứng minh hoạt động chưa xảy ra.

Cùng mã sự kiện của vận đơn khác không tự là bản trùng. Nếu story có thông báo khách hàng, phải quan sát nơi tạo thông báo; lọc một bản nhận chưa tự chứng minh không gửi thông báo hai lần.

Chưa có hợp đồng trạng thái, thời hạn chờ hoặc chính sách giao hàng thì ghi câu hỏi cần làm rõ, không tự thêm đáp án để mọi ca đều có ô kỳ vọng. Có thể vẫn thiết kế phép thử giữ/đối soát cặp khóa với ranh giới rõ.

Hai ví dụ này độc lập với duyệt phiếu và với nhau. Không cộng số giao dịch, sự kiện hoặc tiền của chúng vào các chỉ số của bộ Q01–Q07.

## 14. Rà gói chuẩn bị và theo dõi việc còn mở

Trước phiên, có thể kiểm tra:

- Đã biết phiên cần trả lời hoặc quyết định gì chưa?
- Nhu cầu, phạm vi và điểm kết thúc có cùng nghĩa với các bên không?
- Điều đã xác nhận, giả định và đề xuất có được phân biệt không?
- Có ví dụ thường, biên và ngoại lệ của nghĩa vụ đang nhận không?
- Câu hỏi thiếu có hệ quả, nguồn trả lời và bước phụ thuộc không?
- Có đúng người mang dữ kiện/chuyên môn thay vì chỉ đủ chức danh không?
- Dữ liệu, mô hình và kết quả cũ có được gắn phiên bản, nguồn và giới hạn không?

Sau phiên, kiểm tra hạng mục đã được cập nhật ở nguồn chung, câu hỏi được đóng có căn cứ và phần còn mở không bị coi là đã đạt. Nếu câu trả lời làm đổi phạm vi, ca hoặc thứ tự, cập nhật những liên kết đó; không chỉ thêm một bình luận rời mà giữ mô tả cũ.

Nếu một phần chưa rõ không còn áp dụng vì phạm vi đổi, ghi lý do. Nếu chỉ có người hứa cung cấp dữ liệu, giữ trạng thái đang chờ. Nếu kết quả phép thử bác bỏ giả định, sửa hạng mục thay vì chọn lại ca để làm kết quả thuận lợi.

Giá trị của chuẩn bị refinement nằm ở việc làm cho nhóm thấy rõ điều cần xây, cách biết nó đúng và thông tin nào vẫn có thể làm thay đổi lựa chọn. Một phiên tốt không cần làm mọi chi tiết chắc chắn; cần làm rõ đủ cho bước tiếp và không che những khoảng trống có thể khiến kết quả sai.
