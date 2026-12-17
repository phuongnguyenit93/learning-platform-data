# Phân tích khoảng trống, giao nhau và quy tắc không thể đạt tới

Một bảng quyết định có thể trông đầy đủ nhưng vẫn bỏ sót đúng giá trị biên, trả nhiều kết quả không phù hợp hoặc chứa một dòng không bao giờ ảnh hưởng kết quả. BA cần phân tích **miền đầu vào**, **điều kiện từng rule** và **hit policy** cùng nhau để biết vấn đề thật sự nằm ở đâu.

Bài học sử dụng bảng chọn cấp duyệt của phiếu đề nghị chi. Các bảng có lỗi là dữ liệu giả lập để phân tích, không phải quy tắc mới được phép áp dụng. Các bước kiểm tra dưới đây là nội dung người học thực hành trên mô hình, không phải kết luận rằng một phần mềm cụ thể đã được kiểm tra.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định miền dữ liệu cần được bảng bao phủ.
- Phát hiện khoảng trống tại giá trị biên và tổ hợp điều kiện.
- Phân biệt giao nhau có chủ đích với giao nhau trái yêu cầu.
- Phân biệt rule không thể khớp với rule khớp nhưng bị che.
- Đọc ảnh hưởng của Unique, First và các policy đa kết quả.
- Xây ca kiểm chứng cho miền, từng rule và các điểm giao.
- Giữ bằng chứng khi sửa bảng và đánh giá tác động.

## 2. Xác định miền trước khi tìm lỗi

Một khoảng trống chỉ có nghĩa khi biết bảng có trách nhiệm xử lý tập đầu vào nào.

Trong bài, câu hỏi của bảng **DT-TIER** là:

> Phiếu đã đủ điều kiện cần cấp nào xem xét?

### 2.1. Dữ kiện bắt buộc

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt. Không tự thêm ngoại lệ để giải thích một vùng bảng chưa xử lý.

### 2.2. Miền nghiệp vụ của DT-TIER

Gọi D là tập đầu vào thuộc phạm vi bảng:

- Số tiền nguyên dương, đơn vị đồng Việt Nam.
- Chứng từ đã được xác nhận đủ.
- Các kết quả kiểm tra thuộc cùng phiếu và lần gửi.

Vì vậy:

- Số tiền 0 không thuộc D.
- Số tiền 19.500.000,5 đồng không thuộc D.
- Phiếu 20 triệu thiếu chứng từ chưa thuộc D.
- Phiếu 20 triệu đủ chứng từ thuộc D.

Không dùng rule mặc định của DT-TIER để biến những ca ngoài D thành hợp lệ. Chúng cần được xử lý trước khi chọn cấp.

Bài giả định người đề nghị sửa/bổ sung, kế toán xác nhận đầu vào, hệ thống có thể hỗ trợ định tuyến. Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước. Đây là tổ chức ví dụ, không bổ sung quyền hạn.

### 2.3. Miền hợp lệ không phải miền dữ liệu thực tế có thể nhận

Một trường kiểu số có thể nhận 0, số âm hoặc thập phân. Khai báo kiểu số chưa tự bảo đảm số nguyên dương.

Miền D là hợp đồng nghiệp vụ đã được xác nhận. Cần kiểm chứng cơ chế bảo vệ để chỉ đầu vào phù hợp được chọn cấp. Không ghi “chỉ nhận số hợp lệ” trong chú thích rồi bỏ kiểm tra thực tế.

Phân tích miền trả lời bảng phải làm gì với đầu vào hợp lệ. Kiểm chứng điều kiện gọi trả lời đầu vào ngoài miền có bị đưa vào bảng sai cách hay không. Cả hai đều cần.

## 3. Ba vấn đề khác nhau

