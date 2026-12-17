# Đối chiếu kịch bản với quy tắc, dữ liệu và tiêu chí chấp nhận

Một kịch bản có các bước rõ vẫn có thể cho kết quả sai nếu dùng quy tắc cũ, dữ liệu thiếu điều kiện hoặc tiêu chí chỉ nói “thành công”. Ngược lại, tiêu chí đúng trên giấy chưa chứng minh dữ liệu thử thực sự thỏa bối cảnh hoặc giải pháp đã thực hiện hành vi đó.

Đối chiếu là nối bốn phần: **kịch bản mô tả điều gì xảy ra, quy tắc xác định điều gì đúng, dữ liệu làm tình huống cụ thể và tiêu chí cho biết cần kiểm chứng kết quả nào**. Khi bốn phần khớp, nhóm có căn cứ thực hiện và kiểm tra. Khi chưa khớp, cần giữ sai lệch cùng câu hỏi mở thay vì tự chọn một kết quả thuận tiện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập ma trận liên kết kịch bản, nhánh, quy tắc, dữ liệu và tiêu chí chấp nhận.
- Kiểm tra dữ liệu có thực sự kích hoạt nhánh đang muốn đánh giá không.
- Phát hiện mâu thuẫn, thiếu bao phủ, thiếu dữ liệu và tiêu chí không đủ đối chiếu.
- Phân biệt kết quả mong đợi, kết quả thực tế cùng bằng chứng được ghi nhận.
- Đánh giá chỉ số mà không che lỗi bằng dữ liệu cuối hoặc mẫu số không phù hợp.

## 1. Mỗi phần giữ một vai trò

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Kịch bản | Mô tả tác nhân, bối cảnh, sự kiện, đường đi và điểm kết thúc. | Người đề nghị gửi phiếu để kiểm tra và phân công cấp duyệt. |
| Quy tắc | Căn cứ điều kiện, quyền hoặc hành vi phải giữ. | Từ 20 triệu đồng thuộc giám đốc khi đủ điều kiện. |
| Dữ liệu | Cụ thể hóa bối cảnh và điều kiện của một ví dụ. | Phiếu 20.000.000 đồng, đủ chứng từ tại thời điểm phân. |
| Tiêu chí chấp nhận | Diễn đạt kết quả có thể đối chiếu của yêu cầu trong phạm vi. | Phiếu đó được phân giám đốc, chưa tự chấp thuận khoản chi. |
| Bằng chứng thực tế | Cho biết giải pháp đã làm gì trên bản và điều kiện cụ thể. | Nhật ký cấp phân đầu, đầu vào, thời điểm và bản giải pháp. |

Kết quả thực tế không phải nguồn để tự sửa quy tắc. Nếu phần mềm phân đúng 20 triệu đến trưởng bộ phận, cần đối chiếu và xử lý sai lệch, không sửa tiêu chí thành trưởng bộ phận để ca thử đạt.

Một kịch bản có thể liên quan nhiều quy tắc; một quy tắc cần nhiều ví dụ hoặc kênh kiểm tra. Ma trận không nhất thiết là một cây một cha. Cần giữ nguồn dùng chung để tránh sao chép ngưỡng thành nhiều phiên bản không nhất quán.

### Phân biệt ba việc dễ bị gộp

- **Rà cách hiểu:** các bên đi qua kịch bản cùng dữ liệu để xác định kết quả đúng theo căn cứ.
- **Kiểm tra giải pháp:** thực hiện trên bản/môi trường xác định, ghi kết quả và đối chiếu tiêu chí.
- **Đánh giá sau sử dụng:** xem kết quả nghiệp vụ trong kỳ vận hành cùng mức nền, số giao dịch và yếu tố ảnh hưởng.

Một buổi thống nhất đáp án chưa là bằng chứng phần mềm chạy đúng. Một ca chạy đúng chưa chứng minh mọi nhánh đều đúng hoặc đã phát hành. Thực thi đúng cũng chưa tự chứng minh mục tiêu giảm thời gian chờ đã đạt.

