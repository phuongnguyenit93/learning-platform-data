# Đối chiếu mô hình thông tin với quy trình và quyết định nghiệp vụ

Một sơ đồ quy trình có thể yêu cầu “kiểm tra đủ chứng từ”, nhưng mô hình dữ liệu chỉ có một đường dẫn tệp, không có căn cứ để biết đủ theo loại phiếu nào. Một báo cáo cần biết phân công lần đầu, trong khi dữ liệu chỉ giữ cấp hiện tại. Quy trình, quyết định và mô hình thông tin khi đó đều có vẻ hợp lý riêng lẻ nhưng không nối thành một giải pháp có thể thực hiện và đối chiếu.

BA cần đi qua một giao dịch từ đầu đến cuối, hỏi ở mỗi bước: cần biết gì, lấy từ đâu, quyết định gì, tạo ra dữ liệu nào và phải giữ bằng chứng gì. Hoạt động này giúp phát hiện thiếu dữ liệu, sai nghĩa, dữ liệu được dùng quá sớm hoặc lịch sử bị ghi đè trước khi chúng trở thành lỗi vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập ma trận liên kết hoạt động, dữ liệu, quy tắc, quyết định và kết quả.
- Kiểm tra dữ liệu có đúng nghĩa, đúng thời điểm và đúng nguồn để ra quyết định không.
- Phát hiện khi mô hình chỉ lưu trạng thái cuối nhưng quy trình cần lịch sử hoặc bằng chứng.
- Phân biệt quyết định nghiệp vụ, việc thực thi bằng phần mềm và quyền của người tham gia.
- Dùng dữ liệu bình thường, điều kiện biên và ngoại lệ để rà tính nhất quán xuyên mô hình.

## 1. Ba mô hình cần trả lời cùng một câu chuyện

| Góc nhìn | Câu hỏi chính | Nội dung giúp đối chiếu |
|---|---|---|
| Quy trình | Công việc diễn ra thế nào, ai làm và khi nào chuyển tiếp? | Bước, sự kiện, trách nhiệm, điều kiện đi tiếp và ngoại lệ. |
| Quyết định nghiệp vụ | Trong điều kiện này, kết quả nào đúng theo căn cứ? | Dữ liệu đầu vào, quy tắc, ngưỡng, kết quả và quyền xác nhận. |
| Mô hình thông tin | Những đối tượng, thuộc tính và quan hệ nào cần để thực hiện cùng giải thích việc đó? | Định danh, giá trị, thời điểm, nguồn, trạng thái và lịch sử. |

Một mũi tên quy trình không tự tạo dữ liệu. Một thuộc tính tồn tại không tự chứng minh giá trị đúng nghĩa. Một khóa ngoại đến người duyệt có thật không tự chứng minh đó là cấp đúng cho số tiền của phiếu.

Cần kiểm tra cả ba hướng:

- Từ quy trình sang dữ liệu: mỗi bước có đủ đầu vào cùng nguồn, tạo và giữ kết quả cần thiết không?
- Từ quyết định sang dữ liệu: điều kiện có được biểu diễn và xác nhận tại đúng thời điểm không?
- Từ dữ liệu sang mục đích: thuộc tính hoặc lịch sử đó phục vụ hoạt động, quyết định, quyền hay phép đo nào?

Không phải mọi dữ liệu không xuất hiện trên luồng chính đều thừa. Nó có thể phục vụ ngoại lệ, truy vết, bảo mật hoặc đánh giá sau thay đổi. Cần tìm lý do trước khi bỏ.

## 2. Chốt phạm vi và căn cứ trước khi đối chiếu

Một bản chuẩn bị ngắn nên nêu:

```text
Quy trình và giao dịch đang xét:
Điểm bắt đầu/kết thúc, đơn vị, loại và kênh trong phạm vi:
Phiên bản quy trình, bảng quy tắc và mô hình thông tin:
Tác nhân, nguồn dữ liệu và quyền quyết định đã xác nhận:
Các câu hỏi sử dụng/đo lường cần trả lời:
Dữ liệu mẫu bình thường, biên và không đủ điều kiện:
Giả định, phần chưa biết và người cần xác nhận:
Mục đích: rà cách hiểu hay kiểm tra giải pháp thực tế?
```