| Vấn đề | Định nghĩa trong phạm vi bài | Câu hỏi chẩn đoán |
|---|---|---|
| Khoảng trống | Có đầu vào thuộc D nhưng không rule nào khớp trong khi nghiệp vụ cần kết quả | Phiếu hợp lệ nào chưa có đường trả lời? |
| Giao nhau | Có đầu vào thuộc D đồng thời khớp nhiều rule | Điều này có được phép theo câu hỏi và policy không? |
| Rule không thể đạt tới | Rule không thể khớp trong phạm vi, hoặc không thể được chọn/trả theo cơ chế đang dùng | Không khớp được hay khớp rồi bị che? |

Một điểm có thể nằm trong giao nhau nhưng không tạo nhiều đầu ra vì policy chỉ chọn một. Điều đó chưa chứng minh bảng đúng nghiệp vụ.

Một rule có thể không được chọn vì mọi trường hợp của nó đã bị rule trước bắt. Điều kiện của nó vẫn có thể đúng; cần phân biệt với điều kiện tự mâu thuẫn.

### 3.1. Cách nhìn bằng tập hợp

Gọi M1 là tập đầu vào khớp R01, M2 là tập khớp R02.

- Khoảng trống: phần của D không thuộc M1 hoặc M2 hay bất kỳ rule nào khác.
- Giao nhau: phần của D thuộc đồng thời ít nhất hai tập khớp.
- Rule không khớp được trong D: tập khớp của nó giao với D là rỗng.

Với First, còn phải xét các tập khớp của rule đứng trước để biết rule sau có trường hợp được chọn hay không.

Cách viết tập hợp giúp tách **điều kiện khớp** với **cơ chế trả kết quả**. Không cần dùng công thức phức tạp nếu bảng phân vùng hoặc ca biên đã giải thích rõ.

## 4. Bảng tham chiếu đúng

Với miền D đã nêu:

| Rule | Điều kiện số tiền đã xác thực | Cấp |
|---|---|---|
| R01 | < 20.000.000 đồng | Trưởng bộ phận |
| R02 | >= 20.000.000 đồng | Giám đốc |

Unique — U là một lựa chọn phù hợp với yêu cầu không nhiều hơn một rule khớp. Hai điều kiện còn cần bao phủ toàn bộ miền D.

- 19.999.999 đồng thuộc R01.
- 20.000.000 đồng thuộc R02.
- 20.000.001 đồng thuộc R02.

Unique không tự tạo tính bao phủ. Nó quy định giới hạn số rule được khớp, còn nội dung điều kiện phải được phân tích.

Các biểu thức trong bảng được viết theo ngôn ngữ nghiệp vụ. Nếu chuyển sang FEEL hoặc một công cụ, cần dùng cú pháp tương ứng và giữ cùng nghĩa.

## 5. Khoảng trống: không có rule cho một đầu vào cần được xử lý

### 5.1. Bỏ sót giá trị bằng ngưỡng

Bảng lỗi G:

| Rule | Điều kiện | Cấp |
|---|---|---|
| G01 | < 20.000.000 đồng | Trưởng bộ phận |
| G02 | > 20.000.000 đồng | Giám đốc |

Phiếu đủ điều kiện đúng 20 triệu không khớp G01 hoặc G02. Đây là khoảng trống thuộc miền D.

Cách sửa theo căn cứ là G02 bao gồm bằng ngưỡng. Không tự đưa phiếu sang xử lý thủ công như một ngoại lệ để giữ nguyên điều kiện sai.

### 5.2. Không kết luận sai khi đầu vào ngoài miền

Phiếu 20 triệu thiếu chứng từ chưa được chọn cấp. Việc nó không có kết quả ở DT-TIER không phải một khoảng trống cần thêm rule giám đốc cho hồ sơ thiếu.

Số tiền 0 cũng phải bị xử lý trước. Không thêm “0 → trưởng bộ phận” để làm bảng có kết quả trên mọi số mà công cụ nhận được.

Nếu kiến trúc đang gửi các ca đó vào bảng, cần sửa điều kiện gọi và hành vi bảo vệ. Đừng thay phạm vi nghiệp vụ chỉ để bảng không báo lỗi.

### 5.3. Miền mở chưa có giới hạn trên

