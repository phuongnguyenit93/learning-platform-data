# Đánh giá phụ thuộc thứ tự và rủi ro khi thêm quy tắc mới

Thêm một dòng vào bảng quyết định không phải lúc nào cũng là thay đổi cục bộ. Một rule mới có thể che các rule phía sau, tạo giao nhau, thay thứ tự danh sách hoặc làm nơi sử dụng nhận một kết quả chưa hiểu được. Ngay cả việc sắp lại bảng cho dễ đọc cũng có thể đổi hành vi nếu hit policy phụ thuộc thứ tự rule.

BA cần đánh giá thay đổi theo câu hỏi nghiệp vụ, miền dữ liệu, hit policy và hợp đồng đầu ra. Bài học dùng một ca hỗ trợ nội bộ giả lập để phân tích First, rồi đối chiếu với quy tắc duyệt phiếu đề nghị chi. Hai ca độc lập, không dùng chung chính sách.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt thứ tự rule, ưu tiên đầu ra và thứ tự công việc.
- Xác định hit policy nào nhạy với việc sắp lại dòng.
- Dự báo vùng đầu vào bị ảnh hưởng khi chèn rule mới.
- Phân biệt thay đổi có chủ đích với sai lệch ngoài phạm vi.
- Đánh giá giao nhau, rule bị che và đầu ra chưa tương thích.
- Xây các ca trước/sau và hồi quy dựa trên căn cứ nghiệp vụ.
- Giữ phiên bản, lịch sử và chỉ số khi thay đổi bảng.

## 2. Không có một loại “thứ tự” duy nhất

| Loại thứ tự | Do đâu xác định? | Ví dụ |
|---|---|---|
| Thứ tự rule | Vị trí các dòng trong bảng | Rule 1 được xét trước rule 2 theo First |
| Ưu tiên giá trị đầu ra | Khai báo mức ưu tiên của giá trị | Một khuyến nghị được xếp cao hơn khuyến nghị khác |
| Thứ tự phần tử trả về | Hit policy và hợp đồng kết quả | Rule Order trả theo rule; Output Order trả theo ưu tiên đầu ra |
| Thứ tự công việc | Quy trình, điều kiện và trách nhiệm | Kiểm tra số tiền trước, chứng từ sau |

Một mã rule như R01 không tự làm nó đứng trước R02. Cần xem vị trí thật trong bảng.

Một output entry có tên “CAO” không tự có ưu tiên cao nếu mô hình chưa khai báo nghĩa ưu tiên. Một danh sách có thứ tự cũng chưa tạo các task tuần tự trong BPMN.

Khi đánh giá thay đổi, phải nói rõ đang đổi loại thứ tự nào. Câu “chỉ sắp lại cho đẹp” chưa đủ để kết luận không ảnh hưởng.

## 3. Hit policy quyết định mức phụ thuộc thứ tự

Bảng sau tập trung vào ngữ nghĩa cần cho phân tích tác động:

| Policy | Đổi vị trí rule có thể đổi kết quả theo nghĩa nào? | Rủi ro khi thêm rule |
|---|---|---|
| Unique — U | Với các rule hợp lệ không giao nhau, vị trí không quyết định kết quả | Tạo nhiều rule khớp, kể cả khi cùng đầu ra |
| Any — A | Vị trí không là cơ chế chọn; các rule cùng khớp phải cho cùng kết quả | Một đầu ra khác có thể làm vùng giao nhau không còn phù hợp policy |
| First — F | Có; rule khớp đầu tiên được chọn | Rule mới có thể che rule cũ hoặc bị che |
| Priority — P | Chọn theo ưu tiên đầu ra, không theo vị trí rule | Giá trị hoặc ưu tiên mới có thể đổi kết quả được chọn |
| Collect — C không tổng hợp | Không cam kết thứ tự đầu ra | Thêm phần tử, thêm giá trị lặp hoặc làm thay đổi cách bên nhận xử lý |
| Rule Order — R | Có; tất cả kết quả khớp được trả theo thứ tự rule | Thêm hoặc đổi vị trí phần tử trong danh sách |
| Output Order — O | Dựa vào ưu tiên đầu ra, không lấy vị trí rule làm ưu tiên | Thêm phần tử, đổi thứ tự ưu tiên hoặc đầu ra bên nhận chưa hiểu |