Nếu sơ đồ mô tả quy trình đề xuất còn mô hình dữ liệu lấy từ hiện trạng, cần nói rõ. Sự khác biệt có thể là khoảng trống cần thay đổi, không phải lỗi vẽ của một người. Nếu hai tài liệu dùng hai phiên bản chính sách, phải tìm căn cứ có hiệu lực cho tình huống trước khi chọn đáp án.

Một bản nháp mới hơn chưa tự thay một bản được xác nhận. Một tên trường quen dùng chưa tự là định nghĩa nghiệp vụ. Quyền sửa sơ đồ hoặc cơ sở dữ liệu cũng không tự cấp quyền đổi chính sách.

BA phối hợp chủ quy trình, người dùng, chủ dữ liệu và nhóm hệ thống theo từng câu hỏi. Không cần mọi vai trò cùng dự mọi cuộc họp, nhưng phần cần xác nhận phải đến đúng người có thẩm quyền hoặc hiểu biết.

## 3. Ma trận hoạt động–dữ liệu–quyết định

Một ma trận có thể dùng các cột:

| Cột | Điều cần làm rõ |
|---|---|
| Hoạt động/điểm quyết định | Mã bước, sự kiện và người hoặc thành phần thực hiện. |
| Dữ liệu đọc | Đối tượng, thuộc tính, điều kiện, nguồn và thời điểm. |
| Quy tắc/căn cứ | Phiên bản, phạm vi, người có quyền xác nhận. |
| Kết quả | Điều được quyết định hoặc hành vi được phép/bị ngăn. |
| Dữ liệu tạo/sửa | Giá trị, trạng thái, quan hệ, thời điểm và mã liên kết. |
| Lịch sử/bằng chứng | Điều cần giữ để giải thích hành vi sau đó. |
| Ngoại lệ/khoảng trống | Dữ liệu thiếu, trùng, mâu thuẫn, chưa có quyền hoặc nguồn. |

Có thể bắt đầu bằng các thao tác tạo–đọc–sửa–kết thúc sử dụng thường gọi là CRUD, nhưng chỉ đánh dấu chữ C/R/U/D chưa đủ. Cần biết người nào, trong điều kiện nào và một thay đổi có làm quyết định cũ cần xem lại không.

Ví dụ, “bước phân cấp đọc số tiền” chưa nói đọc tiền hiện tại hay tiền đã được kiểm tra trong cùng lần gửi. Nếu tiền đổi giữa hai bước, hành vi cần được phân tích để không phân cấp bằng dữ liệu khác với căn cứ đã xác nhận.

### Đầu ra của bước trước có thật sự đủ cho bước sau?

Một cờ `valid=true` có thể nghĩa là số tiền hợp lệ, đầu vào đủ chứng từ hoặc toàn bộ phiếu được chấp thuận. Nếu các bên dùng cùng cờ cho ba nghĩa, bước sau dễ bỏ kiểm tra. Nên định nghĩa rõ từng kết quả hoặc dùng cấu trúc đủ thể hiện điều kiện đã đạt và dữ liệu tương ứng.

Không nhất thiết bắt buộc một cách lưu cụ thể. Điều phải bảo vệ là quyết định dùng đúng dữ kiện, đúng phiên bản cùng kết quả kiểm tra liên quan, có nguồn để đối chiếu.

## 4. Tình huống xuyên suốt: kiểm tra và phân cấp phiếu

Dữ kiện giả lập của mô-đun, số tiền tính bằng đồng Việt Nam. Thứ tự bắt buộc:

1. Trước tiên kiểm tra tiền phải là **số nguyên dương**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

0, số âm và số có phần lẻ không hợp lệ. Không tự làm tròn hoặc đổi giá trị để vượt kiểm tra. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công không tự chấp thuận khoản chi.

Danh mục chứng từ, quyền sửa sau gửi, các vòng gửi lại và ủy quyền chưa được quy định đầy đủ trong dữ kiện. Nếu mô hình cần phần đó, ghi câu hỏi và nguồn xác nhận, không tự đưa một chính sách thuận tiện vào sơ đồ.

### 4.1. Chuỗi hoạt động với cổng dữ liệu