Dữ kiện không đặt một mức tiền tối đa. Không viết rule giám đốc chỉ đến 100 triệu rồi coi bảng đã đủ nếu chưa có căn cứ cho giới hạn đó.

Có thể thử một số giá trị lớn, nhưng hữu hạn ví dụ không chứng minh mọi giá trị của một miền mở đều được bao phủ. Cần đọc điều kiện tổng quát như `>= 20000000`.

Không tự đặt mức tối đa hoặc cấp duyệt mới để lấp khoảng trống do mình tạo ra.

## 6. Giao nhau: nhiều rule cùng khớp

### 6.1. Giao tại đúng ngưỡng

Bảng lỗi O:

| Rule | Điều kiện | Cấp |
|---|---|---|
| O01 | <= 20.000.000 đồng | Trưởng bộ phận |
| O02 | >= 20.000.000 đồng | Giám đốc |

Tại đúng 20 triệu, cả hai rule khớp. Với Unique, bảng vi phạm yêu cầu không nhiều hơn một rule khớp.

Theo căn cứ bài, đúng ngưỡng thuộc giám đốc. Cách sửa là O01 chỉ lấy dưới ngưỡng, không phải đổi hit policy để chấp nhận hai đầu ra.

### 6.2. Cùng đầu ra vẫn là giao nhau

Nếu hai rule đều khớp và đều trả giám đốc:

- Với Unique, vẫn có vấn đề nhiều rule khớp.
- Với một policy cho phép cùng đầu ra khi nhiều rule khớp, có thể không vi phạm riêng điều kiện policy đó.
- Vẫn cần hỏi hai rule có thật sự cần thiết, có cùng căn cứ và có nguy cơ cập nhật lệch không.

Không lấy việc kết quả tình cờ giống nhau để tuyên bố mọi bảng đều không có lỗi.

### 6.3. Có giao nhau được chủ đích cho phép

Trong một ca độc lập, bảng liệt kê mọi yêu cầu bổ sung của phiếu hỗ trợ có thể cần nhiều rule cùng khớp. Collect có thể thu thập các kết quả đó; Rule Order hoặc Output Order có thể trả danh sách theo nghĩa thứ tự tương ứng.

Đó là câu hỏi đa kết quả. Không dùng ví dụ ấy để thay câu hỏi chọn một cấp duyệt của bài thành “mọi cấp có thể liên quan”.

Ý nghĩa nghiệp vụ đứng trước lựa chọn policy. Cùng một giao nhau có thể hợp lý ở bảng phát hiện nhiều vấn đề nhưng sai ở bảng chỉ chọn một cấp.

## 7. Không thể đạt tới vì không có đầu vào hợp lệ nào khớp

### 7.1. Điều kiện tự mâu thuẫn

Một rule yêu cầu số tiền cùng lúc:

```text
>= 20.000.000 đồng
và
< 20.000.000 đồng
```

Không có giá trị nào thỏa cả hai. Rule không khớp được.

Trong một bảng nhiều input clause, điều kiện của một dòng cùng phải đúng. Nếu hai cột vô tình đánh giá cùng số tiền bằng các điều kiện mâu thuẫn, dòng vẫn không khớp, dù từng ô riêng có những giá trị thỏa.

Không sửa bằng cách đổi thứ tự rule; mâu thuẫn nằm trong điều kiện.

### 7.2. Có giá trị trên miền số nhưng không có trên miền nghiệp vụ

Rule yêu cầu:

```text
0 < số tiền < 1 đồng
```

Nếu nhìn miền số thực, có giá trị thỏa. Nhưng D chỉ chứa số nguyên dương, nên không có giá trị hợp lệ thuộc khoảng đó.

Cần xét miền đã xác nhận, không chỉ cú pháp biểu thức. Không biến đầu vào thập phân thành hợp lệ để làm rule “được chạy”.

### 7.3. Rule ngoài điều kiện gọi

Giả sử DT-TIER chỉ nhận phiếu chứng từ đủ nhưng có thêm một rule:

> Chứng từ thiếu → giám đốc.

Rule đó không đạt tới theo hợp đồng gọi đúng; đồng thời đầu ra còn trái yêu cầu bổ sung trước chọn cấp.

Không làm nó đạt tới bằng cách bỏ điều kiện đầu vào. Cần loại khỏi bảng chọn cấp hoặc xem lại cách tổ chức mô hình sao cho phiếu thiếu được bổ sung trước, chưa tạo cấp.

Rule không chạy không phải lúc nào cũng là thiếu độ bao phủ của dữ liệu thử. Có thể nó sai phạm vi hoặc không còn phù hợp sau khi hợp đồng thay đổi.

## 8. Không thể được chọn vì bị rule trước che

Với First — F, rule khớp đầu tiên quyết định kết quả. Một rule sau có thể khớp dữ liệu nhưng không bao giờ được chọn nếu mọi đầu vào của nó đều đã khớp một rule trước.

### 8.1. Một rule mặc định đứng đầu che mọi rule sau

Bảng lỗi F1:

| Thứ tự | Rule | Điều kiện | Cấp |
|---:|---|---|---|
| 1 | F01 | `-` — không hạn chế số tiền trong miền D | Trưởng bộ phận |
| 2 | F02 | >= 20.000.000 đồng | Giám đốc |

Với First, F01 khớp mọi đầu vào thuộc D, nên F02 không bao giờ được chọn. Đúng 20 triệu sẽ trả trưởng bộ phận, trái căn cứ.

F02 không có điều kiện tự mâu thuẫn. Nó bị che bởi cơ chế chọn rule đầu và vị trí của F01.

Với Unique, cùng nội dung sẽ tạo giao nhau trên nhóm từ 20 triệu, không nên gọi F02 “bị First che” khi bảng không dùng First.

### 8.2. Bị che hoàn toàn nhưng kết quả cuối chưa chắc sai

Bảng giả lập F2:

| Thứ tự | Rule | Điều kiện | Cấp |
|---:|---|---|---|
| 1 | F11 | >= 20.000.000 đồng | Giám đốc |
| 2 | F12 | >= 25.000.000 đồng | Giám đốc |
| 3 | F13 | < 20.000.000 đồng | Trưởng bộ phận |

Với First, F12 khớp về mặt điều kiện đối với 25 triệu nhưng mọi trường hợp đó đã được F11 chọn. F12 không tạo kết quả được trả.

Trong miền D, kết quả cấp của bảng này vẫn có thể khớp căn cứ. Tuy nhiên, F12 dư thừa về lựa chọn hiện tại và có thể gây hiểu nhầm khi bảo trì.

Cần xác minh vì sao có dòng đó: trùng không cần thiết, điều kiện sai hay một phần yêu cầu chưa được làm rõ. Không tự xóa một căn cứ cần quản lý nếu chưa hiểu, nhưng cũng không cho rằng từng rule đều đã được kiểm chứng chỉ vì thử 25 triệu cho giám đốc.

### 8.3. Che một phần khác che hoàn toàn

Nếu một rule trước chỉ bắt một phần tập đầu vào của rule sau, rule sau vẫn có thể được chọn ở phần còn lại.

Cần tìm ít nhất một đầu vào thuộc D:

- Khớp rule đang xét.
- Không bị các rule trước chọn mất.

Đó là một ca làm chứng cho khả năng được chọn. Nếu chưa tìm thấy trong dữ liệu thử, chưa đủ chứng minh không tồn tại; cần phân tích điều kiện.

### 8.4. Đa kết quả không bị che theo cùng cách First

Với C, R hoặc O, các rule khớp có thể cùng đóng góp đầu ra theo policy. Chỉ đứng sau một rule rộng hơn không tự làm rule sau bị loại như First.

Dù vậy, rule có điều kiện không thể khớp vẫn không có đầu ra trong bất kỳ policy nào. Và đa kết quả vẫn có thể trái yêu cầu nghiệp vụ một cấp.