Bảng không nói mọi thay đổi đều an toàn nếu “không phụ thuộc vị trí”. Thêm điều kiện, thêm đầu ra hoặc đổi hợp đồng vẫn có thể ảnh hưởng lớn.

Với C, bài nói Collect không có phép tổng hợp. Nếu dùng biến thể tổng hợp, cần phân tích thêm ảnh hưởng đến phép tính và hợp đồng kết quả; không áp dụng nguyên cách kiểm tra danh sách.

### 3.1. Không đổi policy chỉ để hết cảnh báo

Nếu Unique có giao nhau trái yêu cầu một kết quả, đổi sang First có thể làm công cụ trả một dòng nhưng chưa chứng minh dòng đó đúng.

Đổi sang Collect có thể trả cả hai, trong khi nghiệp vụ chỉ cần một cấp. Đổi sang Any chỉ có ý nghĩa khi các rule cùng khớp thật sự được phép và cùng đầu ra theo căn cứ.

Hit policy là một phần nghĩa quyết định, không phải một cách tùy chọn để bỏ thông báo lỗi.

## 4. Câu hỏi thay đổi phải đi trước dòng mới

Một đề nghị “thêm rule” cần được làm rõ:

1. Trường hợp nghiệp vụ nào mới được xác nhận?
2. Nguồn nào có quyền xác nhận thay đổi?
3. Miền đầu vào nào cần kết quả khác trước?
4. Miền nào phải giữ nguyên kết quả theo căn cứ?
5. Rule mới thuộc cùng câu hỏi hay là một quyết định khác?
6. Có thay input, output, ưu tiên hoặc nơi sử dụng không?
7. Hiệu lực áp dụng cho trường hợp mới và đang mở thế nào?

Một rule có cú pháp đúng chưa đủ để triển khai. BA cần biết kết quả mong đợi độc lập với cách hiện thực.

Bài chưa cung cấp cơ chế phê chuẩn thay đổi của một doanh nghiệp cụ thể. Các tình huống mới trong ca hỗ trợ bên dưới được ghi là quy ước giả lập để học cách phân tích, không áp dụng cho phiếu chi.

## 5. Ca độc lập: chọn một yêu cầu bổ sung đầu tiên

### 5.1. Câu hỏi và đầu vào

Một phiếu hỗ trợ nội bộ có ba cờ đã được xác nhận:

- `stepsMissing`: thiếu bước tái hiện.
- `contactMissing`: thiếu thông tin liên hệ.
- `environmentMissing`: thiếu thông tin môi trường.

Câu hỏi:

> Theo quy ước của phiên bản đang xét, yêu cầu bổ sung nào cần được hiển thị đầu tiên?

Đây là câu hỏi **một kết quả**, không phải liệt kê mọi nội dung thiếu. Đầu ra chỉ là yêu cầu được chọn để hiển thị; chưa tạo một lịch thực hiện công việc.

Các cờ đều có giá trị true hoặc false đã xác định. Không dùng false cho dữ liệu chưa kiểm tra.

### 5.2. Phiên bản V1 dùng First

Quy ước V1 giả lập:

- Nếu thiếu bước tái hiện, hiển thị yêu cầu đó trước.
- Nếu không thiếu bước tái hiện nhưng thiếu liên hệ, hiển thị yêu cầu liên hệ.
- Nếu không thuộc hai trường hợp trên, chuyển sang bước tiếp theo theo quy trình.
- Cờ môi trường đã có trong dữ liệu nhưng chưa tham gia lựa chọn V1.

| Vị trí | Mã rule | `stepsMissing` | `contactMissing` | `environmentMissing` | Đầu ra |
|---:|---|---|---|---|---|
| 1 | S01 | true | - | - | BO_SUNG_BUOC_TAI_HIEN |
| 2 | S02 | - | true | - | BO_SUNG_LIEN_HE |
| 3 | S03 | - | - | - | TIEP_TUC |

Hit policy là First. Dấu - trong input entry nghĩa là ô không hạn chế giá trị, không phải dữ liệu rỗng.

S03 là dòng bao phủ còn lại trong cách chọn First vì nó đứng sau các rule cụ thể. Đầu ra TIEP_TUC chỉ có nghĩa theo phạm vi quy ước V1; không chứng minh phiếu đầy đủ theo mọi tiêu chí.

