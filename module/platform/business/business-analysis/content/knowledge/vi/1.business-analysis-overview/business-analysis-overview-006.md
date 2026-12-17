# Phân biệt phân tích nghiệp vụ với phân tích dữ liệu kinh doanh

Phân tích nghiệp vụ và phân tích dữ liệu kinh doanh đều hỗ trợ quyết định, nhưng tập trung vào những câu hỏi khác nhau. **Phân tích nghiệp vụ làm rõ nhu cầu thay đổi và đề xuất cách đáp ứng nhu cầu để tạo giá trị. Phân tích dữ liệu kinh doanh khai thác dữ liệu để mô tả, giải thích, dự báo hoặc hỗ trợ quyết định về hoạt động kinh doanh.** Hai hoạt động thường cần nhau và có thể do cùng một người thực hiện.

Trong module BUSINESS_ANALYSIS, người học sẽ khảo sát nhu cầu, mô hình hóa quy trình bằng BPMN, diễn đạt quy tắc bằng DMN, đặc tả và nghiệm thu yêu cầu, đối soát bằng SQL, đánh giá phương án và theo dõi giá trị sau thay đổi. Việc dùng dữ liệu hoặc viết SQL trong những công việc này không tự động biến toàn bộ công việc thành phân tích dữ liệu kinh doanh. Cần nhìn vào mục đích của từng hoạt động và quyết định mà nó hỗ trợ.

Sau bài học, bạn có thể:

- Phân biệt hai hoạt động qua câu hỏi, đối tượng phân tích và đầu ra cần bàn giao.
- Nhận diện phần giao nhau mà không chia trách nhiệm thành các ranh giới cứng nhắc.
- Phối hợp quy tắc nghiệp vụ với dữ liệu để tránh kết luận sai từ những bản ghi gửi trùng.
- Xác định khi nào cần khảo sát, mô hình hóa, truy vấn dữ liệu hoặc kết hợp các cách này.

## 1. Làm rõ thuật ngữ trước khi phân công công việc

Trong bài này:

- **Business Analysis** được gọi là **phân tích nghiệp vụ**. Trọng tâm là hiểu nhu cầu, bối cảnh, bên liên quan, khả năng đáp ứng và giá trị của thay đổi.
- **Business data analysis / Business Analytics** được dùng theo nghĩa **phân tích dữ liệu kinh doanh**. Trọng tâm là dùng dữ liệu và phương pháp phân tích để tạo thông tin hỗ trợ quyết định kinh doanh.

Cách đặt tên chức danh ở mỗi tổ chức có thể khác nhau. Chữ viết tắt “BA” có thể gây nhầm nếu chỉ dùng tên mà không mô tả công việc. Khi trao đổi, hãy nói rõ người đó cần trả lời câu hỏi gì và tạo ra kết quả nào.

Một BA có thể kiểm tra số liệu bằng SQL. Một chuyên viên phân tích dữ liệu có thể phỏng vấn người dùng và làm rõ định nghĩa chỉ số. Công cụ không phải tiêu chí đủ để xác định bản chất hoạt động.

## 2. So sánh theo mục đích và bằng chứng cần tạo

