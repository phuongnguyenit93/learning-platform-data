# Xác định các lớp hợp lệ và không hợp lệ

## Mục tiêu học tập

Sau bài học, bạn có thể chia miền dữ liệu đầu vào thành các lớp tương đương dựa trên quy tắc xử lý của hệ thống; nhận diện lớp hợp lệ và không hợp lệ; chọn giá trị đại diện cho từng lớp; thiết kế test case để kiểm tra các lớp có ý nghĩa; và duy trì liên kết từ yêu cầu đến lớp dữ liệu và kết quả kiểm thử.

## 1. Phân lớp tương đương là gì?

**Phân lớp tương đương (Equivalence Partitioning)** là kỹ thuật thiết kế kiểm thử chia miền đầu vào thành các nhóm mà các giá trị trong cùng một nhóm được kỳ vọng xử lý theo cùng một cách. Mỗi nhóm được gọi là một lớp tương đương. Thay vì thử mọi giá trị có thể có, người kiểm thử chọn một hoặc một số giá trị đại diện trong từng lớp để kiểm tra quy tắc.

Một lớp có thể chứa nhiều giá trị khác nhau nhưng cùng thỏa mãn một điều kiện nghiệp vụ. Ví dụ, nếu hệ thống chấp nhận số lượng sản phẩm từ 1 đến 99, các giá trị 2, 15 và 80 có thể thuộc cùng một lớp hợp lệ nếu mọi giá trị trong khoảng đều được xử lý theo cùng quy tắc.

Miền đầu vào thường được chia thành:

- **Lớp hợp lệ (valid equivalence class):** các giá trị hoặc trạng thái đáp ứng điều kiện và được hệ thống chấp nhận theo quy tắc.
- **Lớp không hợp lệ (invalid equivalence class):** các giá trị hoặc trạng thái vi phạm một điều kiện và phải được xử lý theo hành vi từ chối hoặc xử lý lỗi đã xác nhận.

Không nên gom mọi đầu vào sai vào một lớp không hợp lệ duy nhất. Giá trị âm, dữ liệu thiếu, sai định dạng và vượt giới hạn có thể kích hoạt các quy tắc hoặc thông báo khác nhau. Nếu hành vi mong đợi khác nhau, chúng cần được xem là các lớp riêng.

Kỹ thuật này giúp giảm số lượng test case nhưng vẫn bao phủ có hệ thống các nhóm hành vi. Nó đặc biệt hữu ích khi miền đầu vào lớn, chẳng hạn số tiền, ngày tháng, số lượng, chuỗi văn bản, loại tệp hoặc trạng thái tài khoản.

## 2. Cơ sở để xác định một lớp tương đương

Một lớp tương đương phải được xác định từ yêu cầu, quy tắc nghiệp vụ, hợp đồng API hoặc hành vi đã được phê duyệt. Không chia lớp chỉ dựa vào cảm giác rằng một số giá trị “trông giống nhau”.

Có thể dùng ba câu hỏi:

1. Các giá trị trong lớp có cùng thỏa mãn hoặc vi phạm một quy tắc không?
2. Hệ thống có được kỳ vọng xử lý chúng theo cùng một cách không?
3. Nếu một giá trị đại diện cho lớp đã được kiểm tra, các giá trị còn lại trong lớp có cung cấp thêm một hành vi khác cần kiểm tra không?

Nếu câu trả lời cho câu hỏi thứ hai là không, lớp có thể đang gộp những trường hợp có hành vi khác nhau và cần được tách nhỏ.

Ví dụ, với trường trạng thái tài khoản, các giá trị ACTIVE, LOCKED và CLOSED đều có thể không được phép thực hiện giao dịch. Tuy nhiên, hệ thống có thể trả thông báo khác nhau hoặc áp dụng quy tắc khôi phục khác nhau cho từng trạng thái. Khi đó, nên xem mỗi trạng thái là một lớp riêng để xác minh đúng hành vi.

Ngược lại, nếu các loại tài khoản SUSPENDED và LOCKED đều bị từ chối theo cùng một quy tắc, cùng một phản hồi và không có khác biệt nghiệp vụ cần kiểm tra, nhóm có thể cân nhắc một lớp chung. Quyết định gộp phải có căn cứ và được ghi nhận.

## 3. Quy trình xác định lớp hợp lệ và không hợp lệ

### Bước 1: Xác định yêu cầu và dữ liệu cần kiểm tra

Đọc yêu cầu để xác định:

- Trường đầu vào hoặc trạng thái nào ảnh hưởng đến hành vi?
- Kiểu dữ liệu và miền giá trị được phép là gì?
- Điều kiện bắt buộc, giới hạn, định dạng và quan hệ giữa các trường là gì?
- Hệ thống phải chấp nhận, từ chối hoặc xử lý từng trường hợp như thế nào?
- Kết quả nào có thể quan sát để xác minh?