## 9. Bảng nhiều đầu vào: khoảng trống thuộc tổ hợp

Không chỉ tìm khoảng trống trên một trục số tiền. Khi có nhiều đầu vào, phải xét tổ hợp.

Ví dụ độc lập trong phần xác định trạng thái đầu vào, sau khi số tiền đã được xác nhận hợp lệ:

| Rule | Kết quả chứng từ | Trạng thái trả |
|---|---|---|
| S01 | Đủ | Sẵn sàng chọn cấp |
| S02 | Thiếu | Cần bổ sung |

Nếu hợp đồng còn có giá trị “chưa xác nhận”, bảng trên chưa xử lý trạng thái đó. Cần làm rõ hoặc trả trạng thái chưa sẵn sàng theo thiết kế có căn cứ; không mặc định “đủ”.

Nếu hợp đồng được xác nhận chỉ có hai giá trị đủ/thiếu, thì “chưa xác nhận” là đầu vào ngoài hợp đồng, phải được phát hiện tại nơi phù hợp. Cùng một dữ liệu có thể là khoảng trống hoặc lỗi hợp đồng tùy phạm vi đã chốt.

Ví dụ này không chọn cấp và không thay thứ tự kiểm tra. Số tiền vẫn phải hợp lệ trước bước chứng từ.

### 9.1. Không cần liệt kê mọi tổ hợp hình thức một cách máy móc

Một số tổ hợp không hợp lệ hoặc không thể xuất hiện theo dữ liệu đã xác nhận. Cần ghi căn cứ loại chúng, không chỉ nói “chắc không bao giờ xảy ra”.

Ngược lại, đừng loại một tổ hợp chỉ vì dữ liệu mẫu chưa có. “Chưa quan sát” khác “không thể xảy ra”.

Có thể phân vùng theo những điều kiện tạo khác biệt kết quả, rồi chọn đại diện và ca biên của từng vùng. Điều đó giúp kiểm tra có mục tiêu thay vì chỉ tăng số ví dụ giống nhau.

## 10. Một quy trình phân tích có thể lặp lại

### Bước 1. Chốt câu hỏi, miền và đầu ra

Ghi rõ phiếu đã đủ điều kiện, đơn vị tiền, số nguyên dương, một cấp phải được chọn và phần chưa biết.

### Bước 2. Ghi hit policy và nghĩa được phép

Không suy First từ thứ tự dòng nếu metadata nói Unique. Không coi danh sách đa kết quả là một giá trị đơn.

### Bước 3. Chuẩn hóa cách đọc điều kiện

Làm rõ <, <=, >, >=, tập giá trị, trạng thái chưa biết và các cột cùng phải thỏa. Nếu dùng cú pháp công cụ, giải nghĩa nó đúng.

### Bước 4. Phân vùng và tìm biên

Với ngưỡng 20 triệu, tối thiểu xem 19.999.999, 20.000.000 và 20.000.001 trong miền đủ điều kiện.

### Bước 5. Xét không khớp, nhiều khớp và khả năng từng rule đóng góp

Ghi tập rule khớp và rule/kết quả được policy trả riêng. Không chỉ lưu đầu ra cuối.

### Bước 6. Chọn ca làm chứng

Mỗi phát hiện có dữ liệu tái hiện hoặc lập luận miền rõ. Mỗi rule cần kiểm tra có ca khả dĩ để đóng góp nếu đó là mục tiêu thiết kế.

### Bước 7. Đối chiếu căn cứ và đề xuất sửa

Sửa logic theo nghiệp vụ, không sửa dữ liệu mẫu để tránh lỗi.

### Bước 8. Kiểm tra lại vùng bị ảnh hưởng

Sau sửa tại bằng ngưỡng, xem ngay dưới, đúng, ngay trên và điều kiện đầu vào. Giữ bằng chứng trước/sau và phiên bản.