```mermaid
flowchart LR
    A[Nhận phiếu và dữ liệu của lần gửi] --> B{Tiền nguyên dương?}
    B -->|Không| X[Báo không hợp lệ, chưa phân cấp]
    B -->|Có| C{Đủ chứng từ?}
    C -->|Không| Y[Trả bổ sung, chưa chọn cấp]
    C -->|Có| D{Dưới 20 triệu?}
    D -->|Có| E[Phân trưởng bộ phận]
    D -->|Không| F[Phân giám đốc]
    E --> G[Ghi dữ liệu phân công và mốc giao]
    F --> G
```

Đây là sơ đồ luồng minh họa, không phải mô hình BPMN thực thi đầy đủ. Đường “Không” ở ngưỡng chỉ được đi sau khi đã đạt số nguyên dương và đủ chứng từ; vì vậy nó có nghĩa từ 20 triệu, không có nghĩa mọi đầu vào không dưới ngưỡng đều được chọn giám đốc.

Mốc bắt đầu xem xét phát sinh sau đó từ hoạt động thực sự của người được phân theo nguồn đã xác nhận. Nó không tự bằng thời điểm tạo phân công và chưa có nghĩa người đó đã quyết định chấp thuận chi.

### 4.2. Ma trận đối chiếu cho các bước

| Bước/quyết định | Dữ liệu cần tại bước | Quy tắc và kết quả | Dữ liệu/lịch sử cần giữ |
|---|---|---|---|
| Tiếp nhận. | Mã phiếu, dữ liệu lần gửi, số tiền, thông tin chứng từ thuộc phạm vi. | Có thể liên kết đúng đối tượng và phiên/lần xử lý cần xét. | Định danh cùng nguồn dữ liệu đủ để đối chiếu trong quyền. |
| Kiểm tra tiền. | Giá trị tiền gốc, đơn vị và kiểu/ý nghĩa đã xác định. | Nguyên dương mới đi tiếp; không hợp lệ chưa phân cấp, không tự đổi/làm tròn. | Giá trị và kết quả kiểm tra cùng thời điểm/phiên bản có ý nghĩa. |
| Kiểm tra chứng từ. | Tiền đã đạt; dữ liệu chứng từ và căn cứ đủ/thiếu phù hợp. | Thiếu thì trả bổ sung trước chọn cấp. | Tình trạng tại thời điểm kiểm tra và kết quả trả, không chỉ hiện tại sau bổ sung. |
| Chọn cấp. | Chính dữ liệu đã vượt kiểm tra, ngưỡng/quy tắc có hiệu lực. | Dưới 20 triệu trưởng bộ phận; từ 20 triệu giám đốc. | Cấp được chọn, dữ liệu căn cứ và quy tắc liên quan. |
| Tạo phân công. | Mã phiếu, cấp đã chọn, dữ liệu định danh người/vai trò phù hợp phạm vi. | Chỉ tạo sau đủ điều kiện; quyền cụ thể cần nguồn xác nhận. | Lần phân đầu, mốc giao, lịch sử sửa/chuyển có căn cứ. |
| Bắt đầu xem xét. | Đúng phiếu/phân công, hành động thực sự bắt đầu. | Ghi mốc đúng nghĩa để đo, không dùng mở danh sách tùy ý. | Mã liên kết, thời điểm xảy ra và nguồn ghi nhận phù hợp. |
| Tổng hợp/đối soát. | Điều kiện/cấp tại phân đầu, hai mốc, kỳ/phạm vi, danh sách chưa đủ dữ liệu. | Đúng mẫu số và cách đo; không làm mất lỗi đã sửa. | Công thức, phiên bản nguồn, kết quả và giới hạn. |

Ma trận cho thấy nhu cầu lịch sử không phải phần trang trí. Nếu muốn biết đủ ở lúc phân đầu, dữ liệu chứng từ hiện tại chưa đủ. Nếu muốn tính sai cấp lần đầu, một FK cấp hiện tại chưa đủ.

## 5. Chọn mô hình thông tin đủ đáp ứng, không chốt vật lý quá sớm