Nếu yêu cầu chỉ nói “số tiền hợp lệ” mà chưa xác định đơn vị, độ chính xác hoặc giới hạn, cần ghi câu hỏi làm rõ. Không tự đặt quy tắc để tạo lớp dữ liệu.

### Bước 2: Xác định miền dữ liệu

Liệt kê miền giá trị có thể xuất hiện. Miền này không chỉ gồm giá trị bình thường mà còn có thể gồm:

- Giá trị trong phạm vi được phép.
- Giá trị thấp hơn hoặc cao hơn phạm vi.
- Giá trị rỗng, null hoặc không được gửi.
- Giá trị sai kiểu hoặc sai định dạng.
- Giá trị đặc biệt như số 0, số âm, chuỗi chỉ có khoảng trắng.
- Trạng thái không được phép.
- Tổ hợp dữ liệu vi phạm quan hệ giữa nhiều trường.

Cần phân biệt giá trị không tồn tại, giá trị null, chuỗi rỗng và trường bị bỏ qua trong request nếu hệ thống xử lý chúng khác nhau.

### Bước 3: Chia miền thành các lớp có cùng hành vi

Xác định điều kiện hợp lệ trước, sau đó xác định những cách vi phạm điều kiện. Với một trường số, có thể chia theo miền dương, bằng không, âm, vượt giới hạn, sai độ chính xác và sai kiểu dữ liệu.

Với trường chuỗi, có thể chia theo định dạng, độ dài, ký tự được phép, chuỗi rỗng, thiếu trường và giá trị trùng lặp. Với trường enum, mỗi nhóm giá trị hợp lệ và không hợp lệ cần dựa trên danh sách được hệ thống hỗ trợ.

### Bước 4: Kiểm tra tính đầy đủ và không chồng lấn

Một tập lớp tốt cần bao phủ miền đầu vào liên quan và giúp phân loại rõ một giá trị. Với một chiều dữ liệu, nên bảo đảm:

- **Đầy đủ:** các lớp bao phủ những giá trị có thể xuất hiện trong phạm vi cần kiểm thử.
- **Không chồng lấn:** một giá trị không đồng thời thuộc hai lớp loại trừ nhau, trừ khi nhóm chủ động mô hình hóa các chiều điều kiện độc lập.
- **Có ý nghĩa hành vi:** mỗi lớp đại diện cho một cách xử lý hoặc một quy tắc cần xác minh.
- **Có căn cứ:** điều kiện chia lớp có thể truy về yêu cầu hoặc quyết định đã xác nhận.

Nếu một đầu vào có thể vi phạm nhiều quy tắc cùng lúc, hãy xác định rõ cách phân loại cho mục đích kiểm thử. Có thể thiết kế các ca riêng, mỗi ca chỉ thay đổi một yếu tố không hợp lệ, rồi bổ sung ca kết hợp khi cần xác minh thứ tự ưu tiên xử lý lỗi.

### Bước 5: Chọn giá trị đại diện và tạo test case

Chọn một giá trị đại diện cho mỗi lớp. Giá trị đó nên dễ hiểu, ổn định và đủ xa các ranh giới nếu mục tiêu chỉ là kiểm tra hành vi chung của lớp. Các giá trị sát biên sẽ được chọn bổ sung bằng kỹ thuật phân tích giá trị biên.

Mỗi test case cần có tiền điều kiện, dữ liệu đầu vào cụ thể, hành động, kết quả mong đợi và liên kết tới lớp tương đương cùng yêu cầu nguồn.

### Bước 6: Rà soát và cập nhật

Đối chiếu các lớp với chủ sở hữu nghiệp vụ hoặc nhóm phát triển khi quy tắc còn mơ hồ. Khi yêu cầu thay đổi, xem lại lớp bị ảnh hưởng, giá trị đại diện và test case liên quan. Không giữ lớp cũ nếu quy tắc mới làm thay đổi hành vi.

## 4. Ví dụ xuyên suốt: kiểm tra giao dịch chuyển tiền

Giả sử yêu cầu minh họa cho một hệ thống chuyển tiền nội bộ đã được xác nhận như sau:

- Chỉ tài khoản đang hoạt động mới được tạo lệnh chuyển tiền.
- Số tiền chuyển phải lớn hơn 0.
- Số tiền được nhập theo đơn vị tiền tệ, tối đa hai chữ số thập phân.
- Số tiền không được vượt quá số dư khả dụng của tài khoản nguồn.
- Tài khoản nhận phải tồn tại và khác tài khoản nguồn.
- Request phải có đủ trường tài khoản nguồn, tài khoản nhận và số tiền.

Các quy tắc và giá trị dưới đây chỉ phục vụ ví dụ học tập. Khi áp dụng thực tế, cần dùng giới hạn, định dạng và phản hồi đã được xác nhận của hệ thống cụ thể.