Các mã đầu ra trong bảng là cách viết nghiệp vụ. Nếu chuyển thành output entry biểu thức chuỗi, cần viết phù hợp kiểu và cú pháp của công cụ.

## 6. Rule mới đúng khi xét riêng vẫn có thể đặt sai

### 6.1. Quy ước V2 giả lập

Giả sử thay đổi được xác nhận trong ca học tập là:

- Giữ ưu tiên bước tái hiện trước liên hệ.
- Nếu không thiếu hai phần đó nhưng thiếu môi trường, hiển thị yêu cầu môi trường.
- Sau cùng mới TIEP_TUC.

Rule mới:

> Nếu environmentMissing là true thì BO_SUNG_MOI_TRUONG.

Câu riêng đúng với một phần mục tiêu, nhưng chưa nói đầy đủ quan hệ với các trường hợp cũ. Vị trí phải thể hiện ưu tiên V2.

### 6.2. Chèn đầu bảng tạo sai lệch ngoài ý định

Nếu đặt rule mới S04 ở đầu:

| Thứ tự First | Rule |
|---:|---|
| 1 | S04: thiếu môi trường → bổ sung môi trường |
| 2 | S01: thiếu bước tái hiện → bổ sung bước tái hiện |
| 3 | S02: thiếu liên hệ → bổ sung liên hệ |
| 4 | S03: không hạn chế → tiếp tục |

Mọi phiếu thiếu môi trường bị S04 chọn trước, kể cả đang thiếu bước tái hiện hoặc liên hệ.

Theo quy ước V2, những ca đó vẫn phải giữ yêu cầu cũ ở trước. Chèn đầu đã làm đổi kết quả ngoài phần được yêu cầu.

### 6.3. Chèn sau dòng mặc định làm rule mới không được chọn

Nếu thêm S04 sau S03, S03 đã khớp mọi đầu vào chưa được các dòng trên chọn. S04 không thể được chọn dưới First.

Thử một phiếu chỉ thiếu môi trường vẫn trả TIEP_TUC. Rule mới có trong tài liệu nhưng không có tác dụng mong đợi.

### 6.4. Vị trí đúng trong mô hình V2

Thứ tự theo quy ước mới là:

1. S01: bước tái hiện.
2. S02: liên hệ.
3. S04: môi trường.
4. S03: tiếp tục.

S04 chỉ được chọn nếu các rule trước không khớp. Đây là lý do cần ghi rõ nghĩa của thứ tự, không chỉ câu điều kiện riêng của S04.

Các bảng là ví dụ logic, không phải bản DMN thực thi đã được kiểm tra trong một engine.

## 7. Lập bản đồ vùng đầu vào thay đổi

Với ba cờ Boolean đã xác định, có tám tổ hợp. Viết B là thiếu bước tái hiện, L là thiếu liên hệ, M là thiếu môi trường:

| B | L | M | V1 | V2 đúng | Nếu chèn môi trường đầu bảng |
|---|---|---|---|---|---|
| false | false | false | TIEP_TUC | TIEP_TUC | TIEP_TUC |
| false | false | true | TIEP_TUC | BO_SUNG_MOI_TRUONG | BO_SUNG_MOI_TRUONG |
| false | true | false | BO_SUNG_LIEN_HE | BO_SUNG_LIEN_HE | BO_SUNG_LIEN_HE |
| false | true | true | BO_SUNG_LIEN_HE | BO_SUNG_LIEN_HE | BO_SUNG_MOI_TRUONG |
| true | false | false | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN |
| true | false | true | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_MOI_TRUONG |
| true | true | false | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN |
| true | true | true | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_BUOC_TAI_HIEN | BO_SUNG_MOI_TRUONG |

Chỉ tổ hợp không thiếu B/L nhưng thiếu M được đổi kết quả trong V2. Chèn đầu làm thêm ba tổ hợp đổi sai ý định.

Tám tổ hợp ở đây đủ vì miền đã chốt là ba cờ Boolean. Nếu có trạng thái chưa xác nhận, thiếu giá trị hoặc điều kiện khác, bảng bao phủ này chưa đủ.

### 7.1. Cách lập luận cho First

Vùng rule mới được chọn gồm các đầu vào:

- Thuộc miền hợp lệ.
- Khớp rule mới.
- Không bị bất kỳ rule đứng trước nào chọn mất.