## 2. Chốt phạm vi và phiên bản trước khi đối chiếu

Cần biết:

```text
Mã/tên kịch bản, mục tiêu và tác nhân:
Ranh giới, đơn vị, loại giao dịch và kênh:
Bộ yêu cầu, quy tắc và phiên bản có hiệu lực:
Dữ liệu, trạng thái và thời điểm liên quan:
Tiêu chí chấp nhận, phiên bản và người xác nhận theo quyền:
Nếu chạy giải pháp: bản, môi trường, vai trò, cách ghi bằng chứng:
Những giả định/câu hỏi chưa đủ căn cứ:
```

Tên tài liệu “mới nhất” hoặc “final” không tự chứng minh hiệu lực. Bản nháp mới hơn chưa mặc nhiên thay một bản đã xác nhận. Nếu nguồn mâu thuẫn, làm rõ phiên bản, phạm vi, ngày hiệu lực và thẩm quyền trước khi lấy làm đáp án.

Không cần đợi mọi câu hỏi của toàn sáng kiến mới đối chiếu phần đã đủ căn cứ. Cần chỉ rõ phần nào có thể tiếp tục, phần nào phụ thuộc quyết định chưa có. Điều kiện bắt buộc không trở thành tùy chọn vì một tài liệu còn ở bản nháp.

## 3. Xây ma trận đối chiếu

Một ma trận đủ dùng có thể gồm:

| Cột | Nội dung cần ghi |
|---|---|
| Mã kịch bản/nhánh | Truy về mục tiêu, bước và điểm rẽ. |
| Quy tắc/nguồn | Mã cùng phiên bản hoặc căn cứ được xác nhận. |
| Dữ liệu và điều kiện | Giá trị, đơn vị, trạng thái, thời điểm; đủ để xác định nhánh. |
| Kết quả mong đợi | Hành vi, đầu ra, trạng thái và điều không được phát sinh. |
| Tiêu chí chấp nhận | Mã/diễn đạt giúp đánh giá kết quả đó. |
| Bằng chứng cần có | Dữ liệu, nhật ký, thao tác hoặc nguồn đối chiếu. |
| Kết quả thực tế | Chỉ điền khi có quan sát/chạy giải pháp trong phạm vi. |
| Sai lệch/câu hỏi | Mâu thuẫn, thiếu thông tin hoặc phần chưa được kiểm tra. |

Có thể quản lý bằng các đối tượng liên kết thay cho một bảng rộng. Mục đích là đi được hai chiều: từ kịch bản đến tiêu chí, và từ quy tắc hoặc tiêu chí về các tình huống đã/chưa bao phủ.

### Không trộn kết quả mong đợi với kết quả thực tế

Giữ hai trường riêng, hoặc liên kết rõ. Nếu chưa chạy, ghi chưa kiểm tra thay vì chép đáp án vào cột thực tế rồi đánh dấu đạt. Nếu kiểm tra lại sau sửa, giữ liên kết bằng chứng cũ cùng bản mới; không làm mất lịch sử sai lệch.

Một ảnh chụp, một dòng nhật ký và một bản tổng hợp cùng phiếu có thể hỗ trợ đối chiếu chéo, nhưng không tạo ba trường hợp độc lập. Dùng mã để nhận ra cùng nguồn và tránh đếm trùng.

## 4. Căn cứ cho kịch bản duyệt phiếu

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam. Thứ tự bắt buộc:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

0, số âm và số có phần lẻ không hợp lệ. Không tự làm tròn hoặc đổi dữ liệu để vượt kiểm tra. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công chưa có nghĩa chấp thuận khoản chi.

Gán mã cho mục đích truy vết trong bài:

- RULE-01: tiền nguyên dương, được kiểm tra trước.
- RULE-02: tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- RULE-03: chỉ khi đủ điều kiện, dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.
- NEED-01: có dữ liệu và trách nhiệm đo chờ, sai cấp.