Một mô hình minh họa có thể cần các nhóm thông tin sau. Tên gọi là đề xuất để phân tích, không bắt buộc cơ sở dữ liệu phải có đúng số bảng tương ứng.

| Nhóm/đối tượng | Ý nghĩa và liên kết |
|---|---|
| Phiếu. | Định danh đối tượng nghiệp vụ, liên kết các lần gửi/phiên bản hoặc nguồn dữ liệu tương ứng theo quy tắc được chốt. |
| Dữ liệu lần gửi/đánh giá đầu vào. | Số tiền, tình trạng/căn cứ chứng từ và kết quả kiểm tra của lần xử lý, không lẫn với giá trị sau sửa. |
| Phân công và lịch sử. | Cấp/người được phân trong quyền, mốc giao, thứ tự hoặc dấu hiệu nhận diện lần đầu; các lần đổi có căn cứ. |
| Sự kiện xem xét. | Hoạt động bắt đầu thực sự, mã liên kết phiếu/phân công và thời điểm đúng nghĩa. |
| Quy tắc/nguồn hiệu lực. | Định nghĩa, phiên bản, phạm vi cùng căn cứ xác nhận cho quyết định. |
| Bằng chứng hoặc tham chiếu nguồn. | Đủ để kiểm tra đầu vào, quyết định, lịch sử và phép tính, theo quyền/lưu giữ áp dụng. |

Có thể dùng lịch sử giá trị, sự kiện, phiên bản hoặc bản chụp tùy thiết kế. Không cần lưu trùng toàn bộ chứng từ ở mọi bước nếu có nguồn tham chiếu cùng quyền đủ để đối chiếu. Ngược lại, một liên kết trỏ tới giá trị luôn bị ghi đè có thể không còn giải thích được quá khứ.

### Những khóa và quan hệ cần đặt câu hỏi

- Một phiếu được nhận diện bằng mã nào, phạm vi duy nhất ra sao?
- Các lần gửi là cùng phiếu, phiên bản hay vòng xử lý nào; một bản gửi lại có tạo mới không?
- Một phân công liên kết tới đúng dữ liệu đã kiểm tra bằng cách nào?
- Mốc bắt đầu xem xét thuộc phân công nào nếu phiếu đã được chuyển nhiều lần?
- Quy tắc có hiệu lực tại lần xử lý được nhận diện thế nào nếu sau đó thay đổi?
- Ai có quyền sửa tiền/chứng từ/cấp và hành vi sửa cần đánh giá lại những gì?

Chưa có đáp án không có nghĩa chọn thiết kế ngẫu nhiên. Ghi câu hỏi cùng quyết định bị ảnh hưởng, nguồn, người phụ trách và mốc cần kết quả.

### Cấu trúc hợp lệ chưa bảo đảm nghiệp vụ đúng

FK cấp duyệt trỏ đến một người tồn tại không bảo đảm đúng ngưỡng hoặc được phân trong quyền. Kiểu số không tự bảo đảm nguyên dương. Trường trạng thái không tự bảo đảm chỉ chuyển khi chứng từ đủ. Cần quy tắc, quyền và cơ chế thực thi phù hợp, rồi kiểm tra trên dữ liệu.

Tương tự, có cột thời gian chưa chứng minh đúng mốc. `updated_at` có thể là lần sửa cuối, không phải giao hàng đợi hoặc bắt đầu xem xét. Không dùng tên gần giống thay định nghĩa và nguồn.

## 6. Đối chiếu với thước đo: cần đọc lại đúng quá khứ

Trong bài:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi đã chốt; sửa lại không xóa sai ban đầu. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng, không gọi là đúng cấp chỉ vì số tiền thuộc một khoảng.

Phiếu còn chờ cần số lượng cùng tuổi hàng chờ tại mốc chốt, không gán chờ 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình.

Cần đi ngược từ công thức về mô hình:

| Phần công thức | Mô hình/nguồn phải trả lời được |
|---|---|
| Phiếu đủ điều kiện tại phân đầu. | Tiền và chứng từ lúc đó, không phải sau bổ sung. |
| Cấp phân đầu đúng/sai. | Lịch sử lần đầu, quy tắc áp dụng, mã đúng phiếu. |
| Mốc giao. | Sự kiện tạo/giao đúng phân công đang đo, định nghĩa/múi giờ. |
| Bắt đầu xem xét. | Nguồn phản ánh hành động thật, liên kết đúng lần/phạm vi. |
| Phần dữ liệu thiếu/chưa xong. | Phân biệt chưa xảy ra, đã xảy ra chưa ghi hoặc chưa lấy được nguồn. |