Đầu vào đã được rule trước chọn vẫn giữ kết quả, trừ khi nội dung hoặc thứ tự trước đó cũng bị sửa. Rule phía sau có thể mất một phần hoặc toàn bộ vùng được chọn.

Không cần suy điều này từ số lượng dòng. Cần xét tập đầu vào của từng rule và vị trí.

### 7.2. Rule khớp khác rule được chọn

Một phiếu thiếu cả ba phần khớp các điều kiện của S01, S02, S04 và dòng không hạn chế. First chỉ chọn S01 theo V2.

Nếu bằng chứng chỉ có đầu ra cuối, chưa biết những điều kiện khác có khớp hay không. Khi phân tích che khuất, nên giữ tập rule khớp và rule được chọn nếu công cụ hỗ trợ.

## 8. Rủi ro thêm rule ở các policy khác

### 8.1. Unique: cùng đầu ra vẫn có thể gây lỗi

Một bảng chọn cấp đúng có:

- Số tiền đủ điều kiện dưới 20 triệu → trưởng bộ phận.
- Số tiền đủ điều kiện từ 20 triệu → giám đốc.

Nếu thêm một rule “từ 25 triệu → giám đốc” mà không thay phạm vi hai dòng cũ, phiếu 25 triệu đủ điều kiện khớp hai rule.

Với Unique, điều đó không phù hợp dù đầu ra đều là giám đốc. Nếu không có yêu cầu kết quả khác, cần hỏi rule mới có dư thừa không. Không đổi policy để che giao nhau.

### 8.2. Any: thay đổi đầu ra có thể làm vùng giao không còn hợp lệ

Any cho phép nhiều rule cùng khớp khi chúng cho cùng kết quả. Nếu thêm hoặc sửa một dòng làm kết quả khác ở vùng cùng khớp, cơ chế đó không còn phù hợp.

Vì vậy, việc trước đây hai dòng cùng kết quả không chứng minh có thể sửa một dòng độc lập mà không phân tích vùng giao.

Nếu có nhiều output clause, cần xem cả tập đầu ra liên quan, không chỉ một cột vai trò.

### 8.3. Priority và Output Order: metadata cũng là logic cần quản lý

Thêm một giá trị hoặc đổi thứ tự ưu tiên có thể thay kết quả được chọn theo Priority hoặc thứ tự danh sách theo Output Order.

Đừng chỉ xem diff các hàng rule mà bỏ khai báo ưu tiên. Thứ tự ưu tiên phải có nghĩa và căn cứ, không tự suy theo chữ cái hay giá trị số.

Priority chọn một kết quả theo ưu tiên. Output Order giữ nhiều kết quả khớp theo ưu tiên. Không dùng cách kiểm chứng của cái này thay cái kia.

### 8.4. Collect và Rule Order: danh sách dài hơn là thay đổi hợp đồng

Một rule mới khớp có thể thêm kết quả, kể cả trùng mã đã có.

Với C không tổng hợp, không dựa vào vị trí danh sách. Với R, vị trí rule mới quyết định vị trí phần tử được thêm. Với O, ưu tiên giá trị quyết định thứ tự tương ứng.

Nơi sử dụng có thể bị ảnh hưởng nếu:

- Chỉ đọc phần tử đầu.
- Giả định luôn có tối đa hai kết quả.
- Tạo một task cho mỗi phần tử mà không xử lý trùng.
- Không hiểu mã mới.
- Gộp danh sách theo cách làm mất căn cứ riêng.

Không chỉ kiểm tra bảng trả đúng rồi coi tích hợp đã an toàn.

## 9. Tách thêm rule khỏi đổi câu hỏi quyết định

Một đề nghị có thể trông giống “thêm rule” nhưng thực chất đổi câu hỏi:

| Đề nghị | Điều cần xem lại |
|---|---|
| Từ một yêu cầu đầu tiên sang tất cả nội dung thiếu | Kiểu kết quả từ đơn sang danh sách, hit policy, nơi sử dụng |
| Từ một cấp theo ngưỡng sang hai cấp tuần tự | Cấu trúc quy trình và điều kiện kết thúc |
| Từ trả vai trò sang trả người cụ thể | Dữ liệu tổ chức, quyền và hợp đồng đầu ra |
| Thêm điều kiện chứng từ mới | Nguồn dữ liệu, hoạt động xác nhận và hướng dẫn |
| Thêm một mức ưu tiên | Khai báo đầu ra, cách sắp và nơi dùng |