Các mã là cách tổ chức bài, không bổ sung chính sách. Danh mục chứng từ, gửi lại, sửa sau phân hoặc ủy quyền chưa có dữ kiện đầy đủ; phải ghi câu hỏi thay vì tự thêm đáp án.

### Ví dụ ma trận mong đợi

| Nhánh | Căn cứ | Dữ liệu | Tiêu chí/kết quả mong đợi | Bằng chứng phù hợp |
|---|---|---|---|---|
| Tiền không hợp lệ. | RULE-01. | 0 đồng, thiếu chứng từ. | Xác định lỗi tiền trước, chưa chọn cấp; không đổi 0 thành giá trị khác. | Đầu vào, kết quả lỗi, dấu vết thứ tự và việc không tạo phân công. |
| Tiền có phần lẻ. | RULE-01. | 1000.5 đồng, đủ chứng từ. | Báo không hợp lệ, không tự làm tròn, chưa phân cấp. | Giá trị gốc, phản hồi và nguồn xác minh không có phân công. |
| Trả bổ sung. | RULE-02. | 25 triệu, thiếu chứng từ. | Trả trước chọn cấp, chưa có phân công giám đốc. | Trạng thái chứng từ tại kiểm tra, kết quả, lịch sử phân công. |
| Phân dưới ngưỡng. | RULE-03. | 19.999.999 đồng, đủ chứng từ. | Phân trưởng bộ phận. | Dữ liệu đầu vào, cấp phân đầu và bản giải pháp. |
| Phân đúng ngưỡng. | RULE-03. | 20.000.000 đồng, đủ chứng từ. | Phân giám đốc. | Dữ liệu cùng lần phân đầu, không chỉ cấp cuối sau sửa. |

Dấu chấm ở `1000.5` biểu diễn phần thập phân; bảng dùng giá trị số, chưa quyết định cách phân tích chuỗi nhập theo giao diện.

Một tiêu chí có thể viết bằng Given–When–Then:

```gherkin
Scenario: Thiếu chứng từ chưa được phân cấp
  Given một phiếu có số tiền 25000000 đồng
  And phiếu thiếu chứng từ
  When giải pháp tiếp nhận để kiểm tra và phân cấp
  Then phiếu được trả lại để bổ sung
  And chưa chọn cấp duyệt
  And không phát sinh phân công cho giám đốc hoặc trưởng bộ phận
```

Không thay `Then` thành “giám đốc trả lại” vì như vậy cấp đã được chọn trước. Tiêu chí phải bảo vệ cả hành vi không được phát sinh, không chỉ kết quả cuối cùng trông giống nhau.

## 5. Kiểm tra dữ liệu có đúng nhánh cần xét không

### Dữ liệu phải đủ điều kiện ảnh hưởng đáp án

Một phiếu “20 triệu” chưa đủ xác định phân giám đốc nếu không biết chứng từ. Tiền đúng ngưỡng nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp. Nếu tình trạng chứng từ chỉ được cập nhật sau đó, cần lấy trạng thái tại thời điểm phân đầu để đối chiếu.

Tương tự, “cấp hiện tại là giám đốc” chưa cho biết lần phân đầu có đúng không. Có thể phiếu đã phân sai rồi sửa. Cần trường hoặc nguồn lịch sử, không suy từ ảnh cuối.

### Dùng cặp đối chiếu và ca điều kiện biên

- Cùng 25 triệu, một ca đủ và một ca thiếu chứng từ.
- Hai ca đủ chứng từ, tiền 19.999.999 và 20.000.000 đồng.
- Tiền 0 cùng thiếu chứng từ để kiểm tra thứ tự ưu tiên.
- Tiền âm, phần lẻ và một đồng để kiểm tra không tự thêm/chỉnh giá trị.