Một báo cáo chỉ tính những phiếu có dữ liệu đẹp có thể che việc tồn đọng hoặc thiếu sự kiện. Một mô hình chỉ lưu hiện tại có thể làm tỷ lệ sai về 0 sau khi mọi cấp được sửa. Cần công bố phạm vi, độ đầy đủ và câu hỏi còn mở, không tự điền giá trị để có một con số.

## 7. Kiểm tra bằng ba loại ca

### Ca thuận lợi

Theo một phiếu 19.999.999 đồng đủ chứng từ: dữ liệu từ đâu, kiểm tra gì, phân trưởng bộ phận, ghi mốc, nhận biết bắt đầu và tính chờ. Hỏi người thực hiện liệu mô hình có đủ dữ liệu cho từng bước không.

### Ca biên/không đạt

Dùng đúng 20 triệu, tiền 0/âm/phần lẻ, tiền không hợp lệ đồng thời thiếu chứng từ, 25 triệu thiếu chứng từ. Kiểm tra thứ tự cùng điều không được phát sinh. Một bảng chỉ có 10 triệu/30 triệu đủ chứng từ chưa bảo vệ các điều này.

### Ca thay đổi hoặc đến muộn

Xem phiếu thiếu rồi bổ sung, sai cấp rồi sửa hoặc mốc bắt đầu được ghi bổ sung muộn. Hỏi mô hình trả lời câu hỏi hiện tại và câu hỏi tại phân đầu ra sao. Không để lịch sử bị biến thành hiện tại mới hoặc dữ liệu ghi muộn thành hoạt động nghiệp vụ mới.

Nếu cần ca gửi lại/sửa sau phân mà chính sách chưa đủ, dùng nó để phát hiện câu hỏi, không tự chọn điểm quay lại hoặc quyền mới. Những biến thể này có thể dẫn đến yêu cầu mới về nguồn hoặc mô hình, cần phân tích tác động.

## 8. Áp dụng cách đối chiếu ở hai bối cảnh độc lập

### Hoàn tiền

Đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập thành công một lần và bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Quy trình gửi lại cần đọc mã cùng kết quả cũ; mô hình cần phân biệt đơn, yêu cầu, lần gửi và khoản thành công. Quyết định giới hạn cần số đã thanh toán cùng các khoản độc lập, không cộng tiền từ mọi dòng nhận. Không khử trùng bằng số tiền hoặc gộp khách/đơn theo tên.

Cùng mã khác nội dung, gửi đồng thời và kết quả chưa rõ cần nguồn/quy tắc riêng. Một PK mới cho mỗi dòng không tự ngăn hai dòng đại diện cùng ý định ghi tiền hai lần. Chỉ có ERD đúng không tự chứng minh xử lý với bên ngoài an toàn; cần hành vi và bằng chứng trên bản/môi trường phù hợp.

### API giao hàng

Đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Quy trình tiếp nhận cần nhận diện bản gửi lại; mô hình cần giữ sự kiện cùng các lần nhận và thời điểm xảy ra/nhận. Quyết định trạng thái cần nguồn/quy tắc có căn cứ, không dùng thứ tự nhận làm đáp án duy nhất.

Nguồn tra cứu có thể xác nhận một sự kiện thiếu ở kênh thông báo. Mô hình phải giữ nguồn tra cứu, không tạo lần nhận giả. Cùng cặp mã khác nội dung cần phát hiện/xác minh, không tự cho bản mới nhất ghi đè. Một đường API trong sơ đồ không chứng minh mọi thông báo đủ hoặc được nhận đúng một lần.

Các bối cảnh giữ dữ liệu và quy tắc riêng, không cộng số liệu hoặc lấy ngưỡng duyệt phiếu làm chính sách hoàn/giao hàng. Cách kiểm tra chung là lần theo hoạt động, quyết định và nguồn dữ liệu để bảo vệ ý nghĩa.