Không cố nhét mọi thay đổi vào một dòng nếu nó đòi hỏi hợp đồng hoặc quy trình mới.

Ngược lại, không mặc định mọi thay đổi cần một hệ thống mới. Phân tích cần chỉ rõ lớp nào thật sự bị ảnh hưởng.

## 10. Trường hợp duyệt chi: quy tắc phải giữ khi thêm hoặc sắp lại dòng

Dữ kiện bắt buộc:

1. Kiểm tra số tiền trước; phải nguyên dương, không làm tròn.
2. Thiếu chứng từ sau số tiền hợp lệ phải bổ sung trước chọn cấp.
3. Đủ điều kiện dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc.
4. Đo thời gian chờ và sai cấp.

Bảng cấp chỉ nên xử lý phiếu đủ điều kiện. Một cách diễn đạt:

| Rule | Số tiền đã xác thực, đồng | Đầu ra vai trò |
|---|---:|---|
| A01 | < 20.000.000 | Trưởng bộ phận |
| A02 | >= 20.000.000 | Giám đốc |

### 10.1. Đổi vị trí không đổi kết quả trong bảng Unique đúng

Nếu A01/A02 vẫn không giao nhau và giữ đầy đủ miền, đổi vị trí không phải cách chọn kết quả. Đúng 20 triệu vẫn thuộc A02 dù nó đứng đầu hay cuối.

Tuy vậy, nếu công cụ hoặc nơi sử dụng đang áp dụng First ngoài hợp đồng, cần phát hiện sai khác đó. Không suy ngữ nghĩa chỉ từ một kết quả mẫu.

### 10.2. Không thêm rule chọn cấp cho phiếu thiếu chứng từ

Đề nghị “thiếu chứng từ và từ 20 triệu → giám đốc để theo dõi trước” trái thứ tự được cung cấp nếu nó tạo lựa chọn cấp.

Không làm rule mới đạt tới bằng cách bỏ điều kiện đầu vào. Hướng đúng là bổ sung và kiểm tra lại trước, sau đó mới chọn.

### 10.3. Không thêm quyền thay thế chưa được xác nhận

Đề nghị “chờ lâu thì chuyển trưởng bộ phận duyệt thay giám đốc” chưa có căn cứ. Bài không cung cấp SLA hay ủy quyền.

Có thể ghi đó là câu hỏi vận hành cần xác nhận. Không đưa vào như một rule chính thức chỉ vì nó xử lý được một hàng đợi.

Ngưỡng hiện vẫn là 20 triệu. Các mức khác trong ví dụ về giao nhau không tạo ra một cấp duyệt mới.

## 11. Quy trình đánh giá trước khi sửa bảng

### Bước 1. Ghi yêu cầu thay đổi và nguồn

Nêu trường hợp nào được xác nhận, kết quả mới và phạm vi. Đánh dấu đề xuất chưa chốt, không trộn với căn cứ đã có.

### Bước 2. Lưu trạng thái nền

Giữ bảng/phiên bản, policy, thứ tự rule, metadata đầu ra, hợp đồng và ca kỳ vọng. Không chỉ lưu một ảnh kết quả.

### Bước 3. Xác định điều kiện và phụ thuộc mới

Có input mới không? Dữ liệu được tạo ở đâu? Có đúng phiên bản không? Kết quả có thêm giá trị hoặc đổi kiểu không?

### Bước 4. Phân vùng tác động

Tìm đầu vào khớp rule mới, các vùng giao, vùng bị che, vùng không có kết quả và vùng cần giữ nguyên. Với First, xét vị trí chèn; với O/P, xét ưu tiên.

### Bước 5. Viết kết quả mong đợi độc lập

Dựa trên nguồn nghiệp vụ. Không dùng kết quả hiện có của hệ thống làm đáp án chỉ vì nó đang chạy.

### Bước 6. Kiểm tra logic và nơi sử dụng

Đối chiếu rule, policy, đầu ra, phân công hoặc tác động khác. Thử cả kết quả chưa hiểu được và dữ liệu chưa xác nhận.

### Bước 7. Ghi phiên bản, hiệu lực và cách theo dõi

Ai xác nhận, áp dụng khi nào, cho đối tượng nào và xem lại bằng dữ liệu gì? Bài chưa tự đặt ngày hiệu lực hoặc người phê chuẩn.