| Góc nhìn | Phân tích nghiệp vụ | Phân tích dữ liệu kinh doanh |
|---|---|---|
| Câu hỏi thường gặp | Vì sao cần thay đổi? Ai bị ảnh hưởng? Giải pháp phải đáp ứng điều gì? | Điều gì đang xảy ra? Mức độ bao nhiêu? Có mẫu hình hoặc khác biệt nào? |
| Đối tượng phân tích | Nhu cầu, quy trình, quy tắc, trách nhiệm, yêu cầu, phương án và giá trị | Dữ liệu giao dịch, sự kiện, chỉ số, xu hướng, phân bố và mối liên hệ |
| Nguồn bằng chứng | Phỏng vấn, quan sát, tài liệu, quy định, dữ liệu vận hành và phản hồi | Dữ liệu có cấu trúc hoặc phi cấu trúc, kết hợp hiểu biết về nghiệp vụ và nguồn tạo dữ liệu |
| Hoạt động điển hình | Khảo sát, mô hình hóa BPMN, mô tả quy tắc DMN, phân tích Fit-Gap, đặc tả, hỗ trợ nghiệm thu | Kiểm tra chất lượng dữ liệu, truy vấn, tổng hợp, trực quan hóa, phân tích thống kê hoặc mô hình dự báo khi phù hợp |
| Đầu ra điển hình | Mô hình quy trình, danh sách yêu cầu, quy tắc nghiệp vụ, tiêu chí nghiệm thu, phân tích phương án | Bộ dữ liệu đã kiểm tra, truy vấn, báo cáo, bảng điều khiển, kết quả phân tích và giới hạn diễn giải |
| Quyết định được hỗ trợ | Có nên thay đổi, thay đổi điều gì và cần đáp ứng những điều kiện nào? | Dữ liệu cho thấy gì và quyết định nào có cơ sở từ bằng chứng đó? |
| Rủi ro thường gặp | Giải quyết sai nhu cầu, bỏ sót bên liên quan hoặc mô tả yêu cầu thiếu điều kiện | Đếm sai đơn vị, dữ liệu thiếu hoặc trùng, định nghĩa chỉ số sai hoặc suy diễn quá mức |

Bảng này mô tả trọng tâm thường gặp, không quy định độc quyền công việc. Một báo cáo dữ liệu có thể là thành phần của giải pháp nghiệp vụ. Ngược lại, muốn phân tích đúng dữ liệu thường phải làm rõ quy trình và quy tắc tạo ra dữ liệu đó.

### Ba phát biểu giúp nhận diện trọng tâm

**“Mỗi yêu cầu hoàn tiền được nhận diện bằng thông tin nào để biết đây là lần gửi lại?”** là câu hỏi làm rõ khái niệm và quy tắc nghiệp vụ. Nó quyết định giải pháp cần hoạt động thế nào.

**“Trong kỳ có bao nhiêu lần gửi lại và bao nhiêu khoản hoàn thực sự thành công?”** là câu hỏi phân tích dữ liệu, nhưng chỉ trả lời đúng khi đã hiểu khái niệm “lần gửi” và “khoản hoàn”.

**“Việc gửi lại có gây hoàn tiền hai lần không, và cần thay đổi gì để ngăn điều đó?”** đòi hỏi kết hợp: đối soát bằng chứng giao dịch, làm rõ nguyên nhân và đề xuất thay đổi cùng tiêu chí nghiệm thu.

## 3. Tình huống chung: hoàn tiền và yêu cầu gửi trùng

Dùng tình huống giả lập sau xuyên suốt bài:

- Một đơn hàng trị giá **900.000 đồng**.
- Có hai lần hoàn tiền hợp lệ về mặt tình huống: **300.000 đồng** và **200.000 đồng**.
- **Yêu cầu của lần hoàn thứ hai được gửi trùng**.

Hai lần hoàn tiền là hai ý định nghiệp vụ khác nhau. Lần gửi trùng của yêu cầu thứ hai không tự tạo thêm một ý định hoàn tiền thứ ba.

Tuy nhiên, nhật ký “đã nhận yêu cầu” chưa tự chứng minh tiền đã được chuyển. Khi đối soát thực tế, cần phân biệt:

1. **Lần gửi yêu cầu:** một bản ghi tiếp nhận hoặc truyền lại.
2. **Yêu cầu nghiệp vụ:** một ý định hoàn tiền có định danh ổn định.
3. **Giao dịch hoàn:** thao tác tài chính có định danh và trạng thái kết quả.

Một yêu cầu có thể được gửi nhiều lần; giao dịch có thể đang chờ, thất bại hoặc hoàn thành. Nếu chỉ nhìn số dòng trong một bảng nhật ký rồi gọi mỗi dòng là “một lần hoàn”, cả đặc tả lẫn báo cáo đều có nguy cơ sai.