Để phân tích trường số tiền, giả sử tài khoản nguồn đang hoạt động có số dư khả dụng 1.000.000 đơn vị tiền tệ. Ta giữ trạng thái tài khoản và tài khoản nhận hợp lệ trong các ca kiểm tra số tiền, nhằm cô lập yếu tố đang được kiểm tra.

Để các lớp trong bảng dưới đây không chồng lấn, dùng thứ tự phân loại cho mục đích lập ma trận: trường bị thiếu/null; giá trị không phải số; số có quá hai chữ số thập phân; số nhỏ hơn hoặc bằng 0; số lớn hơn số dư khả dụng; cuối cùng là số hợp lệ. Thứ tự này chỉ giúp gán mỗi đầu vào vào một lớp trong ví dụ. Nó không khẳng định hệ thống phải trả lỗi theo thứ tự đó. Nếu cần kiểm tra thứ tự ưu tiên lỗi thực tế, hãy thiết kế ca kết hợp riêng theo hợp đồng đã xác nhận.

### 4.1. Xác định các lớp cho trường số tiền

| Mã lớp | Miền giá trị | Phân loại | Lý do |
|---|---|---|---|
| AMT-VALID | Lớn hơn 0, không vượt 1.000.000 đơn vị tiền tệ và có tối đa hai chữ số thập phân | Hợp lệ | Đáp ứng điều kiện số tiền và số dư khả dụng. |
| AMT-ZERO | Bằng 0 | Không hợp lệ | Vi phạm điều kiện số tiền phải lớn hơn 0. |
| AMT-NEGATIVE | Nhỏ hơn 0 | Không hợp lệ | Là số tiền âm. |
| AMT-OVER-BALANCE | Lớn hơn 1.000.000 đơn vị tiền tệ và có tối đa hai chữ số thập phân | Không hợp lệ | Vượt số dư khả dụng trong bối cảnh đã cố định. |
| AMT-PRECISION | Có nhiều hơn hai chữ số thập phân, bất kể có vượt số dư hay không | Không hợp lệ | Vi phạm độ chính xác đã quy định; được phân loại trước kiểm tra số dư trong ma trận này. |
| AMT-NON-NUMERIC | Không thể diễn giải thành số theo định dạng được chấp nhận | Không hợp lệ | Sai kiểu hoặc định dạng. |
| AMT-MISSING | Trường số tiền bị thiếu hoặc null (nếu hợp đồng xử lý hai trường hợp như nhau) | Không hợp lệ | Thiếu dữ liệu bắt buộc; tách thành hai lớp nếu phản hồi khác nhau. |

Các lớp trên được xác định trong bối cảnh số dư khả dụng là 1.000.000 đơn vị tiền tệ. Nếu số dư thay đổi, ranh giới của lớp AMT-OVER-BALANCE cũng thay đổi. Vì vậy, test case phải ghi rõ số dư ban đầu hoặc tham chiếu fixture đảm bảo số dư đó.

Nếu một giá trị vừa vượt số dư vừa có quá nhiều chữ số thập phân, nó vi phạm hai điều kiện. Để xác minh từng lớp độc lập, hãy thiết kế các ca riêng: một ca vượt số dư nhưng đúng định dạng; một ca sai độ chính xác nhưng vẫn nằm trong số dư. Nếu nghiệp vụ quy định thứ tự ưu tiên thông báo khi nhiều lỗi cùng xuất hiện, hãy bổ sung ca kết hợp để kiểm tra thứ tự đó.

### 4.2. Chọn giá trị đại diện

Có thể chọn các giá trị sau:

| Mã lớp | Giá trị đại diện | Kết quả mong đợi |
|---|---:|---|
| AMT-VALID | 250.000,50 đơn vị tiền tệ | Được chấp nhận ở bước kiểm tra số tiền. |
| AMT-ZERO | 0 | Bị từ chối vì số tiền không lớn hơn 0. |
| AMT-NEGATIVE | -100 | Bị từ chối vì số tiền âm. |
| AMT-OVER-BALANCE | 1.000.001 | Bị từ chối vì vượt số dư khả dụng. |
| AMT-PRECISION | 100,123 | Bị từ chối vì vượt độ chính xác cho phép. |
| AMT-NON-NUMERIC | "abc" | Bị từ chối vì sai định dạng số tiền. |
| AMT-MISSING | Không gửi trường số tiền | Bị từ chối vì thiếu trường bắt buộc. |

Các giá trị đại diện cho thấy mỗi lớp có một mục đích kiểm tra. Ca AMT-VALID xác minh hệ thống chấp nhận dữ liệu thuộc lớp hợp lệ; các ca còn lại xác minh những lý do từ chối riêng biệt. Kết quả cụ thể như mã lỗi hoặc thông báo cần được lấy từ hợp đồng API hoặc yêu cầu đã phê duyệt.

### 4.3. Phân lớp cho trạng thái tài khoản nguồn