Công cụ phân tích tĩnh hoặc mô phỏng có thể hỗ trợ nếu có, nhưng một thông báo “không phát hiện lỗi” chưa chứng minh hợp đồng và nguồn quy tắc đã đúng.

## 11. Ghi phát hiện đủ để xử lý

| Trường | Ví dụ |
|---|---|
| Mã | GAP-BOUNDARY-01 |
| Bảng/phiên bản | Bảng G của ví dụ |
| Miền | Số nguyên dương, chứng từ đủ |
| Policy | Unique |
| Hiện tượng | Không rule khớp đúng 20 triệu |
| Dữ liệu làm chứng | amountVnd = 20000000, đầu vào đủ điều kiện |
| Kết quả theo căn cứ | Giám đốc |
| Nguyên nhân đã thấy | G02 dùng > thay vì >= |
| Phần chưa biết | Những nơi khác có cùng biểu thức không? |
| Cách khép | Sửa theo căn cứ và kiểm tra lại ca biên, điều kiện gọi |

Không ghi “mọi phiếu sai” nếu chỉ chứng minh một điểm. Không gọi trường hợp thiếu chứng từ là khoảng trống của bảng chọn cấp khi nó chưa thuộc miền D.

Nếu một phát hiện chỉ có chỉ dấu, ghi cần xác minh. Nếu rule bị che hoàn toàn nhưng không đổi kết quả hiện tại, nêu ảnh hưởng bảo trì và phạm vi, không tự mô tả như một quyết định sai đã xảy ra.

## 12. Liên hệ với sai cấp và thời gian chờ

Sửa bảng có thể giảm lỗi định tuyến, nhưng chỉ số cần giữ đúng đơn vị và lịch sử.

Quy ước bài:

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

Phiếu chưa bắt đầu tại chốt báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Mốc hoàn tất quyết định không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Ví dụ mẫu độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa → sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút → trung bình 20 phút trên 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút → báo riêng.
- 1 phiếu đã bắt đầu nhưng thiếu mốc → báo thiếu dữ liệu.
- Thêm 1 phiếu thiếu chứng từ bị phân công → lỗi kiểm soát đầu vào riêng.

Không đếm hai rule khớp thành hai phiếu. Không lấy số ca thử làm mẫu số tỷ lệ vận hành.

Một trường hợp sai cấp có thể đến từ bảng, dữ liệu hoặc nơi dùng đầu ra. Cần giữ đầu vào, rule khớp, kết quả trả và phân công đầu để phân tích. Một bảng đã sửa đúng không tự chứng minh mọi phân công thực tế đều đúng.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Khoảng trống và giao nhau tại ngưỡng

Hai bảng độc lập:

| Bảng | Rule 1 | Rule 2 |
|---|---|---|
| A | Số tiền < 20 triệu → trưởng bộ phận | Số tiền > 20 triệu → giám đốc |
| B | Số tiền <= 20 triệu → trưởng bộ phận | Số tiền >= 20 triệu → giám đốc |

Miền là D và policy Unique.

Yêu cầu:

1. Liệt kê rule khớp tại 19.999.999, 20.000.000, 20.000.001 đồng.
2. Phân loại lỗi mỗi bảng.
3. Viết cách sửa theo căn cứ.
4. Nêu vì sao đổi sang First hoặc Collect chưa thay thế việc sửa điều kiện.
5. Nêu vì sao số tiền 0 và phiếu thiếu chứng từ không được dùng như dữ liệu gọi bảng hợp lệ.

### Bài 2. Phân biệt loại không đạt tới

Các rule độc lập:

- U1: số tiền cùng lúc >= 20 triệu và < 20 triệu.
- U2: 0 < số tiền < 1 đồng, trong miền số nguyên dương.
- U3: rule chứng từ thiếu nằm trong bảng chỉ nhận chứng từ đủ.
- U4: First có rule đầu `-` → trưởng bộ phận, rule sau >= 20 triệu → giám đốc.
- U5: First có rule trước >= 20 triệu → giám đốc, rule sau >= 25 triệu → giám đốc.