Trong phần thực hành, bài cung cấp thêm sổ giao dịch giả lập để xác nhận cả hai khoản hoàn đã thành công. Đây là dữ liệu luyện tập, không phải một quy định về quy trình hoàn tiền của mọi tổ chức.

## 4. Phân tích nghiệp vụ làm gì trong tình huống này?

### 4.1. Xác định nhu cầu và tác động

Một nhu cầu cần làm rõ là xử lý an toàn các yêu cầu gửi lại, đồng thời hiển thị số tiền hoàn chính xác để người vận hành và khách hàng hiểu kết quả.

BA cần trao đổi với các bên liên quan để biết:

- Vì sao yêu cầu được gửi lại: người dùng bấm lại, hệ thống thử lại hay chưa nhận được phản hồi?
- Ai cần biết trạng thái và ai xử lý trường hợp chưa xác định được kết quả?
- Nếu báo cáo đếm thừa, tác động nằm ở hiển thị, đối soát hay đã phát sinh chuyển tiền thừa?
- Căn cứ nào xác định hai bản ghi là cùng một yêu cầu?
- Ai có quyền xác nhận quy tắc và kết quả đối soát?

Không được kết luận “đã hoàn thừa tiền” chỉ từ việc có bản ghi gửi trùng. Cần kiểm tra giao dịch thực tế trước khi xác định vấn đề và phạm vi khắc phục.

### 4.2. Làm rõ các khái niệm và quy tắc

Một quy tắc được dùng trong bài tập là:

> Hai lần gửi có cùng mã đơn hàng và cùng mã yêu cầu hoàn, với nội dung nhất quán, được coi là cùng một yêu cầu nghiệp vụ.

Đây là cách nhận diện đã thống nhất cho dữ liệu bài tập. Trong hệ thống thật, phạm vi duy nhất của mã yêu cầu phải được xác nhận: duy nhất toàn hệ thống, theo đơn hàng, theo đối tác hay theo một phạm vi khác.

Đối với một yêu cầu được gửi lại, hành vi mong muốn cần được đặc tả là tiếp tục hoặc trả kết quả của yêu cầu đã nhận diện, không tạo một khoản hoàn mới chỉ vì nhận thêm bản tin. Đặc tả còn phải làm rõ các trường hợp chưa có trong dữ liệu mẫu, chẳng hạn:

- Cùng mã yêu cầu nhưng số tiền khác nhau.
- Yêu cầu đầu tiên vẫn đang xử lý khi lần gửi lại đến.
- Đã chuyển tiền nhưng chưa ghi nhận được phản hồi.
- Hai lần xử lý chạy gần như đồng thời.

Các câu hỏi này giúp xác định yêu cầu và tiêu chí nghiệm thu. Bài chưa cung cấp chính sách xử lý chi tiết cho mọi ngoại lệ; BA không được tự biến lựa chọn kỹ thuật hoặc suy đoán thành quy tắc đã được phê duyệt.

### 4.3. Mô tả quy trình và trách nhiệm

BA có thể mô tả một luồng ở mức khái niệm:

```text
Nhận yêu cầu hoàn
  → Xác định yêu cầu nghiệp vụ đã tồn tại chưa
      Chưa: kiểm tra điều kiện và thực hiện theo quy trình được chấp thuận
      Rồi: kiểm tra nội dung nhất quán và trạng thái hiện có
           → Trả trạng thái/kết quả phù hợp, không tạo hoàn mới do gửi lại
  → Ghi nhận kết quả để vận hành và đối soát
```

Luồng này cần được bổ sung điều kiện ngoại lệ trước khi trở thành đặc tả triển khai. BPMN có thể giúp mô tả bên nào gửi, bên nào xử lý và khi nào chuyển sang đối soát. Quy tắc có thể được thể hiện bằng bảng quyết định nếu số điều kiện đủ phức tạp. Không phải tình huống nào cũng cần tạo mọi loại tài liệu.