Không cần mọi bảng phải có cùng quy trình phê chuẩn. Cần cơ chế phù hợp tổ chức, rõ quyền và bằng chứng.

## 12. Xây bộ kiểm chứng trước/sau có mục tiêu

Một bộ ca cần tách:

| Nhóm | Mục tiêu |
|---|---|
| Ca thay đổi có chủ đích | Xác minh rule mới tạo kết quả mới đúng phạm vi |
| Ca giữ nguyên | Phát hiện tác động ngoài yêu cầu |
| Ca giao nhau | Kiểm tra policy và ưu tiên |
| Ca biên | Phát hiện <, <=, >, >= không khớp |
| Ca ngoài miền | Kiểm tra không tạo kết quả nghiệp vụ trên đầu vào chưa đạt |
| Ca nơi sử dụng | Kiểm tra kết quả được hiểu và dùng đúng |
| Ca phiên bản/lịch sử | Giữ căn cứ của các quyết định trước |

Mỗi rule mới cần một ca làm chứng nơi nó thật sự được chọn hoặc đóng góp theo policy, nếu đó là mục tiêu. Chỉ thử một dữ liệu có thể khớp rule mà không biết rule nào được chọn chưa đủ.

### 12.1. Ca cũ không phải lúc nào cũng phải giữ nguyên đáp án

Một thay đổi hợp lệ có thể cần sửa kết quả kỳ vọng của một số ca. Phải ghi rõ ca nào đổi và vì sao.

Cũng không giữ một lỗi đã biết để làm hồi quy “giống bản cũ”. Nền cần gồm hành vi đã chấp nhận và các sai lệch đã biết, không coi mọi quan sát cũ là đúng.

### 12.2. Phép thử đảo vị trí có phạm vi

Đảo các rule có thể giúp thấy phụ thuộc First hoặc R. Với bảng U đúng, kỳ vọng kết quả không phụ thuộc vị trí. Với O/P, cần xem ưu tiên riêng.

Đây là cách kiểm tra giả định, không phải cho phép tùy ý đảo một bảng đã có thứ tự nghiệp vụ. Mọi thay đổi dùng thật vẫn cần được quản lý.

## 13. Phiên bản và khôi phục không chỉ là thay tệp

Một thay đổi cần giữ quan hệ giữa:

- Nguồn quy tắc và phiên bản logic.
- Miền/hợp đồng đầu vào.
- Thứ tự rule và ưu tiên đầu ra.
- Cách áp dụng cho phiếu mới hoặc đang mở.
- Kết quả đánh giá và lần phân công.
- Người/thành phần thực hiện.

Nếu tương lai đổi quy tắc, cần xác nhận dùng sự kiện nào để chọn bản áp dụng. Không tự chọn theo ngày gửi, ngày phân công hoặc “luôn bản mới nhất”.

Quay lại bản trước có thể khôi phục một phần logic nhưng chưa tự đảo các tác động đã xảy ra. Những công việc đã tạo, thông báo đã gửi hoặc quyết định đã ghi cần được xem xét theo trạng thái thực tế.

Không chạy lại hàng loạt dữ liệu cũ rồi tạo công việc mới mà chưa có yêu cầu. Có thể đối chiếu lại để phân tích, nhưng phải tách việc tính thử khỏi tác động vận hành.

## 14. Đo rủi ro vận hành sau thay đổi

Bài dùng:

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

Chưa bắt đầu tại chốt báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Một mẫu độc lập:

- 5 phiếu đủ điều kiện đã phân công.
- 1 phiếu sai lần đầu rồi sửa.
- 3 phiếu có chờ 10, 20, 30 phút.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút.
- 1 phiếu đã bắt đầu nhưng thiếu mốc.
- Ngoài nhóm 5 có thêm một phiếu thiếu chứng từ đã bị phân công.

Sai cấp là 20%; chờ trung bình trên ba phiếu đủ mốc là 20 phút. Phiếu thiếu chứng từ bị phân công được báo riêng, không dùng việc tên cấp khớp ngưỡng để coi nó hợp lệ.

Khi so sánh trước/sau, cần cùng định nghĩa, cơ cấu và phạm vi đủ để diễn giải. Nhiều phát hiện hơn sau thêm ghi nhận có thể do quan sát tốt hơn, chưa tự chứng minh logic mới kém hơn.

