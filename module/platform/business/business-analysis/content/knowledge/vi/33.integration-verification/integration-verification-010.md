# Đối soát số lượng, giá trị và trạng thái theo khóa giao dịch

## 1. Mục tiêu của bài học

Hai hệ thống cùng có 100 giao dịch không có nghĩa chúng giữ đúng cùng 100 giao dịch. Hai tổng tiền bằng nhau vẫn có thể gồm một khoản ghi thừa và một khoản thiếu triệt tiêu nhau. Cùng mã giao dịch và cùng tiền cũng chưa đủ nếu một bên báo đang xử lý, bên kia đã kết thúc, hoặc cả hai đều chọn sai cấp duyệt theo nguồn nghiệp vụ.

Đối soát theo khóa giao dịch giúp BA và nhóm tích hợp trả lời ba câu hỏi riêng: **có đủ đúng đối tượng không, giá trị của từng đối tượng có khớp không, trạng thái có cùng nghĩa và cùng phạm vi thời điểm không**. Kết quả còn cần phân biệt lệch dữ liệu với lỗi nghiệp vụ, độ trễ, dữ liệu chưa rõ và tác động lặp.

Sau bài này, người học có thể:

- Chốt phạm vi, mức chi tiết của một dòng, khóa và thời điểm cắt trước khi so số liệu.
- Phân biệt lần nhận, ý định giao dịch, tác động thực và lịch sử trạng thái.
- Kiểm tra dữ liệu thiếu/trùng/không hợp lệ trước khi ghép hai phía.
- So khớp hai chiều theo khóa rồi tổng hợp số lượng, giá trị và trạng thái với phần chưa biết rõ ràng.
- Đọc/viết SQL minh họa, nhận ra phép join nhân dòng, tổng bị triệt tiêu và cách dùng NULL sai.
- Áp dụng các ca phiếu, hoàn tiền và sự kiện giao hàng, giữ Fit-Gap và nhà cung cấp độc lập.
- Lập hồ sơ chênh lệch, cách đối soát lại và trách nhiệm xử lý mà không tự phát lại tác động.

Mọi tên bảng, mã, mốc, cách ánh xạ, trạng thái và dữ liệu bổ sung trong bài là **giả lập hoặc đề xuất**. Chúng không mô tả cơ sở dữ liệu thực của một tổ chức. Dữ kiện/quy tắc nguồn được nêu ngay tại từng ca; các bộ dữ liệu độc lập không cộng chung.

## 2. Chốt “một giao dịch” trước khi đếm

### 2.1. Một dòng đại diện cho điều gì?

Mức chi tiết của một dòng, thường gọi là grain, là điểm xuất phát của đối soát. Với cùng đơn hàng, có thể có một dòng đơn, hai ý định hoàn tiền, ba lần nhận yêu cầu và hai giao dịch tiền đã hoàn. Đếm chúng như cùng một đối tượng sẽ tạo chênh lệch giả hoặc che tác động lặp.

| Mức chi tiết đề xuất | Một dòng đại diện cho | Câu hỏi có thể trả lời |
|---|---|---|
| Đối tượng nghiệp vụ | một phiếu/đơn/vận đơn | có đủ đối tượng trong phạm vi không? |
| Ý định thao tác | một lần nộp/hoàn theo hợp đồng | cùng thao tác có bị thực hiện nhiều lần không? |
| Lần truyền/nhận | một bản gửi/lần nhận API | gửi lại, nhận trùng hoặc lỗi truyền xảy ra ở đâu? |
| Tác động thực | một tác vụ/giao dịch tiền/kết quả ghi | đã tạo tác động nào, có thừa/thiếu không? |
| Sự kiện duy nhất | một cặp vận đơn–sự kiện | sự kiện nào đã có ở mỗi phía? |
| Lịch sử | một lần đổi dữ kiện/trạng thái | trạng thái nào đúng ở thời điểm cắt, cấp đầu là gì? |

Không phải bảng nào nhiều dòng cùng mã cũng sai. Có thể đó là lịch sử hoặc nhiều khoản thành phần hợp lệ. Phải biết grain rồi mới quyết định trùng. Ngược lại, `COUNT(DISTINCT intentId)` có thể bằng nhau dù một ý định tạo hai khoản tiền thật; nó không thay việc đếm tác động.

### 2.2. Khóa cần đúng phạm vi và nối được hai bên

| Khóa giả lập | Vai trò | Giới hạn |
|---|---|---|
| caseId/orderId | đối tượng cha | chưa phân biệt các lần nộp hoặc hoàn khác nhau |
| intentId | cùng ý định theo hợp đồng | phải biết bên sinh, phạm vi, nội dung, hiệu lực |
| operationId | lần xử lý được theo dõi | không tự thay khóa tác động hoặc bảo đảm chống lặp |
| taskId/paymentTxnId | tác động thực ở đích | cần ánh xạ về ý định/đối tượng |
| requestId/traceId | lần truyền/xử lý để tìm bằng chứng | retry có thể có nhiều mã này cho cùng ý định |
| (waybillId, eventId) | sự kiện giao hàng trong ca của bài | cùng eventId ở vận đơn khác không tự là trùng |

Nếu khóa chỉ duy nhất trong từng hệ thống/đơn vị, dùng khóa ghép hoặc bảng ánh xạ có nguồn rõ. Không ghép theo mỗi số tiền, tên khách hoặc thời gian gần nhau rồi coi chắc cùng giao dịch. Hai giao dịch hợp lệ có thể cùng tiền/cùng thời điểm; một mã ở hai miền khác nhau có thể trùng chữ nhưng khác đối tượng.

Đừng bỏ số 0 đầu, đổi hoa/thường, cắt ký tự hoặc trim theo thói quen khi hợp đồng chưa cho phép: có thể làm hai khóa khác thành một. Nếu cần chuẩn hóa biểu diễn, giữ raw, quy tắc/phiên bản và phát hiện va chạm sau chuẩn hóa. Khóa NULL/rỗng cần đưa vào nhóm không liên kết được; không gán mọi NULL thành UNKNOWN rồi ghép chúng với nhau.

### 2.3. Khớp hai bên khác đúng nghiệp vụ

Hai bên cùng ghi 20000000/FULL vào trưởng bộ phận là khớp dữ liệu với nhau nhưng sai nguồn: từ 20 triệu phải giám đốc. Hai bên cùng thiếu E2 cũng có thể khớp mà chưa đủ sự kiện kỳ vọng. Vì vậy cần hai lớp kiểm tra:

1. Đối chiếu dữ liệu/trạng thái giữa các bên theo cùng khóa/phạm vi.
2. Đối chiếu với quy tắc, tập kỳ vọng và kết quả nghiệp vụ đúng có nguồn độc lập.

Một bên được gọi là “nguồn” trong bảng so sánh không mặc nhiên đúng mọi trường. Xác định nguồn chịu trách nhiệm cho khóa, tiền, kết quả chứng từ, cấp thực và trạng thái; giải quyết mâu thuẫn bằng bằng chứng phù hợp, không luôn ghi đè bên đích theo bên nguồn.

## 3. Cố định phạm vi và thời điểm cắt

### 3.1. Thẻ lần đối soát

Mẫu **đề xuất**:

| Mục | Nội dung cần ghi |
|---|---|
| Mã/bản lần đối soát | liên kết tập trích, truy vấn và kết quả |
| Mục tiêu | đếm ý định, xác minh tác động hay đối chiếu trạng thái? |
| Hệ thống/nguồn | bảng/API/báo cáo, người chịu trách nhiệm và giới hạn |
| Phạm vi | loại giao dịch, đơn vị, kênh, tiền tệ và trạng thái nào |
| Grain/khóa | một dòng là gì; ánh xạ/phiên bản nào |
| Khoảng nghiệp vụ | sự kiện nào quyết định đưa vào tập, mốc đầu/cuối |
| Thời điểm biết dữ liệu | trích lúc nào, dữ liệu phản ánh tới đâu, lịch sử nào được dùng |
| Cách xử lý đến muộn | chờ/đối soát bổ sung theo điều kiện được chốt |
| Quy tắc tiền/trạng thái | đơn vị, thang đo, hiệu lực, raw → canonical |
| Chất lượng dữ liệu | thiếu khóa, trùng, thiếu tiền/trạng thái, phần loại/tách |
| Tiêu chí kết luận | khớp ở mức nào, phần chưa biết và người xử lý |

