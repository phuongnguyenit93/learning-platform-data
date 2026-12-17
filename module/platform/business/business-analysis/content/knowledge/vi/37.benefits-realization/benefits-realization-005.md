# Đối soát số liệu và tránh ghi nhận trùng giữa các sáng kiến

## 1. Vì sao từng báo cáo đúng mà tổng lợi ích vẫn sai?

Hai sáng kiến có thể cùng góp phần cải thiện một quy trình. Mỗi nhóm đều nhìn thấy kết quả và đưa vào báo cáo của mình. Nếu tổng hợp bằng cách cộng các dòng đó, tổ chức có thể ghi nhận cùng một cải thiện hai lần dù không có lỗi cộng số.

Trong mô-đun BUSINESS_ANALYSIS, BA cần nối yêu cầu, quy trình To-Be, quy tắc quyết định, dữ liệu nguồn và giá trị sau thay đổi. Đối soát lợi ích không chỉ hỏi “hai bảng có khớp tổng không?” mà còn hỏi “đang đếm điều gì, kết quả nào được tính một lần và ai đang nhận phần đóng góp?”.

Sau bài học, người học có thể:

- Phân biệt trùng dữ liệu, trùng kết quả và chồng lấn định giá lợi ích.
- Xác định đơn vị đo, khóa đối soát, kỳ, phiên bản và nguồn có thẩm quyền.
- Tổng hợp kết quả của nhiều sáng kiến mà không cộng lặp cùng giá trị.
- Tách kết quả chung khỏi việc phân bổ phần ghi nhận cho các sáng kiến.
- Xử lý dữ liệu thiếu, xung đột, gửi trùng, đến muộn và điều chỉnh sau chốt.
- Trình bày tổng đã đối soát cùng giới hạn, thay vì khẳng định tiết kiệm vượt quá bằng chứng.

**Quy ước:** Các mã sáng kiến, bảng đo, mốc giờ, cách phân bổ và cơ chế đối soát bổ sung đều là **giả lập hoặc đề xuất phục vụ học tập**. Các ca phiếu, hoàn tiền, Fit-Gap CRM, nhà cung cấp và API giao hàng sử dụng bộ dữ kiện giả lập đã giao. Bài không mô tả dữ liệu hoặc năng lực của một hệ thống thực tế.

Đối soát là giải thích được quan hệ giữa các nguồn, phát hiện và xử lý chênh lệch có căn cứ. Không phải ép mọi nguồn về cùng một tổng bằng cách xóa dòng khác biệt.

## 2. Nhận biết những loại ghi nhận trùng khác nhau

| Loại vấn đề | Ví dụ giả lập | Cách xử lý cần có |
|---|---|---|
| Bản ghi lặp | Cùng sự kiện được nhận hai lần | Nhận diện đúng định danh, giữ dấu vết lượt nhận |
| Nhiều phiên bản của một kết quả | Bản xuất cũ và bản điều chỉnh cùng được cộng | Chọn phiên bản có hiệu lực theo quy tắc, giữ lịch sử |
| Trùng kết quả giữa sáng kiến | Hai sáng kiến cùng báo cùng một cặp quan sát cải thiện | Tổng kết quả chung tính một lần, ghi liên kết nhiều sáng kiến |
| Trùng giữa cấp báo cáo | Lợi ích dự án đã nằm trong tổng chương trình nhưng được cộng thêm | Xác định cấp tổng hợp và quan hệ cha–con |
| Chồng lấn thành phần | Giảm làm lại đã nằm trong tổng giảm thời gian xử lý | Làm rõ phần bao hàm, không cộng toàn bộ hai đại lượng |
| Trùng cách định giá | Cùng giờ lao động được định giá thành năng lực và tiền tiết kiệm rồi cộng | Tách cách biểu diễn và chỉ cộng phần giá trị độc lập có căn cứ |
| Trùng kỳ | Tổng lũy kế tháng sau được cộng với lũy kế tháng trước | Dùng kỳ phát sinh hoặc chênh lệch giữa lũy kế phù hợp |
| Trùng phạm vi/cơ sở so sánh | Sáng kiến sau nhận lại cải thiện đã có từ sáng kiến trước | Kiểm tra mức nền, phạm vi và phần tăng thêm |

Một đối tượng có hai bản ghi không nhất thiết bị trùng. Một phiếu có thể có nhiều vòng bổ sung hoặc nhiều quyết định thật; một đơn hàng có hai ý định hoàn tiền khác nhau. Xóa mọi dòng cùng mã đối tượng sẽ làm mất thông tin hợp lệ.

Ngược lại, hai dòng có mã báo cáo khác nhau vẫn có thể đại diện cùng một kết quả. Chỉ dùng mã sáng kiến hoặc mã dòng báo cáo làm khóa không ngăn được ghi nhận trùng giữa sáng kiến.