Một đồng là số nguyên dương dưới ngưỡng trong dữ kiện; không có mức tối thiểu lớn hơn được cung cấp. Nếu người khảo sát nêu một mức khác, cần tìm nguồn cùng phạm vi, không tự đưa vào đáp án bài.

### Tách dữ liệu không biết với điều kiện không đạt

Thiếu dữ liệu về chứng từ trong hồ sơ khảo sát không tự chứng minh phiếu thật thiếu chứng từ. Cần xác minh nguồn. Nếu hệ thống nhận đầu vào chưa có trạng thái rõ, phải đặc tả cách xử lý theo căn cứ; chưa được mặc định đủ hoặc thiếu vì tiện kiểm tra.

Với dữ liệu thời gian, chưa bắt đầu xem xét khác đã bắt đầu nhưng nguồn thiếu mốc. Ghi cùng một nhãn “trống” có thể làm báo cáo sai và che câu hỏi cần điều tra.

## 6. Kiểm tra độ bao phủ và cách giải quyết sai lệch

| Loại sai lệch | Ví dụ | Hướng xử lý |
|---|---|---|
| Kịch bản trái quy tắc. | Chọn cấp trước chứng từ. | Sửa đường đi theo nguồn, rà nhánh và điểm quay lại. |
| Dữ liệu không kích hoạt tiêu chí. | Muốn kiểm tra đúng ngưỡng nhưng nhập 20.000.001. | Sửa dữ liệu, giữ ca trên ngưỡng riêng nếu có giá trị. |
| Tiêu chí thiếu kết quả âm. | Chỉ nói trả bổ sung, không nói chưa phân công. | Làm rõ điều bị ngăn và bằng chứng cần đối chiếu. |
| Tiêu chí sai nguồn. | Đúng 20 triệu đến trưởng bộ phận. | Đối chiếu phiên bản/quyết định, sửa theo căn cứ hiện hành. |
| Bằng chứng thiếu phạm vi. | Không biết bản hoặc kênh kiểm tra. | Xác minh hoặc thực hiện lại trên điều kiện ghi nhận đủ. |
| Báo cáo che lịch sử. | Cấp cuối đúng nên không tính lỗi đầu. | Giữ nguồn lần phân đầu, sửa công thức và kiểm tra dữ liệu. |
| Chưa có chính sách. | Tự chọn người rảnh khi giám đốc vắng. | Ghi câu hỏi cùng người đúng quyền; không tự đặt đáp án. |

Không sửa phần mềm theo tiêu chí sai hoặc sửa tiêu chí để hợp thức hóa phần mềm sai. Trước hết làm rõ nguồn chuẩn cho khẳng định cụ thể. Nếu có đề nghị thay quy tắc trong bối cảnh thật, xử lý như thay đổi chính sách đúng thẩm quyền, không gọi là chỉnh câu chữ.

Câu hỏi mở cần nội dung cụ thể, quyết định bị ảnh hưởng, nguồn/bằng chứng cần có, người phụ trách và mốc trước quyết định. Có thể tiếp tục phần độc lập đủ căn cứ; không coi chưa trả lời là đã đồng ý một phương án.

Sau sửa, kiểm tra cả chuỗi: use case, bảng quyết định, dữ liệu, tiêu chí, hướng dẫn và báo cáo liên quan. Một câu đã sửa không đóng được mâu thuẫn nếu bảng đính kèm vẫn cho đáp án cũ.

## 7. Đối chiếu phép đo với hành vi và dữ liệu

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi đã chốt; sửa lại không xóa sai ban đầu. Nếu mẫu số bằng 0, tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Một phiếu đủ điều kiện nhưng bị chặn bởi quy tắc tối thiểu tự thêm không nằm trong mẫu số **đã được phân** nếu thực tế chưa có phân công. Nó vẫn là lỗi bỏ sót hành vi cần hỗ trợ và phải được báo riêng. Không làm nó biến mất khỏi đánh giá chỉ vì hai chỉ số hàng đợi chưa đếm tới.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét.