Ví dụ giả lập: đối soát cohort ý định được tiếp nhận trong khoảng [00:00, 24:00) của một ngày/múi giờ; so kết quả của cùng cohort ở mốc báo cáo t. Cách chọn này khác với lấy giao dịch hoàn tất trong ngày ở cả hai bên. Chọn quy tắc theo mục tiêu và ghi rõ; không trộn hai cách rồi gọi chênh lệch là mất giao dịch.

Khoảng đầu đóng/cuối mở giúp diễn đạt biên không chồng nhau nếu dùng các ngày liên tiếp; đây là đề xuất cho ví dụ, không bắt buộc mọi hệ thống có cùng mốc. Múi giờ và loại thời gian phải thống nhất trước khi lọc.

### 3.2. Thời gian nghiệp vụ, nhận và cập nhật khác nhau

Một sự kiện có thể xảy ra ở nguồn trước mốc cắt nhưng tới đích sau mốc cắt. Một tác vụ có thể đã tồn tại, còn bản sao báo cáo chưa phản ánh. Một lần trích hôm nay cũng có thể chỉ có trạng thái hiện tại, không có trạng thái tại mốc hôm qua.

Cần biết các mốc: xảy ra nghiệp vụ, nhận tại mỗi bên, ghi trạng thái và trích dữ liệu. Nếu muốn trạng thái “as of t”, phải có lịch sử/snapshot đủ nghĩa hoặc nguồn hỗ trợ; không dùng trạng thái hiện tại rồi tự gọi đó là quá khứ. “Lấy bản nhận cuối” cũng chưa chắc là trạng thái nghiệp vụ mới nhất khi thông điệp sai thứ tự.

Nếu không lấy snapshot đồng thời hoặc nhất quán phù hợp được, ghi sai lệch mốc và giới hạn; có thể dùng một cohort/mốc ổn định và đối soát bổ sung theo cơ chế đã chốt. Không hứa mọi hệ thống luôn trích đúng cùng một thời điểm nếu không có khả năng đó.

### 3.3. Không làm mất bên còn thiếu bằng bộ lọc

Muốn tìm ý định nguồn chưa có đích thì phải giữ chúng trong tập nguồn. Nếu lọc cả hai bên chỉ còn “đã hoàn tất”, một ý định đang chờ ở đích có thể biến thành “không có” hoặc bị loại khỏi câu hỏi cần kiểm chứng. Chọn trạng thái theo mục tiêu và báo rõ tập nào.

Tương tự, join xong rồi đặt `WHERE target.status = 'SUCCEEDED'` có thể loại các dòng không có đích. Hãy lọc phạm vi nguồn/đích có chủ ý trước ghép hoặc dùng điều kiện đúng mục tiêu, rồi giữ nhóm only-source/only-target trong kết quả. Không chỉ dùng INNER JOIN nếu cần đối soát đầy đủ hai chiều.

## 4. Chuẩn hóa có kiểm soát và kiểm tra chất lượng

### 4.1. Kiểm tra tiền trước diễn giải điều kiện sau

Theo quy tắc nguồn của ca phiếu: trước tiên số tiền phải là số nguyên dương, đơn vị đồng. Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước cấp. Đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Vì vậy 0, âm, số thập phân không phải số nguyên đồng hoặc giá trị không đọc được không được đưa thẳng vào nhánh chọn cấp. Không ép/làm tròn 1.5 thành 2 hoặc NULL thành 0 để qua kiểm tra. Với tiền hợp lệ nhưng chứng từ chưa rõ, không mặc định đủ.

SQL/báo cáo cần phân biệt raw không hợp lệ với giá trị đã chuẩn hóa đúng nguồn. Kiểu bigint trong ví dụ chỉ là lựa chọn lưu số nguyên, chưa tự chứng minh raw đã đúng trước khi ép kiểu. Việc parse, giới hạn miền giá trị và lỗi tràn cần được thiết kế theo dữ liệu thật.

Các khoản hoàn 300000/200000 trong ca riêng cũng là số nguyên dương. Nếu báo cáo kế toán khác cần biểu diễn chiều tiền bằng dấu hoặc bút toán đảo, đó là quy ước riêng phải được xác nhận; không dùng nó để sửa quy tắc nhập phiếu số nguyên dương. Không cộng các tiền tệ khác nhau thành một tổng nếu chưa có mục tiêu/quy tắc quy đổi có nguồn.

### 4.2. Trạng thái phải có nghĩa tương đương

| Raw giả lập | Ánh xạ có thể xem xét | Bằng chứng cần có |
|---|---|---|
| API_ACCEPTED | đã nhận để xử lý | hợp đồng xác nhận mức tiếp nhận |
| QUEUED | đang chờ bước xử lý cụ thể | hàng đợi nào, chưa hoàn tất gì |
| SUCCESS | chưa ánh xạ chỉ từ tên | thành công của lời gọi, bước hay toàn nghiệp vụ? |
| tác vụ đã ghi đúng cấp | ROUTED ở phạm vi định tuyến | tác vụ/cấp thực và liên kết theo hợp đồng |
| có tệp tải lên | trạng thái tệp | chưa đủ ánh xạ FULL |
| FULL | chứng từ đã xác minh đủ | nguồn/danh mục/bản cho đúng bộ dữ kiện |

Ánh xạ raw → canonical cần giữ nguồn và phiên bản. Giá trị chưa biết/không ánh xạ được phải là nhóm thiếu nghĩa, không gộp vào thành công hoặc thất bại. Hai bên cùng NULL trạng thái chưa đủ gọi khớp nghiệp vụ; nó là thiếu dữ liệu cả hai.

Một API 2xx ở mỗi lần nhận khác trạng thái tác động cuối. Một tác vụ được định tuyến khác phiếu được duyệt. Một khoản hoàn đang xử lý khác khoản hoàn đã xác nhận. Đối chiếu cùng tầng và giữ trạng thái mỗi tầng khi câu hỏi cần.

### 4.3. Những kiểm tra cần làm trước join

- Đếm dòng raw và dòng trong phạm vi theo từng bên; giải thích phần ngoài phạm vi.
- Tìm khóa NULL/rỗng/sai miền hoặc không nối được ánh xạ.
- Kiểm tra số dòng trên mỗi khóa tại grain đã chọn; phân biệt lịch sử, receipt và tác động lặp.
- Kiểm tra tiền thiếu/không hợp lệ/khác tiền tệ/đơn vị; đừng chỉ SUM phần còn đọc được.
- Kiểm tra trạng thái chưa ánh xạ, mốc/phiên bản thiếu và mức độ bao phủ nguồn.
- Giữ danh sách vấn đề và phần chưa so được thay vì xóa chúng để tập đầu vào “sạch” mà không dấu vết.

Nếu một bên có hai dòng và bên kia ba dòng cho cùng khóa, join trực tiếp có thể tạo sáu cặp. Số tiền sau join sẽ bị nhân mà không có thêm giao dịch thật. Phải đưa từng phía về grain phù hợp **theo quy tắc có nguồn** hoặc tách nhóm không đủ điều kiện so. Không dùng DISTINCT cuối truy vấn để chữa một cách mù.

`SUM(DISTINCT amount)` đặc biệt nguy hiểm: hai giao dịch hợp lệ khác nhau cùng tiền sẽ bị gộp. Chọn bản mới bằng MAX(status), MAX(receivedAt) hoặc lấy dòng bất kỳ cũng có thể bỏ lịch sử/xung đột. Nếu chọn trạng thái tại mốc cắt, cần thứ tự/phiên bản có nghĩa và cách xử lý trường hợp không xác định được duy nhất.

## 5. So theo khóa trước khi tổng hợp

### 5.1. Các chiều chênh lệch độc lập

| Chiều kiểm tra | Nhóm kết quả |
|---|---|
| Hiện diện | có ở cả hai; chỉ nguồn; chỉ đích; chưa liên kết được |
| Grain/chất lượng | đúng một dòng theo mục tiêu; lịch sử cần chọn; trùng; xung đột |
| Giá trị | khớp; khác; thiếu/không hợp lệ; không cùng đơn vị |
| Trạng thái | tương đương; khác; chưa biết/chưa ánh xạ; không cùng mốc |
| Quy tắc/kỳ vọng | hai bên khớp và đúng; khớp nhưng cùng sai; chưa đủ nguồn |

Một khóa có thể vừa lệch tiền vừa lệch trạng thái. Nếu dùng một nhãn chính để phân công, vẫn giữ các cờ độc lập; không để CASE chọn nhãn đầu làm mất lỗi thứ hai. Không trộn các nhóm chất lượng chưa so được vào “khớp” hoặc “không khớp” như đã đủ thông tin.

