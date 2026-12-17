# Kiểm tra tính đầy đủ, nhất quán và khả năng giải thích của mô hình DMN

Một mô hình DMN có thể đọc được trong công cụ nhưng vẫn bỏ sót một giá trị biên, dùng dữ liệu của hai phiên bản phiếu hoặc không giải thích được vì sao một kết quả đã được trả. Một bảng cho kết quả đúng trên vài ví dụ cũng chưa chứng minh mọi nơi sử dụng kết quả đều thực hiện đúng.

Trong quản trị quyết định, BA cần đánh giá ba mặt liên quan nhưng khác nhau: **đầy đủ**, **nhất quán** và **giải thích được**. Kết luận phải có phạm vi, căn cứ, bằng chứng và phần chưa biết. Bài học sử dụng quy trình duyệt phiếu đề nghị chi để xây một cách kiểm tra có thể tái hiện.

Các mô hình, mã quy tắc và bản ghi dưới đây là dữ liệu giả lập để học cách đánh giá. Bài không chạy engine DMN hoặc đưa ra kết luận rằng một triển khai thực tế đã được kiểm chứng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định câu hỏi, miền dữ liệu và ranh giới của mô hình cần đánh giá.
- Kiểm tra đủ dữ liệu, phụ thuộc, logic, trường hợp biên và cách sử dụng đầu ra.
- Phân biệt giao nhau được cho phép với mâu thuẫn trái nghiệp vụ.
- Đối chiếu sự nhất quán giữa nguồn, bảng, phiên bản và quy trình.
- Truy từ một kết quả đến dữ liệu, rule, phiên bản và hành vi thực tế.
- Phân biệt sai lệch đã có bằng chứng với trường hợp chưa đủ căn cứ.
- Lập hồ sơ phát hiện, tiêu chí khép và trách nhiệm theo dõi.
- Đọc chỉ số cùng giới hạn dữ liệu, không để một số tổng hợp che lỗi.

## 2. Ba mặt chất lượng không thay thế nhau

| Mặt cần đánh giá | Câu hỏi chính | Ví dụ chưa đạt |
|---|---|---|
| Đầy đủ | Mô hình có trả lời được các trường hợp thuộc phạm vi và xử lý rõ phần chưa xác nhận không? | Đúng 20 triệu không có rule khớp |
| Nhất quán | Các điều kiện, kết quả, dữ liệu và nơi sử dụng có cùng nghĩa, đúng căn cứ không? | Tài liệu ghi từ 20 triệu, bảng dùng trên 20 triệu |
| Giải thích được | Có tái hiện được kết quả từ dữ liệu và căn cứ đã dùng không? | Chỉ còn vai trò hiện tại, không biết lần phân công đầu |

Một mô hình có thể:

- Bao phủ mọi số tiền hợp lệ nhưng luôn chọn sai cấp tại một vùng.
- Có các rule không giao nhau nhưng dùng đơn vị tiền khác với nguồn.
- Trả đúng kết quả hiện tại nhưng không truy được quyết định quá khứ.
- Có log rất đầy đủ về một kết quả sai.
- Có bảng đúng nhưng được quy trình gọi trước khi đủ điều kiện.

Vì vậy, “không còn cảnh báo công cụ” không phải một kết luận đầy đủ về chất lượng nghiệp vụ.

Cũng không nên lấy trung bình điểm của ba mặt để bù một sai lệch bắt buộc. Nhiều mục ghi nhận tốt không làm việc chọn cấp trước chứng từ trở thành phù hợp.

## 3. Chốt căn cứ và phạm vi của bài

### 3.1. Quy tắc bắt buộc

Bài đặt nhãn **CTX-01** cho nhóm dữ kiện được cung cấp:

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

CTX-01 là mã tham chiếu học tập, không phải tên văn bản chính sách thật. Chưa có ngày hiệu lực, người ký hoặc cơ chế phê chuẩn của doanh nghiệp.

Chọn cấp không đồng nghĩa chấp thuận khoản chi. Dữ kiện chưa có danh mục chứng từ, SLA, chính sách tự duyệt hoặc ủy quyền. Không tự dùng các nội dung đó để đánh giá hoặc giải thích sai lệch.

### 3.2. Giả định tổ chức

Bài giả định:

- Người đề nghị lập, sửa và bổ sung phiếu.
- Kế toán tiếp nhận xác nhận đầu vào và điều phối phân công.
- Hệ thống có thể hỗ trợ đánh giá logic và ghi nhận.
- Cấp phù hợp thực tế xem xét, quyết định.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Phạm vi kết thúc ở quyết định về phiếu, chưa gồm thanh toán.

Kết quả đủ/thiếu chứng từ là dữ kiện thực hành đã cho, không phải kết luận tự suy từ số lượng tệp.

### 3.3. Câu hỏi được mô hình trả lời

Mô hình minh họa có hai câu hỏi:

- **D-READY:** Phiếu đã đủ điều kiện chọn cấp chưa?
- **D-TIER:** Khi đã đủ điều kiện, cấp nào phải xem xét?

Mô hình chưa trả lời khoản chi có nên được chấp thuận hay không. Muốn quyết định nội dung đó cần thêm quy tắc và dữ liệu có căn cứ.

## 4. Thiết lập hồ sơ mô hình trước khi kiểm tra

| Nội dung | Cần ghi |
|---|---|
| Câu hỏi và đầu ra | D-READY trả trạng thái, D-TIER trả vai trò |
| Miền đầu vào | Số tiền, đơn vị VND, kết quả xác nhận và phiên bản |
| Nguồn | CTX-01 và phần giả định được đánh dấu |
| Phụ thuộc | Quyết định nào cần dữ liệu hoặc kết quả nào |
| Logic | Bảng/biểu thức của từng decision, hit policy |
| Nơi gọi | Hoạt động quy trình nào dùng kết quả, trong điều kiện nào |
| Phiên bản | Bản mô hình, logic và hợp đồng đang được đánh giá |
| Bằng chứng | Tài liệu, ca đối chiếu, chẩn đoán công cụ, bản ghi thực hiện |
| Giới hạn | Phần chưa có nguồn, chưa chạy hoặc chưa quan sát |

Không chỉ lưu hình DRD. DRD cho thấy quan hệ phụ thuộc, còn nội dung bảng/biểu thức xác định kết quả. Cách ánh xạ dữ liệu và nơi sử dụng lại thuộc phần liên kết với giải pháp.

Một mô hình được gọi “bản mới nhất” vẫn cần định danh cụ thể. Nếu nguồn hoặc hiệu lực chưa rõ, không tự áp dụng nó cho mọi phiếu cũ.

## 5. Kiểm tra tính đầy đủ theo từng lớp

### 5.1. Đủ câu hỏi và kết quả

Mỗi decision cần có câu hỏi và đầu ra rõ. D-READY có thể phân biệt:

| Kết quả đề xuất | Nghĩa |
|---|---|
| SAI_SO_TIEN | Có kết quả số tiền không nguyên dương |
| CAN_BO_SUNG | Số tiền hợp lệ, chứng từ thiếu |
| CAN_LAM_RO | Chưa đủ dữ liệu/căn cứ để xác nhận sẵn sàng |
| SAN_SANG | Số tiền hợp lệ và chứng từ đủ cùng lần gửi |

Các mã là quy ước thiết kế thực hành. Không coi “chưa có kết quả thiếu” là SAN_SANG.

D-TIER chỉ tạo vai trò khi sẵn sàng. Khi chưa sẵn sàng, chưa được chọn một vai trò mặc định. Lý do chưa chọn cần được giữ ở kết quả đầu vào hoặc hợp đồng phù hợp.

### 5.2. Đủ thông tin để đánh giá

Cần xác định:

- Số tiền có phải giá trị gốc, đã xác thực hay một giá trị đã biến đổi?
- Kết quả chứng từ có đúng lần gửi không?
- Cờ đủ điều kiện do hoạt động nào tạo?
- Dữ liệu thiếu có được phân biệt với dữ liệu không đạt không?
- Đầu ra có đủ để nơi sử dụng tiếp tục mà không đoán không?

Nếu đầu vào thiếu dữ liệu bắt buộc, một mô hình có thể đầy đủ về cách xử lý chưa rõ mà chưa thể trả vai trò. Đầy đủ không có nghĩa ép mọi dữ liệu thành một cấp duyệt.

### 5.3. Đủ miền của bảng cấp duyệt

Miền D-TIER là:

- Số tiền nguyên dương.
- Chứng từ đã đủ.
- Dữ liệu cùng phiếu và phiên bản.

Bảng tham chiếu:

| Rule | Input entry của số tiền đã xác thực | Output entry vai trò |
|---|---|---|
| T01 | `< 20000000` | `"TRUONG_BO_PHAN"` |
| T02 | `>= 20000000` | `"GIAM_DOC"` |

Với miền này, hai nhánh bao phủ toàn bộ số tiền hợp lệ. Không có mức tối đa được cung cấp, nên không tự giới hạn T02 ở một số tiền cao hơn rồi bỏ các giá trị còn lại.

Phiếu số tiền 0 hoặc thiếu chứng từ nằm ngoài điều kiện chọn cấp, không phải một khoảng trống cần thêm rule cấp duyệt. Cần kiểm tra chúng bị xử lý trước đúng cách.

### 5.4. Đủ logic, không chỉ đủ ví dụ

Bảng lỗi A:

| Rule | Điều kiện | Cấp |
|---|---|---|
| A01 | < 20 triệu | Trưởng bộ phận |
| A02 | > 20 triệu | Giám đốc |

Đúng 20 triệu là khoảng trống. Thử 19 triệu và 25 triệu đều đúng chưa chứng minh bảng đầy đủ.