## 9. Ghi nhận và xử lý sai lệch xuyên mô hình

| Loại phát hiện | Ví dụ | Hướng xử lý |
|---|---|---|
| Thiếu đầu vào quyết định. | Không có trạng thái chứng từ tại phân đầu. | Tìm nguồn hoặc bổ sung yêu cầu giữ dữ liệu, nêu giới hạn lịch sử hiện có. |
| Dùng dữ liệu sai thời điểm. | Cấp hiện tại thay cấp đầu. | Sửa nguồn/công thức, giữ lịch sử phù hợp và kiểm tra lại. |
| Dùng dữ liệu sai nghĩa. | Mở danh sách được gọi bắt đầu xem xét. | Xác minh hành động, định nghĩa và nguồn, không chỉ đổi nhãn. |
| Dữ liệu có nhưng không được kiểm soát. | Chứng từ thiếu vẫn tạo phân công. | Sửa hành vi/quy tắc thực thi, không chỉ thêm cột. |
| Thông tin vượt mục đích/quyền. | Báo cáo chờ xuất toàn bộ chứng từ. | Giảm dữ liệu, xác nhận quyền/căn cứ, giữ nguồn đối chiếu phù hợp. |
| Quy tắc mới chưa có thẩm quyền. | Tự thêm tiền tối thiểu hoặc quyền thay người duyệt. | Chuyển câu hỏi đúng nguồn, chưa dùng như chính sách đã chốt. |

Mỗi phát hiện nên có vị trí/phiên bản, kịch bản, căn cứ, tác động, người xử lý, cách sửa/kiểm chứng và trạng thái. Sau sửa, rà cả mô hình, quy trình, quy tắc, giao tiếp, tiêu chí và báo cáo bị ảnh hưởng. Không đóng chỉ vì một sơ đồ đã đổi.

Rà tài liệu giúp làm rõ cách hiểu. Kiểm tra giải pháp cần dữ liệu, bản/môi trường, kênh và kết quả thực tế. Đánh giá sau dùng cần kỳ, mức nền, số đối tượng và các yếu tố ảnh hưởng. Một mô hình khớp trên giấy không tự chứng minh mọi quy tắc được thực thi hoặc thời gian chờ sẽ giảm.

## 10. Bài thực hành: một bảng phiếu hiện tại có đủ không?

### Đề bài và mô hình nháp

Dùng nguyên quy tắc mục 4 cùng phép đo mục 6. Nhóm chỉ đề xuất:

```text
PHIEU(
  ma_phieu,
  so_tien_hien_tai,
  du_chung_tu_hien_tai,
  cap_hien_tai,
  updated_at,
  decided_at
)
```

Nhóm chưa có lịch sử/phiên bản hoặc nguồn khác được liên kết trong mô hình nháp. Quy trình vẫn muốn kiểm tra tiền → chứng từ → cấp, tính sai cấp lần đầu và chờ từ giao đến bắt đầu xem xét. `updated_at` là lần cập nhật cuối, `decided_at` là thời điểm có quyết định; không được định nghĩa là hai mốc chờ.

Nguồn khảo sát độc lập cung cấp sáu phiếu giả lập trên B07 trong D1. Giá trị tiền là dữ liệu số, trạng thái chứng từ tại phân đầu hoặc lần kiểm tra đang được nêu; các kết quả đã đối chiếu đúng mã/phạm vi:

| Phiếu | Số tiền (đồng) | Chứng từ lúc xét | Kết quả thực tế |
|---|---:|---|---|
| P01 | `0` | Thiếu | Trả thiếu chứng từ trước, chưa kiểm tra lỗi tiền; không phân công. |
| P02 | `1000.5` | Đủ | Làm tròn rồi phân trưởng bộ phận. |
| P03 | `25000000` | Thiếu | Phân giám đốc, sau đó người đề nghị bổ sung; hiện tại đã đủ. |
| P04 | `19999999` | Đủ | Phân trưởng bộ phận. |
| P05 | `20000000` | Đủ | Phân đầu trưởng bộ phận, sau đó sửa giám đốc; hiện tại giám đốc. |
| P06 | `25000000` | Đủ | Phân giám đốc. |