Yêu cầu:

1. Ca nào không thể khớp trên miền?
2. Ca nào có thể khớp nhưng không được chọn?
3. Ca nào cho thấy đầu ra sai căn cứ?
4. Với U5, thử 25 triệu trả giám đốc có chứng minh rule sau được chọn không?
5. Cần giữ dấu vết gì để phân biệt khớp và được trả?

### Bài 3. Xem lại hợp đồng dữ liệu

Bảng trạng thái có hai rule: chứng từ đủ → sẵn sàng, chứng từ thiếu → bổ sung.

Yêu cầu:

1. Nếu hợp đồng có thêm “chưa xác nhận”, vấn đề là gì?
2. Nếu hợp đồng chỉ cho đủ/thiếu nhưng nhận một giá trị khác, cần xử lý ở đâu?
3. Vì sao không dùng mặc định “sẵn sàng”?
4. Nêu điều kiện số tiền đứng trước.
5. Ghi một câu hỏi cần xác nhận thay vì tự tạo chính sách.

### Bài 4. Chọn ca kiểm chứng

Xây một bộ ca cho bảng đúng ở mục 4:

1. Ba ca ngay dưới, đúng và ngay trên ngưỡng.
2. Ba ca không hợp lệ: 0, âm, thập phân.
3. Một ca đúng ngưỡng thiếu chứng từ.
4. Một ca chứng từ chưa xác nhận.
5. Một ca gửi lại có dữ liệu thay đổi theo giả định trước phân công.

Với mỗi ca, nêu có được chọn cấp không, rule nếu có và bằng chứng cần. Không tự chọn trước giám đốc khi hồ sơ thiếu.

### Bài 5. Đọc chỉ số sau sửa

Dùng mẫu ở mục 12:

1. Tính sai cấp và chờ trung bình.
2. Phân loại phiếu chưa bắt đầu, đã bắt đầu thiếu mốc và phiếu thiếu chứng từ bị phân công.
3. Nêu ảnh hưởng của việc chỉ dùng cấp sau sửa.
4. Giải thích vì sao không dùng mốc hoàn tất thay bắt đầu.
5. Nêu dữ liệu cần để biết lỗi do bảng hay nơi phân công.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

| Giá trị, đã đủ điều kiện | Bảng A | Bảng B |
|---|---|---|
| 19.999.999 | Rule 1 | Rule 1 |
| 20.000.000 | Không rule | Rule 1 và Rule 2 |
| 20.000.001 | Rule 2 | Rule 2 |

A có khoảng trống tại bằng ngưỡng. B có giao nhau tại bằng ngưỡng, không phù hợp Unique.

Cách sửa chung là dưới 20 triệu → trưởng bộ phận; từ 20 triệu → giám đốc. First có thể chọn một kết quả theo vị trí nhưng không chứng minh đúng căn cứ. Collect trả nhiều kết quả, trái yêu cầu một cấp nếu để nguyên giao nhau.

Số 0 không nguyên dương, phiếu thiếu chứng từ chưa đủ điều kiện. Cả hai được xử lý trước, không làm miền bảng rộng ra để lấp lỗi gọi.

### Đối chiếu Bài 2

U1 tự mâu thuẫn. U2 không có giá trị trong miền số nguyên dương. U3 nằm ngoài miền gọi; hơn nữa chọn cấp cho hồ sơ thiếu trái căn cứ.

U4 và U5 có thể khớp điều kiện nhưng bị rule trước che hoàn toàn dưới First.

U4 gây đầu ra sai cho nhóm từ 20 triệu vì rule đầu luôn trả trưởng bộ phận. U5 có thể vẫn trả đúng cấp theo miền đã cho, nhưng rule sau không góp kết quả. Cần xem lý do dư thừa và rủi ro bảo trì.

Thử 25 triệu trong U5 chỉ thấy đầu ra giám đốc chưa chứng minh rule sau đã được chọn. Cần tập rule khớp và rule/kết quả thật sự được policy chọn, cùng phiên bản và dữ liệu.