Giữ mã phiên bản để tìm sai lệch theo đúng phần thay đổi. Không chỉ tổng hợp toàn bộ rồi mất dấu hiệu một bản đang gây lỗi.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Đánh giá vị trí rule mới

Dùng V1/V2 của ca hỗ trợ:

1. Nêu kết quả thay đổi có chủ đích.
2. Chỉ ra ba tổ hợp bị đổi ngoài ý định nếu S04 đứng đầu.
3. Giải thích vì sao S04 đứng sau S03 không được chọn.
4. Nêu thứ tự đúng của V2.
5. Với một phiếu thiếu cả ba phần, phân biệt rule khớp và rule được chọn.

### Bài 2. Phân tích theo policy

Với từng đề nghị, nêu rủi ro:

- A: Unique thêm rule hẹp nằm hoàn toàn trong rule cũ và cùng đầu ra.
- B: First chèn một điều kiện rộng trước các rule cũ.
- C: Rule Order sắp lại dòng để gom theo tên.
- D: Output Order thêm mã mới nhưng chưa khai báo ưu tiên.
- E: Collect thêm một kết quả giống mã đang có.
- F: Any sửa một trong hai rule cùng khớp thành đầu ra khác.
- G: Priority đổi ưu tiên đầu ra mà giữ nguyên mọi hàng rule.

Không chỉ nêu “được” hoặc “không được”; phải nói loại thay đổi có thể xảy ra.

### Bài 3. Giữ đúng quy tắc duyệt chi

Đánh giá:

1. Thêm rule >= 25 triệu → giám đốc vào bảng Unique vẫn có rule >= 20 triệu.
2. Đổi Unique thành First để không còn báo hai rule khớp.
3. Thêm rule thiếu chứng từ → giám đốc cho phiếu đúng 20 triệu.
4. Đổi vị trí hai rule không giao nhau của bảng Unique đúng.
5. Thêm rule chờ lâu thì người khác duyệt thay khi chưa có chính sách.
6. Chỉ thử 25 triệu sau sửa ngưỡng, không thử đúng 20 triệu.

Viết bộ ca tối thiểu để kiểm tra thay đổi ngưỡng mà vẫn giữ điều kiện trước.

### Bài 4. Lập hồ sơ thay đổi

Với S04 trong ca hỗ trợ, ghi:

- Câu hỏi, nguồn và phạm vi giả lập.
- Miền cần đổi và miền phải giữ.
- Vị trí, policy và đầu ra.
- Ca mới, ca hồi quy và dữ liệu chưa xác nhận.
- Nơi sử dụng kết quả.
- Thông tin phiên bản/hiệu lực cần được xác nhận khi triển khai thật.

Không tự tạo tên người ký hoặc ngày triển khai.

### Bài 5. Đọc chỉ số

Dùng mẫu mục 14:

1. Tính tỷ lệ sai cấp và chờ trung bình.
2. Nêu cách báo dữ liệu chưa tính được.
3. Giải thích vì sao sửa cấp không xóa lỗi đầu.
4. Phân loại phiếu thiếu chứng từ bị phân công.
5. Nêu dữ liệu cần để biết sai lệch do logic mới, dữ liệu hay nơi phân công.

## 16. Tự đối chiếu

### Đối chiếu Bài 1

Chỉ tổ hợp B=false, L=false, M=true cần đổi từ TIEP_TUC sang BO_SUNG_MOI_TRUONG.

Chèn S04 đầu làm ba tổ hợp sau đổi sai:

- B=false, L=true, M=true.
- B=true, L=false, M=true.
- B=true, L=true, M=true.

Đứng sau S03 thì S04 bị dòng không hạn chế che hoàn toàn theo First. Thứ tự đúng là S01, S02, S04, S03.

Thiếu cả ba phần có thể khớp nhiều điều kiện nhưng First V2 chọn S01. Cần bằng chứng về rule được chọn nếu muốn biết dòng nào đã tạo kết quả, không chỉ đầu ra cuối.

### Đối chiếu Bài 2

| Đề nghị | Rủi ro cần phân tích |
|---|---|
| A | Unique có nhiều rule khớp ở vùng hẹp, dù đầu ra giống nhau |
| B | Rule mới lấy mất một phần/toàn bộ vùng chọn của rule sau |
| C | Thứ tự danh sách R có thể đổi, không chỉ hình thức trình bày |
| D | Thiếu căn cứ xếp giá trị mới và có thể không phù hợp hợp đồng O |
| E | Danh sách có thể thêm phần tử lặp; nơi dùng không được mặc định tự loại trùng |
| F | Any không còn đáp ứng điều kiện cùng kết quả ở vùng giao |
| G | Kết quả được chọn có thể đổi dù diff các hàng rule bằng không |