Dấu chấm ở `1000.5` là phần thập phân. Chỉ P04–P06 đủ điều kiện tại phân đầu và đã được phân cấp lần đầu. Tất cả ba đã bắt đầu xem xét tại cấp phân đầu trước mọi lần sửa có liên quan, cùng ngày/múi giờ. Nguồn độc lập cung cấp đúng hai mốc:

| Phiếu | Giao hàng đợi lần đầu | Bắt đầu xem xét tại cấp phân đầu |
|---|---|---|
| P04 | 08:00 | 08:30 |
| P05 | 08:10 | 09:10 |
| P06 | 08:20 | 09:50 |

Không có phiếu khác, dữ liệu nguyên nhân chờ, thời gian vòng sau hoặc kết quả vận hành sau sửa trong bài. Nguồn khảo sát độc lập không chứng minh mô hình nháp đã có các dữ liệu lịch sử/mốc đó.

Thực hiện:

1. Lập ma trận cho kiểm tra tiền, chứng từ, chọn cấp, tạo phân công, bắt đầu xem xét và tổng hợp chỉ số. Nêu dữ liệu đọc, tạo, nguồn, quy tắc và lịch sử cần giữ.
2. Đối chiếu P01–P06 với quy tắc; phân biệt lỗi thứ tự, thay tiền, lọt đầu vào và sai cấp.
3. Đề xuất các đối tượng/thuộc tính/quan hệ tối thiểu hoặc nguồn liên kết để khắc phục khoảng trống mô hình, chưa cần chọn công nghệ vật lý.
4. Tính tỷ lệ sai cấp cùng chờ trung bình cho phạm vi dữ liệu dùng được; báo sai lệch khác riêng.
5. Giải thích vì sao giá trị hiện tại của P03/P05 không xóa sai lệch và vì sao `decided_at − updated_at` chưa là phép đo yêu cầu.
6. Viết ba tiêu chí đối chiếu mô hình–quy trình–quyết định và ba câu hỏi mở về nhiều vòng, quyền sửa hoặc chứng từ.
7. Nêu bằng chứng sau sửa cần có trước kết luận giải pháp thực thi đúng và kết quả nghiệp vụ đã cải thiện.

Hãy tự đối chiếu trước khi đọc phần giải.

### Tự đối chiếu

**1. Ma trận và khoảng trống**

Có thể dùng cấu trúc mục 4.2, sau đó chỉ ra mô hình nháp chưa giữ rõ dữ liệu lần kiểm tra, điều kiện/cấp tại phân đầu, mốc giao và bắt đầu xem xét. Một bảng hiện tại có thể phục vụ tra cứu hiện hành, nhưng không đủ tự trả lời câu hỏi lịch sử trong phạm vi yêu cầu.

Đề xuất tách hoặc liên kết phiếu, dữ liệu lần gửi/đánh giá, phân công/lịch sử và sự kiện xem xét, cùng nguồn quy tắc. Không nhất thiết đúng số bảng; cách khác đạt yêu cầu nếu trả lời được các câu hỏi bằng nguồn có căn cứ, giữ quyền và lịch sử cần thiết.

Không tạo một trường “đã kiểm tra=1” mà chưa định nghĩa kiểm tra gì và trên dữ liệu nào. Không thêm cột bắt đầu xem xét rồi mặc định dữ liệu thật tự có; cần nguồn/sự kiện và trách nhiệm ghi nhận.

**2. Hành vi đúng và sai lệch**

P01 phải xác định tiền 0 không hợp lệ trước; trả thiếu chứng từ thay lỗi tiền là sai thứ tự/kết quả kiểm tra, dù chưa phân công. P02 có phần lẻ nên không hợp lệ; làm tròn và tạo phân công vừa đổi dữ liệu trái căn cứ vừa để lọt đầu vào.

P03 tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp; phân giám đốc là lỗi kiểm soát đầu vào/thứ tự. P04 dưới ngưỡng đủ chứng từ đến trưởng bộ phận đúng. P05 đúng 20 triệu đủ chứng từ phải giám đốc, nên phân đầu sai. P06 trên ngưỡng đủ chứng từ đến giám đốc đúng.