Không gọi một rule dưới Unique là “bị First che” nếu bảng không dùng First. Policy là một phần căn cứ phân loại.

### Đối chiếu Bài 3

Nếu “chưa xác nhận” thuộc hợp đồng, có vùng dữ liệu chưa được hai rule xử lý. Cần một trạng thái/đường làm rõ đúng ý nghĩa, không tự coi đủ.

Nếu giá trị ngoài hợp đồng xuất hiện, cần phát hiện đầu vào không phù hợp và xử lý theo thiết kế, không cố gán vào một rule bằng suy đoán. Bảng và nơi gọi phải có trách nhiệm rõ.

Mặc định sẵn sàng sẽ đổi thiếu căn cứ thành đủ điều kiện, tạo nguy cơ chọn cấp sớm. Số tiền vẫn phải được xác nhận hợp lệ trước khi kiểm tra chứng từ.

Có thể hỏi tiêu chí và vai trò nào xác nhận chứng từ đủ, hoặc trạng thái chưa xác nhận được vận hành thế nào. Chưa có dữ kiện thì không tự đặt danh mục tài liệu hoặc thời hạn.

### Đối chiếu Bài 4

Ba ca đủ điều kiện 19.999.999, 20.000.000, 20.000.001 đồng lần lượt chọn trưởng bộ phận, giám đốc, giám đốc.

0, số âm và thập phân không đi tới chọn cấp; không làm tròn. Đúng ngưỡng thiếu chứng từ đi bổ sung, chưa có cấp. Chưa xác nhận chứng từ thì làm rõ, chưa chọn.

Bản gửi lại phải được kiểm tra trên dữ liệu hiện tại, giữ mã phiếu và phiên bản, rồi xác định cấp sau đủ điều kiện. Nếu trước đó số tiền dưới ngưỡng và bản mới đúng 20 triệu, không dùng kết quả cũ để phân công trưởng bộ phận.

Bằng chứng cần gồm đầu vào, kết quả kiểm tra và thứ tự, rule khớp, kết quả trả cùng phiên bản. Điều kiện gọi cần được kiểm tra qua hành vi, không chỉ annotation.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Chờ trung bình là **20 phút** trên ba phiếu đủ hai mốc.

Báo một phiếu đang chờ tuổi 40 phút và một phiếu đã bắt đầu thiếu mốc. Phiếu thiếu chứng từ bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp đã định nghĩa.

Chỉ dùng cấp sau sửa có thể che lỗi đầu và làm tỷ lệ thấp giả. Dùng hoàn tất làm bắt đầu sẽ cộng cả công đoạn xem xét vào chờ, đồng thời che dữ liệu thiếu.

Cần giữ số tiền/chứng từ tại phân công, bảng/phiên bản, rule khớp, đầu ra trả và cấp đầu thực tế. Đầu ra sai gợi điều tra logic/dữ liệu; đầu ra đúng nhưng phân công sai gợi điều tra nơi sử dụng. Cả hai vẫn cần đối chiếu bằng chứng cụ thể.

## 15. Khép phát hiện theo đúng phạm vi

Sau sửa, cần kiểm tra lại đầu vào làm chứng và những vùng bị ảnh hưởng trực tiếp. Sửa dấu bằng có thể khép lỗi biên, chưa tự khép điều kiện chứng từ, lỗi dữ liệu hoặc ánh xạ phân công.

Giữ mã bảng, phiên bản, policy, miền và bằng chứng để lần phân tích sau không bị lẫn với trước sửa. Nếu loại một rule, ghi lý do: không thể khớp, bị che, trùng không cần thiết hay sai phạm vi.

Một bảng đáng tin cần trả đúng kết quả cho miền được phép, xử lý rõ dữ liệu chưa đủ và không chứa các đường logic bị hiểu nhầm. Phân tích khoảng trống, giao nhau và khả năng đạt tới giúp BA kiểm tra các điều đó bằng căn cứ và dữ liệu cụ thể.