### 4.4. Viết yêu cầu có thể nghiệm thu

Một ví dụ tiêu chí nghiệm thu cho tình huống mẫu:

> Khi yêu cầu hoàn thứ hai được gửi lại với cùng định danh và cùng số tiền 200.000 đồng, sau khi giao dịch ban đầu đã thành công, kết quả trả về phải tham chiếu giao dịch đã có và không phát sinh thêm giao dịch hoàn tiền.

Tiêu chí này kiểm tra hành vi của giải pháp. Để nghiệm thu, cần bằng chứng về mã yêu cầu, mã giao dịch và trạng thái giao dịch; chỉ kiểm tra thông báo trên giao diện chưa đủ chứng minh không phát sinh hoàn thêm.

## 5. Phân tích dữ liệu kinh doanh làm gì trong tình huống này?

### 5.1. Xác định một dòng dữ liệu đại diện cho điều gì

Trước khi tính tổng, chuyên viên phân tích cần xác định **đơn vị của mỗi dòng dữ liệu**. Ví dụ:

| Nguồn dữ liệu | Một dòng đại diện cho | Có thể dùng trực tiếp để tính tiền đã hoàn? |
|---|---|---|
| Nhật ký nhận yêu cầu | Một lần nhận bản tin hoặc yêu cầu | Không; có thể gồm gửi lại và yêu cầu chưa xử lý xong |
| Danh sách yêu cầu nghiệp vụ | Một yêu cầu sau khi nhận diện trùng | Chưa chắc; yêu cầu có thể chưa hoàn thành |
| Sổ giao dịch hoàn | Một giao dịch có trạng thái | Có thể, nếu chọn đúng trạng thái thành công và kiểm chứng tính duy nhất |

Một lỗi phổ biến là cộng số tiền trong nhật ký nhận yêu cầu rồi đặt tên chỉ số là “tiền đã hoàn”. Phép cộng có thể đúng về kỹ thuật nhưng sai về nghiệp vụ.

Một lỗi khác là dùng `SUM(DISTINCT amount)` để loại trùng. Cách đó loại các **giá trị số tiền giống nhau**, không nhận diện cùng một yêu cầu. Hai yêu cầu độc lập có cùng số tiền vẫn có thể đều hợp lệ. Khóa nhận diện phải dựa trên định danh nghiệp vụ hoặc giao dịch đã được xác nhận.

### 5.2. Kiểm tra chất lượng và quan hệ dữ liệu

Các kiểm tra cần thiết gồm:

- Có thiếu mã đơn hàng, mã yêu cầu hoặc mã giao dịch không?
- Mã nào duy nhất trong phạm vi nào?
- Một giao dịch có xuất hiện nhiều lần do nguồn lưu lịch sử trạng thái không?
- Bản ghi gửi lại có giữ nguyên mã yêu cầu không?
- Giá trị và đơn vị tiền có thống nhất giữa các nguồn không?
- Trạng thái nào chứng minh giao dịch thành công, và có dữ liệu đến muộn chưa được cập nhật không?

Nếu dữ liệu thiếu định danh để nhận diện bản ghi trùng, người phân tích cần báo giới hạn. Không nên tự coi hai dòng có cùng số tiền là một yêu cầu.

Khi nối nhật ký yêu cầu với giao dịch, cần kiểm tra quan hệ một–nhiều. Một giao dịch thành công có thể khớp hai dòng nhật ký do gửi lại; nếu cộng tiền sau phép nối mà không kiểm soát đơn vị dòng, số tiền có thể bị nhân lên.

### 5.3. Tạo kết quả và trình bày đúng giới hạn

Kết quả phân tích nên tách rõ:

- Có bao nhiêu lần nhận yêu cầu.
- Có bao nhiêu yêu cầu nghiệp vụ khác nhau.
- Có bao nhiêu giao dịch hoàn thành công.
- Tổng số tiền hoàn thành công là bao nhiêu.
- Phần nào chưa thể xác nhận do thiếu hoặc mâu thuẫn dữ liệu.