Trạng thái tài khoản là một chiều dữ liệu khác. Không nên gộp nó vào lớp số tiền vì một số tiền hợp lệ vẫn có thể bị từ chối do trạng thái tài khoản.

| Mã lớp | Trạng thái tài khoản | Phân loại | Hành vi cần xác minh |
|---|---|---|---|
| ACC-VALID | ACTIVE | Hợp lệ | Có thể tiếp tục kiểm tra điều kiện chuyển tiền khác. |
| ACC-LOCKED | LOCKED | Không hợp lệ | Từ chối giao dịch theo quy tắc khóa tài khoản. |
| ACC-CLOSED | CLOSED | Không hợp lệ | Từ chối giao dịch do tài khoản đã đóng. |
| ACC-PENDING | PENDING_VERIFICATION | Không hợp lệ trong ví dụ | Từ chối nếu quy tắc yêu cầu xác minh hoàn tất. |

Các trạng thái LOCKED, CLOSED và PENDING_VERIFICATION được tách riêng vì nguyên nhân và hành vi nghiệp vụ có thể khác nhau. Nếu hệ thống thực tế trả cùng một phản hồi và không có khác biệt cần kiểm tra, nhóm có thể ghi nhận lý do để gộp chúng thành một lớp.

### 4.4. Phân lớp cho tài khoản nhận

| Mã lớp | Dữ liệu tài khoản nhận | Phân loại | Hành vi cần xác minh |
|---|---|---|---|
| DST-VALID | Tài khoản tồn tại, được phép nhận và khác tài khoản nguồn | Hợp lệ | Giao dịch có thể tiếp tục xử lý. |
| DST-NOT-FOUND | Định danh đúng định dạng nhưng tài khoản không tồn tại | Không hợp lệ | Từ chối do không tìm thấy tài khoản nhận. |
| DST-SAME | Tài khoản nhận trùng tài khoản nguồn | Không hợp lệ | Từ chối giao dịch tự chuyển theo quy tắc ví dụ. |
| DST-FORMAT | Định danh sai định dạng | Không hợp lệ | Từ chối dữ liệu đầu vào. |
| DST-MISSING | Thiếu định danh tài khoản nhận | Không hợp lệ | Từ chối do thiếu trường bắt buộc. |

Phân lớp theo từng trường giúp nhận diện nguyên nhân đầu vào không hợp lệ. Sau đó, nhóm cần kiểm tra các quan hệ giữa trường, chẳng hạn tài khoản nguồn và tài khoản nhận phải khác nhau.

## 5. Thiết kế test case từ các lớp

Một bộ test case cơ bản có thể dùng cùng fixture hợp lệ cho tài khoản nguồn và tài khoản nhận, sau đó thay đổi một lớp dữ liệu ở mỗi ca.

Giả sử:

- Tài khoản nguồn là ACC-SRC-01, trạng thái ACTIVE, số dư khả dụng 1.000.000 đơn vị tiền tệ.
- Tài khoản nhận là ACC-DST-01, tồn tại và khác tài khoản nguồn.
- Request có đủ các trường bắt buộc, trừ ca kiểm tra trường bị thiếu.

| Test case | Lớp được kiểm tra | Dữ liệu thay đổi | Kết quả mong đợi |
|---|---|---|---|
| TC-AMT-01 | AMT-VALID | Số tiền 250.000,50 đơn vị tiền tệ | Số tiền được chấp nhận; giao dịch tiếp tục theo luồng nghiệp vụ. |
| TC-AMT-02 | AMT-ZERO | Số tiền 0 | Request bị từ chối do số tiền phải lớn hơn 0. |
| TC-AMT-03 | AMT-NEGATIVE | Số tiền -100 | Request bị từ chối do số tiền âm. |
| TC-AMT-04 | AMT-OVER-BALANCE | Số tiền 1.000.001 đơn vị tiền tệ | Request bị từ chối do vượt số dư khả dụng. |
| TC-AMT-05 | AMT-PRECISION | Số tiền 100,123 đơn vị tiền tệ | Request bị từ chối do có quá hai chữ số thập phân. |
| TC-AMT-06 | AMT-NON-NUMERIC | Số tiền "abc" | Request bị từ chối do sai định dạng. |
| TC-AMT-07 | AMT-MISSING | Không gửi trường amount | Request bị từ chối do thiếu trường bắt buộc. |
| TC-ACC-01 | ACC-LOCKED | Tài khoản nguồn ở trạng thái LOCKED; số tiền hợp lệ | Giao dịch bị từ chối theo quy tắc trạng thái tài khoản. |
| TC-ACC-02 | ACC-CLOSED | Tài khoản nguồn ở trạng thái CLOSED; số tiền hợp lệ | Giao dịch bị từ chối do tài khoản đã đóng. |
| TC-ACC-03 | ACC-PENDING | Tài khoản nguồn ở trạng thái PENDING_VERIFICATION; số tiền hợp lệ | Giao dịch bị từ chối do chưa hoàn tất xác minh. |
| TC-DST-01 | DST-NOT-FOUND | Tài khoản nhận không tồn tại; số tiền và nguồn hợp lệ | Giao dịch bị từ chối do không tìm thấy tài khoản nhận. |
| TC-DST-02 | DST-SAME | Tài khoản nhận giống tài khoản nguồn | Giao dịch bị từ chối do không được chuyển tới chính tài khoản nguồn. |
| TC-DST-03 | DST-FORMAT | Định danh tài khoản nhận sai định dạng; các trường khác hợp lệ | Giao dịch bị từ chối do định danh sai định dạng. |
| TC-DST-04 | DST-MISSING | Không gửi trường tài khoản nhận; các trường khác hợp lệ | Giao dịch bị từ chối do thiếu trường bắt buộc. |