P03 được bổ sung sau không hợp thức hóa việc phân trước đó. P05 được sửa cấp sau không xóa lần đầu. Bản ghi hiện tại có thể đúng cho câu hỏi hiện tại, nhưng không thay lịch sử để tính chỉ số hoặc giải thích quyết định quá khứ.

**3. Chỉ số trong mẫu**

```text
Đủ điều kiện và đã phân đầu: P04, P05, P06 → 3 phiếu
Sai cấp lần đầu: P05 → 1 phiếu
Tỷ lệ sai cấp = 1 / 3 × 100 ≈ 33,33%

Chờ tại phân đầu:
  P04 = 30 phút
  P05 = 60 phút
  P06 = 90 phút
Trung bình = (30 + 60 + 90) / 3 = 60 phút
```

Báo riêng P01 sai thứ tự/loại lỗi; P02 tiền có phần lẻ lọt vào hàng duyệt; P03 thiếu chứng từ lọt vào hàng duyệt. Không gọi hai phiếu P02/P03 là phân đúng theo số tiền và không dùng cả sáu làm mẫu số để hạ tỷ lệ sai cấp.

Không có thời gian chờ đủ nghĩa của P01–P03 cho bộ đo chính, không gán 0. Dữ liệu độc lập cho phép tính bài tập, chưa chứng minh mô hình nháp đáp ứng. Mẫu không đại diện toàn tổ chức và không có mục tiêu số phút được xác nhận để tự kết luận 60 phút đạt mọi yêu cầu.

**4. Sai nghĩa thời gian và giới hạn nguyên nhân**

`updated_at` có thể là bổ sung hoặc chuyển cấp, không phải giao hàng đợi; `decided_at` là có quyết định, gồm cả xử lý, không phải bắt đầu xem xét. Phép trừ hai cột đó trả một khoảng khác, chưa đáp ứng định nghĩa chờ.

P05 vừa sai cấp vừa chờ 60 phút không chứng minh toàn bộ 60 phút do phân sai. Cần lịch sử chuyển, tải, hoạt động và các mốc liên quan. P04/P06 đúng cấp vẫn có chờ; không suy một lỗi ngưỡng giải thích mọi khoảng thời gian.

**5. Tiêu chí và câu hỏi mở**

Tiêu chí có thể gồm: dữ liệu phiếu 25 triệu thiếu chứng từ phải dẫn đến trả bổ sung và chưa có phân công; phiếu đúng 20 triệu đủ chứng từ được phân giám đốc, nguồn giữ lần phân đầu; báo cáo truy được tiền/chứng từ/cấp tại phân đầu cùng mốc giao/bắt đầu đúng nghĩa, không dùng hiện tại để che sai lệch.

Cần hỏi mã/phiên bản/vòng khi gửi lại và cách đếm; ai được sửa tiền/chứng từ sau gửi, sửa có đánh giá lại cấp không; danh mục chứng từ theo loại nào, nguồn/người xác nhận ở đâu. Các câu hỏi cần nguồn, quyền, tác động và người theo dõi, không tự cho thêm quyền hoặc một cách quay lại luồng khi chưa đủ dữ kiện.

**6. Bằng chứng cần có sau sửa**

Rà lại ma trận, mô hình, quy trình và quy tắc để bảo đảm cùng cách hiểu. Chạy đúng ca đã để lọt trên bản/môi trường/kênh xác định, thêm 0/âm/phần lẻ, thiếu chứng từ, sát/đúng ngưỡng và lịch sử sửa có liên quan; đối chiếu cả hành vi bị ngăn cùng dữ liệu thực tế, không chỉ phản hồi màn hình.

Sau sử dụng, đo theo kỳ/phạm vi/mức nền đã xác nhận, công bố số phiếu, dữ liệu thiếu, hàng chờ còn mở và những thay đổi về tải/nhân sự/cách vận hành. Mô hình cùng quy trình nhất quán tạo căn cứ để thực hiện đúng; cải thiện kết quả vẫn cần dữ liệu thật và phân tích đóng góp. Việc đối chiếu có ích khi nó nối được thông tin cần biết với quyết định cần làm, đồng thời giữ đúng những gì bằng chứng hiện có có thể khẳng định.