Báo cáo cũng phải nêu kỳ đo, nguồn dữ liệu, định nghĩa trạng thái và cách nhận diện trùng. Khi các định nghĩa thay đổi, phải xem lại khả năng so sánh với báo cáo trước đó.

## 6. Hai hoạt động phối hợp như thế nào?

Thay vì bàn giao một danh sách yêu cầu cố định rồi chờ báo cáo, các bên nên trao đổi theo câu hỏi và bằng chứng.

| Công việc | Đóng góp về nghiệp vụ | Đóng góp về dữ liệu | Kết quả cần thống nhất |
|---|---|---|---|
| Định nghĩa “một lần hoàn” | Phân biệt ý định hoàn, lần gửi và giao dịch | Kiểm tra cấu trúc và khóa của từng nguồn | Thuật ngữ và đơn vị đếm |
| Xác định vấn đề | Làm rõ tác động và nhu cầu của các bên | Đo mức độ, kiểm tra trường hợp bất thường | Phát biểu vấn đề có bằng chứng |
| Đề xuất thay đổi | Mô tả hành vi, trách nhiệm và ngoại lệ | Đánh giá khả năng theo dõi kết quả | Phương án cùng điều kiện thực hiện |
| Nghiệm thu | Xác nhận các kịch bản và kết quả mong muốn | Đối soát giao dịch và nhật ký | Bằng chứng đáp ứng yêu cầu |
| Đánh giá sau thay đổi | Xem thay đổi có đáp ứng nhu cầu không | So sánh chỉ số với dữ liệu nền và nêu giới hạn | Quyết định duy trì, điều chỉnh hoặc khảo sát thêm |

Bảng không chỉ định rằng một chức danh luôn làm riêng từng cột. Trong nhóm nhỏ, một người có thể đảm nhiệm cả hai góc nhìn. Điều cần giữ là chất lượng lập luận và trách nhiệm xác nhận.

### Không suy diễn quan hệ nhân quả từ một con số

Nếu sau một thay đổi, số bản ghi gửi lại giảm, chưa thể lập tức kết luận tiền hoàn sai đã giảm nhờ thay đổi đó. Có thể lưu lượng đơn giảm, cách ghi nhật ký thay đổi hoặc còn giao dịch chưa đối soát.

Để đánh giá giá trị, cần xem xét dữ liệu nền, phạm vi đo, cơ cấu giao dịch và các thay đổi đồng thời. Phân tích nghiệp vụ giúp xác định kết quả cần đạt; phân tích dữ liệu giúp kiểm tra bằng chứng; quyết định cuối cùng cần dựa trên cả hai.

## 7. Thực hành với dữ liệu hoàn tiền giả lập

### Đề bài

Đơn hàng `O900` có giá trị **900.000 đồng**. Hai yêu cầu hoàn độc lập là `R01` với **300.000 đồng** và `R02` với **200.000 đồng**. Yêu cầu `R02` được gửi lại một lần.

Trong dữ liệu bài tập, khóa nhận diện yêu cầu là cặp `(order_id, request_id)`. Số tiền đều tính bằng đồng.

**Nhật ký nhận yêu cầu:** mỗi dòng là một lần nhận, không phải một khoản chuyển tiền.

| log_id | order_id | request_id | amount_vnd | Thời điểm nhận |
|---|---|---|---:|---|
| L01 | O900 | R01 | 300.000 | 09:00:00 |
| L02 | O900 | R02 | 200.000 | 09:05:00 |
| L03 | O900 | R02 | 200.000 | 09:05:03 |

**Sổ giao dịch hoàn:** trong bảng mẫu, mỗi `refund_id` có đúng một dòng và `SUCCEEDED` biểu thị giao dịch đã thành công.

| refund_id | order_id | request_id | amount_vnd | status |
|---|---|---|---:|---|
| F01 | O900 | R01 | 300.000 | SUCCEEDED |
| F02 | O900 | R02 | 200.000 | SUCCEEDED |