Các ca này thay đổi từng yếu tố không hợp lệ trong khi giữ các điều kiện khác ở trạng thái hợp lệ. Cách thiết kế đó giúp xác định rõ lớp nào gây ra hành vi từ chối. Ca hợp lệ cần được chạy để xác nhận hệ thống xử lý được dữ liệu chuẩn trước khi đánh giá các ca từ chối.

Với một ca kiểm tra lớp không hợp lệ, expected result nên xác định được ít nhất:

- Request hoặc hành động bị từ chối theo quy tắc nào.
- Mã lỗi, thông báo hoặc trạng thái phản hồi được yêu cầu nếu có.
- Không có tác động nghiệp vụ ngoài dự kiến, ví dụ số dư không bị trừ và không tạo giao dịch chuyển tiền thành công.
- Có thể truy vết tới lớp dữ liệu và yêu cầu nguồn nào.

Không tự điền mã lỗi cụ thể nếu hợp đồng API chưa quy định. Khi chưa rõ phản hồi, ghi câu hỏi làm rõ và giữ expected result ở trạng thái chưa chốt.

## 6. Phân lớp theo từng loại dữ liệu

Không phải mọi dữ liệu đều là số. Cách xác định lớp thay đổi tùy kiểu và quy tắc của trường.

### 6.1. Số và khoảng giá trị

Với trường số, xác định:

- Miền hợp lệ, ví dụ lớn hơn 0 và không vượt giới hạn.
- Giá trị bằng 0 hoặc âm nếu có thể xuất hiện.
- Giá trị dưới giới hạn và trên giới hạn.
- Độ chính xác, số chữ số, đơn vị và quy tắc làm tròn.
- Dữ liệu không phải số, null hoặc bị bỏ qua.

Ví dụ, số lượng sản phẩm từ 1 đến 99 có thể chia thành lớp hợp lệ 1–99, lớp dưới phạm vi nhỏ hơn 1 và lớp trên phạm vi lớn hơn 99. Nếu số lượng phải là số nguyên, giá trị thập phân cần được xem xét như một lớp vi phạm kiểu dữ liệu hoặc độ chính xác riêng.

### 6.2. Chuỗi văn bản

Với trường tên hoặc mã định danh, các lớp có thể dựa trên:

- Chuỗi hợp lệ theo bộ ký tự được cho phép.
- Chuỗi rỗng hoặc chỉ chứa khoảng trắng.
- Chuỗi ngắn hơn độ dài tối thiểu.
- Chuỗi dài hơn độ dài tối đa.
- Chuỗi có ký tự không được phép.
- Chuỗi có định dạng không đúng.
- Trường bị thiếu hoặc null.
- Giá trị trùng lặp nếu tính duy nhất là một quy tắc.

Nếu hệ thống chuẩn hóa khoảng trắng, chữ hoa/chữ thường hoặc Unicode, cần xác định các dạng đầu vào nào tương đương sau chuẩn hóa và dạng nào phải bị từ chối.

### 6.3. Enum và danh mục

Với trường có danh sách giá trị được hỗ trợ, chia thành:

- Giá trị được định nghĩa và đang được phép dùng.
- Giá trị được định nghĩa nhưng không được phép trong trạng thái hiện tại.
- Giá trị không nằm trong danh sách.
- Trường bị thiếu hoặc null.

Một giá trị có trong enum kỹ thuật chưa chắc hợp lệ về nghiệp vụ ở mọi trạng thái. Ví dụ, phương thức giao hàng có thể tồn tại nhưng không khả dụng ở khu vực nhận hàng cụ thể. Khi đó, cần lớp riêng cho quan hệ giữa phương thức và khu vực.

### 6.4. Ngày và thời gian

Với ngày tháng, có thể chia theo:

- Ngày hợp lệ trong phạm vi cho phép.
- Ngày trước thời điểm bắt đầu.
- Ngày sau thời điểm kết thúc.
- Ngày không tồn tại hoặc sai định dạng.
- Thời điểm ở quá khứ/tương lai nếu quy tắc phân biệt.
- Thời điểm nằm đúng ranh giới hiệu lực.
- Giá trị thiếu hoặc null.

Cần làm rõ múi giờ, định dạng, thời điểm bao gồm hay không bao gồm, và cách xử lý giờ chuyển mùa nếu hệ thống có dùng múi giờ địa phương. Một chuỗi ngày hợp lệ về cú pháp vẫn có thể không hợp lệ về nghiệp vụ.

### 6.5. Tệp tải lên

Các lớp thường gặp gồm:

- Loại tệp được hỗ trợ và kích thước trong giới hạn.
- Định dạng không được hỗ trợ.
- Tệp vượt kích thước tối đa.
- Tệp rỗng hoặc không đọc được.
- Tệp có phần mở rộng và nội dung không khớp.
- Tệp bị thiếu hoặc request không đính kèm tệp.

Nếu quy tắc phân biệt MIME type, phần mở rộng, nội dung thực tế hoặc kích thước, hãy thiết kế lớp cho từng điều kiện. Không coi việc đổi phần mở rộng là đủ để đại diện cho mọi dạng tệp không hợp lệ.

### 6.6. Trạng thái và chuyển trạng thái

Với đối tượng có vòng đời, các trạng thái hợp lệ có thể phụ thuộc hành động. Một đơn hàng ở trạng thái PENDING có thể cho phép hủy; đơn hàng SHIPPED có thể không còn cho phép hủy theo cùng quy tắc. Vì vậy, lớp cần được xác định theo cặp **trạng thái ban đầu và hành động**, không chỉ theo tên trạng thái.

Ví dụ:

| Trạng thái ban đầu | Hành động | Lớp theo quy tắc minh họa |
|---|---|---|
| PENDING | Hủy đơn | Hợp lệ nếu chính sách cho phép hủy trước xử lý. |
| CONFIRMED | Hủy đơn | Cần áp dụng quy tắc hủy đã xác nhận cho trạng thái này. |
| SHIPPED | Hủy đơn | Không hợp lệ nếu đơn đã bàn giao vận chuyển và không còn cho phép hủy. |
| CANCELLED | Hủy đơn lần nữa | Có thể là thao tác lặp được chấp nhận hoặc bị từ chối tùy quy tắc idempotency. |

Bảng này minh họa cách phân tích; không phải mọi hệ thống đều có cùng trạng thái hoặc quy tắc. Khi hành vi phụ thuộc lịch sử hoặc sự kiện trước đó, cần kết hợp phân lớp tương đương với kiểm thử chuyển trạng thái.

## 7. Phân lớp cho nhiều trường và điều kiện phụ thuộc

Trong hệ thống thực tế, tính hợp lệ thường phụ thuộc nhiều trường. Nếu chia từng trường riêng rẽ mà không xét quan hệ giữa chúng, nhóm có thể bỏ sót các lớp quan trọng.

Ví dụ, số tiền chuyển hợp lệ riêng lẻ vẫn có thể không hợp lệ khi số tiền vượt số dư khả dụng. Tài khoản nhận tồn tại nhưng không hợp lệ nếu trùng tài khoản nguồn. Phương thức giao hàng hợp lệ nhưng có thể không được hỗ trợ tại địa chỉ cụ thể.

Có thể xử lý theo các bước:

1. Phân lớp từng trường độc lập để bao phủ định dạng và miền giá trị của trường.
2. Xác định các ràng buộc liên trường và điều kiện phụ thuộc.
3. Tạo lớp cho những quan hệ làm thay đổi hành vi.
4. Chọn các tổ hợp đại diện, đặc biệt tại các giao điểm có rủi ro cao.
5. Bổ sung ca kết hợp để kiểm tra thứ tự ưu tiên nếu nhiều điều kiện không hợp lệ cùng xảy ra.

Không nên tạo toàn bộ tích Descartes của mọi lớp nếu số lượng tổ hợp quá lớn và nhiều tổ hợp không có giá trị kiểm thử. Hãy chọn tổ hợp theo quy tắc nghiệp vụ, kỹ thuật bảng quyết định hoặc đánh giá rủi ro.

### 7.1. Tránh làm nhiều điều kiện sai trong cùng một ca cơ bản

Nếu mục tiêu là xác minh lớp số tiền bằng 0, hãy dùng tài khoản nguồn đang hoạt động, tài khoản nhận hợp lệ và request đầy đủ. Nếu đồng thời dùng tài khoản nguồn bị khóa và tài khoản nhận không tồn tại, hệ thống có thể trả lỗi đầu tiên theo thứ tự kiểm tra; khi đó ca không chứng minh được cách xử lý số tiền bằng 0.

### 7.2. Kiểm tra trường hợp nhiều điều kiện cùng sai