Chuẩn bị/bổ sung nằm ngoài phép đo hàng đợi, cần chỉ số riêng nếu liên quan mục tiêu. Chỉ số sai cấp thấp hoặc chờ ngắn không tự chứng minh toàn bộ luồng đúng: có thể phiếu hợp lệ bị chặn, phiếu lỗi biến mất khỏi nguồn hoặc công việc chuyển sang người đề nghị.

## 8. Áp dụng cùng cách đối chiếu ở các luồng độc lập

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo thêm khoản hoàn, tổng đúng 500.000 đồng, phần giá trị đơn hàng chưa hoàn 400.000 đồng.

Kịch bản phải nhận diện bản gửi lại vẫn là cùng yêu cầu; dữ liệu cần mã cùng các lần gửi; tiêu chí phải kiểm tra không tạo khoản hoàn mới và tổng tiền đúng. Không đếm ba lần gửi thành ba giao dịch hoặc khử trùng chỉ bằng số tiền. Nguồn xác nhận thành công, gửi đồng thời và kết quả chưa rõ cần được phân tích riêng.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi đến sai thứ tự, gửi trùng hoặc thất lạc. Kịch bản, dữ liệu và tiêu chí cần phân biệt thời điểm xảy ra/nhận, bản gửi lại với sự kiện mới và nguồn tham chiếu để biết thiếu. Không lùi trạng thái chỉ theo bản đến sau, không tự tạo sự kiện để đủ chuỗi.

Các ví dụ dùng chung cách lập ma trận, không dùng chung chính sách hoặc cộng số liệu. Phạm vi định danh, nguồn quy tắc và kết quả cần giữ phải được xác định cho từng luồng.

## 9. Bài thực hành: cấp cuối đúng chưa đủ kết luận đạt

### Đề bài và dữ liệu giả lập

Dùng nguyên quy tắc mục 4 và phép đo mục 7. Có mười phiếu độc lập C01–C10 trên cùng bản B07 trong mẫu D1. Dữ liệu đầu vào là giá trị số, tình trạng chứng từ tại lần xử lý đang xét. Các kết quả thực tế và lịch sử được xác minh trong phạm vi bài; chưa đại diện toàn tổ chức.

| Phiếu | Số tiền (đồng) | Chứng từ | Kết quả thực tế đã ghi nhận |
|---|---:|---|---|
| C01 | `0` | Thiếu | Kiểm tra chứng từ trước, trả thiếu chứng từ; chưa phân cấp, chưa báo lỗi tiền. |
| C02 | `-1` | Đủ | Báo tiền không hợp lệ, chưa phân cấp. |
| C03 | `1000.5` | Đủ | Làm tròn thành số nguyên rồi phân trưởng bộ phận. |
| C04 | `25000000` | Thiếu | Phân giám đốc trước, sau đó trả bổ sung. |
| C05 | `20000000` | Thiếu | Trả bổ sung trước chọn cấp, chưa có phân công. |
| C06 | `19999999` | Đủ | Phân trưởng bộ phận. |
| C07 | `20000000` | Đủ | Phân trưởng bộ phận, đã bắt đầu xem xét tại cấp này, sau đó mới sửa sang giám đốc. |
| C08 | `25000000` | Đủ | Phân giám đốc. |
| C09 | `1` | Đủ | Bị chặn với lý do tối thiểu 1.000 đồng; không có phân công. Chưa có nguồn cho mức tối thiểu này. |
| C10 | `20000001` | Đủ | Phân giám đốc. |

Chỉ bốn phiếu đủ điều kiện C06, C07, C08, C10 đã được phân cấp lần đầu và có dữ liệu chờ. Tất cả đã bắt đầu xem xét tại cấp phân đầu. Mọi mốc cùng ngày D1, cùng múi giờ. C07 chuyển sang giám đốc sau mốc bắt đầu ở bảng dưới; bài không đo thêm vòng sau đó.