Ở thời điểm quan sát, không có giao dịch hoàn nào khác, không có khoản hoàn đang chờ và không có điều chỉnh khác. Để tính toán trong bài, phần giá trị đơn chưa hoàn được định nghĩa là giá trị đơn trừ tổng giao dịch hoàn thành công. Định nghĩa này không tự xác định quyền được hoàn thêm theo chính sách thực tế.

Hãy thực hiện:

1. Nêu hai câu hỏi thuộc trọng tâm phân tích nghiệp vụ và hai câu hỏi thuộc trọng tâm phân tích dữ liệu kinh doanh.
2. Tính số lần nhận yêu cầu, số yêu cầu nghiệp vụ, số giao dịch thành công và tổng tiền đã hoàn.
3. Tính phần giá trị đơn chưa hoàn theo định nghĩa của bài.
4. Giải thích sai sót nếu cộng tiền từ nhật ký nhận yêu cầu để báo cáo “tiền đã hoàn”.
5. Viết một tiêu chí nghiệm thu kiểm tra trường hợp gửi lại `R02`.
6. Nêu bằng chứng còn thiếu nếu chỉ được cung cấp bảng nhật ký mà không có sổ giao dịch.

### Tự đối chiếu: các câu hỏi

Câu hỏi phân tích nghiệp vụ có thể là:

- Khi người gửi chưa nhận được phản hồi, quy trình cần cho phép gửi lại và thông báo trạng thái ra sao?
- Thông tin nào nhận diện cùng một yêu cầu, và giải pháp phải phản ứng thế nào khi yêu cầu đó được gửi lại?

Câu hỏi phân tích dữ liệu kinh doanh có thể là:

- Có bao nhiêu bản ghi nhận yêu cầu và bao nhiêu yêu cầu nghiệp vụ khác nhau?
- Dựa trên giao dịch có trạng thái thành công, tổng số tiền đã hoàn là bao nhiêu?

Việc thảo luận định danh và kiểm chứng khóa thường cần phối hợp cả hai góc nhìn. Không cần ép mọi hoạt động vào một nhóm duy nhất.

### Tự đối chiếu: kết quả tính toán

| Đại lượng | Kết quả | Căn cứ |
|---|---:|---|
| Số lần nhận yêu cầu | 3 | Ba dòng L01, L02, L03 |
| Số yêu cầu nghiệp vụ | 2 | Hai khóa O900–R01 và O900–R02 |
| Số giao dịch hoàn thành công | 2 | Hai mã F01 và F02 có trạng thái SUCCEEDED |
| Tổng tiền đã hoàn | 500.000 đồng | 300.000 + 200.000 |
| Phần giá trị đơn chưa hoàn | 400.000 đồng | 900.000 − 500.000 |

Nếu cộng nhật ký nhận yêu cầu, kết quả sẽ là:

```text
300.000 + 200.000 + 200.000 = 700.000 đồng
```

Con số này là tổng số tiền ghi trên các lần nhận yêu cầu, bao gồm gửi lại. Nó đếm thừa 200.000 đồng nếu dùng để mô tả tiền đã hoàn. Suy tiếp từ đó sẽ cho phần chưa hoàn là 200.000 đồng, cũng sai theo dữ liệu giao dịch mẫu.

Không thể chỉ nhìn ba dòng nhật ký để kết luận hệ thống đã chuyển tiền ba lần. Sổ giao dịch mẫu xác nhận chỉ có hai khoản hoàn thành công.

### Tự đối chiếu: truy vấn minh họa

Với bảng `refund_transactions` có cấu trúc và tính duy nhất như sổ giao dịch mẫu, có thể kiểm tra tiền đã hoàn bằng SQL:

```sql
SELECT
    order_id,
    COUNT(*) AS successful_refund_count,
    SUM(amount_vnd) AS refunded_amount_vnd
FROM refund_transactions
WHERE status = 'SUCCEEDED'
  AND order_id = 'O900'
GROUP BY order_id;
```