Sau khi từng lớp đã được kiểm tra riêng, có thể tạo ca kết hợp nếu cần xác minh:

- Quy tắc ưu tiên lỗi nào được trả trước.
- Hệ thống có trả danh sách lỗi cho nhiều trường hay chỉ một lỗi.
- Không có tác động dữ liệu khi request chứa nhiều lỗi.
- Thông báo và mã lỗi có ổn định theo hợp đồng đã xác nhận.

Đây là một mục tiêu kiểm thử riêng. Không dùng ca kết hợp thay cho các ca kiểm tra từng lớp độc lập.

## 8. Phân biệt phân lớp tương đương với phân tích giá trị biên

Hai kỹ thuật thường được sử dụng cùng nhau nhưng có trọng tâm khác nhau.

| Kỹ thuật | Trọng tâm | Ví dụ với số lượng từ 1 đến 99 |
|---|---|---|
| Phân lớp tương đương | Chia miền thành các nhóm có cùng hành vi và chọn đại diện. | Lớp hợp lệ 1–99; lớp không hợp lệ nhỏ hơn 1; lớp không hợp lệ lớn hơn 99. |
| Phân tích giá trị biên | Kiểm tra sát ranh giới nơi lỗi thường xảy ra. | 0, 1, 2 và 98, 99, 100. |

Phân lớp tương đương giúp trả lời “những nhóm đầu vào nào cần được đại diện?”. Phân tích giá trị biên giúp trả lời “những giá trị sát giới hạn nào cần kiểm tra thêm?”.

Một lớp hợp lệ có thể chứa cả giá trị biên và giá trị ở giữa. Nếu chọn duy nhất giá trị 50 để đại diện cho lớp 1–99, ta chưa kiểm tra lỗi ở giới hạn dưới hoặc trên. Vì vậy, sau khi xác định lớp, hãy xem các ranh giới có rủi ro và bổ sung test case biên tương ứng.

Với các lớp không liên tục, chẳng hạn các mã khu vực được phép là A, C và F, không nên tự coi mọi giá trị giữa chúng là hợp lệ. Hãy phân lớp theo danh sách được xác nhận và xem xét giá trị không nằm trong danh sách như lớp không hợp lệ.

## 9. Chọn số lượng giá trị đại diện

Một giá trị đại diện cho mỗi lớp là điểm bắt đầu phổ biến, nhưng không phải quy tắc cứng. Cần thêm giá trị khi:

- Lớp có nhiều biến thể định dạng có thể gây lỗi khác nhau.
- Các giá trị nằm ở những vùng kỹ thuật khác nhau, chẳng hạn số nguyên, số thập phân hoặc giá trị rất lớn.
- Quy tắc làm tròn, chuẩn hóa hoặc mã hóa có thể tạo ra hành vi khác nhau.
- Rủi ro của một vùng dữ liệu cao hơn đáng kể.
- Kết quả phụ thuộc một điều kiện khác chưa được bao phủ.
- Bằng chứng kiểm thử cho thấy giả định các giá trị trong lớp xử lý giống nhau không đúng.

Ví dụ, một trường tên chấp nhận Unicode có thể cần đại diện cho ký tự Latin, ký tự có dấu, ký tự tổ hợp và chuỗi có dấu cách nếu các dạng này đi qua những xử lý khác nhau. Không nên gộp chúng chỉ vì tất cả đều là chuỗi hợp lệ về mặt khái niệm.

Ngược lại, không cần chọn hàng chục giá trị ngẫu nhiên nếu chúng cùng lớp, cùng điều kiện và không tạo ra khác biệt hành vi. Mục tiêu là bao phủ lớp có ý nghĩa, không phải tăng số lượng dữ liệu.

## 10. Ghi nhận lớp và truy vết

Mỗi lớp nên có mã định danh, điều kiện phân loại, trạng thái hợp lệ, ví dụ đại diện, quy tắc nguồn và các test case bao phủ.

Một bảng quản lý có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| Class ID | Mã duy nhất của lớp tương đương. |
| Input / condition | Trường hoặc điều kiện được phân lớp. |
| Partition rule | Điều kiện xác định giá trị thuộc lớp. |
| Validity | Hợp lệ hoặc không hợp lệ. |
| Expected behavior | Cách hệ thống cần xử lý lớp đó. |
| Representative value | Giá trị cụ thể được chọn để kiểm tra. |
| Requirement reference | Yêu cầu hoặc quy tắc nguồn. |
| Test case IDs | Các ca kiểm thử bao phủ lớp. |
| Risk / notes | Rủi ro, giả định hoặc điểm cần làm rõ. |

Chuỗi truy vết có thể được tổ chức như sau:

**Requirement → Business rule → Equivalence class → Representative value → Test case → Execution result / Defect**