[Hướng dẫn của Department of Finance về quản lý lợi ích](https://www.finance-ni.gov.uk/articles/implementation-management-monitoring-and-benefits-management) nêu việc xác định ranh giới với các chương trình/dự án khác để tránh tính trùng. Bài dùng nguyên tắc này làm tham khảo; quy định và thủ tục đầu tư của nguồn không tự áp dụng cho tổ chức giả lập.

## 3. Chốt ngữ nghĩa trước khi nối dữ liệu

### 3.1. Đơn vị đo phải đủ cụ thể

Đề xuất mỗi chỉ số hoặc giá trị có một bản định nghĩa:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Kết quả/lợi ích | Cải thiện nào đang được xem xét? |
| Đơn vị | Người, phiếu, vòng chờ, quyết định, ý định giao dịch hay sự kiện? |
| Phạm vi | Quy trình, nhóm, kênh, loại công việc nào? |
| Kỳ và mốc chốt | Đo phát sinh trong kỳ hay lũy kế; dữ liệu đến mốc nào? |
| Chuẩn/mức nền | So với điều gì, phiên bản nào, điều kiện có thể so sánh không? |
| Giá trị và đơn vị tính | Phút, số trường hợp, tỷ lệ, đồng hay giá trị mô hình hóa? |
| Nguồn | Nguồn xác nhận đầu vào, kết quả và hiệu lực là gì? |
| Ngoại lệ | Đang chờ, chưa rõ, thử, hủy, gửi lại, điều chỉnh xử lý thế nào? |
| Điều kiện được cộng | Phần nào độc lập; phần nào thuộc tổng khác? |
| Trách nhiệm | Ai cung cấp, đối soát, giải thích và quyết định cách ghi nhận? |

Hai con số cùng tên “thời gian xử lý” có thể khác nghĩa: một nguồn tính thao tác, nguồn khác tính cả chờ. Không cộng hoặc so trực tiếp trước khi làm rõ.

Một sáng kiến dùng đơn vị người, sáng kiến khác dùng lượt tham gia. Cùng 10 trong hai bảng có thể là 10 người và 10 lượt của 6 người, không phải một chênh lệch cần tự sửa.

### 3.2. Thiết kế khóa theo đối tượng và mục đích

Khóa đối soát đề xuất có thể gồm:

- Mã đối tượng nghiệp vụ: phiếu, đơn, vận đơn hoặc tài khoản phù hợp.
- Định danh kết quả/tác vụ/vòng xử lý đang đo.
- Chỉ số hoặc thành phần lợi ích.
- Kỳ phát sinh và phạm vi tổ chức.
- Phiên bản dữ kiện/quy tắc/phương pháp khi cần.

Không phải mọi trường đều phải ghép thành một khóa duy nhất. Cần phân biệt **định danh kết quả ổn định** với **phiên bản của kết quả**. Nếu đưa phiên bản vào khóa rồi cộng mọi phiên bản như các kết quả độc lập, vẫn tính trùng.

Mã sáng kiến nên được lưu ở quan hệ liên kết giữa sáng kiến và kết quả, thay vì dùng nó để làm một kết quả chung trở thành hai kết quả.

Với dữ liệu thiếu khóa, không tự ghép theo số tiền và giờ gần nhau rồi coi chắc là cùng ý định. Có thể dùng dấu hiệu để tạo danh sách nghi trùng cần xác minh; kết luận trùng phải có căn cứ phù hợp.

### 3.3. Tách bốn lớp thông tin

Đề xuất giữ riêng:

1. **Dấu vết nguồn:** sự kiện, giao dịch, tác vụ và lịch sử nguyên gốc trong phạm vi được phép.
2. **Kết quả đo đã đối soát:** mỗi đơn vị đo với nguồn, phiên bản và trạng thái xác minh.
3. **Đề nghị ghi nhận của sáng kiến:** sáng kiến nào nêu kết quả nào và lý do.
4. **Bảng tổng hợp lợi ích:** những giá trị được cộng, phần loại trùng/chưa đủ cơ sở và cách phân bổ nếu có.

Nhờ tách lớp, một kết quả có thể liên quan hai sáng kiến nhưng chỉ xuất hiện một lần trong tổng chung. Lượt gửi trùng vẫn có thể được đếm ở chỉ số độ ổn định tích hợp, trong khi không tạo thêm một giao dịch nghiệp vụ.

Trong vận dụng thực tế, chỉ đọc và sử dụng dữ liệu theo quyền đã có; báo cáo cần mức chi tiết đủ để truy vết, tránh đưa thông tin cá nhân không cần thiết.

## 4. Quy trình đối soát đề xuất

### Bước 1. Xác định câu hỏi và cấp tổng hợp

Cần biết đang tổng hợp đề nghị, kết quả quan sát hay lợi ích đã xác nhận; cấp sáng kiến, chương trình hay toàn tổ chức. Không cộng một tổng chương trình cùng các dự án con của chính tổng đó.

### Bước 2. Chốt dữ liệu và định nghĩa

Ghi nguồn, kỳ, mốc chốt, phiên bản định nghĩa, đơn vị và cách xử lý ngoại lệ. Có thể dùng bản dữ liệu được chốt để tái lập phép tính; cập nhật sau chốt cần có phiên bản mới.

### Bước 3. Chuẩn hóa cách biểu diễn

Đề xuất chuẩn hóa đơn vị tiền/thời gian, múi giờ, mã và kiểu dữ liệu có căn cứ. Không biến giá trị trống thành 0, hoặc biến chứng từ chưa xác minh thành đủ để thuận tiện tính toán.

### Bước 4. Đối chiếu ở mức chi tiết

So theo khóa đúng để tìm:

- Có ở cả hai nguồn và giá trị phù hợp.
- Có ở một nguồn nhưng chưa thấy ở nguồn kia.
- Cùng định danh nhưng khác giá trị hoặc nội dung.
- Bản gửi lặp, phiên bản cũ hoặc kết quả bị đề nghị ở nhiều sáng kiến.
- Kết quả thật sự khác nhau dù cùng đối tượng cha.

Tổng bằng nhau không chứng minh chi tiết khớp: một dòng thiếu có thể bị bù bởi một dòng thừa cùng giá trị. Ngược lại, tổng khác nhau chưa chắc lỗi nếu nguồn có phạm vi hoặc mốc chốt khác.

### Bước 5. Phân loại chênh lệch và xác minh

Phân biệt trễ, thiếu, xung đột, ngoài phạm vi, thay đổi phiên bản và chưa biết. Giao phần xác minh cho đầu mối phù hợp. Không tự chọn nguồn có số thuận lợi hơn; nguồn có thẩm quyền phải được xác định theo loại dữ kiện.

### Bước 6. Chọn quy tắc tổng hợp và ghi điều chỉnh

Loại phần lặp khỏi phép cộng nhưng giữ liên kết với nguồn và lý do. Nếu chưa xác định được cùng hay khác kết quả, trình bày phần chưa rõ; chưa đưa vào tổng “đã xác nhận” như thể đã giải quyết.

### Bước 7. Kiểm tra cầu nối giữa đề nghị và tổng sau đối soát

Ví dụ cấu trúc:

> Tổng giá trị các đề nghị → loại phần lặp → điều chỉnh khác có căn cứ → tách phần chưa đủ cơ sở → tổng đủ điều kiện của loại báo cáo đang xét.

Các nhóm điều chỉnh phải được định nghĩa không chồng lấn trong cùng phép tính. Một dòng vừa bị loại vì trùng vừa bị loại toàn bộ lần nữa vì chưa đủ dữ liệu sẽ làm tổng bị giảm hai lần.

### Bước 8. Báo cáo và cập nhật có lịch sử

Công bố tổng, phạm vi, phần điều chỉnh, phần chưa rõ, cách ghi nhận đóng góp và giới hạn nhân quả/định giá. Khi có dữ liệu mới, liên kết bản cũ với bản cập nhật; không viết lại thành như lúc chốt trước đã biết.

## 5. Ví dụ: hai sáng kiến cùng đề nghị ghi nhận một kết quả

### 5.1. Dữ liệu nguồn và điều kiện của ví dụ

Hai sáng kiến giả lập:

- **SK-A:** chuẩn hóa cách tiếp nhận.
- **SK-B:** cải thiện phần hỗ trợ chọn cấp.

Cả hai cùng nêu một số kết quả đo. Bảng nguồn có bốn mã O01–O04; **mỗi mã là một cặp quan sát tham chiếu–sau trên tác vụ giả lập tương đương theo phương pháp của bài**. Các cặp tách biệt nhau, cùng đơn vị phút thao tác và cùng phạm vi đo. Mã O không phải mã một yêu cầu gửi lại hay một sáng kiến.

Phương pháp đo cặp được coi là đầu vào thống nhất của bài tập để học cách tổng hợp. Nó chưa phải thiết kế chứng minh nhân quả; các phút dưới không phải tiền tiết kiệm hoặc giá trị đã được xác nhận cho toàn bộ vận hành.

| Mã kết quả đo | Phút thao tác tham chiếu | Phút thao tác sau | Chênh lệch tham chiếu − sau |
|---|---:|---:|---:|
| O01 | 12 | 7 | 5 |
| O02 | 10 | 6 | 4 |
| O03 | 15 | 9 | 6 |
| O04 | 9 | 6 | 3 |
| Tổng bốn cặp | 46 | 28 | 18 |

Kết quả có thể nói là “tổng chênh lệch thao tác của bốn cặp quan sát giả lập là 18 phút”. Chưa gọi đó là mức giảm do riêng SK-A, SK-B hoặc tiền đã tiết kiệm.

### 5.2. Bảng đề nghị của từng sáng kiến

| Sáng kiến | Kết quả được nêu | Giá trị đề nghị, phút |
|---|---|---:|
| SK-A | O01 | 5 |
| SK-A | O02 | 4 |
| SK-A | O03 | 6 |
| SK-B | O02 | 4 |
| SK-B | O03 | 6 |
| SK-B | O04 | 3 |

Từng sáng kiến cộng bảng của mình không sai số học:

- SK-A: 5 + 4 + 6 = **15 phút**.
- SK-B: 4 + 6 + 3 = **13 phút**.
- Cộng thẳng hai đề nghị: **28 phút**.

Nhưng O02 và O03 xuất hiện ở cả hai bảng. Phần được cộng thêm do lặp là 4 + 6 = **10 phút**. Tổng không lặp theo kết quả nguồn là:

> 28 − 10 = **18 phút**, tương ứng bốn kết quả O01–O04.

Có sáu quan hệ sáng kiến–kết quả nhưng chỉ bốn kết quả đo duy nhất. Hai quan hệ bổ sung không phải hai kết quả mới.

Không xóa O02/O03 khỏi một nguồn gốc để làm mất đóng góp của bên đó. Giữ quan hệ hai sáng kiến cùng liên quan, còn phép tổng chung lấy mỗi kết quả đúng một lần.

### 5.3. Cầu nối đối soát

| Bước | Giá trị, phút | Giải thích |
|---|---:|---|
| Tổng đề nghị trước đối soát | 28 | Tổng các dòng sáng kiến |
| Điều chỉnh phần cộng thêm do lặp | −10 | Bỏ một lần cộng của O02 và O03 |
| Tổng kết quả đo không lặp | 18 | Tổng O01–O04 theo nguồn |
| Giá trị lợi ích tiền tệ đã xác nhận | Chưa xác định | Không có căn cứ định giá hoặc hiệu lực tiền mặt |
| Tác động riêng do từng sáng kiến | Chưa xác định | Chưa có thiết kế phân biệt tác động |

Dòng 18 phút không tự chuyển trạng thái thành “lợi ích đã hiện thực hóa”. Cần các điều kiện của hồ sơ lợi ích, mức nền/phương pháp, thời kỳ, chất lượng và cách sử dụng nguồn lực phù hợp với tuyên bố muốn đưa ra.

### 5.4. Hai cách ghi nhận đóng góp — chọn một cách trình bày nhất quán

**Cách đề xuất 1: ghi một kết quả chung.** Sổ tổng có 18 phút chênh lệch đo, liên kết SK-A và SK-B là các sáng kiến góp phần. Chưa chia con số cho từng sáng kiến khi chưa có căn cứ. Đây là cách tránh tạo cảm giác đã xác định tỷ lệ nhân quả.

**Cách đề xuất 2: phân bổ phục vụ quản trị theo quy ước được thống nhất.** Chỉ để minh họa, giả sử phần chung 10 phút được phân bổ **60% cho SK-A, 40% cho SK-B**; O01 thuộc SK-A, O04 thuộc SK-B:

- SK-A: 5 + 60% × 10 = **11 phút được phân bổ**.
- SK-B: 3 + 40% × 10 = **7 phút được phân bổ**.
- Tổng phân bổ: 11 + 7 = **18 phút**.

Tỷ lệ 60/40 là **quy ước giả lập**, không được suy từ bảng đo và không chứng minh phần tác động nhân quả. Trong thực tế chưa thống nhất thì ghi “chưa phân bổ”, không tự chia đôi hoặc tự áp tỷ lệ này.

Hai cách là lựa chọn trình bày cùng một tổng. Không cộng 18 phút chung với 11 + 7 phút phân bổ rồi báo 36 phút.

Quy tắc kiểm soát đề xuất cho mỗi kết quả được phân bổ: tổng phần ghi nhận giữa các sáng kiến không vượt 100%; phần chưa phân bổ phải hiện rõ. Việc tổng tỷ trọng bằng 100% chỉ chứng minh phân bổ đủ theo quy ước, chưa chứng minh các sáng kiến gây ra toàn bộ kết quả.

### 5.5. Không loại trùng theo giá trị số

O02 và O04 lần lượt chênh 4 và 3 phút. Nếu hai kết quả khác nhau tình cờ cùng chênh 4 phút, vẫn phải tính cả hai khi hợp lệ. Ngược lại, cùng O02 nhưng một nguồn ghi 4, nguồn kia ghi 5 là xung đột giá trị, không phải hai cải thiện để cộng.

Câu lệnh kiểu “cộng các giá trị khác nhau” không nhận biết được kết quả nghiệp vụ. Tương tự, chỉ đếm mã sáng kiến duy nhất không xử lý được O02/O03.

SQL minh họa dưới giả định bảng kết quả nguồn đã được đối soát, có đúng một dòng hiện hành cho mỗi mã; bảng đề nghị chỉ liên kết sáng kiến với kết quả. Đây là **cấu trúc giả lập**, không phải lệnh chạy trên cơ sở dữ liệu thật:

~~~sql
WITH selected_outcomes AS (
    SELECT DISTINCT outcome_id
    FROM initiative_claim
    WHERE period_id = :period_id
),
source_outcomes AS (
    SELECT outcome_id, reference_minutes, observed_minutes
    FROM reconciled_outcome
    WHERE period_id = :period_id
      AND verification_status = 'CONFIRMED'
)
SELECT COUNT(*) AS unique_outcome_count,
       SUM(reference_minutes - observed_minutes) AS measured_difference_minutes
FROM source_outcomes s
JOIN selected_outcomes c
  ON c.outcome_id = s.outcome_id;
~~~

Kết quả kỳ vọng cho dữ liệu ví dụ là bốn kết quả và 18 phút. Tham số và tên trạng thái chỉ để minh họa; khi dùng công cụ thực tế phải theo cú pháp và định nghĩa của môi trường tương ứng.

Truy vấn không tự giải quyết nguồn trùng, nhiều phiên bản, thiếu khóa hoặc xung đột. Không tự chọn một dòng bất kỳ hay lấy số lớn nhất làm “dòng đúng”; cần quy tắc xác minh trước bước tổng hợp.

## 6. Những phép tổng hợp không thể cộng thẳng

### 6.1. Tỷ lệ phải trở về tử số và mẫu số

Bộ dữ liệu định tuyến độc lập giả lập có hai nhóm **không giao nhau**, cùng kỳ, cùng quy tắc và cùng định nghĩa “sai cấp ở lần chuyển đầu của phiếu đủ điều kiện”:

| Nhóm | Phiếu đủ điều kiện | Xác định được cấp | Sai cấp trong nhóm xác định được |
|---|---:|---:|---:|
| G1 | 20 | 18 | 1 |
| G2 | 30 | 27 | 3 |
| Tổng | 50 | 45 | 4 |

Tính riêng:

- G1: 1/18 ≈ **5,56%**.
- G2: 3/27 ≈ **11,11%**.
- Tổng: (1 + 3)/(18 + 27) = 4/45 ≈ **8,89%**.
- Bao phủ tổng: 45/50 = **90%**, còn 5 kết quả chưa rõ.

Trung bình đơn giản hai phần trăm là khoảng 8,33%, không phải tỷ lệ sai của tập hợp này. Phải tổng tử/mẫu số phù hợp, hoặc dùng trọng số là mẫu số tương ứng.

Nếu hai nhóm có phiếu trùng nhau, trước tiên phải đối soát ở mức phiếu/lần quyết định; cộng tử và mẫu ngay sẽ vẫn lặp. Nếu hai nguồn dùng quy tắc hay đơn vị khác nhau, chưa thể gộp theo công thức trên.

Độ bao phủ 90% không phải độ chắc chắn 90% hoặc tỷ lệ tuân thủ toàn bộ. Tỷ lệ sai chính xác của cả 50 phiếu chưa biết khi 5 kết quả còn thiếu.

### 6.2. Thời gian chờ khác thời gian thao tác

Đề xuất đo chờ từ lúc phiếu tiền hợp lệ, chứng từ đã xác minh đủ và vào hàng đợi đến lúc người có thẩm quyền bắt đầu xử lý. Đây là định nghĩa cho ví dụ, không phải thời gian đến lúc duyệt xong.

Bộ chờ độc lập giả lập, cùng ngày/múi giờ, chốt 11:00:

| Phiếu | Vào hàng đợi | Bắt đầu xử lý | Tình trạng xác nhận |
|---|---|---|---|
| W1 | 08:00 | 08:30 | Đã bắt đầu |
| W2 | 08:10 | Chưa có | Vẫn chờ tại 11:00 |
| W3 | 08:20 | Thiếu dữ liệu | Chưa rõ |

W1 có **30 phút chờ đã kết thúc**; W2 có **170 phút tuổi chờ còn mở**; W3 chưa tính được, không gán 0 hoặc mặc định đang chờ.

Không cộng các giá trị này như các khoảng chờ đã kết thúc. Không cộng 30 phút chờ với 18 phút thao tác ở mục 5 rồi gọi “48 phút lao động tiết kiệm”: khác đơn vị nghiệp vụ, khác tập đo và chưa có căn cứ tiết kiệm.

Nếu các chặng thời gian không chồng lấn, cùng một hồ sơ và cùng định nghĩa, có thể tính tổng hành trình theo ranh giới đã thống nhất. Nếu hai người làm song song hoặc hai phép đo cùng bao hàm một khoảng, cộng thời lượng có thể không bằng thời gian trôi qua đầu cuối.

### 6.3. Lũy kế và phát sinh trong kỳ

Ví dụ độc lập giả lập: tổng kết quả được ghi nhận lũy kế đến cuối kỳ 1 là 10 đơn vị; đến cuối kỳ 2 là 16 đơn vị, cùng phạm vi/định nghĩa và không có điều chỉnh.

- Lũy kế cuối kỳ 2 là **16**, không phải 10 + 16 = 26.
- Phần phát sinh thêm kỳ 2 là **6** theo các giả định trên.

Nếu có điều chỉnh hồi tố, chênh 6 có thể bao gồm phần sửa kỳ trước. Cần bảng cầu nối tách phát sinh và điều chỉnh, không tự gọi toàn bộ là kết quả mới.

### 6.4. Lợi ích thành phần và lợi ích cuối cùng

Giả lập: tổng thao tác xử lý giảm gồm giảm nhập lại và giảm làm lại. Nếu đã đo tổng thao tác toàn tác vụ, các thành phần có thể nằm trong tổng đó. Có thể báo cả tổng và phân rã để giải thích, nhưng không cộng lại để tạo giá trị lớn hơn.

[Service Manual của Scotland](https://servicemanual.gov.scot/benefits-management) lưu ý một phép đo có thể phản ánh nhiều lợi ích và cần tránh tính trùng; có thể nhóm dưới cùng mục tiêu hoặc lợi ích cuối. Trong bài, việc nhóm cụ thể phải dựa trên phạm vi đo thực tế, không xóa các cải thiện độc lập chỉ vì chúng có liên quan.

### 6.5. Mức nền của sáng kiến sau phải được làm rõ

Ví dụ độc lập giả lập trên cùng kịch bản đo:

- Tham chiếu ban đầu: 100 phút.
- Sau sáng kiến thứ nhất: 80 phút.
- Sau sáng kiến thứ hai: 70 phút.

Chênh lệch mô tả toàn hành trình là 100 − 70 = **30 phút**. Các chặng kế tiếp là 20 và 10 phút. Nếu sáng kiến thứ nhất ghi 20, sáng kiến thứ hai cũng dùng mức 100 để ghi 30, cộng thành 50 sẽ nhận lại phần 20 đã có.

Đây là cách tách số theo mốc, chưa chứng minh tác động nhân quả riêng của mỗi sáng kiến. Cần kiểm tra các thay đổi cùng kỳ, điều kiện đo và thiết kế đánh giá trước khi quy kết.

### 6.6. Không cộng các phương án loại trừ nhau như cùng đạt

Nếu CRM-A và CRM-B là hai phương án thay thế cho một lựa chọn Fit-Gap, lợi ích dự kiến của mỗi phương án là các kịch bản, không phải hai dòng lợi ích đều sẽ đạt để cộng.

Tương tự, giá trị dự báo và giá trị thực tế của cùng lợi ích cần được so sánh, không cộng vào tổng hiện thực hóa. Lợi ích một lần khác lợi ích định kỳ; tổng nhiều kỳ cần thời hạn và giả định nhất quán.

## 7. Đối soát giá trị tiền tệ mà không phóng đại lợi ích

### 7.1. Phân biệt các loại tuyên bố

- **Chênh lệch thời gian quan sát:** kết quả phép đo theo phạm vi cụ thể.
- **Năng lực được giải phóng hoặc sử dụng lại:** cần căn cứ về công việc và nguồn lực.
- **Giá trị tiền tệ mô hình hóa:** có đơn giá, giả định và phương pháp được nêu.
- **Tiết kiệm tiền mặt:** cần bằng chứng chi tiêu/nguồn lực theo cách định nghĩa thực tế.
- **Chi phí tránh được:** cần kịch bản tham chiếu và điều kiện xảy ra phù hợp.

Chúng có thể liên quan nhưng không tự là các lợi ích độc lập. Cùng một giờ được định giá thành năng lực rồi ghi tiếp thành tiền mặt có thể là hai cách biểu diễn cùng phần cải thiện, không phải hai giá trị để cộng.

Chờ ngắn hơn không tự bằng giờ lao động giảm vì người chờ có thể làm việc khác. Tổng hoàn đúng trong ca giao dịch cũng không phải lợi ích tiền tiết kiệm của sáng kiến.

### 7.2. Khi nào cần tách chi phí và tác động bất lợi?

Một sáng kiến có thể giảm thao tác nhưng tăng chi phí vận hành hoặc công việc của đơn vị khác. Nếu báo lợi ích ròng, cần kiểm tra chi phí nào đã nằm trong phương pháp và chi phí nào chưa.

Cầu nối đề xuất cần ghi rõ đang báo:

- Giá trị cải thiện trước chi phí, hay sau những chi phí nào.
- Chi phí một lần hay định kỳ, cùng phạm vi thời gian hay không.
- Phần tiền tệ và phần chưa định giá.
- Giả định, phần chưa đo và quan hệ với sáng kiến khác.

Không trừ cùng một chi phí hai lần ở cấp sáng kiến và chương trình. Ngược lại, không bỏ chi phí chung chỉ vì không sáng kiến nào tự nhận. Phân bổ chi phí phục vụ quản trị cũng cần cơ sở và dấu vết, tương tự phân bổ kết quả.

Bài không đưa khuyến nghị đầu tư hoặc hạch toán cụ thể. Trong áp dụng thực tế, cách xác nhận tiền tệ cần phối hợp với đầu mối tài chính theo định nghĩa và bằng chứng của tổ chức.

## 8. Áp dụng vào các ca nghiệp vụ độc lập

Các ca dưới độc lập với nhau và với O01–O04, G1/G2, W1–W3. Không cộng số tiền, số sự kiện hoặc phần trăm giữa chúng.

### 8.1. Phiếu: điều kiện nghiệp vụ quyết định tập được tính

Giữ đúng thứ tự:

1. Kiểm tra tiền là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả lại bổ sung **trước khi chọn cấp**.
3. Tiền hợp lệ, đủ chứng từ: trưởng bộ phận duyệt **dưới 20 triệu đồng**, giám đốc duyệt **từ 20 triệu đồng**.

Đúng 20 triệu đồng thuộc giám đốc. Có tệp tải lên chưa chứng minh đủ chứng từ theo tiêu chí nghiệp vụ. Với tình trạng chứng từ chưa xác minh được, **đề xuất** giữ để làm rõ trước khi chọn cấp; cần thống nhất cách xử lý trường hợp chưa biết.

Khi đối soát các sáng kiến liên quan phiếu:

- Dùng cùng phiên bản dữ kiện và quy tắc tại thời điểm quyết định.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ vẫn được chuyển là vi phạm đầu vào/thứ tự, báo riêng với sai cấp của tập đủ điều kiện.
- Nếu cùng một lần sai được phát hiện bởi sáng kiến dữ liệu và sáng kiến quy trình, đó vẫn là một lần sai trong tổng chung.
- Lần chuyển sai đã sửa vẫn sai trong chỉ số lần chuyển đầu.
- Nếu phiếu được bổ sung rồi đánh giá lại, phân biệt vòng/lần quyết định thật, không xóa mọi bản ghi cùng mã phiếu.

Quy tắc chọn cấp không đủ để tự kết luận đã duyệt nội dung, chi tiền hoặc hoàn thành toàn bộ quy trình. Tương tự, số lỗi được phát hiện không tự bằng số lỗi đã tránh được nhờ một sáng kiến.

### 8.2. Hoàn tiền: ba lượt gửi không phải ba ý định

Dữ kiện giả lập: đơn hàng **900.000 đồng** có hai ý định hoàn lần lượt **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Nếu hai ý định có hiệu lực đúng một lần và nguồn giao dịch xác nhận:

- Tổng hoàn **500.000 đồng**.
- Phần giá trị đơn còn **400.000 đồng**.
- Bản gửi trùng không tạo thêm ý định hoàn.

Đề xuất đối soát theo các lớp:

| Lớp | Điều cần xác định |
|---|---|
| Đơn hàng | Đúng đơn 900.000 đồng và phạm vi giao dịch liên quan |
| Ý định hoàn | Hai ý định riêng, với định danh phù hợp |
| Lượt gửi/nhận | Lần gửi lại của ý định thứ hai; xác nhận từ nhật ký |
| Hiệu lực giao dịch | Nguồn giao dịch xác nhận số lần và số tiền thực sự có hiệu lực |
| Ghi nhận sáng kiến | Nếu nhiều sáng kiến cùng nêu một hiệu quả, chỉ cộng một lần ở cấp tổng |

Cùng số tiền chưa đủ để kết luận cùng ý định. Phản hồi đã nhận không chứng minh tiền đã hoàn; kết quả chưa rõ không chứng minh thất bại.

Nếu nguồn xác nhận bản gửi trùng đã tạo thêm hiệu lực, không loại bản đó khỏi sự thật nghiệp vụ chỉ vì nó “đáng lẽ là trùng”. Cần báo sai lệch và xử lý theo quy trình được phép; khử trùng báo cáo không đảo ngược giao dịch.

Ngược lại, nếu không có hiệu lực trùng, chưa thể gọi 200.000 đồng là “tiền đã tiết kiệm nhờ chống lặp” mà không có căn cứ cho kịch bản đối chiếu và tuyên bố lợi ích. Một thiết kế xử lý đúng chưa tự chứng minh khoản tiền chắc chắn đã tránh mất.

Khi kết quả chưa rõ, đề xuất đối soát theo cùng ý định/cơ chế liên kết đã thống nhất, không tự tạo ý định mới không liên quan. Bài chỉ phân tích dữ liệu học tập, không thực hiện hoàn tiền thật.

### 8.3. Fit-Gap: hai CRM là hai phương án so sánh

Bài Fit-Gap có đúng **CRM-A và CRM-B**, cùng bộ yêu cầu, tiêu chí và phiên bản để so sánh.

Đề xuất ghi riêng:

- Khả năng đã có bằng chứng và phần chưa xác minh.
- Khoảng trống, cấu hình/tùy biến, tác động và giả định chi phí.
- Lợi ích dự kiến của mỗi phương án theo kịch bản.
- Phần phụ thuộc vào thay đổi quy trình, dữ liệu hoặc sáng kiến khác.

Không cộng lợi ích của hai phương án thay thế như cùng được triển khai. Nếu cùng khả năng được cả sáng kiến CRM và sáng kiến dữ liệu nêu, cần liên kết tới kết quả chung; không nhân đôi chỉ vì có hai hồ sơ đề xuất.

Thiếu bằng chứng/chi phí/tiêu chí cần thiết thì chưa chọn bên thắng. Bản mẫu chưa chứng minh năng lực sản phẩm thật. Bảng Fit-Gap đầy đủ là sản phẩm phân tích, chưa phải lợi ích vận hành đã đạt.

### 8.4. Nhà cung cấp: ba hồ sơ độc lập, loại trước chấm

Ba hồ sơ **NCC1, NCC2, NCC3 độc lập với bài CRM**.

Giả lập bổ sung để minh họa: NCC1 và NCC3 chứng minh đáp ứng điều kiện bắt buộc; NCC2 chưa chứng minh đủ. NCC2 bị loại trước vòng chấm điểm. Không dùng giá hoặc điểm trình diễn bù điều kiện bắt buộc.

Bài chưa cung cấp nội dung điều kiện, trọng số và điểm. Không tự thêm yêu cầu chứng chỉ thực tế, xếp hạng NCC1/NCC3 hoặc chọn bên thắng.

Về tránh tính trùng: nhiều báo cáo đánh giá có thể trích cùng bằng chứng nhà cung cấp; đó không tự là nhiều khả năng độc lập. Chi phí đã bao gồm trong một gói cũng không nên được cộng lại toàn bộ dưới một dòng riêng mà không kiểm tra phạm vi.

Nếu quy trình cho phép bổ sung hồ sơ và đánh giá lại, giữ phiên bản, bằng chứng mới và lịch sử. Không cộng điểm hoặc kết quả các phiên bản như các hồ sơ nhà cung cấp mới; cũng không sửa quá khứ thành như NCC2 luôn đã đủ.

### 8.5. API giao hàng: đối soát theo vận đơn và sự kiện

Giả lập bổ sung: nguồn xác nhận vận đơn **WB001** có trình tự nghiệp vụ **E1 → E2 → E3**. Hệ thống nhận **E1, E3, E3, E2**.

Theo khóa **(mã vận đơn, mã sự kiện)**:

- Có **4 lượt nhận**.
- Có **3 định danh sự kiện duy nhất**.
- E3 gửi trùng, E2 đến muộn.
- Sau lượt cuối, tập đã nhận không thiếu E1–E3 so với tập nguồn xác nhận.

Trình tự được biết từ nguồn, không suy từ tên mã hay thứ tự mạng. E2 đến muộn không được làm tiến độ lùi theo trình tự đã xác nhận nếu không có quy tắc khác cho phép.

Nhận đủ chưa chứng minh áp dụng đúng, không có hiệu lực trùng hoặc trạng thái đích đúng. Cần đối chiếu dấu vết xử lý/hiệu lực. Cùng khóa khác nội dung là xung đột cần xác minh, không mặc định một bản sao hợp lệ.

Muốn gọi sự kiện thất lạc cần tập kỳ vọng và mốc/thời hạn đối soát đã thống nhất. Chưa thấy sự kiện tại một thời điểm chưa đủ để kết luận mất. Thông điệp đã đến nhưng thiếu mã sự kiện là vấn đề dữ liệu khác với sự kiện không đến.

Nếu hai sáng kiến giám sát và tích hợp cùng báo “đã phát hiện E3 trùng”, tổng sự kiện trùng của WB001 không tăng lên hai chỉ vì hai bên phát hiện. Có thể ghi hai bên liên quan, còn đơn vị kết quả giữ nguyên.

Bài không tự đặt tên trạng thái, chính sách thông báo hoặc cam kết thời gian cho hệ thống giao hàng.

## 9. Giữ sổ điều chỉnh và phân định trách nhiệm

### 9.1. Điều chỉnh tổng phải có khả năng giải thích

Cấu trúc sổ điều chỉnh đề xuất:

| Trường | Nội dung |
|---|---|
| Mã điều chỉnh | Định danh riêng để truy vết |
| Kết quả/đề nghị liên quan | Khóa nguồn và các dòng sáng kiến |
| Bản báo cáo/kỳ | Phần tổng hợp nào bị ảnh hưởng |
| Trước và sau | Giá trị, đơn vị và trạng thái |
| Loại chênh lệch | Trùng, xung đột, sai phạm vi, phiên bản, trễ hoặc chưa rõ |
| Lý do và bằng chứng | Vì sao cần đổi, dựa trên nguồn nào |
| Người xử lý/xem xét | Đầu mối và vai trò theo cơ chế thực tế |
| Thời điểm hiệu lực | Điều chỉnh áp dụng từ đâu, có sửa kỳ trước không |
| Phụ thuộc còn mở | Cần thêm gì để kết luận phần chưa rõ |

Ví dụ giả lập: điều chỉnh D01 bỏ một lần cộng O02 là −4 phút; D02 bỏ một lần cộng O03 là −6 phút. Tổng điều chỉnh −10 phút, cầu nối từ 28 tới 18. Đây là điều chỉnh **phép cộng đề nghị**, không xóa kết quả nguồn hoặc phủ nhận cả hai sáng kiến đều có thể đóng góp.

Nếu một dòng trước đó đã bị loại trùng rồi sau lại được xác định sai nguồn, kiểm tra hiệu lực các điều chỉnh để không trừ cùng dòng hai lần. Sổ điều chỉnh cần nói rõ đang điều chỉnh lớp dữ liệu nào.

### 9.2. Trách nhiệm đề xuất

| Vai trò | Phần việc |
|---|---|
| BA/người phân tích | Làm rõ định nghĩa, khóa, quan hệ sáng kiến–kết quả; đối chiếu và giải thích chênh lệch |
| Chủ dữ liệu | Xác minh nguồn, phiên bản, chất lượng và quyền sử dụng |
| Chủ sở hữu lợi ích từng sáng kiến | Giải thích đề nghị, phụ thuộc và cách sử dụng kết quả |
| Đầu mối tổng hợp danh mục/chương trình | Giữ tổng chung, quan hệ cha–con và quy tắc ghi nhận giữa sáng kiến |
| Tài chính | Phối hợp kiểm tra tuyên bố giá trị tiền tệ và chi phí trong phạm vi thực tế |
| Chủ quy trình/nhóm giải pháp | Xác minh điều kiện nghiệp vụ hoặc hành vi hệ thống liên quan |
| Người có trách nhiệm quyết định | Giải quyết phương án phân bổ/điều chỉnh vượt quyền theo cơ chế tổ chức |

Các vai trò và cơ chế trên là đề xuất. Một người có thể kiêm nhiệm, nhưng cần phân biệt phần xác minh dữ liệu, đề nghị lợi ích và tổng hợp. Không để một nhóm tự nhận toàn bộ kết quả chung mà không đối chiếu với bên còn lại.

Nếu chưa thống nhất phân bổ, có thể giữ tổng kết quả chung và trạng thái chưa phân bổ. Không cần bịa tỷ lệ để báo cáo trông hoàn chỉnh.

### 9.3. Xử lý đến muộn và sửa sau chốt

Đề xuất ghi riêng:

- Kết quả thực sự phát sinh trong kỳ mới.
- Kết quả thuộc kỳ cũ nhưng nhận muộn.
- Điều chỉnh giá trị hoặc phân loại đã báo.
- Thay đổi phương pháp/định nghĩa.

Một kết quả kỳ cũ xuất hiện muộn không tự là lợi ích mới của sáng kiến kỳ này. Khi báo lại, nêu tác động tới kỳ trước và tổng lũy kế; không cộng vào cả hai kỳ như hai kết quả.

Mốc chốt giúp tái lập báo cáo, không làm thông tin đến muộn mất giá trị. Bản cập nhật cần liên kết bản cũ, giữ lý do và phạm vi đổi.

## 10. Trình bày kết quả sau đối soát

Báo cáo ngắn nên cho biết:

1. Tổng nào được tổng hợp: đề nghị, kết quả đo hay lợi ích đã xác nhận.
2. Đơn vị, phạm vi, kỳ, mốc chốt và phiên bản.
3. Cầu nối từ tổng trước tới sau đối soát.
4. Phần lặp, xung đột, thiếu hoặc chưa đủ cơ sở.
5. Cách ghi nhận đóng góp, phần chưa phân bổ và giới hạn nhân quả/định giá.
6. Hành động tiếp theo, đầu mối và bằng chứng cần có.

Ví dụ giả lập:

> SK-A đề nghị 15 phút, SK-B đề nghị 13 phút. Hai kết quả O02/O03 cùng được nêu, tạo phần cộng lặp 10 phút. Tổng chênh lệch thao tác của bốn cặp quan sát nguồn sau loại phần cộng thêm là 18 phút. Các quan hệ đóng góp của cả hai sáng kiến được giữ; chưa có căn cứ xác định tỷ lệ tác động riêng hoặc tiền tiết kiệm. Nếu dùng phân bổ quản trị, cần ghi quy ước riêng và không cộng số phân bổ thêm vào tổng chung.

Không viết “đã tạo 28 phút lợi ích” khi chưa đối soát. Cũng không viết “chỉ SK-A tạo ra phần lặp” chỉ vì chọn giữ dòng ở bảng A để tính: lựa chọn dòng đại diện không chứng minh nhân quả.

Đối với dữ liệu chưa rõ, báo phạm vi chưa xác định và cách xử lý. Một tổng nhỏ hơn nhưng có thể giải thích tốt hơn tổng lớn được tạo bởi cộng lặp và giả định không công bố.

## 11. Bài tập thực hành

Các bài dùng dữ liệu giả lập trong bài. Hãy tự làm trước khi xem mục 12.

### Bài 1. Phân loại trùng và chọn đơn vị

Với từng trường hợp, nêu loại vấn đề, đơn vị/khóa cần kiểm tra và điều chưa thể kết luận:

a. Hai sáng kiến cùng nêu O02 nhưng có mã dòng báo cáo khác nhau.

b. Hai ý định hoàn khác nhau có cùng số tiền.

c. Cùng một mã sự kiện trên cùng vận đơn được nhận hai lần với nội dung khác nhau.

d. Báo cáo tháng 1 là 10 lũy kế, tháng 2 là 16 lũy kế.

e. Một bảng đo thao tác, bảng kia đo cả chờ nhưng đều ghi “thời gian xử lý”.

f. Một chương trình cộng tổng của mình với toàn bộ lợi ích dự án con đã có trong tổng đó.

### Bài 2. Đối soát SK-A và SK-B

Dùng O01–O04:

1. Tính tổng đề nghị từng sáng kiến và tổng trước đối soát.
2. Xác định kết quả lặp, phần cộng thêm và tổng đo không lặp.
3. Lập cầu nối điều chỉnh theo từng kết quả.
4. Tính phần phân bổ minh họa nếu phần chung 10 phút chia 60/40 và phần riêng giữ nguyên.
5. Giải thích vì sao phân bổ không chứng minh nhân quả và không được cộng thêm vào tổng chung.
6. Nếu SK-B ghi O02 là 5 phút thay vì 4 phút, cần làm gì trước khi tổng hợp?

### Bài 3. Gộp tỷ lệ và đọc thời gian chờ

1. Từ G1/G2, tính tỷ lệ sai cấp chung và độ bao phủ. Vì sao không lấy trung bình hai phần trăm?
2. Nếu hai nhóm có hồ sơ trùng nhau, bước nào phải làm trước?
3. Từ W1–W3, tính chờ đã kết thúc và tuổi chờ còn mở; trình bày W3 thế nào?
4. Có thể cộng chờ W1 với 18 phút thao tác ở mục 5 để báo giờ lao động tiết kiệm không?
5. Nêu cách xử lý tiền không hợp lệ, thiếu chứng từ và đúng 20 triệu đồng khi lập tập sai cấp.

### Bài 4. Mức nền, thành phần và định giá

1. Với mốc 100 → 80 → 70 phút, tính chênh lệch toàn hành trình và hai chặng kế tiếp. Sai ở đâu nếu cộng 20 và 30?
2. Một tổng thao tác đã bao gồm giảm làm lại; có được cộng toàn bộ giảm làm lại vào tổng lần nữa không?
3. Khi một giờ được báo thành năng lực và giá trị tiền mô hình hóa, cần kiểm tra gì trước khi cộng?
4. Dữ kiện nào còn thiếu để gọi tiền tiết kiệm thực tế?
5. Có thể cộng lợi ích dự kiến của hai CRM thay thế nhau hoặc cộng dự báo với thực tế của cùng lợi ích không?

### Bài 5. Đối soát các ca độc lập

1. Đơn 900.000 đồng có ý định hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai trùng. Viết kết quả kỳ vọng, đơn vị đối soát và bằng chứng hiệu lực cần có.
2. Nếu bản trùng đã tạo giao dịch thật, có thể chỉ xóa dòng khỏi báo cáo để coi đã giải quyết không?
3. Với ba hồ sơ NCC1–NCC3, nêu nguyên tắc loại trước chấm và điều chưa thể xếp hạng.
4. Với WB001 nhận E1, E3, E3, E2, tính lượt nhận/định danh; nêu giới hạn kết luận.
5. Trước khi nói một sự kiện mất, cần thêm gì? Nếu hai sáng kiến cùng phát hiện E3 trùng, tổng sự kiện trùng có tăng gấp đôi không?

### Bài 6. Lập sổ điều chỉnh và báo cáo

Dùng SK-A/SK-B, viết:

- Hai dòng điều chỉnh cho O02/O03.
- Một đoạn báo cáo gồm tổng trước/sau, đơn vị, lý do điều chỉnh và giới hạn.
- Vai trò xác minh nguồn, giải thích đề nghị và giữ tổng chung được đề xuất.
- Cách xử lý nếu chưa thống nhất phân bổ hoặc có kết quả kỳ cũ đến muộn.

Không tự thêm số tiền tiết kiệm, tỷ lệ nhân quả hoặc kết quả đã xác nhận ngoài dữ liệu bài.

## 12. Gợi ý đáp án tự đối chiếu

### Bài 1

a. Trùng kết quả giữa sáng kiến; cần định danh kết quả, chỉ số, kỳ, phạm vi và phiên bản nguồn. Mã dòng đề nghị khác không tạo kết quả mới; chưa biết phần tác động riêng.

b. Không tự coi là trùng. Cần mã đơn và định danh ý định/yêu cầu cùng nguồn giao dịch. Số tiền bằng nhau không đủ làm khóa.

c. Xung đột nội dung trên cùng khóa, không mặc nhiên là bản sao hợp lệ. Cần nguồn và quy tắc xác minh; chưa biết nội dung đúng hoặc hiệu lực đã áp dụng.

d. Trùng kỳ nếu cộng lũy kế. Với cùng phạm vi và không điều chỉnh, cuối tháng 2 là 16, phần thêm là 6, không phải 26.

e. Khác định nghĩa; cần chốt ranh giới và đơn vị. Chưa so/cộng trực tiếp chỉ vì trùng tên chỉ số.

f. Trùng giữa cấp báo cáo. Cần quan hệ cha–con và phạm vi đã bao gồm; chọn tổng ở đúng cấp, không cộng phần con lần nữa.

### Bài 2

1. SK-A **15 phút**, SK-B **13 phút**, tổng đề nghị **28 phút**.
2. O02/O03 lặp; phần cộng thêm **4 + 6 = 10 phút**; tổng đo không lặp **18 phút** trên bốn kết quả.
3. Điều chỉnh đề xuất: D01 bỏ một lần cộng O02 **−4 phút**; D02 bỏ một lần cộng O03 **−6 phút**. Cầu nối 28 − 4 − 6 = 18.
4. SK-A: 5 + 60% × 10 = **11 phút phân bổ**. SK-B: 3 + 40% × 10 = **7 phút phân bổ**.
5. Tỷ lệ 60/40 chỉ là quy ước giả lập; chưa có thiết kế xác định tác động riêng. 11 + 7 phân rã tổng 18, không phải phần thêm. Không cộng thành 36.
6. Cùng O02 khác giá trị là xung đột. Đối chiếu nguồn, kỳ, phiên bản, định nghĩa và phép đo; chưa cộng cả 4 và 5, chưa tự lấy lớn nhất hoặc dòng mới nhất nếu chưa có quy tắc chọn phiên bản.

### Bài 3

1. Sai cấp chung 4/45 ≈ **8,89%**, bao phủ 45/50 = **90%**, còn 5 chưa rõ. Mẫu số khác nhau nên không trung bình đơn giản hai tỷ lệ; dùng tổng tử/mẫu phù hợp.
2. Đối soát khóa hồ sơ/lần quyết định, loại phần cộng lặp và giải quyết xung đột trước khi gộp.
3. W1 **30 phút chờ kết thúc**; W2 **170 phút tuổi chờ mở** tại 11:00; W3 chưa rõ, không gán 0 hoặc tự coi đang chờ.
4. Không. Khác tập đo, khác ý nghĩa chờ/thao tác và chưa có căn cứ giờ lao động hoặc tiền tiết kiệm.
5. Tiền phải nguyên dương trước. Phiếu không hợp lệ hoặc thiếu chứng từ đã chuyển là vi phạm đầu vào/thứ tự, báo riêng với sai cấp của tập đủ điều kiện. Tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp. Đúng 20 triệu, đủ chứng từ chọn giám đốc.

### Bài 4

1. Toàn hành trình **30 phút**; hai chặng **20** và **10 phút**. Cộng 20 + 30 nhận lại phần 20 đã có vì sáng kiến sau dùng lại mức nền ban đầu.
2. Không cộng phần đã bao hàm lần nữa. Có thể trình bày tổng và phân rã, kiểm tra các thành phần có độc lập/chồng lấn không.
3. Kiểm tra có cùng giờ nguồn, cùng kỳ, cùng đối tượng và hai cách biểu diễn cùng giá trị không; không mặc định hai lợi ích độc lập.
4. Cần cách định nghĩa tiền tệ thực tế, nguồn chi tiêu/nguồn lực, cơ sở so sánh, phương pháp định giá nếu có, chi phí phát sinh và điều kiện hiện thực hóa. Thời gian quan sát chưa tự tạo tiền mặt.
5. Không cộng các kịch bản thay thế như cùng đạt; dự báo và thực tế cùng lợi ích để đối chiếu, không cộng. Phải kiểm tra quan hệ các dòng trước khi tổng hợp.

### Bài 5

1. Khi hai ý định có hiệu lực đúng một lần: tổng hoàn **500.000 đồng**, phần giá trị đơn còn **400.000 đồng**. Đối soát đơn, ý định/yêu cầu và giao dịch nguồn; lượt gửi/nhận không chứng minh hiệu lực.
2. Không. Phải giữ sự thật giao dịch và xử lý sai lệch theo quy trình được phép. Khử trùng phép báo cáo không đảo ngược tiền hoặc làm giao dịch chưa từng xảy ra.
3. Theo giả lập, NCC1/NCC3 đủ điều kiện vào chấm, NCC2 chưa chứng minh đủ nên loại trước chấm. Giá/điểm khác không bù điều kiện bắt buộc. Chưa có điểm và trọng số nên chưa xếp hạng hai hồ sơ còn lại; ba hồ sơ độc lập với CRM.
4. **4 lượt nhận**, **3 định danh duy nhất** theo vận đơn/sự kiện; E3 trùng, E2 muộn. Sau lượt cuối không thiếu E1–E3 trong tập nhận đã được nguồn xác nhận. Chưa chứng minh áp dụng/trạng thái/hiệu lực đúng; không suy trình tự từ mã hoặc mạng.
5. Cần tập kỳ vọng, khóa và mốc/thời hạn đối soát đã thống nhất cùng xác minh nguồn. Cùng khóa khác nội dung cần xử lý xung đột. Hai sáng kiến phát hiện cùng bản trùng không tạo hai bản trùng nghiệp vụ; giữ một kết quả và hai quan hệ đóng góp.

### Bài 6

Hai dòng có thể ghi:

| Mã | Phần điều chỉnh | Giá trị | Căn cứ |
|---|---|---:|---|
| D01 | Bỏ một lần cộng O02 khỏi tổng các đề nghị | −4 phút | O02 là cùng kết quả nguồn trong hai sáng kiến |
| D02 | Bỏ một lần cộng O03 khỏi tổng các đề nghị | −6 phút | O03 là cùng kết quả nguồn trong hai sáng kiến |

Cần bổ sung kỳ/bản báo cáo, nguồn, người xử lý/xem xét, thời điểm và liên kết thực tế khi áp dụng. Không xóa quan hệ đóng góp hoặc nguồn đo.

Một đoạn báo cáo phù hợp:

> Tổng đề nghị của SK-A/SK-B là 28 phút. Hai kết quả O02/O03 được cộng ở cả hai bên, tạo phần lặp 10 phút. Sau điều chỉnh, tổng chênh lệch thao tác của bốn cặp quan sát nguồn là 18 phút; đây chưa phải tiền tiết kiệm hoặc tác động nhân quả riêng của sáng kiến. Các quan hệ đóng góp được giữ và phần phân bổ, nếu có, được trình bày như phân rã cùng tổng.

Đề xuất chủ dữ liệu xác minh nguồn; chủ lợi ích từng sáng kiến giải thích đề nghị; BA hỗ trợ khóa/định nghĩa và cầu nối; đầu mối danh mục giữ tổng chung. Phần tiền tệ phối hợp tài chính khi có tuyên bố tương ứng.

Chưa thống nhất thì giữ tổng chung với trạng thái chưa phân bổ, không tự chia tỷ lệ. Kết quả kỳ cũ đến muộn cần liên kết kỳ phát sinh và bản cập nhật, tách điều chỉnh khỏi kết quả mới; không cộng ở cả kỳ cũ và kỳ mới như hai kết quả khác nhau.