Kết quả kỳ vọng là hai giao dịch và 500.000 đồng. Truy vấn này dựa vào giả định đã nêu rằng mỗi mã giao dịch có một dòng trong bảng. Nếu nguồn lưu nhiều phiên bản trạng thái của cùng giao dịch, phải xác định bản ghi trạng thái phù hợp trước khi tổng hợp; không áp dụng nguyên truy vấn rồi mặc định kết quả đúng.

Để kiểm tra lần nhận yêu cầu trong `refund_request_logs` của riêng đơn hàng này:

```sql
SELECT
    COUNT(*) AS received_log_count,
    COUNT(DISTINCT request_id) AS business_request_count
FROM refund_request_logs
WHERE order_id = 'O900';
```

Kết quả kỳ vọng là 3 và 2. `COUNT(DISTINCT request_id)` phù hợp ở đây vì truy vấn đã giới hạn trong một đơn hàng và khóa yêu cầu của bài là cặp mã đơn hàng, mã yêu cầu. Khi tổng hợp nhiều đơn hàng, phải giữ đúng phạm vi khóa; không mặc định mã yêu cầu duy nhất toàn hệ thống.

Hai truy vấn cho thấy SQL chỉ thực hiện được phép đếm đúng sau khi khái niệm nghiệp vụ, đơn vị dòng và khóa nhận diện đã rõ. Bản thân việc viết được truy vấn chưa chứng minh định nghĩa chỉ số là đúng.

### Tự đối chiếu: nghiệm thu và bằng chứng

Một tiêu chí nghiệm thu phù hợp là: sau khi `R02` đã hoàn thành qua `F02`, khi nhận lại cùng yêu cầu `R02` với số tiền 200.000 đồng, hệ thống tham chiếu kết quả `F02`, không tạo giao dịch mới và tổng tiền hoàn thành công của `O900` vẫn là 500.000 đồng.

Nếu chỉ có nhật ký nhận yêu cầu, còn thiếu bằng chứng về việc giao dịch nào đã được tạo, trạng thái thực tế của từng giao dịch và số tiền đã chuyển. Khi đó chỉ nên kết luận có ba lần nhận và hai yêu cầu theo khóa đã thống nhất; chưa đủ căn cứ xác nhận tiền đã hoàn là 500.000 hay 700.000 đồng.

## 8. Chọn cách làm theo câu hỏi cần trả lời

Khi nhận một nhiệm vụ mới, hãy đi theo câu hỏi cụ thể:

- Nếu chưa rõ vấn đề, người bị ảnh hưởng hoặc kết quả mong muốn, cần khảo sát và phân tích nghiệp vụ để làm rõ.
- Nếu chưa rõ mức độ, tần suất, xu hướng hoặc chênh lệch giữa các nhóm, cần phân tích dữ liệu phù hợp.
- Nếu định nghĩa chỉ số hoặc ý nghĩa bản ghi chưa rõ, cần thống nhất nghiệp vụ và kiểm tra dữ liệu cùng lúc.
- Nếu đã có số liệu bất thường nhưng chưa biết nguyên nhân, cần kiểm tra dữ liệu, quan sát quy trình và trao đổi với bên liên quan trước khi đề xuất sửa.
- Nếu chuẩn bị nghiệm thu hoặc đánh giá sau thay đổi, cần kết hợp hành vi mong muốn với bằng chứng từ giao dịch và vận hành.

Năng lực BA trong module này bao gồm khả năng đọc, kiểm tra và sử dụng dữ liệu để làm rõ yêu cầu và đánh giá giá trị. Khi phối hợp với người chuyên phân tích dữ liệu, BA cần đưa ra câu hỏi và định nghĩa đủ rõ; đồng thời sẵn sàng điều chỉnh giả thuyết khi bằng chứng cho thấy vấn đề thực tế khác với nhận định ban đầu.