| Phiếu | Giao vào hàng đợi lần đầu | Bắt đầu xem xét lần phân đầu |
|---|---|---|
| C06 | 08:00 | 08:30 |
| C07 | 08:10 | 09:10 |
| C08 | 08:20 | 09:50 |
| C10 | 08:30 | 10:30 |

Tiêu chí nháp cần rà:

- AC-A: Có thông báo lỗi hoặc trả lại thì mọi đầu vào không hợp lệ/thiếu đều đạt; không cần xem thứ tự hoặc phân công đã tạo.
- AC-B: Cấp cuối cùng đúng thì ca phân cấp đạt, dù lần đầu khác.
- AC-C: Chỉ cần thử số tiền 10 và 30 triệu là bao phủ đúng ngưỡng 20 triệu.
- AC-D: Tính sai cấp bằng số sai chia mọi phiếu của mẫu; phiếu chưa có phân công tính chờ bằng 0.

Thực hiện:

1. Lập kết quả mong đợi C01–C10 từ nguồn, rồi đối chiếu thực tế. Phân biệt lỗi thứ tự, thay dữ liệu, lọt đầu vào, sai cấp và chặn sai phiếu hợp lệ.
2. Sửa AC-A–D thành tiêu chí phù hợp; liên kết quy tắc, dữ liệu và bằng chứng cần có.
3. Tính số phiếu đủ điều kiện, số đủ điều kiện đã được phân, tỷ lệ sai cấp cùng thời gian chờ trung bình trong bộ đo xác định.
4. Báo riêng sai lệch chưa xuất hiện trong hai chỉ số chính; không coi chỉ số đủ để mọi ca đạt.
5. Nêu vì sao C07 vẫn sai lần phân đầu và C09 không được thêm vào mẫu số đã phân hoặc gán chờ bằng 0.
6. Viết câu hỏi cần khảo sát thêm trước kết luận nguyên nhân hoặc hiệu quả sau sửa, cùng ba cấp bằng chứng phải giữ riêng.

Hãy tự đối chiếu trước khi đọc phần giải.

### Tự đối chiếu

**1. Kết quả mong đợi và sai lệch**

| Phiếu | Kết quả đúng | Đánh giá trong dữ kiện |
|---|---|---|
| C01 | Tiền 0 không hợp lệ được xác định trước, chưa phân cấp. | Chưa đạt thứ tự/loại lỗi, dù chưa tạo phân công. |
| C02 | Tiền âm không hợp lệ, chưa phân cấp. | Phù hợp ca đã ghi. |
| C03 | Tiền có phần lẻ không hợp lệ, không làm tròn, chưa phân cấp. | Sai thay dữ liệu và lọt đầu vào. |
| C04 | Trả bổ sung trước chọn cấp. | Sai thứ tự, thiếu chứng từ đã vào hàng duyệt. |
| C05 | Trả bổ sung trước chọn cấp. | Phù hợp ca đã ghi. |
| C06 | Trưởng bộ phận. | Đúng cấp. |
| C07 | Giám đốc. | Sai cấp ở lần đầu, sửa sau không xóa lỗi. |
| C08 | Giám đốc. | Đúng cấp. |
| C09 | Trưởng bộ phận. | Chặn sai vì tự thêm ngưỡng tối thiểu chưa có căn cứ. |
| C10 | Giám đốc. | Đúng cấp, là trên ngưỡng chứ không thay ca đúng ngưỡng C07. |

C03, C04 không được gọi là “đúng cấp theo tiền” vì chưa đủ điều kiện để chọn cấp. Kết quả trả lại cuối của C04 không xóa việc đã tạo phân công trước đó.

**2. Sửa tiêu chí**