Trong tập sạch mỗi bên một dòng/khóa và cùng phạm vi, có thể kiểm tra các đẳng thức số lượng:

```text
Số khóa nguồn = số khóa chung + số khóa chỉ nguồn
Số khóa đích = số khóa chung + số khóa chỉ đích
Hợp khóa = số khóa chung + chỉ nguồn + chỉ đích
```

Đây là kiểm tra tính nhất quán của tập kết quả, chưa chứng minh raw đầy đủ hoặc nghiệp vụ đúng. Nếu có khóa không hợp lệ/trùng chưa giải quyết, báo chúng riêng; các đẳng thức áp dụng cho phần đủ điều kiện đã nêu.

### 5.2. Ví dụ tổng bằng nhau nhưng từng khóa sai

Dữ liệu giả lập độc lập, cùng tiền tệ và trạng thái đã hoàn tất:

| Khóa | Nguồn | Đích | Đích − nguồn |
|---|---|---|---|
| Y1 | 300000 | 200000 | −100000 |
| Y2 | 200000 | 300000 | +100000 |
| Tổng | 500000 | 500000 | 0 |

Số lượng đều 2, tổng đều 500000, nhưng cả hai khóa lệch giá trị. Vì vậy báo số khóa lệch, chi tiết giá trị hai phía, tổng chênh có dấu và, khi phù hợp, tổng trị tuyệt đối chênh. Trong ví dụ, tổng trị tuyệt đối trên hai khóa chung là 200000; đó là đại lượng phát hiện lệch, không tự là thiệt hại tiền thật.

Một ví dụ khác: nguồn có Z1, đích có Z2, cùng tiền và trạng thái. Số lượng/tổng vẫn bằng nhưng không phải cùng giao dịch. Không ghép Z1 với Z2 bằng số tiền để làm báo cáo khớp.

### 5.3. Tổng tiền phải nói đang tổng cái gì

Phân biệt tổng giá trị khai báo, giá trị đủ điều kiện, giá trị đã định tuyến, giá trị hoàn thành và giá trị đang chờ. Một tổng trên mọi trạng thái có thể hữu ích để kiểm tra dữ liệu, nhưng không được gọi là “tiền đã thực hiện” nếu gồm PENDING.

Ở các nhóm thiếu đối ứng, tổng giá trị một phía giúp xác định phần cần xem. Giá trị thiếu không phải 0; tổng phần đã biết phải đi cùng số dòng thiếu/không hợp lệ. Không dùng chênh tổng bằng 0 làm điều kiện duy nhất đóng đối soát.

## 6. Ví dụ SQL: so đủ hai chiều trên tập cùng grain

### 6.1. Dữ liệu và expected trước khi viết truy vấn

Bộ dữ liệu dưới đây hoàn toàn giả lập, độc lập với ca hoàn tiền. Một dòng là một giao dịch theo txn_key tại cùng mốc/phạm vi đã chốt. Hai phía đã được xác nhận cùng đơn vị VND, cùng nghĩa SUCCEEDED/PENDING và tối đa một dòng hợp lệ cho mỗi khóa. amount_vnd là **giá trị khai báo của giao dịch**, chưa tự là tiền đã thực hiện nếu còn PENDING.

| Khóa | Nguồn: tiền | Nguồn: trạng thái | Đích: tiền | Đích: trạng thái |
|---|---|---|---|---|
| X1 | 100000 | SUCCEEDED | 100000 | SUCCEEDED |
| X2 | 200000 | SUCCEEDED | 250000 | SUCCEEDED |
| X3 | 300000 | SUCCEEDED | 300000 | PENDING |
| X4 | 400000 | SUCCEEDED | không có | không có |
| X5 | không có | không có | 500000 | SUCCEEDED |

Expected của phần so dữ liệu:

- X1 khớp giá trị/trạng thái trong phạm vi này.
- X2 lệch giá trị +50000 theo chiều đích − nguồn.
- X3 cùng tiền nhưng lệch trạng thái; chưa kết luận nguyên nhân hoặc bên nào đúng nếu chưa có bằng chứng nghiệp vụ.
- X4 chỉ nguồn, X5 chỉ đích. Chưa tự gọi chúng là mất/ghi thừa thật trước khi xác minh phạm vi/mốc và tác động.
- Nguồn 4 khóa, đích 4 khóa, chung 3, hợp 5. Cùng số lượng nhưng chưa khớp tập khóa.

### 6.2. Truy vấn minh họa PostgreSQL

Ví dụ dùng dữ liệu VALUES tự chứa, chỉ đọc và không ghi dữ liệu. Đây là mẫu để học, chưa được chạy trên cơ sở dữ liệu dự án. Khi áp dụng phải thay tập đầu vào bằng snapshot/phạm vi và phép ánh xạ đã được kiểm chứng, đồng thời xử lý dữ liệu không đủ điều kiện trước.

```sql
WITH source_rows (txn_key, amount_vnd, business_status) AS (
    VALUES
        ('X1'::text, 100000::bigint, 'SUCCEEDED'::text),
        ('X2',       200000,         'SUCCEEDED'),
        ('X3',       300000,         'SUCCEEDED'),
        ('X4',       400000,         'SUCCEEDED')
),
target_rows (txn_key, amount_vnd, business_status) AS (
    VALUES
        ('X1'::text, 100000::bigint, 'SUCCEEDED'::text),
        ('X2',       250000,         'SUCCEEDED'),
        ('X3',       300000,         'PENDING'),
        ('X5',       500000,         'SUCCEEDED')
),
paired AS (
    SELECT
        COALESCE(s.txn_key, t.txn_key) AS txn_key,
        s.txn_key IS NOT NULL AS source_present,
        t.txn_key IS NOT NULL AS target_present,
        s.amount_vnd AS source_amount,
        t.amount_vnd AS target_amount,
        s.business_status AS source_status,
        t.business_status AS target_status
    FROM source_rows s
    FULL OUTER JOIN target_rows t
        ON s.txn_key = t.txn_key
),
checked AS (
    SELECT
        *,
        (
            (source_present AND (
                source_amount IS NULL OR source_status IS NULL
                OR source_status NOT IN ('SUCCEEDED', 'PENDING')
            ))
            OR
            (target_present AND (
                target_amount IS NULL OR target_status IS NULL
                OR target_status NOT IN ('SUCCEEDED', 'PENDING')
            ))
        ) AS field_issue,
        CASE
            WHEN source_present AND target_present
                 AND source_amount IS NOT NULL
                 AND target_amount IS NOT NULL
            THEN source_amount IS DISTINCT FROM target_amount
            ELSE false
        END AS amount_diff,
        CASE
            WHEN source_present AND target_present
                 AND source_status IN ('SUCCEEDED', 'PENDING')
                 AND target_status IN ('SUCCEEDED', 'PENDING')
            THEN source_status IS DISTINCT FROM target_status
            ELSE false
        END AS status_diff
    FROM paired
)
SELECT
    *,
    CASE
        WHEN source_present AND target_present
             AND source_amount IS NOT NULL
             AND target_amount IS NOT NULL
        THEN target_amount - source_amount
        ELSE NULL
    END AS delta_on_common_key,
    CASE
        WHEN NOT source_present THEN 'ONLY_TARGET'
        WHEN NOT target_present THEN 'ONLY_SOURCE'
        WHEN field_issue THEN 'INCOMPLETE_OR_UNMAPPED'
        WHEN amount_diff AND status_diff THEN 'AMOUNT_AND_STATUS_DIFF'
        WHEN amount_diff THEN 'AMOUNT_DIFF'
        WHEN status_diff THEN 'STATUS_DIFF'
        ELSE 'MATCHED_IN_SCOPE'
    END AS primary_result
FROM checked
ORDER BY txn_key;
```