Các đề nghị có thể cần hoặc không cần thay đổi nghiệp vụ, nhưng phải có căn cứ và ca kiểm chứng. Không gọi “chỉ metadata” để bỏ đánh giá.

### Đối chiếu Bài 3

1. Tạo giao nhau trên nhóm từ 25 triệu; Unique không chấp nhận nhiều rule khớp dù cùng giám đốc.
2. Không thay thế việc phân tích đúng yêu cầu. Policy đổi có thể che chồng lấn hoặc làm thứ tự thành căn cứ chọn ngoài ý định.
3. Trái bổ sung trước chọn cấp.
4. Nếu miền và điều kiện giữ nguyên, kết quả theo Unique không đổi; vẫn cần bảo đảm nơi sử dụng đúng policy.
5. Chưa có căn cứ quyền thay thế; ghi câu hỏi, không áp dụng.
6. Không phát hiện được lỗi > thay >= tại đúng ngưỡng.

Bộ ca gồm 19.999.999, 20.000.000, 20.000.001 đồng với chứng từ đủ; số 0, âm, thập phân bị chặn trước; đúng 20 triệu thiếu/chưa xác nhận chứng từ chưa được chọn cấp.

Có thể thêm ca gửi lại đổi dữ liệu trong phạm vi giả định trước phân công, để kiểm tra phiên bản hiện tại. Không tự mở quyền sửa sau quyết định.

### Đối chiếu Bài 4

Hồ sơ phải nói rõ S04 chỉ có tác dụng sau S01/S02 không khớp và trước S03. Miền thay đổi là chỉ thiếu môi trường theo ba cờ; các tổ hợp còn lại giữ kết quả V1 theo quy ước V2.

Cần ca chứng minh S04 thật sự được chọn, các ca giao với S01/S02 và ca không thiếu gì. Nếu cờ chưa xác nhận, không thay false; cần đường làm rõ dữ liệu theo hợp đồng.

Kết quả được dùng để hiển thị yêu cầu đầu tiên, không tự tạo toàn bộ task tuần tự. Phiên bản, nguồn xác nhận và hiệu lực thực tế cần được quản trị, chưa tự có từ bài học.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Chờ trung bình trên ba phiếu có hai mốc là **20 phút**.

Báo một phiếu chưa bắt đầu tuổi hàng đợi 40 phút và một phiếu đã bắt đầu thiếu mốc. Không gán bằng 0 hoặc dùng mốc hoàn tất thay bắt đầu.

Sửa là khôi phục một trường hợp, không thay lịch sử phân công đầu. Phiếu thiếu chứng từ bị phân công là lỗi đầu vào riêng, không nằm trong mẫu số sai cấp của bài.

Cần số tiền/chứng từ tại sự kiện, bảng/phiên bản, policy, thứ tự hoặc ưu tiên liên quan, rule khớp/được chọn, đầu ra và phân công đầu thực tế. Nếu đầu ra đúng nhưng phân công sai, cần điều tra nơi sử dụng; nếu đầu ra sai, tiếp tục đối chiếu dữ liệu và logic.

## 17. Hoàn thiện một thay đổi có thể giải thích

Một thay đổi được chuẩn bị tốt cho biết đầu vào nào cần kết quả mới, đầu vào nào giữ nguyên, thứ tự nào có nghĩa và nơi nào sử dụng kết quả. Nó cũng giữ phần chưa biết để xác minh thay vì lấp bằng một rule mặc định.

Khi thêm rule, xem cả policy, metadata ưu tiên, hợp đồng, phiên bản và tác động quy trình. Số dòng thêm ít không đồng nghĩa rủi ro nhỏ; thay đổi nhìn giống sắp xếp vẫn có thể đổi hành vi.

Hồ sơ BA cần nối căn cứ thay đổi, vùng tác động, ca kiểm chứng và bằng chứng sau sửa. Nhờ đó, bảng phát triển mà vẫn giữ đúng ý nghĩa nghiệp vụ và có thể tìm nguyên nhân khi kết quả khác mong đợi.