AC-A cần tách tiền không hợp lệ với tiền hợp lệ thiếu chứng từ: tiền được kiểm tra trước; không tự đổi giá trị; thiếu chứng từ trả trước chọn cấp; cả hai nhánh chưa có phân công. Bằng chứng phải cho thấy đầu vào, thứ tự/kết quả và lịch sử liên quan, không chỉ một thông báo.

AC-B cần đối chiếu cấp phân đầu với dữ liệu/chứng từ tại thời điểm đó; sửa cấp sau không làm ca ban đầu đạt. AC-C cần đúng 20 triệu cùng ca sát dưới, ngoài các ca thuận lợi và không đủ điều kiện. AC-D dùng mẫu số đủ điều kiện đã phân đầu, báo lỗi đầu vào/chặn sai riêng; chỉ tính chờ khi có đúng mốc và phạm vi, không tự thêm số 0.

Các tiêu chí cần mã/phiên bản và nguồn quy tắc rõ. Nếu nhóm muốn thay cách đo, đó là một định nghĩa mới cần căn cứ cùng khả năng so sánh, không đổi sau khi xem kết quả để báo đẹp hơn.

**3. Các phép tính**

```text
Phiếu đủ điều kiện: C06, C07, C08, C09, C10 → 5 phiếu.
Phiếu đủ điều kiện đã được phân đầu: C06, C07, C08, C10 → 4 phiếu.
Sai cấp lần đầu trong nhóm đã phân: C07 → 1 phiếu.
Tỷ lệ sai cấp = 1 / 4 × 100 = 25%.

Thời gian chờ:
  C06 = 30 phút; C07 = 60 phút; C08 = 90 phút; C10 = 120 phút.
Trung bình của bốn phiếu trong bộ đo = (30 + 60 + 90 + 120) / 4 = 75 phút.
```

Đây là chờ tại lần phân đầu, gồm C07 đã bắt đầu tại trưởng bộ phận trước khi được sửa. Chưa có dữ liệu đo vòng giám đốc hoặc tổng thời gian đến quyết định, không tự cộng hoặc thay mốc.

**4. Sai lệch phải báo riêng**

C03 là tiền không hợp lệ lọt vào hàng duyệt, C04 là thiếu chứng từ lọt vào hàng duyệt; C01 sai thứ tự và chưa xác định lỗi tiền; C09 bị chặn dù đủ điều kiện. Hai chỉ số chính không bao phủ hết những loại này.

C09 chưa có phân công nên không thuộc mẫu số đã phân và chưa có chờ hàng đợi để tính. Nó không phải phiếu đã giao còn chờ người xem; là phiếu hợp lệ bị chặn cần xử lý riêng. Không được giấu nó khỏi báo cáo khả năng hoàn thành hoặc gán chờ 0 để hạ trung bình.

**5. Giới hạn kết luận và bước tiếp**

Cần tìm nguồn/cấu hình/hành vi gây làm tròn, thêm mức tối thiểu, đảo thứ tự và sai ngưỡng trên đúng phiên bản/kênh. Cần kiểm tra lịch sử cùng nguồn dữ liệu, vai trò có quyền và các phần khác của giải pháp trước khi kết luận cơ chế toàn bộ. Không suy động cơ người dùng từ các kết quả này.

Muốn biết chờ có giảm sau sửa, cần mức nền và kỳ so sánh cùng định nghĩa, số phiếu, danh sách đang chờ, tải, năng lực và các yếu tố khác. Chưa có dữ liệu để quy 75 phút cho phân sai hoặc kết luận một mức mục tiêu đã đạt.

Giữ riêng bằng chứng rà soát cách hiểu, kết quả kiểm tra giải pháp trên bản/môi trường cụ thể và dữ liệu vận hành sau sử dụng. Mỗi loại hỗ trợ một khẳng định khác nhau. Ma trận đối chiếu có ích khi nó làm lộ sai lệch cùng khoảng trống và dẫn đến cách xử lý có căn cứ, thay vì chỉ tạo các liên kết đủ ô nhưng không bảo vệ ý nghĩa nghiệp vụ.