FULL OUTER JOIN giữ cả dòng không có đối ứng ở mỗi phía, còn join trên khóa không duy nhất có thể tạo nhiều cặp cho cùng khóa. Đây là lý do điều kiện grain/duy nhất phải được kiểm tra trước. Xem [tài liệu PostgreSQL về joined tables](https://www.postgresql.org/docs/current/queries-table-expressions.html#QUERIES-JOIN).

COALESCE ở đây chỉ chọn khóa hiển thị từ hai khóa hợp lệ không NULL; nó không ghép các khóa NULL hoặc bù tiền thiếu. source_present/target_present được xác định từ khóa đầu vào đã hợp lệ. Nếu thay dữ liệu bằng bảng có khóa NULL mà chưa tách, giả định này không còn đúng.

IS DISTINCT FROM là phép so sánh có quy tắc xử lý NULL rõ trong PostgreSQL, nhưng hai NULL không tự có nghĩa nghiệp vụ là đầy đủ/khớp. Mẫu vẫn có field_issue và chỉ so trường đã đủ điều kiện. Tham khảo [các phép so sánh của PostgreSQL](https://www.postgresql.org/docs/current/functions-comparison.html).

Mẫu chưa thay kiểm tra số nguyên dương/đơn vị/miền giá trị: các số trong VALUES đã được thiết kế hợp lệ. Với dữ liệu thật, phải có bước chất lượng tương ứng. Với canonical enum có UNKNOWN, không chỉ thêm nó vào danh sách rồi coi UNKNOWN = UNKNOWN là đã khớp kết quả nghiệp vụ; phải định nghĩa nhóm chưa xác minh.

### 6.3. Kết quả dự kiến và các tổng khác nghĩa

| Khóa | Nhãn chính dự kiến | Cờ lệch tiền | Cờ lệch trạng thái | Delta trên khóa chung |
|---|---|---|---|---|
| X1 | MATCHED_IN_SCOPE | false | false | 0 |
| X2 | AMOUNT_DIFF | true | false | 50000 |
| X3 | STATUS_DIFF | false | true | 0 |
| X4 | ONLY_SOURCE | false | false | NULL, chưa có giá trị đích |
| X5 | ONLY_TARGET | false | false | NULL, chưa có giá trị nguồn |

false ở cờ lệch của dòng thiếu đối ứng không có nghĩa trường đã khớp; nó chưa được so, và nhãn hiện diện/các trường gốc giữ lý do. NULL ở delta không được tự đổi thành 0 rồi báo hai dòng đó không lệch.

Các phép tính dự kiến:

```text
Nguồn: 4 dòng/khóa, tổng giá trị khai báo 1000000
Đích:  4 dòng/khóa, tổng giá trị khai báo 1150000
Chênh tổng khai báo đích − nguồn: +150000
Khóa chung: 3; chỉ nguồn: 1; chỉ đích: 1; hợp: 5
Khớp đầy đủ trong phạm vi: 1 khóa (X1)
Lệch tiền trên khóa chung: 1 (X2)
Lệch trạng thái trên khóa chung: 1 (X3)
```

Nếu đang so **giá trị khai báo**, chênh tổng có thể giải thích từ các nhóm: +50000 trên X2, −400000 do X4 chỉ nguồn, +500000 do X5 chỉ đích, tổng +150000. Đây là phân rã chênh của hai tập, không phải tự kết luận số tiền thiệt hại hoặc mỗi khóa một lỗi thực thi.

Nếu chỉ tổng SUCCEEDED theo trạng thái trong bộ dữ liệu: nguồn 1000000; đích 100000 + 250000 + 500000 = 850000. Phần PENDING ở đích là 300000. Không gọi 1150000 là tiền đã thành công, không cộng 300000 chờ vào thành công và không dùng chênh −150000 của tập SUCCEEDED lẫn với chênh +150000 của tổng khai báo.

Đối chiếu trạng thái X3 cần nguồn/mốc và cơ chế thực thi: có thể đích chậm, nguồn báo sai hoặc lỗi xử lý. Bảng so chỉ phát hiện khác nhau, chưa xác định nguyên nhân. X1 cũng chỉ khớp trong phạm vi/nguồn đã định, chưa chứng nhận mọi quy tắc nghiệp vụ khác.

### 6.4. Đừng để aggregate che dữ liệu thiếu

Trong PostgreSQL, COUNT(*) đếm dòng, COUNT(cột) đếm giá trị không NULL và nhiều aggregate bỏ qua NULL; SUM trên tập không có dòng không tự trả 0. Cần hiểu các quy tắc này khi diễn giải kết quả. Xem [tài liệu aggregate functions](https://www.postgresql.org/docs/current/functions-aggregate.html).

Báo cáo tổng hợp nên kèm số dòng/khóa trong phạm vi, số giá trị thiếu/không hợp lệ, số trạng thái chưa ánh xạ và phần chưa so được. Có thể hiển thị tổng rỗng thành 0 để đọc báo cáo nếu đã phân biệt “không có dòng” với “có dòng nhưng thiếu tiền”; không COALESCE mọi tiền NULL thành 0 ở bước đối soát.

Các nhóm trùng/không liên kết được phải có số raw và danh sách riêng. Khi một khóa vừa lệch tiền vừa lệch trạng thái, hai cờ đều cần được đếm dù nhãn chính chỉ một. Phải nói rõ đếm khóa, dòng hay số issue: một khóa có hai issue không phải hai giao dịch.

## 7. Ca hoàn tiền: đối soát lần nhận, ý định và tác động

### 7.1. Bộ dữ kiện nguồn và trường hợp đúng

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Đặt mã giả lập O900, R1/R2. Cả hai khoản là số nguyên dương. Dữ liệu đúng có thể gồm:

| Mức | Các dòng/đối tượng giả lập | Số lượng |
|---|---|---|
| Ý định | R1: 300000; R2: 200000 | 2 |
| Lần nhận | L1→R1; L2→R2; L3→R2 cùng nội dung | 3 |
| Tác động tiền đã xác nhận | T1→R1: 300000; T2→R2: 200000 | 2 |

Tổng hoàn đúng khi hai giao dịch đã thành công là 500000, còn 400000. Ba lần nhận không phải ba khoản hoàn. Chênh 3 receipts so với 2 intents là khác grain có thể đúng; không tự là một giao dịch tiền dư.

Đối soát cần nối mã đơn, ý định/nội dung, từng lần nhận, giao dịch tiền/trạng thái ở nguồn. Chỉ COUNT(DISTINCT R1/R2) và tổng tiền ý định không đủ chứng minh nguồn không ghi thêm. Màn hình số dư còn 400000 cũng chưa thay được bằng chứng giao dịch nguồn.

### 7.2. Biến thể lỗi riêng: R2 tạo hai tác động tiền

Giả lập lần thử khác có T1→R1: 300000, T2→R2: 200000 và T3→R2: 200000, đều được nguồn xác nhận đã thực hiện. Khi đó:

| Ý định | Expected số tác động/giá trị | Actual số tác động/giá trị |
|---|---|---|
| R1 | 1 / 300000 | 1 / 300000 |
| R2 | 1 / 200000 | 2 / 400000 |
| Tổng | 2 / 500000 | 3 / 700000 |

Còn lại theo tác động lỗi là 200000, khác expected 400000. Không dùng DISTINCT bỏ T3 chỉ để canonical còn một dòng/R2; đó là tác động thật cần giữ. Có thể tổng hợp **tác động theo ý định** để thấy R2 có count 2/sum 400000, đồng thời giữ chi tiết T2/T3. COUNT(DISTINCT intentId) ở nguồn/đích đều 2 sẽ bỏ lọt lỗi này nếu dùng một mình.

Hai dòng R2 ở log nhận khác hai dòng giao dịch tiền. Cùng tiền không đủ chứng minh trùng ý định, nhưng ở biến thể đã cho T2/T3 cùng R2 và hai tác động được xác nhận. Không cập nhật quy tắc thành hoàn theo mỗi lần nhận để hợp actual.

Nếu một giao dịch còn PENDING hoặc kết quả chưa biết, tách phần chờ/chưa biết; chưa được cộng như khoản thành công hoặc tự coi chưa hoàn để gửi mới. Cùng mã khác nội dung cần cơ chế xung đột theo hợp đồng. Bài chỉ mô phỏng; khắc phục tiền thật nếu có phải theo quyền/trạng thái thật, không tự phát lại hoặc thu hồi.

## 8. Ca phiếu: đối soát điều kiện, cấp thực và trạng thái

### 8.1. Bộ dữ liệu giả lập độc lập

FULL là chứng từ đã xác minh đủ; MISSING là thiếu đã xác nhận. UNKNOWN là chưa có kết quả đủ nghĩa. Các cấp/trạng thái thực dưới đây là dữ liệu giả lập để phát hiện chênh lệch, không phải kết quả hệ thống thật.

| Phiếu | Tiền | Chứng từ | Expected theo nguồn/giới hạn | Actual tác vụ cấp đầu |
|---|---|---|---|---|
| P1 | 0 | MISSING | tiền không hợp lệ trước, chưa chọn cấp | xác nhận không có tác vụ cấp |
| P2 | 12000000 | MISSING | trả bổ sung trước cấp | trưởng bộ phận |
| P3 | 19999999 | FULL | trưởng bộ phận | trưởng bộ phận |
| P4 | 20000000 | FULL | giám đốc | trưởng bộ phận |
| P5 | 21000000 | FULL | giám đốc | thiếu log, chưa xác nhận cấp thực |
| P6 | 12000000 | UNKNOWN, chỉ có tệp | chưa đủ căn cứ chọn cấp; xác minh theo cơ chế đã chốt | giám đốc |

P1 đúng thứ tự ở phạm vi dữ kiện đã xác nhận; không thay lỗi tiền bằng nhánh trả bổ sung. P2 vi phạm điều kiện chứng từ trước cấp, không chỉ là nhầm giữa trưởng bộ phận/giám đốc. P3 khớp cấp. P4 sai cấp ở biên. P5 chưa biết, không mặc định giám đốc vì expected như vậy. P6 chưa đủ căn cứ định tuyến; không tự xem UNKNOWN là FULL hoặc MISSING, và hướng chờ xác minh là đề xuất cần xác nhận.

Để chứng minh “không có tác vụ”, cần dữ liệu/phạm vi đủ bảo đảm, không chỉ UI trống. Với P5, nguồn chưa xác nhận và log thiếu nên giữ chưa biết. Cách ghi hai dòng này khác nhau là chủ ý của đề.

### 8.2. Giá trị trên phiếu không tự là tiền đã thực hiện

Đối soát tiền khai báo của P3/P4 với tác vụ giúp kiểm tra dữ kiện dùng chọn cấp. Nó không có nghĩa số tiền đó đã được thanh toán/chi. Không cộng mọi phiếu đã nhận thành giá trị đã được duyệt; cần đúng trạng thái và nguồn quyết định duyệt.

Nếu một phiếu bị sửa tiền/bộ chứng từ khi bổ sung, giữ phiên bản và quan hệ lần nộp. Cấp thực phải so với dữ kiện/bản quy tắc tại lần định tuyến tương ứng. Chuyển cấp vì dữ kiện mới hợp lệ khác sửa cấp sai trên cùng dữ kiện. Cấp sau không được ghi đè cấp đầu để làm tỷ lệ sai cấp thành 0.

Trong bộ trên, phiếu đủ điều kiện là P3/P4/P5. Có hai phiếu đủ log cấp đầu, một đúng/một sai; observed sai cấp 1/2 = 50%, bao phủ log 2/3 ≈ 66.67%; tỷ lệ toàn ba chưa xác định. Đây là dữ liệu nhỏ giả lập, không phải ngưỡng chấp nhận hay tỷ lệ vận hành thật. P2/P6 có vấn đề điều kiện riêng dù không nằm trong mẫu số đủ điều kiện này.

### 8.3. Chờ phải nối mốc cùng hồ sơ/tác vụ

Định nghĩa **đề xuất**: chờ đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt; tuổi mở = mốc báo cáo − vào hàng đợi khi xác nhận còn chờ. Vào hàng đợi ở sau tiền/chứng từ đạt; bắt đầu xử lý khác phê duyệt xong. Nguồn, khóa/lần, đơn vị/múi giờ và định nghĩa cần được xác nhận.

Tập thời gian **độc lập**: W1 vào hàng đợi 08:00, bắt đầu 08:30 → chờ đã kết thúc 30 phút. W2 vào 08:10, xác nhận còn chờ lúc 11:00 → tuổi mở 170 phút; chưa có chờ đã kết thúc. W3 thiếu mốc bắt đầu và chưa rõ trạng thái → chưa biết, không tự là đang mở hoặc 0.

Không join mọi lần bắt đầu với mọi lần vào hàng đợi chỉ bằng caseId nếu có nhiều task/lần; phải chọn cặp có nghĩa. Không lấy mốc UI nhận API thành công làm mốc hàng đợi nếu hợp đồng không xác nhận như vậy. Chờ xác minh/bổ sung có thể là chỉ số riêng. Dữ liệu chờ/sai cấp giả lập chỉ giúp kiểm tra cách đối soát/cách tính, chưa chứng minh thay đổi đã cải thiện giá trị.

## 9. Ca sự kiện giao hàng: số lần nhận khác số sự kiện duy nhất

### 9.1. Đối chiếu theo cặp khóa

Nguồn giả lập xác nhận thứ tự nghiệp vụ E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Giữ raw mỗi lần nhận và tập sự kiện duy nhất theo (mã vận đơn, mã sự kiện):

| Lần nhận | Khóa | Nhận định |
|---|---|---|
| 1 | (WB001, E1) | sự kiện thứ nhất |
| 2 | (WB001, E3) | sự kiện duy nhất tiếp theo; E2 chưa thấy tại đích lúc này |
| 3 | (WB001, E3) | bản trùng nếu cùng nội dung theo hợp đồng |
| 4 | (WB001, E2) | E2 tới muộn so với E3 |

Bốn lần nhận, ba cặp khóa duy nhất; E3 trùng, E2 sai thứ tự. Cuối chuỗi E2 đã có. Không so 4 receipts với 3 sự kiện nguồn rồi kết luận có một sự kiện nghiệp vụ thừa; cần đếm cùng grain. Nếu mỗi E3 tạo tác động hai lần thì lại có lỗi khác cần nhìn nơi tác động.

Cùng eventId ở vận đơn khác không gộp với WB001. Cùng cặp khóa khác nội dung cần nhóm xung đột, không DISTINCT tùy ý một payload rồi báo khớp. Không suy thứ tự từ chữ E1/E2/E3; thứ tự nghiệp vụ là dữ kiện đã được nguồn xác nhận riêng.

### 9.2. Đủ sự kiện chưa đủ trạng thái đúng

Chưa có ngữ nghĩa trạng thái E1/E2/E3 trong đề. Phải xác nhận mô hình/thứ tự và cách xử lý trước khi chọn trạng thái hiện tại. Không lấy bản nhận sau luôn mới hơn; E2 cũ không được làm lùi chỉ vì tới sau E3. Một event được tiếp nhận/trả 2xx khác tác động đã hoàn tất theo hợp đồng.

Nếu E3 đã lưu nhưng chưa xử lý, bản E3 trùng phải nối trạng thái cùng sự kiện và cơ chế tra/tiếp tục/đối soát; không bỏ mặc phần chưa làm vì khóa đã thấy, cũng không làm lại tác động đã có. Đối soát tập khóa và đối soát trạng thái xử lý/tác động là hai phần cần tách.

### 9.3. Chưa thấy khác thất lạc

Ngay sau E3 đầu, thiếu E2 ở đích chưa đủ gọi mất. Cần tập kỳ vọng, phạm vi/phiên bản, mốc/hạn theo dõi và đối soát nguồn–đích đã thỏa thuận. Cuối chuỗi bài này không còn thiếu E2. Nếu xét biến thể E2 không tới sau hạn, nêu đó là ca riêng và giữ dữ kiện nguồn/đích trước khi kết luận.

Bản nhận eventId rỗng là lỗi dữ liệu/định danh, khác sự kiện không tới. Log trích không đủ hoặc sai mốc cũng có thể khiến “không thấy”; giữ giới hạn bằng chứng. Khi cần replay sự kiện được xác nhận thiếu, phải trong quyền và có cơ chế tránh tác động lần hai khi bản cũ đến muộn. Đối soát không tự cho phép phát lại trên hệ thống thật.

## 10. Báo cáo chênh lệch và đối soát lại

### 10.1. Báo cáo phải lần xuống được từng khóa

Một trang tổng hợp đề xuất nên có:

- Mã/bản lần đối soát, phạm vi, grain, khóa, mốc nghiệp vụ và thời điểm dữ liệu ở từng bên.
- Số dòng raw, số trong phạm vi, số không liên kết được/trùng/không hợp lệ và phần đủ điều kiện so.
- Khóa chung, chỉ nguồn, chỉ đích; số khớp đầy đủ và các cờ lệch tiền/trạng thái/chưa biết.
- Tổng theo đúng tiền tệ/đơn vị/trạng thái, số giá trị thiếu và cách phân rã chênh; không chỉ một tổng ròng.
- Danh sách drill-down tới khóa, raw/canonical, giá trị hai bên, nguồn, bằng chứng, nhận định và việc tiếp theo.
- Giới hạn kết luận, nhóm cần đối soát bổ sung và người nhận xử lý.

Nếu báo tỷ lệ khớp, định nghĩa mẫu số: trên hợp khóa đủ điều kiện, trên khóa nguồn hay trên phần đã quan sát? Các tỷ lệ khác nhau không thay nhau được. Với bộ X1–X5, khớp đầy đủ trên hợp khóa đủ điều kiện là 1/5 = 20%; đó không phải tỷ lệ đầy đủ của toàn dữ liệu hệ thống. Không dùng nó làm ngưỡng nghiệm thu khi chưa có tiêu chí được xác nhận. Mẫu số 0 là không có tập phù hợp để tính, không tự 100% hoặc 0%.

Cờ issue có thể chồng nhau. Tổng số cờ không tự bằng số khóa lỗi; số raw trùng cũng không tự bằng số tác động thừa. Nếu cần nhóm độc quyền để cân số lượng, định nghĩa quy tắc phân nhóm và vẫn giữ cờ chi tiết.

### 10.2. Một dòng chênh lệch cần đủ thông tin để hành động

Mẫu **đề xuất**:

```text
Mã issue/lần đối soát:
Khóa đối tượng, ý định, tác động và ánh xạ:
Nguồn/bản/mốc cắt và phạm vi:
Expected cùng căn cứ độc lập:
Actual hai phía, cờ hiện diện/tiền/trạng thái/chất lượng:
Bằng chứng và phần còn thiếu:
Phân loại hiện tại, chưa khẳng định nguyên nhân nếu chưa đủ:
Người nhận và bước xác minh/khắc phục trong quyền:
Điều kiện đóng, lịch đối soát bổ sung hoặc liên kết lần sau:
Kết quả xử lý và lịch sử:
```

“Chỉ nguồn” là nhận định tập dữ liệu, chưa tự là “đích mất giao dịch”. “Chỉ đích” cũng chưa tự là “giao dịch trái phép”. Cần kiểm tra phạm vi, mốc, ánh xạ, trạng thái/tác động và quy tắc. Tuy nhiên một điều kiện bắt buộc đã xác nhận bị vi phạm không được làm nhẹ thành chậm cập nhật chỉ để đóng báo cáo.

### 10.3. Sửa đúng loại, không chỉ sửa cho tổng bằng

| Nguyên nhân đã được xác nhận | Hướng xử lý có thể phù hợp trong quyền |
|---|---|
| bộ lọc/múi giờ/ánh xạ sai | sửa bản quy tắc/truy vấn, tạo lần đối soát mới và giữ kết quả cũ |
| bản sao cập nhật chậm theo cơ chế | theo dõi/khôi phục cập nhật theo điều kiện đã chốt, giữ nguồn thực |
| thiếu khóa/liên kết | bổ sung từ nguồn tin cậy hoặc giữ chưa biết, sửa cách ghi về sau |
| sai tiền/trạng thái/cấp thật | xác định phần ảnh hưởng, sửa thực thi và khắc phục trạng thái/tác động theo quyền |
| tác động lặp | đối soát giao dịch/tác vụ thực, cơ chế chống lặp và xử lý tác động đã có |
| expected sai | sửa chuẩn theo nguồn, giữ run cũ và kiểm chứng sản phẩm theo chuẩn đúng |

Không sửa trực tiếp tiền/cấp/status để hai bên khớp khi chưa có căn cứ và quyền. Không xóa dòng trùng là tác động thật; không chọn MAX hoặc DISTINCT để biến lỗi thành số đẹp. Rollback mã không tự thu hồi tiền/tác vụ đã tạo. Replay/khắc phục là hành động có điều kiện và kết quả riêng, không phải bước đọc dữ liệu.

### 10.4. Đối soát lại vẫn cần giữ lần cũ

Ghi bản mới của truy vấn/ánh xạ, nguồn, thời điểm và quan hệ với issue/lần trước. Nếu dữ liệu đến muộn, có thể kết quả mới khớp nhưng lần cũ vẫn phản ánh trạng thái quan sát tại mốc đó. Không viết lại lịch sử cho mọi lần đều trông đã khớp.

Đóng issue khi có bằng chứng giải quyết đúng câu hỏi: khớp tập dữ liệu, sửa cấp thực, khắc phục tiền hoặc giải thích độ trễ có căn cứ. “Truy vấn chạy được”, “tổng đã bằng”, “đã gửi lại” và “đã sửa đặc tả” chưa tự bằng kết quả nghiệp vụ đã đạt. Nếu một phần vẫn chưa đủ dữ liệu, ghi giới hạn/người nhận thay vì gán đạt.

Các điều kiện trong quyền đã được giao và được xác nhận thì tiếp tục; không thêm cổng xin lại chỉ vì đổi bản báo cáo. Phần mở rộng phạm vi hoặc khắc phục vượt quyền cần quyết định đúng trách nhiệm. BA liên kết ý nghĩa/bằng chứng, chủ nghiệp vụ và các chủ hệ thống xác nhận phần thuộc họ; không mặc định BA hay người duyệt phiếu quyết định mọi sửa dữ liệu.

## 11. Hai bài lựa chọn phải giữ dữ liệu độc lập

### 11.1. Fit-Gap với hai phương án CRM

Ca Fit-Gap so sánh **đúng hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Có thể dùng một bộ dữ liệu/nhiệm vụ giả lập tương đương để kiểm chứng khả năng đối soát tích hợp, nếu đó là tiêu chí nhu cầu được xác nhận. Cần cùng grain, khóa, trạng thái, mốc và mức bằng chứng để so hai bên.

Một tổng số bản ghi hoặc tổng giá trị CRM báo khớp chưa chứng minh từng khóa/trạng thái đúng. Một prototype/mock do nhóm dựng chưa chứng minh sản phẩm/cấu hình CRM thực có khả năng đó. Giữ nguồn/phiên bản, phần đáp ứng đã thử, gap và phần chưa rõ; không sửa nhu cầu để hợp bên được ưa thích.

Chưa có dữ liệu đáp ứng/chi phí thì chưa đủ chọn bên thắng. Không thêm nhà cung cấp thứ ba vào bảng CRM để “đủ số” của ca nhà cung cấp; đó là tình huống khác.

### 11.2. Nhà cung cấp với ba hồ sơ riêng

Ca nhà cung cấp có **ba hồ sơ độc lập với Fit-Gap**, giả lập NCC-1/NCC-2/NCC-3. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Nếu NCC-1/NCC-3 đã chứng minh đủ và NCC-2 chưa chứng minh một điều kiện bắt buộc thì chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Đối soát số hồ sơ được nhận khác số hồ sơ đủ điều kiện và số hồ sơ được chấm. Ba hồ sơ nhận, hai đủ điều kiện, hai được chấm có thể đúng theo dữ kiện; không dùng chênh 3−2 để tự kết luận hệ thống mất một hồ sơ. Ngược lại, NCC-2 vẫn vào chấm thì vi phạm điều kiện, dù số tổng hoặc điểm trung bình trông hợp lý.

Điểm/giá không bù điều kiện chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu cơ chế cho phép bổ sung/xét lại, giữ bằng chứng/kết luận/phiên bản từng lần, không sửa quá khứ thành đã đủ từ đầu. Chưa chứng minh một lần không đồng nghĩa không thể đáp ứng mãi mãi.

## 12. Bài tập thực hành

Các bài dùng dữ liệu giả lập và độc lập theo từng đề. Chỉ lập bảng/SQL/kế hoạch, không truy cập hay sửa dữ liệu thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Grain, khóa và mốc cắt

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Nguồn ý định có hai dòng; log nhận có ba dòng. Chưa biết bảng giao dịch tiền có bao nhiêu khoản thật.

1. Ghi grain cho từng tập, đề xuất khóa và liên kết cần có.
2. Có thể kết luận một khoản tiền bị hoàn thừa chỉ từ 2 so với 3 không? Cần thêm dữ kiện gì?
3. Đề xuất thẻ lần đối soát cho cohort ý định được nhận trong một khoảng nghiệp vụ, theo dõi kết quả tới mốc t. Ghi rõ tiền tệ/đơn vị, các mốc, trạng thái và cách giữ phần đến muộn.
4. Vì sao lấy “ý định tiếp nhận trong ngày” một bên và “giao dịch hoàn tất trong ngày” bên kia có thể không cùng tập?

### Bài 2. Đọc kết quả theo khóa và tổng

Dùng đúng bộ X1–X5 ở phần 6: nguồn X1/100000/SUCCEEDED, X2/200000/SUCCEEDED, X3/300000/SUCCEEDED, X4/400000/SUCCEEDED; đích X1/100000/SUCCEEDED, X2/250000/SUCCEEDED, X3/300000/PENDING, X5/500000/SUCCEEDED.

Tính số khóa từng bên, khóa chung, hợp, chỉ nguồn/chỉ đích; nhãn và cờ cho từng khóa. Tính tổng giá trị khai báo và tổng SUCCEEDED riêng. Giải thích vì sao số lượng bằng nhau chưa khớp tập và vì sao chưa kết luận X3 là lỗi đích chỉ từ bảng.

Sau đó dùng bộ độc lập Y1 nguồn 300000/đích 200000, Y2 nguồn 200000/đích 300000, cùng trạng thái hoàn tất. Tính chênh ròng và tổng trị tuyệt đối chênh trên khóa chung. Tổng bằng có đủ đóng đối soát không?

### Bài 3. Sửa cách ghép và cách xử lý dữ liệu thiếu

Trong một tập giả lập khác, nguồn có hai dòng cùng khóa K1, đích có ba dòng cùng K1. Chưa rõ đó là lịch sử, receipts hay tác động tiền. Một người đề nghị join trực tiếp rồi dùng DISTINCT và SUM(DISTINCT amount) để sửa tổng. Một số dòng có khóa NULL, amount NULL hoặc status chưa ánh xạ.

Yêu cầu:

1. Nếu mọi cặp K1 đều thỏa join, có bao nhiêu dòng ghép? Vì sao không thể coi đó là số giao dịch?
2. Nêu dữ kiện cần xác nhận trước khi đưa về một dòng/khóa hoặc tổng hợp theo ý định.
3. Nêu nguy cơ của DISTINCT, SUM(DISTINCT amount), MAX(status), lấy bản nhận cuối và COALESCE khóa/tiền thiếu.
4. Đề xuất nhóm chất lượng và cách báo phần chưa so được. Hai NULL trạng thái có được gọi khớp nghiệp vụ không?
5. Vì sao INNER JOIN hoặc lọc trạng thái đích ở WHERE sau outer join có thể bỏ lọt dòng chỉ nguồn?

### Bài 4. Hoàn tiền: receipts trùng hay tác động lặp?

Dữ kiện độc lập: cùng đơn 900000, R1=300000 và R2=200000, R2 gửi trùng. Trường hợp A có ba receipts L1→R1, L2→R2, L3→R2 và hai giao dịch đã thành công T1→R1/300000, T2→R2/200000. Trường hợp B riêng có thêm T3→R2/200000, cũng được nguồn xác nhận đã thực hiện.

Với mỗi trường hợp, tính số receipts, ý định, tác động tiền; tổng hoàn/còn lại. Lập bảng expected/actual theo R1/R2. Có được DISTINCT bỏ T3 trong B để làm khớp không? Cần giữ bằng chứng gì, và vì sao chưa được tự thực hiện khắc phục tiền thật?

### Bài 5. Phiếu, cấp đầu và thời gian chờ

Dùng bộ P1–P6 phần 8: P1 tiền 0/MISSING/không có tác vụ đã xác nhận; P2 12000000/MISSING/trưởng bộ phận; P3 19999999/FULL/trưởng bộ phận; P4 20000000/FULL/trưởng bộ phận; P5 21000000/FULL/chưa xác nhận cấp do thiếu log; P6 12000000/UNKNOWN/chỉ có tệp/giám đốc.

1. Phân loại từng ca theo nguồn tiền → chứng từ → cấp. Tách sai cấp của phiếu đủ điều kiện khỏi vi phạm điều kiện tiếp nhận và chưa biết.
2. Tính sai cấp quan sát và bao phủ log trên tập đủ điều kiện. Có được gán P5 giám đốc theo expected không?
3. Nếu hai hệ thống cùng ghi P4 trưởng bộ phận, có được kết luận đúng nghiệp vụ không? Nếu cấp sau đã sửa, có xóa sai đầu không?
4. Với tập thời gian độc lập W1 08:00→08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc và chưa rõ trạng thái, tính được gì? Cần khóa nào nếu một phiếu có nhiều tác vụ/lần vào hàng đợi?

### Bài 6. Sự kiện giao hàng và tiêu chí lựa chọn

Các phần độc lập.

**a. API.** Nguồn xác nhận thứ tự E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Đếm receipts/khóa duy nhất, chỉ ra trùng/sai thứ tự và phần thiếu ở cuối. Nêu bằng chứng cần trước khi gọi thất lạc, cách xử lý cùng khóa khác nội dung, và vì sao MAX(receivedAt) chưa tự cho trạng thái nghiệp vụ mới nhất. Đã nhận sự kiện có bằng đã hoàn tất tác động không?

**b. Fit-Gap.** Đúng hai CRM-A/CRM-B; một bên mới có báo cáo tổng khớp và nguyên mẫu do nhóm dựng, chưa có bằng chứng sản phẩm/cấu hình thật hoặc chi phí đầy đủ. Nêu kết luận được/chưa được và dữ liệu kiểm chứng cần bổ sung.

**c. Nhà cung cấp.** Ba hồ sơ độc lập với CRM; NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc. Nhận đủ ba hồ sơ nhưng chỉ hai được chấm có đúng không? Chưa có điểm/trọng số thì có xếp hạng được không? Có lấy giá/điểm bù điều kiện chưa chứng minh không?

## 13. Gợi ý tự đối chiếu

Các gợi ý áp dụng cho dữ liệu giả lập, chưa xác nhận hệ thống thật đã đạt. Cách trình bày khác vẫn phù hợp nếu giữ grain/phạm vi, nguồn và phần chưa biết.

### 13.1. Đối chiếu Bài 1

Nguồn ý định: một dòng/R1 hoặc R2 theo phạm vi hợp đồng. Log nhận: một dòng/lần nhận, nhiều dòng có thể nối cùng ý định. Giao dịch tiền: một dòng/tác động nguồn với mã giao dịch và trạng thái. Mã đơn là đối tượng cha, chưa phân biệt hai lần hoàn; trace/lần gọi cũng chưa tự là khóa ý định.

Chênh 2 ý định/3 receipts chưa chứng minh hoàn thừa; cần giao dịch nguồn, trạng thái, số tiền và liên kết R1/R2. Expected khi hai khoản đã hoàn là tổng 500000/còn 400000, nhưng dữ kiện đề ban đầu chưa cho actual tác động.

Thẻ cần ghi cohort, khoảng/múi giờ, mốc báo cáo t, nơi trích và độ mới, grain/khóa/ánh xạ, VND/số nguyên đồng, trạng thái đã hoàn/chờ/chưa biết và cách đối soát đến muộn. Ý định nhận hôm trước có thể hoàn hôm nay; ý định nhận hôm nay có thể chưa hoàn. Vì vậy hai bộ lọc theo loại mốc khác nhau không tự chọn cùng giao dịch.

### 13.2. Đối chiếu Bài 2

Nguồn 4, đích 4, chung 3, hợp 5, chỉ nguồn X4, chỉ đích X5. X1 khớp trong phạm vi; X2 lệch tiền +50000; X3 lệch trạng thái dù tiền bằng. Hai cờ có thể độc lập, không gọi X4/X5 khớp chỉ vì cờ so tiền chưa được bật.

Tổng khai báo nguồn 1000000, đích 1150000, chênh +150000. Phân rã +50000 −400000 +500000 = +150000. Tổng SUCCEEDED nguồn 1000000, đích 850000; đích có 300000 PENDING. Các tổng khác nghĩa, không báo 1150000 là giá trị đã thành công.

X3 cần mốc/độ mới và bằng chứng thực thi/nguồn của trạng thái. Có thể bên đích chậm hoặc có lỗi một bên; bảng chưa chốt nguyên nhân. Cùng số lượng 4 không cùng tập khóa. Với Y1/Y2, tổng mỗi bên 500000, chênh ròng 0, nhưng hai khóa sai; tổng trị tuyệt đối 200000 trên khóa chung là chỉ báo lệch, chưa tự là thiệt hại. Không đủ đóng đối soát chỉ vì tổng bằng.

### 13.3. Đối chiếu Bài 3

Nếu hai dòng nguồn và ba dòng đích cùng K1 đều ghép, có 2×3=6 dòng kết quả. Đó là cặp ghép, không phải sáu giao dịch mới. Cần biết grain, phiên bản, sự kiện/thời gian nghiệp vụ, nhận, mã tác động, nội dung và hợp đồng trước khi chọn/tổng hợp.

Nếu là lịch sử, chọn bản tại mốc theo quy tắc có nguồn và giữ lịch sử. Nếu là receipts, đếm nhận riêng và nối ý định/sự kiện. Nếu là nhiều tác động thật, giữ chúng và đối soát count/sum theo ý định; không chọn một dòng để che tác động lặp.

DISTINCT có thể bỏ bằng chứng hoặc không sửa được nhân dòng; SUM(DISTINCT amount) gộp hai giao dịch khác cùng tiền. MAX(status) là thứ tự giá trị, không tự là diễn tiến nghiệp vụ. Bản nhận cuối có thể là sự kiện cũ tới muộn. Gán khóa thiếu thành cùng một hằng sẽ ghép đối tượng không liên kết được; gán tiền thiếu 0 làm mất khác biệt chưa biết.

Tách khóa thiếu/sai, trùng chưa phân loại, tiền thiếu/không hợp lệ, trạng thái chưa ánh xạ và phần đã đủ điều kiện so. Hai NULL trạng thái là thiếu nghĩa cả hai, chưa khớp nghiệp vụ. Báo số raw, danh sách và giới hạn; không âm thầm loại. INNER JOIN giữ phần có đối ứng; WHERE đòi trạng thái đích cụ thể sau outer join có thể loại dòng không có đích, nên bỏ lọt câu hỏi only-source.

### 13.4. Đối chiếu Bài 4

A: ba receipts, hai ý định, hai tác động đã thành công, hoàn 500000/còn 400000. R1 có 1/300000, R2 có 1/200000; bản gửi trùng R2 chỉ là thêm receipt trong dữ kiện này.

B: ba receipts, hai ý định, ba tác động đã thành công, hoàn 700000/còn 200000. R1 vẫn 1/300000; R2 actual 2/400000 so expected 1/200000. COUNT(DISTINCT intentId) vẫn 2 nhưng không phát hiện lỗi một mình. Không DISTINCT bỏ T3 là tác động thật.

Giữ mã đơn/ý định/nội dung, receipts, mã giao dịch tiền, trạng thái, số dư và nguồn/phiên bản/mốc. Cùng tiền chưa đủ nhận diện trùng, nhưng biến thể B đã xác nhận T2/T3 gắn R2 và đều thực hiện. Khắc phục cần quyền/trạng thái thật và có kết quả riêng; bài chỉ mô phỏng, không tự thu hồi hoặc hoàn tiếp để thử sửa số.

### 13.5. Đối chiếu Bài 5

P1: tiền sai trước, không chọn cấp ở phạm vi đã xác nhận. P2: thiếu chứng từ vẫn tạo cấp, vi phạm điều kiện trước. P3: đủ điều kiện, trưởng bộ phận đúng. P4: đủ điều kiện tại 20 triệu, expected giám đốc nhưng actual trưởng bộ phận, sai cấp. P5: đủ điều kiện nhưng cấp thực chưa biết. P6: chưa đủ căn cứ chứng từ, không được dùng tệp tải làm FULL rồi định tuyến; cơ chế UNKNOWN cần xác nhận.

Tập đủ điều kiện P3/P4/P5: hai có log cấp đầu, một sai nên observed 1/2=50%, bao phủ 2/3≈66.67%; toàn ba chưa xác định. Không điền P5 theo expected. P2/P6 cần theo dõi vấn đề điều kiện riêng, không để ngoài mẫu số rồi quên lỗi. Hai hệ thống cùng ghi sai P4 vẫn sai nguồn; sửa sau không xóa cấp đầu.

W1 chờ đã kết thúc 30 phút. W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa biết, không tự là mở hoặc 0. Không trộn tuổi mở và chờ kết thúc trong một trung bình. Cần khóa tác vụ/lần định tuyến/vào hàng đợi cùng hồ sơ để nối đúng mốc, không join mọi lần chỉ bằng caseId. Mốc API/UI không tự thay mốc nghiệp vụ nguồn.

### 13.6. Đối chiếu Bài 6

**a. API:** bốn receipts, ba cặp khóa duy nhất, E3 trùng, E2 muộn; cuối chuỗi E2 có rồi. Chưa thấy ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng, phạm vi/mốc, thời hạn và đối soát hai bên. Cùng khóa khác nội dung là xung đột theo hợp đồng, không chọn tùy ý một payload. MAX(receivedAt) có thể chọn E2 cũ tới sau; trạng thái cần ngữ nghĩa/thứ tự nguồn, chưa được cho cụ thể trong đề. Nhận/lưu khác tác động hoàn tất; cần trạng thái và bằng chứng xử lý/khôi phục khi đã nhận mà chưa xong.

**b. Fit-Gap:** hai phương án vẫn là CRM-A/CRM-B. Tổng khớp chưa chứng minh từng khóa/trạng thái; nguyên mẫu chưa chứng minh năng lực sản phẩm/cấu hình thật. Cần cùng tiêu chí, grain, khóa, mốc, dữ kiện, phiên bản và bằng chứng chi tiết. Chưa đủ dữ liệu đáp ứng/chi phí thì chưa chọn thắng hoặc đánh dấu toàn bộ fit.

**c. Nhà cung cấp:** nhận ba hồ sơ, chỉ NCC-1/NCC-3 vào chấm là phù hợp dữ kiện vì NCC-2 chưa chứng minh đủ và phải loại trước chấm. Grain/trạng thái của nhận, đủ điều kiện và chấm khác nhau, không gọi chênh 3/2 là mất hồ sơ. Chưa có điểm/trọng số thì chưa xếp hạng hai bên. Giá/điểm không bù điều kiện bắt buộc. Hồ sơ độc lập với CRM; xét lại nếu được phép phải giữ bằng chứng/kết luận/phiên bản từng lần.

## 14. Những lỗi thường gặp khi đối soát

| Lỗi | Cách làm rõ |
|---|---|
| Đếm receipt, ý định và tác động như một loại | chốt grain và báo từng mức riêng, nối bằng khóa có nghĩa |
| Cùng số lượng/tổng là đạt | so tập khóa hai chiều, tiền/trạng thái từng khóa và nguồn quy tắc |
| Join theo tiền/tên/giờ gần nhau | dùng khóa/ánh xạ được xác nhận, giữ phần không liên kết được |
| Chuẩn hóa khóa làm va chạm hoặc gán NULL cùng một hằng | giữ raw/quy tắc và phát hiện va chạm/thiếu khóa riêng |
| Hai bên lọc các loại mốc khác nhau | chốt cohort, mốc nghiệp vụ, mốc báo cáo/độ mới và đến muộn |
| Dùng trạng thái hiện tại cho mốc quá khứ | cần lịch sử/snapshot đủ nghĩa hoặc báo giới hạn |
| Join nhiều–nhiều rồi SUM | kiểm tra grain/duy nhất và xử lý đúng mỗi bên trước ghép |
| DISTINCT bỏ mọi dòng cùng intentId | giữ tác động thật/lịch sử, chỉ chọn/gom theo quy tắc có nguồn |
| SUM(DISTINCT amount) chữa trùng | tổng theo giao dịch/ý định đúng grain, không gộp giao dịch khác cùng tiền |
| INNER JOIN bỏ phần thiếu hoặc WHERE xóa dòng outer join | giữ only-source/only-target có chủ ý |
| NULL tiền thành 0, NULL trạng thái thành khớp | báo thiếu/không hợp lệ, tổng phần biết cùng độ bao phủ |
| Chênh ròng 0 che lệch ngược chiều | giữ từng khóa, số khóa lệch và trị tuyệt đối khi phù hợp |
| Mọi giá trị khai báo là tiền đã thực hiện | tách pending/succeeded và ý nghĩa tổng |
| Hai bên cùng sai nhưng gọi đúng | kiểm tra nguồn quy tắc/tập kỳ vọng độc lập |
| Cấp sau xóa sai đầu, log thiếu điền theo expected | giữ lịch sử cấp/dữ kiện và phần chưa biết |
| Bản nhận cuối là trạng thái mới nhất, chưa thấy là mất | dùng ngữ nghĩa/thứ tự nguồn và thời hạn đối soát |
| Truy vấn chạy được hoặc tổng bằng là issue đã đóng | kiểm chứng đúng câu hỏi/tác động, giữ bằng chứng và giới hạn |
| Replay/sửa dữ liệu để làm tổng khớp | xác minh nguyên nhân và hành động trong quyền theo trạng thái thật |

Một kết quả đối soát có thể đánh giá được cần chỉ ra tập nào đã so, theo khóa/grain/mốc nào, chênh lệch nằm ở từng giao dịch nào và phần nào còn chưa biết. Từ đó nhóm mới chọn đúng việc sửa dữ liệu, hợp đồng, cách ghi, thực thi hoặc phép đo; không biến một con số tổng khớp thành kết luận vượt bằng chứng.