Các ví dụ hữu hạn giúp tìm lỗi, còn với miền số mở cần đọc điều kiện tổng quát. Một ca giá trị rất lớn không thay cho việc chứng minh nhánh từ ngưỡng không có biên trên ngoài căn cứ.

## 6. Kiểm tra tính nhất quán

### 6.1. Nhất quán với hit policy

Bảng lỗi B:

| Rule | Điều kiện | Cấp |
|---|---|---|
| B01 | <= 20 triệu | Trưởng bộ phận |
| B02 | >= 20 triệu | Giám đốc |

Đúng 20 triệu khớp hai rule. Unique không cho phép các rule giao nhau; đổi thứ tự không sửa được lỗi này. Annotation cũng không tham gia thay điều kiện hay kết quả của policy. [Đặc tả DMN 1.5 về hit policy và annotation](https://www.omg.org/spec/DMN/1.5/PDF#page=80).

Trong ca chọn một cấp, cần sửa miền theo căn cứ. Không đổi sang Collect để trả cả hai cấp, hoặc First để lấy dòng trên rồi coi như đã giải quyết.

Nếu một quyết định khác thật sự cần nhiều kết quả, giao nhau có thể được cho phép theo policy phù hợp. Phải bắt đầu từ câu hỏi nghiệp vụ, không dùng một quy tắc cấm giao nhau cho mọi mô hình.

### 6.2. Nhất quán giữa các decision

D-READY trả SAN_SANG thì phải có căn cứ số tiền hợp lệ và chứng từ đủ.

D-TIER dùng đúng dữ liệu đã được xác nhận đó. Nếu D-READY dùng bản 1 còn D-TIER dùng số tiền bản 2, kết quả có thể không còn cùng phạm vi.

Các kết quả cần được hiểu cùng nhau:

| Kết hợp | Đánh giá |
|---|---|
| SAN_SANG, số tiền hợp lệ, chứng từ đủ, cấp đúng ngưỡng | Nhất quán theo dữ kiện |
| CAN_BO_SUNG nhưng đã có GIAM_DOC được chọn | Trái điều kiện chọn cấp |
| SAN_SANG nhưng không có số tiền đã xác thực | Hợp đồng hoặc bằng chứng mâu thuẫn |
| Chưa xác nhận chứng từ nhưng dùng phủ định “không thiếu” để cho sẵn sàng | Chưa đủ căn cứ |

Mũi tên phụ thuộc trong DRD không tự bảo đảm điều kiện được phép đánh giá. Logic, hợp đồng và nơi gọi phải giữ giới hạn đó.

### 6.3. Nhất quán giữa nguồn và hiện thực

Đối chiếu:

- “Từ” với toán tử >=.
- “Nguyên dương” với kiểm tra kiểu và miền.
- “Đủ chứng từ” với kết quả xác nhận, không chỉ có tệp.
- Vai trò đầu ra với nghĩa được nơi nhận sử dụng.
- Quy tắc phiên bản đang áp dụng với dữ liệu và thời điểm liên quan.

Một công cụ chấp nhận biểu thức không tự xác nhận đúng căn cứ. Một bản cấu hình đang chạy cũng không tự có quyền thay nội dung nghiệp vụ.

### 6.4. Nhất quán với quy trình

Ba đầu ra/hành vi cần giữ riêng:

1. Cấp theo quy tắc.
2. Cấp được phân công lần đầu.
3. Người/vai trò thực tế quyết định.

Nếu D-TIER trả giám đốc nhưng công việc đến trưởng bộ phận, sai lệch ở nơi sử dụng cần được điều tra.

Nếu phân công giám đốc nhưng người thực tế quyết định chỉ có vai trò trưởng bộ phận, phân công đúng chưa chứng minh thẩm quyền thực hiện đúng.

Nếu hồ sơ thiếu chứng từ được tính sẵn giám đốc rồi mới bổ sung, việc trì hoãn tạo công việc chưa xóa hành vi chọn cấp sớm.

## 7. Khả năng giải thích: tái hiện kết quả, không chỉ viết lời hợp lý

Một lời giải thích có căn cứ nên cho biết:

- Trường hợp nào, lần gửi nào được đánh giá.
- Dữ liệu liên quan đã có lúc đó.
- Quy tắc và phiên bản được áp dụng.
- Các kết quả con cần thiết.
- Rule khớp và kết quả được policy trả nếu có.
- Nơi sử dụng đã làm gì với kết quả.

Không cần đưa mọi chi tiết kỹ thuật vào màn hình người dùng. Nhưng hồ sơ phải giữ được đường dẫn đến bằng chứng khi cần đối chiếu.

### 7.1. Giải thích cho người dùng và dấu vết phân tích

| Lớp giải thích | Nội dung minh họa |
|---|---|
| Người đề nghị | “Phiếu đủ điều kiện, số tiền từ 20 triệu nên chuyển giám đốc xem xét.” |
| Người vận hành | Mã phiếu, lần gửi, kết quả đầu vào, cấp cần nhận, cấp thực nhận và trạng thái |
| Người phân tích | Đầu vào, decision/model version, rule, thời điểm, lịch sử sửa và liên kết dữ liệu |

Câu đầu phải đúng nghĩa: “chuyển xem xét” không phải “đã đồng ý chi”.

Không suy diễn một lý do nghe hợp lý sau khi có kết quả. Nếu thiếu snapshot quá khứ, lời giải thích dựa trên bản hiện tại chưa tái hiện được lần cũ.

### 7.2. Hồ sơ một lần đánh giá đề xuất

| Nhóm dữ liệu | Nội dung |
|---|---|
| Nhận biết | Mã phiếu, phiên bản/lần gửi, mã lần đánh giá |
| Đầu vào | Giá trị/nguồn số tiền, kết quả chứng từ đúng bản |
| Căn cứ | Mô hình và phiên bản, rule/căn cứ liên quan |
| Kết quả | Trạng thái đầu vào, cấp được trả, chẩn đoán nếu có |
| Thời gian | Thời điểm đánh giá và các sự kiện sử dụng |
| Tác động | Phân công đầu, sửa phân công, người thực hiện |
| Truy nguyên | Tham chiếu dữ liệu hoặc bằng chứng gốc |

Đây là cấu trúc logic đề xuất, chưa quy định công nghệ hoặc thời hạn lưu.

Một mã rule không tự chứng minh rule đúng. Có thể truy được “T02 đã trả trưởng bộ phận” nhưng vẫn phải đối chiếu T02 với căn cứ.

### 7.3. Annotation không tự là bằng chứng thực hiện

Chú thích có thể giải thích giá trị biên hoặc tham chiếu nguồn, nhưng không chứng minh rule đã được sử dụng trong một phiên đánh giá.

Nếu cần biết rule nào khớp, phải có cơ chế cung cấp dữ liệu đó từ phần thực thi hoặc cách tái hiện phù hợp. Không mặc định mọi engine tự lưu annotation và mọi thông tin chẩn đoán.

Có log không chứng minh log đầy đủ, chính xác hoặc không bị điều chỉnh. Cách giữ lịch sử và trách nhiệm ghi nhận cần được thiết kế, xác nhận và kiểm tra trong phạm vi thực tế.

## 8. Chọn bằng chứng theo mức kết luận

| Bằng chứng | Có thể hỗ trợ | Chưa tự chứng minh |
|---|---|---|
| DRD và hợp đồng | Phụ thuộc, câu hỏi và dữ liệu cần có | Logic bên trong đúng |
| Bảng/biểu thức | Điều kiện, đầu ra và cấu trúc logic | Bản triển khai đang dùng đúng dữ liệu |
| Ca mẫu với đáp án | Tính nhất quán trên các trường hợp đã chọn | Mọi đầu vào đều được bao phủ |
| Kết quả engine và chẩn đoán | Hành vi trong môi trường và lần chạy đó | Mọi nơi gọi hoặc hệ thống đích giống hệt |
| Lịch sử vận hành | Những trường hợp thực tế trong mẫu | Tỷ lệ toàn doanh nghiệp nếu chưa có thiết kế mẫu |
| Phỏng vấn | Ngữ cảnh, cách hiểu và giả thuyết | Mọi hành vi được mô tả đều đã xảy ra |

Đọc bằng chứng theo phạm vi: một bảng đúng ở môi trường thử chưa chứng minh cấu hình vận hành đã được cập nhật. Một mẫu không có lỗi chưa chứng minh lỗi không thể xảy ra.

Ngược lại, một ca có bằng chứng sai đủ để ghi nhận sai lệch trong ca đó. Không phải chờ đo được tỷ lệ phổ biến mới được nêu lỗi đã rõ.

## 9. Bộ dữ liệu giả lập để đánh giá

Chốt lúc 10:00, các thời điểm cùng ngày, theo giờ lịch. Những trường không được ghi là thiếu đã có mã phiếu và phiên bản phù hợp trong dữ liệu thực hành.

### 9.1. Đầu vào và phân công

| Phiếu | Số tiền, đồng | Bằng chứng chính |
|---|---:|---|
| P01 | 19.000.000 | Số tiền hợp lệ 08:55; chứng từ đủ 08:57; chọn/phân công trưởng bộ phận 09:00 |
| P02 | 20.000.000 | Số tiền hợp lệ 09:01; chứng từ đủ 09:02; cấp đầu trưởng bộ phận 09:05; sửa giám đốc 09:15 |
| P03 | 20.000.000 | Số tiền hợp lệ 09:00; chứng từ thiếu 09:01; chọn giám đốc 09:03; bổ sung/kiểm tra lại đủ 09:10; phân công giám đốc 09:12 |
| P04 | 0 | Không hợp lệ 09:01; trả sửa 09:02; chưa kiểm tra chứng từ, chưa chọn/phân công |
| P05 | 25.000.000 | Số tiền hợp lệ 09:15; chứng từ đủ 09:16; chọn/phân công giám đốc 09:20 |
| P06 | 21.000.000 | Số tiền hợp lệ 09:30; phân công giám đốc 09:35; chứng từ hiện tại đủ nhưng thiếu thời điểm và phiên bản đã kiểm tra |
| P07 | 30.000.000 | Số tiền hợp lệ 09:25; chứng từ đủ 09:27; chọn/phân công giám đốc 09:30 |

P02 chưa có ai thực tế xem xét trước 09:25. P03 có bằng chứng đã chọn cấp trước khi đủ chứng từ, không chỉ là một tên hiển thị chưa được sử dụng.

P06 chưa đủ căn cứ để biết chứng từ đã đủ tại lúc phân công hay chưa. Không dùng kết quả hiện tại thay bằng chứng quá khứ.

### 9.2. Xem xét và kết quả

| Phiếu | Bắt đầu thực tế | Vai trò khi quyết định | Hoàn tất |
|---|---|---|---|
| P01 | 09:10 | Trưởng bộ phận | 09:20 |
| P02 | 09:25 | Giám đốc | 09:40 |
| P03 | 09:30 | Giám đốc | 09:45 |
| P04 | Chưa có | Chưa có | Chưa có |
| P05 | 09:40 | Trưởng bộ phận | 09:55 |
| P06 | Đã bắt đầu, thiếu mốc | Giám đốc | 09:55 |
| P07 | Chưa bắt đầu tại 10:00 | Chưa có | Chưa có |

Vai trò tại quyết định trong bảng đã được xác nhận. Không có ủy quyền hoặc ngoại lệ khác được cung cấp.

Các phiếu độc lập. Chúng không đại diện một mẫu ngẫu nhiên của doanh nghiệp; mục đích là đối chiếu các loại bằng chứng.

## 10. Dùng bốn kết luận rõ ràng

| Kết luận | Khi dùng |
|---|---|
| Đạt theo bằng chứng | Có đủ căn cứ về phạm vi và hành vi đáp ứng |
| Có sai lệch | Có bằng chứng không khớp quy tắc |
| Chưa đủ bằng chứng | Thiếu dữ liệu để xác định điều kiện hoặc hành vi |
| Không áp dụng | Trường hợp chưa đi vào điều kiện cần xét |

Áp dụng cho dữ liệu:

| Phiếu | Kết luận nổi bật |
|---|---|
| P01 | Các điều kiện và cấp phù hợp trong phạm vi đã cho |
| P02 | Sai cấp lần đầu, dù sau đó được sửa |
| P03 | Sai thứ tự chọn cấp; tại phân công sau bổ sung, cấp giám đốc phù hợp |
| P04 | Chặn đúng ở số tiền; chọn cấp và quyết định chưa áp dụng |
| P05 | Chọn/phân công đúng cấp, nhưng người thực tế quyết định sai vai trò |
| P06 | Chưa đủ bằng chứng về chứng từ tại phân công; thiếu mốc bắt đầu; vai trò quyết định có dữ liệu |
| P07 | Đầu vào và phân công phù hợp; đang chờ không tự là vi phạm thời hạn |

Không coi P06 là đạt vì chưa thấy chứng cứ vi phạm. Không coi P07 sai vì chưa hoàn tất khi chưa có SLA.

P05 cho thấy tính đúng của mô hình chọn cấp và tính đúng của hành vi sử dụng cần được kết luận riêng. Kết quả ở một lớp không làm cả trường hợp tự đạt.

## 11. Chỉ số phải đi cùng phạm vi và phần chưa biết

### 11.1. Quy ước đo

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu tại chốt thì báo tuổi hàng đợi. Đã bắt đầu nhưng thiếu mốc thì báo thiếu dữ liệu. Không gán bằng 0, không dùng hoàn tất thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

### 11.2. Kết quả từ mẫu

Các phiếu có bằng chứng đủ điều kiện tại lần phân công đầu là P01, P02, P03, P05, P07: tổng 5. P02 sai lần đầu:

```text
Tỷ lệ sai cấp trên nhóm xác định đủ điều kiện
  = 1 / 5 × 100% = 20%
```

P03 đã đủ điều kiện khi phân công, nên ở trong mẫu số, nhưng vẫn có sai lệch chọn sớm riêng. P05 phân công đúng nên không ở tử số, dù người thực tế quyết định sai vai trò.

P06 chưa đủ bằng chứng về điều kiện tại phân công, phải báo riêng cùng giới hạn mẫu số. P04 chưa được phân công.

Chờ đủ hai mốc:

| Phiếu | Khoảng chờ |
|---|---:|
| P01 | 10 phút |
| P02 | 20 phút |
| P03 | 18 phút |
| P05 | 20 phút |

Trung bình là **17 phút** trên bốn phiếu này. Tính được thời gian của P05 không làm thẩm quyền thực hiện trở thành đúng.

P07 đang chờ tuổi **30 phút** tại 10:00. P06 đã bắt đầu nhưng thiếu mốc, không được báo là vẫn chờ hoặc gán 0.

Một chỉ số sai cấp 20% không bao quát toàn bộ lỗi thứ tự, người thực hiện và dữ liệu thiếu. Cần bảng kết luận theo từng kiểm soát.

### 11.3. Độ bao phủ kết luận

Ví dụ đánh giá “chứng từ đủ trước chọn cấp” áp dụng P01, P02, P03, P05, P06, P07:

- Đạt theo bằng chứng: 4.
- Có sai lệch: P03, tổng 1.
- Chưa đủ bằng chứng: P06, tổng 1.

Quy ước phân tích của bài:

```text
Độ bao phủ kết luận = (Đạt + Sai lệch) / Số áp dụng
                    = 5 / 6 ≈ 83,33%

Tỷ lệ đạt trên nhóm kết luận được = Đạt / (Đạt + Sai lệch)
                                 = 4 / 5 = 80%
```

80% không phải kết luận đã chứng minh đạt trên toàn bộ sáu trường hợp. Nếu chỉ báo tỷ lệ mà bỏ độ bao phủ, dữ liệu thiếu có thể bị che.

Các tỷ lệ này là quy ước trình bày mẫu, không phải thang chấm chuẩn hoặc xác suất vận hành của toàn doanh nghiệp.

## 12. Tổ chức việc đánh giá trong quản trị quyết định

Một cách tổ chức đề xuất:

| Vai trò cần xác định | Việc cần làm |
|---|---|
| Chủ thể có thẩm quyền nghiệp vụ | Xác nhận quy tắc và phần còn chưa rõ |
| Chủ sở hữu mô hình/quy tắc | Theo dõi nghĩa, phạm vi và phiên bản |
| BA | Liên kết căn cứ, mô hình, bằng chứng và phát hiện |
| Nhóm triển khai | Làm rõ hiện thực, mapping, engine và chẩn đoán |
| Đại diện vận hành | Cung cấp cách dùng và các trường hợp thực tế |
| Người kiểm chứng được giao | Đối chiếu ca mẫu và bằng chứng theo phạm vi |

Một người có thể giữ nhiều trách nhiệm nếu tổ chức xác nhận. Bài không tự đặt yêu cầu phải có một hội đồng hoặc một số cấp phê chuẩn cố định.

Người có quyền sửa cấu hình chưa mặc nhiên có quyền đổi ngưỡng. Người có quyền duyệt một phiếu cũng chưa tự có quyền ban hành quy tắc mới.

### 12.1. Trình tự đề xuất

1. Chốt câu hỏi, nguồn, miền và phiên bản.
2. Kiểm tra phụ thuộc và hợp đồng dữ liệu.
3. Phân tích bao phủ, giao nhau và kết quả.
4. Đối chiếu với quy trình và nơi sử dụng.
5. Chọn ca biên, dữ liệu chưa rõ và ngoại lệ trong phạm vi.
6. Thu bằng chứng phù hợp mức kết luận.
7. Ghi phát hiện, người xử lý và tiêu chí khép.
8. Kiểm chứng lại sau thay đổi và theo dõi vận hành.

Đây là nội dung phương pháp cho người học. Không có nghĩa các ca trong bài đã được chạy trên công cụ.

### 12.2. Không khép bằng một chữ “đã sửa”

Một phát hiện nên có:

- Mã và mô hình/phiên bản.
- Quy tắc nguồn.
- Điều kiện gây ra sai lệch.
- Bằng chứng và ảnh hưởng đã biết.
- Phần chưa xác định.
- Việc sửa hoặc xác minh.
- Người/vai trò xử lý.
- Tiêu chí và bằng chứng sau xử lý.

Nếu chỉ thiếu dữ liệu lịch sử không thể tái hiện, cần giữ kết luận giới hạn cho quá khứ. Cải thiện ghi nhận từ nay không tạo được bằng chứng đã mất của lần trước.

## 13. Kiểm chứng lại theo vùng thay đổi

| Thay đổi | Ca cần đối chiếu |
|---|---|
| Sửa > thành >= | Ngay dưới, đúng, ngay trên ngưỡng |
| Sửa điều kiện chứng từ | Đủ, thiếu, chưa xác nhận; thời điểm chọn |
| Sửa phiên bản đầu vào | Bản gửi lại, kết quả cũ, dữ liệu cùng mã/phiên bản |
| Sửa ánh xạ vai trò | Đầu ra model, phân công và người thực hiện |
| Bổ sung lịch sử | Lần đầu, lần sửa, nguồn và khả năng truy xuất |
| Đổi hit policy | Các vùng cùng khớp, không khớp và nghĩa số lượng/thứ tự đầu ra |

Không chỉ chạy lại ca từng sai. Cần các ca liên quan để phát hiện thay đổi làm một vùng khác sai.

Đáp án phải dựa trên căn cứ, không sao lại toàn bộ kết quả bản cũ. Bản cũ có thể có lỗi đã biết; một thay đổi hợp lệ cũng có thể cần một số ca đổi đáp án có lý do rõ.

Công cụ có thể hỗ trợ phân tích tĩnh, đánh giá biểu thức và chạy ca. Mức hỗ trợ cần được xác minh theo sản phẩm. Không coi một thông báo không có lỗi là bảo đảm đầy đủ, nhất quán và giải thích được trong mọi phạm vi.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Lập khung đánh giá

Với D-READY và D-TIER:

1. Viết câu hỏi, đầu ra và miền.
2. Nêu căn cứ bắt buộc và giả định.
3. Liệt kê dữ liệu/phụ thuộc cần có.
4. Nêu một câu hỏi về tính đầy đủ, một câu về nhất quán và một câu về giải thích.
5. Ghi phần không thuộc phạm vi quyết định chọn cấp.

### Bài 2. Phân tích hai bảng lỗi

Dùng bảng A và B ở mục 5–6:

1. Tại 19.999.999, 20.000.000 và 20.000.001 đồng, rule nào khớp?
2. Bảng nào có khoảng trống, bảng nào giao nhau?
3. Vì sao Unique chưa tự chứng minh tính bao phủ?
4. Vì sao đổi sang First hoặc Collect chưa sửa được nghiệp vụ?
5. Viết bảng đúng và điều kiện gọi.

### Bài 3. Đánh giá P01–P07

Yêu cầu:

1. Nêu kết luận nổi bật của từng trường hợp.
2. Phân biệt P02 và P03.
3. Giải thích vì sao P05 không được coi toàn bộ đạt chỉ vì phân công đúng.
4. Nêu dữ liệu cần để tiếp tục đánh giá P06.
5. Nêu vì sao P07 chưa tự là một vi phạm thời hạn.

### Bài 4. Viết lời giải thích có căn cứ

Chọn P02 và P06:

1. Viết lời giải thích cho người dùng/vận hành với phần đã biết.
2. Liệt kê dữ liệu để người phân tích tái hiện.
3. Nêu phần không được suy ra.
4. Giải thích vì sao không dùng dữ liệu mới nhất để viết lại quá khứ.
5. Nêu vì sao chỉ có mã rule chưa đủ chứng minh kết quả đúng.

### Bài 5. Tính và đọc chỉ số

Dùng mẫu mục 9:

1. Tính sai cấp trên nhóm xác định đủ điều kiện.
2. Tính chờ trung bình trên nhóm đủ mốc.
3. Báo P06 và P07 riêng.
4. Tính độ bao phủ kết luận và tỷ lệ đạt cho điều kiện chứng từ trước chọn.
5. Nêu những sai lệch tỷ lệ sai cấp không phản ánh hết.

### Bài 6. Chuẩn bị khép phát hiện

Viết tiêu chí cho:

- Lỗi ngưỡng của P02.
- Chọn sớm của P03.
- Người thực tế quyết định của P05.
- Thiếu dữ liệu của P06.

Mỗi tiêu chí phải nêu bằng chứng cần, không chỉ “đã triển khai chức năng”.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

D-READY trả trạng thái sẵn sàng từ dữ liệu đã kiểm tra. D-TIER chỉ trả vai trò sau đủ điều kiện, không trả quyết định chấp thuận khoản chi.

Miền D-TIER là số nguyên dương VND, chứng từ đủ, cùng phiếu và lần gửi. Nguồn là CTX-01; cách phân công trách nhiệm là giả định.

Câu hỏi đầy đủ có thể là “đúng 20 triệu có kết quả không?”. Câu hỏi nhất quán là “SAN_SANG có cùng nghĩa với điều kiện trước D-TIER không?”. Câu hỏi giải thích là “có truy được dữ liệu và phiên bản đã tạo kết quả không?”.

Không thuộc phạm vi là mọi tiêu chí nội dung để đồng ý chi, ủy quyền và thanh toán.

### Đối chiếu Bài 2

| Giá trị, đã đủ điều kiện | Bảng A | Bảng B |
|---|---|---|
| 19.999.999 | A01 | B01 |
| 20.000.000 | Không rule | B01 và B02 |
| 20.000.001 | A02 | B02 |

A thiếu đúng ngưỡng. B giao nhau tại đúng ngưỡng. Unique quy định không nhiều hơn một rule khớp, chưa tự tạo một rule cho mọi giá trị cần trả lời.

First chọn theo vị trí có thể che lỗi. Collect trả cả hai trái câu hỏi một cấp. Cách sửa là < 20 triệu → trưởng bộ phận; >= 20 triệu → giám đốc, chỉ sau đủ điều kiện.

Không dùng rule cấp để xử lý số tiền 0, âm, thập phân hoặc chứng từ thiếu.

### Đối chiếu Bài 3

P01 phù hợp theo dữ kiện. P02 sai lần phân công đầu dù đã sửa. P03 sai thời điểm chọn cấp nhưng phân công sau đủ chứng từ là đúng vai trò.

P04 dừng đúng ở số tiền 0; các bước chọn/duyệt chưa áp dụng.

P05 phân công đúng nhưng người quyết định có vai trò trưởng bộ phận, không phải giám đốc theo ngưỡng. Không có ngoại lệ hoặc ủy quyền được cung cấp.

P06 thiếu lịch sử chứng từ và mốc bắt đầu. Cần phiên bản, kết quả/thời điểm xác nhận chứng từ, sự kiện chọn/phân công và mốc thực tế. Không dùng trạng thái hiện tại làm bằng chứng quá khứ.

P07 đang chờ, nhưng chưa có SLA hoặc cơ chế thay thế. Cần theo dõi tuổi hàng đợi và quy tắc điều phối được xác nhận, không tự đổi quyền duyệt.

### Đối chiếu Bài 4

Với P02 có thể nói: “Phiếu đủ điều kiện đúng 20 triệu phải thuộc giám đốc; lần đầu đã đến trưởng bộ phận lúc 09:05 và được sửa lúc 09:15.” Không nói lỗi chưa từng xảy ra hoặc đã có thiệt hại tài chính.

Với P06, chỉ có thể nêu đã phân công giám đốc nhưng chưa đủ dữ liệu để xác định chứng từ tại lúc đó. Không khẳng định đạt hoặc sai thứ tự.

Tái hiện cần dữ liệu cùng phiên bản, nguồn quy tắc, logic/phiên bản, kết quả, sự kiện phân công và lịch sử. Mã rule chỉ dẫn đến phần logic; logic đó vẫn có thể sai nguồn hoặc nhận sai dữ liệu.

Dữ liệu mới nhất có thể đã được bổ sung hoặc sửa. Dùng nó để viết lại quá khứ che phần chưa biết và có thể đổi kết luận sai.

### Đối chiếu Bài 5

Nhóm đủ điều kiện tại phân công được xác định là P01, P02, P03, P05, P07. Một sai cấp đầu:

```text
1 / 5 × 100% = 20%
```

Chờ tính được là 10, 20, 18, 20 phút, trung bình **17 phút** trên bốn trường hợp. P07 đang chờ tuổi **30 phút** tại chốt. P06 báo thiếu dữ liệu, không gán 0 hoặc dùng mốc hoàn tất.

Với điều kiện chứng từ trước chọn, có 6 áp dụng, 4 đạt, 1 sai, 1 chưa đủ bằng chứng:

- Độ bao phủ kết luận: 5/6 ≈ 83,33%.
- Tỷ lệ đạt trên nhóm kết luận được: 4/5 = 80%.

Tỷ lệ sai cấp không phản ánh đầy đủ việc chọn sớm P03, sai vai trò thực hiện P05 và dữ liệu thiếu P06. Không dùng một chỉ số thay bảng kết luận.

### Đối chiếu Bài 6

P02 cần bảng/phiên bản đúng ngưỡng, đầu vào đủ điều kiện và ca ngay dưới/đúng/ngay trên; lịch sử sai đầu vẫn được giữ.

P03 cần bằng chứng chưa tạo cấp khi chứng từ thiếu, chỉ chọn sau xác nhận đủ đúng phiên bản. Giấu tên cấp trên giao diện chưa đủ.

P05 cần ánh xạ và kiểm soát người thực hiện theo vai trò đã xác nhận, cùng bằng chứng quyết định thực tế. Sửa nhãn của bản ghi không thay người đã làm.

P06 cần nguồn lịch sử và mốc phù hợp. Nếu không thể tái hiện dữ liệu cũ, giữ giới hạn cho quá khứ và kiểm chứng ghi nhận mới; không tạo snapshot suy đoán để khép.

## 16. Hoàn thiện kết luận quản trị

Một kết luận cần nói rõ mô hình/phiên bản, căn cứ, miền, bằng chứng và phần chưa kiểm chứng. “Đạt trong các ca đã thử” khác “đủ miền”, “đủ miền” khác “được sử dụng đúng”, còn “có log” khác “giải thích được bằng dữ liệu đúng thời điểm”.

Giữ các phát hiện theo lớp giúp chọn đúng hành động: sửa logic, làm rõ dữ liệu, bổ sung truy vết hoặc điều chỉnh nơi sử dụng. Quy tắc được xác nhận vẫn là căn cứ; không đổi nghĩa chỉ để mọi chỉ số đẹp hơn.

Quản trị quyết định có giá trị khi người đọc biết kết quả được tạo từ đâu, điều kiện nào được giữ và phần nào vẫn chưa có bằng chứng. Nhờ đó, thay đổi và vận hành mô hình có thể được theo dõi bằng kết luận cụ thể, tái hiện được.