Nếu một lớp chưa có test case liên kết, đó là dấu hiệu có khoảng trống bao phủ. Nếu test case không liên kết được với yêu cầu hoặc lớp nào, cần xem lại mục đích của ca đó hoặc bổ sung căn cứ.

Khi yêu cầu thay đổi, cập nhật điều kiện phân lớp và xác định những test case bị ảnh hưởng. Ví dụ, nếu giới hạn số lượng thay đổi từ 99 thành 199, lớp hợp lệ và lớp vượt giới hạn đều thay đổi; các giá trị đại diện và ca biên cần được rà soát lại.

## 11. Những lỗi thường gặp

- **Gộp mọi dữ liệu sai vào một lớp:** các lỗi thiếu trường, sai định dạng, vượt giới hạn và sai trạng thái có thể có hành vi khác nhau. Hãy tách lớp theo quy tắc và kết quả cần xác minh.
- **Chia lớp chỉ theo kiểu dữ liệu:** tất cả chuỗi bị xem là một lớp dù có độ dài, định dạng và quy tắc duy nhất khác nhau. Hãy phân tích theo từng điều kiện nghiệp vụ.
- **Bỏ qua null và trường bị thiếu:** hai trường hợp có thể được xử lý khác nhau. Hãy xác định rõ hợp đồng request và tạo lớp riêng khi hành vi khác.
- **Không xét quan hệ giữa các trường:** từng trường hợp lệ nhưng tổ hợp lại không hợp lệ. Hãy bổ sung lớp cho ràng buộc liên trường.
- **Chọn giá trị đại diện ở sát biên mà không có chủ đích:** ca có thể vô tình kiểm tra ranh giới thay vì hành vi chung của lớp. Hãy chọn đại diện phù hợp và thiết kế ca biên riêng.
- **Đưa nhiều lỗi vào một ca cơ bản:** hệ thống trả lỗi đầu tiên nên không chứng minh được các lớp còn lại. Hãy kiểm tra từng lớp riêng trước khi kiểm tra kết hợp.
- **Gộp các trạng thái có hành vi khác nhau:** các trạng thái cùng bị từ chối nhưng khác quyền, thông báo hoặc khả năng chuyển trạng thái. Hãy tách lớp nếu hành vi khác.
- **Không ghi căn cứ của lớp:** người khác không thể biết vì sao một giá trị được xem là hợp lệ. Hãy liên kết tới yêu cầu hoặc quyết định đã xác nhận.
- **Coi một giá trị đại diện là bằng chứng cho mọi trường hợp:** một test pass không chứng minh tuyệt đối toàn bộ lớp nếu giả định tương đương chưa đúng. Hãy rà soát lớp và bổ sung mẫu khi có rủi ro hoặc bằng chứng khác biệt.

## 12. Checklist trước khi bàn giao

Trước khi đưa bộ test case vào thực thi, hãy kiểm tra:

- Miền dữ liệu và các điều kiện hợp lệ được trích từ yêu cầu đã xác nhận.
- Lớp hợp lệ và không hợp lệ được định nghĩa rõ ràng.
- Các lớp bao phủ miền đầu vào cần kiểm thử và không chồng lấn ngoài chủ ý.
- Các lớp riêng biệt phản ánh những hành vi hoặc nguyên nhân từ chối khác nhau.
- Null, trường bị thiếu, rỗng, sai kiểu, sai định dạng và giá trị đặc biệt đã được cân nhắc.
- Quan hệ giữa nhiều trường và điều kiện phụ thuộc đã được xem xét.
- Mỗi lớp có ít nhất một giá trị đại diện hoặc có lý do rõ ràng nếu chưa kiểm thử.
- Các ranh giới quan trọng được bổ sung bằng phân tích giá trị biên.
- Test case cơ bản cô lập được lớp đang kiểm tra.
- Expected result có căn cứ và có thể quan sát hoặc đo lường.
- Mỗi lớp và test case có mã truy vết tới yêu cầu nguồn.
- Giả định và câu hỏi chưa được xác nhận được ghi riêng, không trở thành tiêu chí chính thức.

## 13. Nguyên tắc thực hành

Hãy bắt đầu từ quy tắc đã xác nhận, xác định miền dữ liệu, chia thành các lớp có cùng cách xử lý, rồi chọn giá trị đại diện cho từng lớp. Kiểm tra từng lớp riêng để biết chính xác điều kiện nào làm hệ thống chấp nhận hoặc từ chối dữ liệu. Sau đó, bổ sung giá trị biên, tổ hợp liên trường và ca theo rủi ro để tăng độ bao phủ.

Một bộ phân lớp tốt giúp nhóm kiểm thử có lý do rõ ràng cho từng test case: lớp nào đang được xác minh, quy tắc nào quyết định hành vi, dữ liệu nào đại diện và kết quả nào cần quan sát. Khi các lớp được truy vết và cập nhật cùng yêu cầu, việc thiết kế, thực thi và bảo trì test case trở nên nhất quán hơn.
