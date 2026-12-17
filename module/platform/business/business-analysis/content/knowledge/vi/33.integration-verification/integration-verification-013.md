# Nghiệm thu sau khi gửi lại sự kiện giao hàng bị trùng hoặc thất lạc

## 1. Mục tiêu của bài học

Gửi bù một sự kiện không phải là kết thúc kiểm chứng. Sau khi gửi lại, hệ thống có thể đã nhận đủ dữ liệu nhưng làm lùi trạng thái, bỏ sót xử lý hoặc phát thông báo đã giao lần thứ hai. Ngược lại, API có thể nhận thành công nhưng chuỗi còn khuyết, nên kết quả nghiệp vụ vẫn chưa hoàn tất.

Trong bài này, BA chuẩn bị điều kiện nghiệm thu, đối soát ba bên và thu thập bằng chứng sau gửi lại. Trọng tâm là **đúng sự kiện, đủ chuỗi, giữ lịch sử, trạng thái không lùi và một thông báo đã giao cho mỗi vận đơn**. Mã phản hồi API hoặc tổng số bản ghi riêng lẻ chưa đủ thay thế các điều kiện đó.

Sau bài này, người học có thể:

- Phân biệt một lần nhận, một sự kiện duy nhất và một tác động thông báo.
- Dùng mã vận đơn, mã sự kiện và số thứ tự nguồn để phát hiện trùng/khuyết/sai thứ tự.
- Lập ca nghiệm thu và đối soát trước–sau gửi bù, giữ expected độc lập với actual.
- Vẽ tương tác giữa đơn vị vận chuyển, hệ thống bán hàng và dịch vụ thông báo.
- Kiểm tra việc hoàn tất chuỗi không làm lùi trạng thái hoặc phát lại thông báo đã giao.
- Xử lý trường hợp chưa biết kết quả, lỗi từng phần và bằng chứng còn thiếu đúng phạm vi.
- Nộp hồ sơ có thể truy vết yêu cầu → ca → lần chạy → kết quả ở các hệ thống.

Tình huống `api-giao-hang` dưới đây là dữ liệu học tập giả lập được cung cấp cho bài. Mọi mã yêu cầu/ca, cấu trúc log, cơ chế kỹ thuật, cách phân trách nhiệm hoặc biến thể thêm ngoài tình huống đều là **đề xuất/giả lập**, chưa phải năng lực hệ thống có sẵn. Bài không thực hiện gửi bù, gửi thông báo hoặc sửa dữ liệu thật.

## 2. Đề thực hành và dữ liệu trước khi xem lời giải

### 2.1. Bối cảnh và quy tắc nguồn

Đơn vị vận chuyển là **nguồn chuẩn về trạng thái kiện hàng**. Mỗi vận đơn có dãy số thứ tự riêng bắt đầu từ 1. Một sự kiện gửi lại giữ nguyên mã. Hệ thống nhận phải giữ lịch sử, phát hiện số thứ tự bị khuyết và tránh làm lùi trạng thái khi sự kiện cũ đến muộn. **Chỉ phát thông báo đã giao khi đủ chuỗi sự kiện và mỗi vận đơn chỉ được thông báo một lần.**

Dữ liệu nhận ban đầu:

| Lúc nhận | Vận đơn | Mã sự kiện | Thứ tự tại nguồn | Trạng thái |
|---|---|---|---:|---|
| 09h00 | VD-10 | E01 | 1 | Đã nhận hàng |
| 09h03 | VD-10 | E03 | 3 | Đã giao |
| 09h04 | VD-10 | E03 | 3 | Đã giao |
| 09h05 | VD-10 | E02 | 2 | Đang vận chuyển |
| 09h06 | VD-11 | E11 | 1 | Đã nhận hàng |
| 09h07 | VD-11 | E13 | 3 | Đã giao |

Mốc đối soát đầu là **09h08**. Sau đó, truy vấn lại nguồn xác nhận VD-11 có **E12, thứ tự 2, trạng thái Đang vận chuyển**. Giả sử E12 được gửi bù lúc **09h10**, E13 được phát lại lúc **09h11**. Không đổi mã, vận đơn, thứ tự, trạng thái hoặc mốc thời gian này.

Đề chưa cho thời điểm chính xác truy vấn nguồn/yêu cầu gửi bù, thời gian xử lý nội bộ hay phản hồi từng lần gọi dịch vụ thông báo. Khi lập kế hoạch có thể đề xuất cách ghi; khi báo actual phải dùng nhật ký thật của lần thử, không tự điền thời điểm như dữ kiện đã có.

### 2.2. Nhiệm vụ

Trước khi xem phần tự đối chiếu ở cuối bài, hãy:

1. Xác định nhu cầu, phạm vi, ba bên tham gia và trách nhiệm quyết định/kết quả. Giữ vai trò nguồn chuẩn của đơn vị vận chuyển.
2. Dựng sơ đồ tuần tự giữa đơn vị vận chuyển, hệ thống bán hàng và dịch vụ thông báo cho dữ liệu nhận, truy vấn/gửi bù và phát lại.
3. Lập bảng đối soát tại 09h08 theo từng vận đơn: lần nhận, sự kiện duy nhất, số thứ tự đã có, khoảng trống, trạng thái và thông báo.
4. Nêu cách xử lý sau khi nguồn xác nhận E12, rồi lập kết quả sau 09h10 và 09h11.
5. Viết ca nghiệm thu cho nhận trùng, cũ đến muộn, thiếu sự kiện và gửi bù; chỉ rõ nơi quan sát expected/actual.
6. Giải thích vì sao API đã nhận không đồng nghĩa giao dịch nghiệp vụ hoàn tất, và vì sao sửa đủ chuỗi chưa tự chứng minh thông báo đúng một lần.

### 2.3. Bằng chứng cần nộp

- Bảng ánh xạ mã vận đơn, mã sự kiện, số thứ tự và trạng thái giữa nguồn vận chuyển và hệ thống bán hàng.
- Nhật ký các lần nhận, nhận diện trùng, khoảng trống, thời điểm truy vấn/yêu cầu gửi bù và kết quả nhận bù.
- Lịch sử xử lý trạng thái và liên kết tới kết quả tại dịch vụ thông báo.
- Số thông báo theo từng vận đơn và kết quả sau gửi lại, không chỉ một tổng chung.
- Yêu cầu/quy tắc, ca nghiệm thu, bản/môi trường/lần chạy và phần giới hạn bằng chứng.

Có thể nộp biểu mẫu hoặc sơ đồ khác nhau nếu giữ được các liên kết trên. Không thay bảng actual bằng bảng đáp án mong muốn.

### 2.4. Tiêu chí chấm của tình huống

Mỗi tiêu chí nhận 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng, 2 điểm nếu kiểm tra lại được. Người chấm ghi một điểm cần sửa cho từng tiêu chí chưa đạt tối đa.

| Tiêu chí | Nội dung |
|---|---|
| 1 | xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định |
| 2 | quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên |
| 3 | truy vết yêu cầu đến ca nghiệm thu và bằng chứng thực tế |
| 4 | giải thích lựa chọn, rủi ro còn lại và cách đo sau thay đổi |

Không chấp nhận lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Với bài này, lỗi thông báo đã giao hai lần hoặc vi phạm điều kiện đủ chuỗi phải được sửa quy tắc/thực thi và chạy lại đúng ca đã để lọt lỗi. Các lỗi nghiệp vụ của tình huống khác không được đem vào để bù hoặc tính điểm thay.

## 3. Ba lớp phải được nghiệm thu riêng

### 3.1. Lần nhận, sự kiện duy nhất và thông báo

| Lớp | Một đơn vị là gì? | Khóa đề xuất để quan sát | Câu hỏi nghiệm thu |
|---|---|---|---|
| Lần nhận | một bản thông điệp tới hệ thống bán hàng | receiptId cùng thời điểm nhận, khóa sự kiện gốc | đã nhận những bản nào, có giữ lịch sử không? |
| Sự kiện duy nhất | một sự kiện nguồn trong một vận đơn | (mã vận đơn, mã sự kiện) | bản gửi lại có nối cùng sự kiện, nội dung có nhất quán không? |
| Vị trí trong chuỗi | số thứ tự nguồn của vận đơn | (mã vận đơn, số thứ tự) | từ 1 tới sự kiện liên quan còn thiếu vị trí nào? |
| Tác động thông báo | thông báo Đã giao của một vận đơn | ý định thông báo gắn vận đơn và loại Đã giao | đã phát đúng một lần sau đủ điều kiện chưa? |

receiptId hoặc khóa thông báo là thiết kế đề xuất, không có sẵn trong dữ liệu đề. Mã vận đơn/mã sự kiện/số thứ tự là dữ kiện nguồn bắt buộc giữ. Một requestId mới cho mỗi retry không được biến sự kiện cũ thành sự kiện nghiệp vụ mới.

Khóa sự kiện và khóa thông báo giải quyết hai câu hỏi khác nhau. Chống trùng theo eventId chưa tự bảo đảm mỗi vận đơn chỉ có một thông báo, nhất là khi việc hoàn tất chuỗi được đánh giá lại hoặc có nhiều lần gọi dịch vụ thông báo. Cũng không dùng một eventId riêng lẻ để gộp sự kiện của hai vận đơn khác.

### 3.2. Tiếp nhận thành công chưa phải hoàn tất nghiệp vụ

Phản hồi API có thể xác nhận một lần nhận đã được chấp nhận/lưu theo hợp đồng. Sau đó vẫn cần xác định sự kiện mới/trùng/xung đột, cập nhật chuỗi, trạng thái và kết quả thông báo. Phải nói rõ lời hứa của từng phản hồi; nếu API hứa đã hoàn tất, cần kiểm chứng đúng lời hứa đó chứ không hạ nghĩa sau khi có lỗi.

Tài liệu [Stripe về webhook](https://docs.stripe.com/webhooks) là một ví dụ thực tế phân biệt phản hồi sớm với xử lý tiếp, đồng thời mô tả gửi trùng và không bảo đảm thứ tự nhận. Bài không áp dụng hợp đồng Stripe cho đơn vị vận chuyển: thứ tự nguồn, giữ mã khi gửi lại và điều kiện thông báo ở đây đến từ chính đề `api-giao-hang`.

Một log “đã gọi dịch vụ thông báo” chưa là bằng chứng dịch vụ đã phát. Một response “đã nhận yêu cầu thông báo” cũng chưa tự là người nhận đã nhận tin. Cần thống nhất phạm vi chữ “phát thông báo”: kết quả nghiệp vụ nào ở dịch vụ được dùng để đếm; bằng chứng thực hiện tới mức nào. Không tự thêm yêu cầu người dùng mở/đọc tin khi đề chỉ yêu cầu phát một lần.

### 3.3. Nguồn chuẩn không thay bằng dữ liệu suy đoán

Đơn vị vận chuyển cung cấp trạng thái và thứ tự nguồn. Hệ thống bán hàng giữ các bản đã nhận, phát hiện khuyết và đánh giá điều kiện dùng dữ liệu. Dịch vụ thông báo cung cấp bằng chứng phần phát mà nó chịu trách nhiệm. Đây là cách phân trách nhiệm đề xuất phù hợp ba bên của đề; cơ chế nội bộ còn cần xác nhận.

Khi thiếu một số thứ tự, biết có vị trí khuyết không đồng nghĩa đã biết eventId/nội dung ở vị trí đó. Chỉ sau truy vấn có căn cứ mới điền mã/trạng thái từ nguồn. Không tự tạo một sự kiện “bù” bằng cách đoán mã từ mẫu tên.

Nếu nguồn xác nhận sự kiện mà đích chưa có, ghi chênh lệch nguồn–đích. Trước khi xác nhận nguyên nhân, có thể nói “chưa nhận/khuyết tại đích”, chưa tự nói chắc mạng làm mất. Dữ kiện đề có thể yêu cầu thử gửi bù; quyền thao tác thật và thời hạn mất/chờ của hệ thống thật vẫn cần hợp đồng/phạm vi tương ứng.

## 4. Quy tắc nhất quán để nghiệm thu

### 4.1. Đủ chuỗi khác với đã nhận trạng thái Đã giao

Với mỗi vận đơn, gọi tập số thứ tự hợp lệ đã có là S. Gọi k là số thứ tự của sự kiện Đã giao đang được đánh giá. Điều kiện đủ chuỗi cho thông báo ở phạm vi tình huống là **mọi vị trí 1..k đã có sự kiện nguồn nhất quán**, không có xung đột chưa giải quyết.

```text
Được xét phát thông báo Đã giao khi:
  có sự kiện nguồn Đã giao ở vị trí k
  AND đủ, nhất quán các vị trí 1..k của cùng vận đơn
  AND chưa có tác động thông báo Đã giao cho vận đơn theo hợp đồng
```

Điều kiện này chưa là thuật toán đồng thời hoàn chỉnh. Nó diễn đạt chuẩn kết quả để thiết kế và kiểm chứng. Một số lớn nhất đã thấy không chứng minh các số ở giữa đầy đủ; đếm dòng raw cũng không làm bản trùng lấp khoảng trống.

Có thể theo dõi tiền tố liên tục h: số lớn nhất sao cho 1..h đều có. Dữ liệu ngoài tiền tố vẫn được giữ trong lịch sử/tập đang chờ; không xóa chỉ vì chưa áp dụng được. Khi một khoảng trống được lấp, đánh giá lại cả phần đã giữ phía sau, không chỉ trạng thái của sự kiện vừa đến.

### 4.2. Không làm lùi trạng thái do thứ tự nhận

Hệ thống cần tách thứ tự nhận khỏi thứ tự nghiệp vụ nguồn. Một sự kiện cũ đến sau được lưu, dùng để hoàn tất lịch sử/chuỗi; nó không mặc nhiên ghi đè trạng thái mới hơn bằng trạng thái cũ.

Đề bắt buộc trạng thái cuối đúng và không lùi; cách hiển thị trung gian có thể cần thiết kế. Ví dụ **đề xuất**: tách “nguồn đã báo Đã giao nhưng chuỗi chưa đủ” với trạng thái đã xác nhận qua tiền tố. Không gọi kiện hàng chắc chắn chưa giao chỉ vì thiếu một thông điệp; cũng không dùng báo cáo Đã giao chưa đủ chuỗi để phát thông báo sớm.

Các trạng thái trung gian thêm không được biến thành quy tắc nguồn mới. Nếu chọn chỉ cập nhật phần liên tục, ghi rõ đó là lựa chọn thiết kế và không phủ nhận nguồn đã có sự kiện về sau. Nếu chọn hiển thị candidate, phải giữ cảnh báo/điều kiện thông báo tương ứng.

### 4.3. Bản gửi trùng khác xung đột hoặc xử lý chưa xong

| Trường hợp đề xuất để phân loại | Hành vi cần rõ |
|---|---|
| cùng vận đơn/mã sự kiện, cùng nội dung | giữ lần nhận mới, nối cùng sự kiện; không tạo tác động lặp |
| cùng khóa nhưng khác số thứ tự/trạng thái/nội dung quyết định | ghi xung đột, xác minh nguồn; không ghi đè hoặc tự coi bản mới đúng |
| cùng vận đơn/số thứ tự nhưng khác eventId | kiểm tra hợp đồng nguồn/xung đột, chưa tự có hai vị trí khác nhau |
| thiếu mã/thiếu thứ tự hoặc không đọc được | giữ bằng chứng lỗi/nhóm không đủ điều kiện; không lấp khoảng trống |
| đã lưu sự kiện nhưng xử lý chưa hoàn tất | tra/tiếp tục cùng công việc theo cơ chế, không bỏ mất vì khóa đã thấy |

Các hàng xung đột/lỗi là biến thể bổ sung để học, không phải dữ kiện lỗi đã xảy ra trong chuỗi ban đầu. Đề đã nói gửi lại giữ nguyên mã; tạo mã mới khi replay để né chống trùng sẽ làm sai ý nghĩa.

Một bản trùng không được tạo thêm sự kiện duy nhất, nhưng vẫn cần giữ lịch sử nhận. Không dùng DISTINCT xóa bằng chứng trùng khỏi log raw. Cũng không coi “đã thấy khóa” là “đã hoàn tất tác động”: hệ thống có thể lỗi giữa lưu và xử lý.

### 4.4. Một thông báo là yêu cầu tại ranh giới tác động

Bán hàng có thể đánh giá đủ điều kiện nhiều lần: nhận sự kiện mới, nhận trùng, xử lý lại sau lỗi hoặc đối soát bù. Chuẩn vẫn là một thông báo Đã giao cho mỗi vận đơn. Cần định danh ý định thông báo ổn định và cơ chế ngăn tác động lặp tới nơi phát.

Tài liệu [AWS Builders’ Library về retry an toàn](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) nêu vấn đề bên gọi không biết kết quả khi mất phản hồi và vai trò định danh ý định. Với bài này, yêu cầu không phát trùng cần được xác nhận cả ở hệ thống bán hàng và dịch vụ thông báo; không giả định một cờ cục bộ tự bảo đảm hai hệ thống.

Nếu ghi “đã báo” trước khi gọi mà lời gọi chưa xảy ra, có thể bỏ mất thông báo. Nếu dịch vụ đã phát nhưng bên bán hàng lỗi trước lưu kết quả, gọi lại mù có thể phát hai lần. Thiết kế có thể dùng bản ghi nghĩa vụ gửi bền vững, khóa chống lặp ở đích, tra kết quả và đối soát; đây là các hướng đề xuất cần hiện thực/kiểm chứng, không phải cơ chế đã có.

Một thao tác kiểm tra chưa gửi rồi gửi trên sơ đồ chưa tự an toàn với hai tiến trình đồng thời. Nếu dịch vụ không cung cấp đủ định danh/tra cứu/bảo đảm, đó là khoảng trống cần giải quyết trước khi kết luận đạt yêu cầu một lần, không đổi expected thành chấp nhận hai thông báo. Không hứa “exactly once toàn hệ thống” chỉ bằng một mũi tên hoặc một unique key nội bộ.

## 5. Chuẩn bị lần nghiệm thu trước gửi bù

### 5.1. Chốt phạm vi và trạng thái ban đầu

Mẫu hồ sơ **đề xuất**:

| Mục | Nội dung cần có |
|---|---|
| Mã lần chạy | định danh ổn định cho ca/bản thử, không thay eventId nguồn |
| Môi trường/bản | ứng dụng, cấu hình, hợp đồng, nguồn thật hay mô phỏng |
| Phạm vi | hai vận đơn, chuỗi gốc và hai bước gửi bù/phát lại của đề |
| Mốc kiểm tra | trước bù tại 09h08, sau nhận bù, sau phát lại 09h11 |
| Trạng thái đầu | raw nhận, sự kiện duy nhất, khoảng trống, trạng thái và thông báo đã có |
| Tác động | chỉ mô phỏng trong bài; nếu chạy thật phải có phạm vi/đích gửi phù hợp đã được giao |
| Nguồn expected | quy tắc và dữ kiện đề, cùng hợp đồng được xác nhận cho phần bổ sung |
| Người nhận phần việc | nguồn vận chuyển, bán hàng, thông báo, chủ nghiệp vụ/QA/BA theo trách nhiệm |
| Điều kiện dừng/chưa đủ | xung đột nguồn, thiếu bằng chứng phát, không tra được kết quả, lỗi môi trường |

Giữ snapshot/log trước gửi lại. Không dọn trạng thái “đã thông báo” của vận đơn chỉ để dễ chạy: như vậy không kiểm tra được replay trên đối tượng đã có tác động. Nếu cần reset để tạo một lần thử mới, ghi rõ đó là dữ liệu cô lập/lần mới; không trộn với lịch sử cùng vận đơn trong một lần nghiệm thu.

Đề không nêu đầy đủ cấu hình vận hành, phương thức xác thực nguồn hay hợp đồng gửi thông báo. Các phần đó cần được xác nhận ở lần thử tương ứng, nhưng không được tự thêm kiến trúc/cổng phê duyệt như quy tắc nguồn. Việc đã được giao và đủ điều kiện trong quyền thì tiếp tục; phần tác động vượt quyền/phạm vi mới cần quyết định phù hợp.

### 5.2. Viết các yêu cầu kiểm chứng có thể truy vết

Bộ mã dưới đây là **đề xuất cho bài**:

| Mã | Chuẩn kết quả | Dấu hiệu vi phạm |
|---|---|---|
| R-SOURCE | trạng thái/thứ tự theo nguồn vận chuyển, số thứ tự riêng từ 1 | tự suy thứ tự theo mã/giờ mạng hoặc trộn vận đơn |
| R-HISTORY | giữ mọi lần nhận và ánh xạ tới sự kiện gốc | xóa bản trùng hoặc ghi đè lịch sử cũ |
| R-IDENTITY | replay giữ mã, cùng khóa/nội dung nối cùng sự kiện | mỗi replay thành sự kiện nghiệp vụ mới |
| R-GAP | phát hiện vị trí khuyết và đối soát với nguồn | bản trùng được tính lấp chỗ thiếu hoặc bỏ qua khoảng trống |
| R-STATE | sự kiện cũ muộn không làm lùi trạng thái | lấy bản nhận cuối rồi ghi đè trạng thái cũ |
| R-ELIGIBLE | chỉ xét thông báo khi có Đã giao và đủ chuỗi nhất quán | phát ngay khi thấy Đã giao dù thiếu số trước |
| R-ONCE | mỗi vận đơn một thông báo Đã giao | replay/tiếp tục xử lý tạo thông báo thứ hai |
| R-RESULT | phân biệt API nhận, xử lý chuỗi và kết quả phát | báo nghiệp vụ hoàn tất chỉ từ mã API |

R-HISTORY không có nghĩa giữ mọi bản raw vô hạn ngoài cơ chế lưu của tổ chức; với phạm vi nghiệm thu phải có lịch sử đủ để kiểm tra. R-ONCE không chỉ là giới hạn nhiều nhất một rồi chấp nhận không gửi: khi đủ chuỗi và có sự kiện Đã giao, tình huống yêu cầu thông báo đúng một lần. Cần kiểm tra cả **không gửi sớm, không gửi thiếu và không gửi lặp**.

### 5.3. Dự kiến nơi quan sát

| Nguồn bằng chứng | Điều có thể hỗ trợ | Giới hạn |
|---|---|---|
| Nguồn vận chuyển | mã, số thứ tự, trạng thái và kết quả truy vấn/gửi lại | không tự chứng minh bán hàng đã nhận/xử lý |
| Log tiếp nhận bán hàng | từng lần nhận, payload/khóa, phản hồi theo hợp đồng | không tự chứng minh đã áp dụng hoặc phát thông báo |
| Kho sự kiện/lịch sử bán hàng | tập duy nhất, trùng/xung đột, tiền tố/khoảng trống, trạng thái | cần biết mốc/phiên bản và cơ chế lấy dữ liệu |
| Ý định/kết quả gửi thông báo | điều kiện kích hoạt, khóa thông báo, liên kết vận đơn | mới có ý định chưa chắc dịch vụ đã phát |
| Dịch vụ thông báo | kết quả tác động trong phạm vi nó xác nhận | chấp nhận yêu cầu chưa tự là người dùng đã đọc |
| Ca/lần chạy | expected, input, actual, bản/môi trường | không thay bằng chứng nguồn nếu actual chỉ được gõ tay |

Không cần dùng một công cụ log cụ thể. Quan trọng là nối được từng kết luận với đúng nguồn và mức bằng chứng. Nếu thiếu một mắt xích, ghi “chưa đủ bằng chứng” cùng việc tiếp theo thay vì điền đáp án đúng thành actual.

## 6. Thực hiện theo mốc, giữ nguyên định danh

### 6.1. Chụp trạng thái trước phục hồi

Tại mốc đối soát đã định, lấy riêng:

1. Các lần nhận trong phạm vi đến mốc cắt, có khóa và thời gian.
2. Tập sự kiện duy nhất và nội dung đã xác nhận.
3. Dãy số đã có theo từng vận đơn, tiền tố liên tục và vị trí khuyết.
4. Trạng thái nguồn đã quan sát, trạng thái/điều kiện tại bán hàng và phần chưa đủ.
5. Thông báo theo từng vận đơn, trạng thái thực ở dịch vụ và liên kết.

Không chỉ nhìn tổng raw hoặc trạng thái cuối màn hình. Một bản trùng có thể làm raw đủ số dòng trong khi thiếu một vị trí. Tổng thông báo đúng cũng có thể gồm hai cho vận đơn này và không cho vận đơn kia, nên phải nhóm theo vận đơn.

### 6.2. Truy vấn nguồn và yêu cầu gửi bù có đích rõ

Khi phát hiện số thứ tự khuyết, truy vấn đúng vận đơn và vị trí theo hợp đồng. Ghi kết quả nguồn: eventId, thứ tự, trạng thái/nội dung cần dùng và phiên bản/phạm vi. Trước khi được nguồn xác nhận, không tự đoán eventId từ E11/E13.

Sau xác nhận, yêu cầu gửi bù đúng sự kiện nguồn, giữ nguyên mã. Mẫu log đề xuất:

```text
reconciliationRun:
waybillId:
missingSequence:
sourceQueryAt:
sourceResponseReference:
confirmedEventId, sequence, state:
resendRequestedAt:
resendRequestReference:
sourceResendOutcome:
receivedAt and receiptReference:
processingOutcome and remainingGaps:
notificationIntent/resultReference:
```

Thời điểm yêu cầu gửi bù cần lấy từ lần chạy. Không điền 09h08 hoặc 09h09 như actual nếu đề/lần thử chưa cho. Có thể ghi trong kế hoạch một mốc dự kiến, nhưng phải gắn nhãn dự kiến và thay bằng actual có bằng chứng sau thực hiện.

Truy vấn nguồn xác nhận một sự kiện khác với thông điệp sự kiện đã tới đích. Không tăng số lần nhận/sự kiện đã nhận chỉ vì đã biết nó tồn tại ở nguồn. Nếu dùng kết quả truy vấn để cập nhật trực tiếp thay gửi bù, đó là một phương án khác cần được cho phép và ghi nguồn/lịch sử; bài thực hành này vẫn dùng diễn tiến gửi bù đã giao.

### 6.3. Sau nhận bù phải đánh giá lại chuỗi đã giữ

Không chỉ áp dụng trạng thái của sự kiện vừa nhận rồi dừng. Bản mới có thể lấp khoảng trống, cho phép hoàn tất phần sau đã giữ. Kiểm tra lại vị trí từ 1, xung đột, sự kiện Đã giao và trạng thái hiện tại; lưu lịch sử không lùi theo thứ tự nhận.

Nếu đủ điều kiện thông báo và chưa có tác động, tạo/tiếp tục cùng ý định thông báo theo cơ chế đã chốt. Nếu đã có thông báo, kết quả đánh giá lại không tạo ý định nghiệp vụ mới. Nếu chưa biết dịch vụ đã phát hay chưa, tra/đối soát trước khi kết luận hoặc gửi lại theo hợp đồng không thêm tác động.

### 6.4. Sau phát lại sự kiện đã có phải kiểm tra tác động đứng yên

Bản phát lại hợp lệ được ghi thêm lần nhận và nối sự kiện cũ; tập duy nhất, chuỗi đã đủ, trạng thái và số thông báo không tăng trái quy tắc. Đó là điều cần **quan sát**, không chỉ viết trong mã xử lý.

Giữ trạng thái thông báo đã có trong phép thử này. Không xóa khóa/lịch sử để lần phát lại trông như lần đầu. Nếu có retry tự động đồng thời với phát lại thủ công, phải giữ chúng trong phạm vi bằng chứng hoặc tách ca rõ, không bỏ log làm số đẹp.

## 7. Bảng nghiệm thu và hồ sơ actual

### 7.1. Ma trận câu hỏi trước khi chạy

| Nhóm ca | Expected cần định nghĩa | Bằng chứng bắt buộc phù hợp |
|---|---|---|
| Nhận đúng thứ tự | lưu/áp dụng đúng và thông báo sau đủ chuỗi | mapping nguồn–đích, trạng thái, thông báo |
| Nhận trùng | thêm receipt, không thêm sự kiện/tác động nghiệp vụ | log raw, sự kiện duy nhất, dịch vụ thông báo |
| Số lớn tới trước | nhận ra khoảng trống, chưa phát sớm | tập số/khuyết và không có tác động sớm trong phạm vi |
| Cũ tới muộn | bổ sung lịch sử/chuỗi, không làm lùi | lịch sử trước–sau và trạng thái sau xử lý |
| Gửi bù được xác nhận | đúng khóa/nội dung, đóng đúng khoảng trống | nguồn xác nhận, yêu cầu bù, receipt và kết quả |
| Phát lại sau đủ chuỗi | không thông báo lần hai | so trước–sau theo từng vận đơn tại đích phát |
| API nhận nhưng còn việc | trạng thái tiếp nhận khác kết quả nghiệp vụ | phản hồi, chuỗi và tác động đối chiếu cùng mốc |

Đây là khung kế hoạch. Expected cụ thể cho bộ dữ liệu gốc được để ở phần tự đối chiếu sau các yêu cầu thực hành. Không dùng một ảnh màn hình sau cùng thay kiểm tra “chưa phát sớm”: cần bằng chứng/lịch sử ở mốc còn khuyết.

### 7.2. Một bản ghi lần chạy đề xuất

```text
Mã yêu cầu/quy tắc và bản:
Mã ca/lần chạy, bản ứng dụng/cấu hình, môi trường:
Input và thứ tự/mốc nhận, điều kiện đầu:
Phụ thuộc thật/mô phỏng, giới hạn:
Expected và nguồn độc lập:
Actual: receipt, event identity, sequence, state, gap:
Actual: notification intent, call/attempt and effect/result:
Liên kết bằng chứng ở ba bên:
Kết quả khớp/không khớp/chưa đủ bằng chứng:
Issue, phạm vi ảnh hưởng và người nhận:
```

Một lần gọi thông báo và một tác động thông báo là hai đơn vị khác nhau. Nếu có hai lần gọi cùng ý định nhưng dịch vụ xác nhận một tác động theo hợp đồng, phải báo đúng cả hai. Nếu chỉ có một dòng cục bộ “đã gửi” mà không nối được kết quả dịch vụ, chưa đủ khẳng định chỉ một tác động.

Mọi bảng mẫu/đáp án trong bài là expected giả lập; chúng chưa phải actual của một hệ thống đã chạy. Nghiệm thu trên sản phẩm cần điền actual và bằng chứng riêng. Không ghi PASS chỉ vì đã tạo log mẫu hoặc sơ đồ trông đúng.

### 7.3. Không ghép nhầm các tập dữ liệu

Chốt mốc cắt tại 09h08 và mốc sau các bản gửi lại. Dữ liệu tới sau không viết ngược vào snapshot 09h08 như đã có từ trước. Nếu trích lịch sử sau cùng để dựng lại mốc cũ, phải dùng thời gian nhận/trạng thái xử lý đủ nghĩa và nêu cách dựng; không chỉ chọn trạng thái hiện tại.

So theo mã vận đơn và mã sự kiện, giữ số thứ tự và trạng thái nguồn. Không join chỉ theo số thứ tự 1/2/3 giữa hai vận đơn. Không suy thiếu từ số raw, hoặc dùng MAX(receivedAt) làm thứ tự nghiệp vụ. Cùng khóa khác nội dung phải là xung đột, không chọn tùy ý một dòng để so.

## 8. Những biến thể cần xét khi bằng chứng hoặc thiết kế còn hở

Các ca dưới là **đề xuất bổ sung**, không thay dữ kiện gốc hoặc cộng vào số đếm của tình huống.

| Biến thể | Điều cần nghiệm thu |
|---|---|
| Hai bản trùng tới đồng thời | cơ chế nhận diện/xử lý không tạo hai tác động |
| Lỗi sau lưu sự kiện, trước xử lý | đã nhận chưa được coi đã xong; có đường tiếp tục/đối soát |
| Lỗi sau đủ chuỗi, trước chuyển việc thông báo | không bỏ mất nghĩa vụ thông báo |
| Dịch vụ đã phát, phản hồi bị mất | bên gọi chưa biết phải tra/gửi lại cùng ý định an toàn, không phát lần hai |
| Cùng khóa nhưng payload khác | phát hiện xung đột và xác minh nguồn, không ghi đè im lặng |
| Số thứ tự thiếu/không hợp lệ | không áp dụng như vị trí hợp lệ hoặc bỏ qua điều kiện chuỗi |
| Hai vận đơn có cùng mã sự kiện trong phạm vi nguồn cho phép | không gộp nhầm vận đơn |
| Chạy lại sau khởi động lại | giữ đủ lịch sử/định danh để không mất việc hoặc phát lặp |

Bổ sung ca theo thay đổi/rủi ro liên quan, không lặp vô hạn những ca đã đủ cho cùng bản/phạm vi. Cần ca ở ranh giới chưa chứng minh; một unit test hoặc mock nhận không tự chứng minh dịch vụ thông báo thật chống lặp.

Nếu lỗi thông báo thứ hai đã xảy ra thật, rollback phần mềm không thu hồi tin đã phát. Phải ghi actual, xác định phạm vi/đối tượng, xử lý trong quyền và giữ lịch sử; không xóa bản thông báo thứ hai để kết luận đạt. Với bài giả lập, chỉ nêu kế hoạch và giới hạn, không suy tổng ảnh hưởng thực tế.

## 9. Câu hỏi mở rộng trước khi tự đối chiếu

Các câu hỏi dùng cùng tình huống gốc, còn biến thể thêm phải được gắn nhãn giả lập riêng.

1. Tại sao hai bản E03 không thể thay một số thứ tự còn thiếu? Trước truy vấn nguồn, có được tự điền eventId cho vị trí khuyết không?
2. Nếu sau nhận E02 hệ thống lưu trạng thái VD-10 là Đang vận chuyển, lỗi nằm ở đâu dù lịch sử đã đủ? Ca nào phải chạy lại sau sửa?
3. Nếu sau E12 hệ thống chỉ cập nhật VD-11 thành Đang vận chuyển mà không đánh giá lại E13 đã giữ, đã đạt điều kiện nghiệm thu chưa?
4. Nếu E13 phát lại tạo thông báo thứ hai nhưng tổng số thông báo được báo cáo theo DISTINCT vận đơn vẫn là 2, báo cáo đó che mất điều gì?
5. Nếu dịch vụ đã phát thông báo nhưng bán hàng timeout, bên nào biết gì? Cần bằng chứng gì trước khi kết luận thất bại hoặc gọi lại?
6. Nếu API trả thành công cho mọi lần nhận nhưng không có log tác động ở dịch vụ thông báo, có đủ chấm 2 điểm cho truy vết/bằng chứng không?
7. Hãy lập một issue giả lập theo mẫu: expected, actual, bằng chứng, giới hạn, điều sửa, ca cần chạy lại. Không ghi actual của hệ thống thật khi chưa chạy.

## 10. Tự đối chiếu tình huống `api-giao-hang`

Các bảng/sơ đồ sau là **kết quả mong đợi của dữ liệu giả lập**, chưa phải bằng chứng chạy sản phẩm. Khi nghiệm thu thật, đối chiếu actual với chúng và giữ những phần chưa đủ thông tin.

### 10.1. Đối soát tại 09h08

| Vận đơn | Các lần nhận tới 09h08 | Sự kiện duy nhất | Số thứ tự đã có | Tiền tố liên tục | Vị trí còn khuyết | Kết luận/điều kiện | Thông báo Đã giao mong đợi |
|---|---|---|---|---:|---|---|---:|
| VD-10 | E01, E03, E03, E02: 4 lần | E01, E02, E03: 3 | {1,2,3} | 3 | không | đủ chuỗi; kết quả Đã giao, không lùi khi E02 tới muộn | 1 |
| VD-11 | E11, E13: 2 lần | E11, E13: 2 | {1,3} | 1 | 2 | có báo cáo nguồn Đã giao ở #3 nhưng chuỗi tại đích chưa đủ; chưa được thông báo | 0 |
| Tổng | 6 lần nhận | 5 sự kiện duy nhất | tính riêng từng vận đơn | không cộng tiền tố | một vị trí ở VD-11 | chưa hoàn tất phục hồi cho VD-11 | 1 |

VD-10 có một receipt trùng E03 ở 09h04. Nó không tăng số sự kiện duy nhất và không lấp vị trí 2. E02 ở 09h05 lấp chỗ khuyết, làm chuỗi 1..3 đủ; khi đánh giá theo thứ tự nguồn, kết quả là Đã giao ở E03. Không để trạng thái cũ của E02 kéo kiện hàng về Đang vận chuyển.

VD-11 chưa có vị trí 2 trong tập đích lúc 09h08. Chưa được phát thông báo dù đã có E13/Đã giao. Trước nguồn xác nhận, chỉ kết luận vị trí 2 đang khuyết ở đích, không tự suy eventId E12 hay nội dung chỉ từ mẫu tên. Sau truy vấn mới bổ sung thông tin nguồn được xác nhận.

Bảng tách báo cáo nguồn đã quan sát khỏi điều kiện chuỗi. Có thể chọn cách hiển thị trung gian phù hợp, nhưng không được gọi “đã giao và hoàn tất mọi xử lý” rồi bỏ điều kiện chưa đủ, hoặc phủ nhận trạng thái nguồn chỉ vì thiếu thông điệp ở đích.

### 10.2. Sơ đồ tuần tự tới mốc đối soát đầu

Sơ đồ là phương án expected với kết quả thông báo thành công trong phạm vi tình huống. Cách lưu bền, khóa chống lặp và tra kết quả cần được thực thi/kiểm chứng; chúng không có sẵn chỉ vì tên mũi tên.

```mermaid
sequenceDiagram
    participant V as Đơn vị vận chuyển
    participant S as Hệ thống bán hàng
    participant N as Dịch vụ thông báo
    V-)S: 09h00 VD-10 E01, thứ tự 1, Đã nhận hàng
    S->>S: Giữ receipt và sự kiện, tiền tố 1
    V-)S: 09h03 VD-10 E03, thứ tự 3, Đã giao
    S->>S: Giữ E03, phát hiện khuyết 2, chưa thông báo
    V-)S: 09h04 VD-10 E03, thứ tự 3, Đã giao
    S->>S: Giữ receipt trùng, không thêm sự kiện hay thông báo
    V-)S: 09h05 VD-10 E02, thứ tự 2, Đang vận chuyển
    S->>S: Đủ 1..3, kết quả Đã giao, không lùi theo E02
    S->>N: Phát Đã giao cho VD-10 theo cùng ý định ổn định
    N-->>S: Kết quả một thông báo theo hợp đồng
    V-)S: 09h06 VD-11 E11, thứ tự 1, Đã nhận hàng
    S->>S: Giữ receipt và sự kiện, tiền tố 1
    V-)S: 09h07 VD-11 E13, thứ tự 3, Đã giao
    S->>S: Giữ E13, phát hiện khuyết 2, chưa thông báo
    Note over V,N: 09h08 đối soát riêng receipt, event, chuỗi và thông báo
```

Mốc 09h05 là lúc nhận E02 của đề, từ đó điều kiện chuỗi cho VD-10 có thể đạt sau xử lý. Thời gian chính xác gọi/phát thông báo nội bộ không được đề cung cấp; bảng expected tại 09h08 yêu cầu một thông báo đã có cho VD-10. Lần chạy thực phải có log để chứng minh kết quả này và việc không phát sớm trước đủ chuỗi.

Sơ đồ lược bỏ ACK từng lần nhận để tập trung vào nghiệp vụ. Khi lập hợp đồng thật, ghi ACK xác nhận mức nào và khi nào; không coi sự lược bỏ đó là không cần hợp đồng hoặc bằng chứng nhận.

### 10.3. Xác nhận nguồn và gửi bù E12

Sau mốc đối soát, nguồn xác nhận VD-11 có E12, số thứ tự 2, trạng thái Đang vận chuyển. Cần đối chiếu đúng VD-11, giữ bằng chứng nguồn và yêu cầu gửi lại E12 với nguyên mã/thứ tự/trạng thái. Không tạo một sự kiện mới với mã khác để bù vị trí 2.

Trong hồ sơ, ghi actual thời điểm truy vấn/nhận phản hồi/yêu cầu bù. Dữ kiện gốc chỉ chốt gửi bù E12 lúc 09h10 và phát lại E13 lúc 09h11, nên chưa có cơ sở điền một giờ cụ thể cho yêu cầu bù. Có thể ghi “thời điểm chưa được đề cho; cần log lần chạy” trong lời giải giấy.

Biết E12 ở nguồn chưa làm số sự kiện **đã nhận ở bán hàng** tăng. Tới lúc nhận bản bù theo diễn tiến 09h10, hệ thống mới có thêm receipt và sự kiện đó; khi đó đủ bộ 1,2,3 của VD-11 và đánh giá lại E13 đã giữ.

```mermaid
sequenceDiagram
    participant V as Đơn vị vận chuyển
    participant S as Hệ thống bán hàng
    participant N as Dịch vụ thông báo
    Note over V,S: Sau đối soát 09h08, giờ truy vấn thực phải lấy từ log
    S->>V: Tra VD-11 và vị trí khuyết 2
    V-->>S: Xác nhận E12, thứ tự 2, Đang vận chuyển
    S->>S: Ghi nguồn và thời điểm yêu cầu bù thực tế
    S->>V: Yêu cầu gửi bù nguyên E12 của VD-11
    V-->>S: Kết quả tiếp nhận yêu cầu gửi bù
    Note over V,S: Tiếp nhận yêu cầu bù chưa là đã nhận sự kiện
    V-)S: 09h10 E12, thứ tự 2, Đang vận chuyển
    S->>S: Giữ E12, đủ 1..3 cùng E13 đã có
    S->>S: Kết quả Đã giao, không lùi về trạng thái E12
    S->>N: Phát Đã giao cho VD-11 theo cùng ý định ổn định
    N-->>S: Kết quả một thông báo theo hợp đồng
    V-)S: 09h11 phát lại E13, thứ tự 3, Đã giao
    S->>S: Thêm receipt trùng, giữ sự kiện và lịch sử
    S->>S: Đã có thông báo VD-11, không phát thêm
```

Đường nhận phản hồi thông báo thành công trong sơ đồ là expected của tình huống, không bao quát timeout. Nếu phản hồi bị mất, phải thêm đường tra/kết quả chưa biết theo hợp đồng; không chuyển nó thành lần thông báo mới. Cơ chế phải giữ yêu cầu một lần ở nơi tác động.

### 10.4. Kết quả sau 09h10 và 09h11

| Mốc | Vận đơn | Lần nhận lũy kế | Sự kiện duy nhất | Số thứ tự | Khoảng trống | Kết quả nghiệp vụ | Thông báo Đã giao lũy kế |
|---|---|---:|---:|---|---|---|---:|
| sau xử lý bản bù 09h10 | VD-10 | 4 | 3 | {1,2,3} | không | Đã giao | 1 |
| sau xử lý bản bù 09h10 | VD-11 | 3 | 3 | {1,2,3} | không | Đã giao nhờ chuỗi đủ tới E13 | 1 |
| sau phát lại 09h11 | VD-10 | 4 | 3 | {1,2,3} | không | giữ Đã giao | 1 |
| sau phát lại 09h11 | VD-11 | 4 | 3 | {1,2,3} | không | giữ Đã giao | 1 |

Tổng expected sau E12: 7 lần nhận, 6 sự kiện duy nhất, 2 thông báo. Đến 09h11: **8 lần nhận, 6 sự kiện duy nhất, 2 thông báo, không còn khoảng trống**. Hai receipt gửi lại ngoài lần đầu là E03 lúc 09h04 và E13 lúc 09h11; chúng không tạo thêm sự kiện duy nhất hoặc thông báo.

Đếm hai thông báo phải nối được một cho VD-10 và một cho VD-11. Chỉ tổng 2 chưa loại trừ lỗi hai cho VD-10/không cho VD-11. COUNT(DISTINCT waybillId) cũng chưa phát hiện một vận đơn có nhiều tác động; cần đếm tác động theo vận đơn và ý định/kết quả dịch vụ.

Kết quả ở các mốc là expected sau phần xử lý tương ứng trong tình huống. Không tự biến thời gian nhận thành cam kết rằng xử lý/nhà cung cấp luôn hoàn tất tức thì; nghiệm thu thực phải có mốc kết quả và điều kiện thời gian đã được thống nhất. Chưa có dữ kiện nguồn về thời điểm tạo E12 nên không tính độ trễ tạo→nhận từ các mốc này.

### 10.5. Bảng ánh xạ và lịch sử cần giữ

| Vận đơn | Sự kiện nguồn | Thứ tự | Trạng thái nguồn | Bán hàng tới 09h08 | Bán hàng sau 09h11 |
|---|---|---:|---|---|---|
| VD-10 | E01 | 1 | Đã nhận hàng | đã có, receipt 09h00 | giữ lịch sử |
| VD-10 | E02 | 2 | Đang vận chuyển | đã có, receipt 09h05, tới muộn so với #3 | giữ, không làm lùi kết quả |
| VD-10 | E03 | 3 | Đã giao | một sự kiện, receipts 09h03/09h04 | vẫn một sự kiện |
| VD-11 | E11 | 1 | Đã nhận hàng | đã có, receipt 09h06 | giữ lịch sử |
| VD-11 | E12 | 2 | Đang vận chuyển | chưa có tại đích; mã/nội dung chỉ được nguồn xác nhận sau đối soát | có bản bù 09h10 |
| VD-11 | E13 | 3 | Đã giao | đã có, receipt 09h07, đang chờ đủ chuỗi | một sự kiện, thêm receipt 09h11 |

Dòng E12 trong bảng tổng hợp này dùng thông tin nguồn **xác nhận sau** mốc 09h08; nó không tuyên bố hệ thống bán hàng đã biết mã/nội dung đó trước truy vấn. Cần giữ thời điểm biết nguồn trong hồ sơ để không viết lại lịch sử.

Nhật ký nhận, nhật ký khoảng trống và nhật ký thông báo có thể là các bảng khác nhau, nhưng phải nối được. Giữ lần phát hiện khuyết, xác nhận nguồn, yêu cầu bù, nhận bù, đóng khoảng trống và kết quả thông báo. Không xóa dấu vết khuyết cũ sau khi đã đóng.

### 10.6. Ma trận ca nghiệm thu cụ thể

Các mã ca và mã bằng chứng dưới đây là **đề xuất**; chúng chưa được thực hiện.

| Ca | Input/điều kiện | Expected | Truy vết chính | Bằng chứng cần |
|---|---|---|---|---|
| T-01 | VD-10 E01 rồi E03 | giữ hai sự kiện, nhận ra thiếu #2, chưa thông báo | R-SOURCE, R-GAP, R-ELIGIBLE | receipt, tập số, khoảng trống, không có thông báo sớm |
| T-02 | E03 trùng 09h04 | thêm receipt, vẫn cùng E03, chưa phát vì chuỗi thiếu | R-HISTORY, R-IDENTITY, R-ELIGIBLE | hai receipts/E03, một event, lịch sử dịch vụ |
| T-03 | E02 09h05 sau E03 | đủ VD-10, kết quả Đã giao, một thông báo | R-GAP, R-STATE, R-ONCE | lịch sử #1/#2/#3, trạng thái và một tác động |
| T-04 | VD-11 E11/E13 tại 09h08 | thiếu #2, không thông báo | R-GAP, R-ELIGIBLE | snapshot chuỗi và không có tác động VD-11 |
| T-05 | nguồn xác nhận E12 và nhận bù 09h10 | giữ đúng mã, đóng gap, dùng E13 đã có, Đã giao, một thông báo VD-11 | R-SOURCE, R-IDENTITY, R-STATE, R-ONCE | nguồn, yêu cầu bù, receipt, xử lý và dịch vụ |
| T-06 | E13 replay 09h11 trên trạng thái đã có thông báo | thêm receipt, không thêm event/notification, giữ Đã giao | R-HISTORY, R-IDENTITY, R-ONCE | trước–sau, khóa ý định và kết quả dịch vụ |
| T-07 | đối soát toàn bộ ở hai mốc | 09h08: 6/5/1; 09h11: 8/6/2 theo receipt/event/notification; từng vận đơn đúng | R-RESULT và các quy tắc liên quan | báo cáo chi tiết, mapping và drill-down |

T-07 là kiểm tra tổng hợp, không thay T-01/T-04 về không gửi sớm hoặc T-06 về không phát lặp. Nếu có mã API thành công cho T-04, nó chỉ hỗ trợ mức tiếp nhận theo hợp đồng; chưa đủ kết quả nghiệp vụ. Nếu thiếu log dịch vụ, phần thông báo chưa đủ bằng chứng dù bảng chuỗi đúng.

Kết luận đạt phải có actual trên bản/môi trường của lần thử. Bảng expected không phải chứng nhận sản phẩm; không tự chấm tối đa chỉ vì đã chép đúng các con số.

### 10.7. Đối chiếu câu hỏi mở rộng

Hai E03 cùng vị trí #3 không tạo vị trí #2; chỉ số receipt tăng. EventId vị trí thiếu phải lấy từ nguồn, không đoán. E02 tới sau mà làm VD-10 về Đang vận chuyển vi phạm R-STATE; sau sửa cần chạy lại đường cũ tới muộn và phần liên quan, giữ run lỗi.

E12 tới mà chỉ cập nhật Đang vận chuyển, không xét E13 đã giữ, sẽ bỏ sót hoàn tất chuỗi/kết quả và thông báo. Cần kiểm tra T-05 cùng T-06 để không sửa thiếu gửi thành gửi lặp. Thông báo thứ hai bị COUNT(DISTINCT waybillId) che mất vì số vận đơn không tăng; phải quan sát số tác động từng vận đơn.

Khi dịch vụ đã phát nhưng bán hàng timeout, dịch vụ biết kết quả, bán hàng chưa chắc biết. Không tự coi chưa phát; tra/đối soát theo ý định hoặc gửi lại an toàn theo hợp đồng đã được chứng minh ở đích. Thiếu bằng chứng tác động chưa đủ chấm 2 cho truy vết thực thi. Cần ghi giới hạn và việc bổ sung, không bịa actual.

Một issue giả lập có thể ghi: T-06 expected VD-11 vẫn một thông báo, actual thử có hai tác động tại dịch vụ gắn cùng vận đơn; giữ mã/bản/input/log; chưa chốt nguyên nhân nếu chưa đủ; sửa cơ chế định danh/điều phối liên quan rồi chạy lại T-06 và cửa sổ lỗi/đồng thời phù hợp. Không xóa tác động thứ hai hoặc sửa expected để khớp.

## 11. Những lỗi thường gặp khi nghiệm thu gửi lại sự kiện

| Lỗi | Cách sửa hồ sơ/ca kiểm chứng |
|---|---|
| Đếm mỗi dòng nhận là một sự kiện nghiệp vụ | tách receipt, sự kiện duy nhất và tác động thông báo |
| Dùng E01/E02/E03 hoặc giờ nhận để suy thứ tự nguồn | lấy số thứ tự và trạng thái từ nguồn chuẩn |
| Gửi bù với mã mới | giữ nguyên mã sự kiện theo quy tắc, nối cùng vận đơn/vị trí |
| E03 trùng được tính để lấp vị trí 2 | kiểm tra tập số duy nhất và khoảng trống trước khi thông báo |
| Có E13/Đã giao là thông báo ngay | chờ đủ chuỗi 1..3 và điều kiện không xung đột |
| E02 đến muộn ghi đè Đã giao thành Đang vận chuyển | tách thứ tự nhận khỏi thứ tự nghiệp vụ, giữ trạng thái không lùi |
| Nhận E12 xong bỏ qua E13 đã giữ | đánh giá lại tiền tố và sự kiện phía sau đã có |
| Phát lại E13 tạo thông báo mới | nối cùng ý định thông báo, kiểm tra tác động tại dịch vụ |
| Ghi “đã gửi thông báo” là đã phát | kiểm tra kết quả ở ranh giới dịch vụ thông báo |
| API 2xx được coi là chuỗi/tác động đã hoàn tất | đọc đúng lời hứa phản hồi, đối soát trạng thái và tác động |
| Không lưu receipt trùng để báo dữ liệu sạch | giữ lịch sử raw và cờ trùng, tách khỏi tập duy nhất |
| Điền giờ truy vấn/yêu cầu bù không có trong đề | ghi dự kiến hoặc chưa biết, thay bằng actual có log khi chạy |
| Đếm tổng hai thông báo mà không nhóm vận đơn | kiểm tra một thông báo cho từng vận đơn, không chỉ tổng |
| Nguồn xác nhận E12 bị ghi ngược vào snapshot 09h08 | giữ thời điểm biết nguồn và mốc dữ liệu riêng |
| Thiếu log dịch vụ nhưng vẫn chấm tối đa truy vết | báo giới hạn và việc cần bổ sung, không bịa actual |
| Xóa tác động sai để chạy lại cho đẹp | giữ lịch sử, xác định phạm vi khắc phục và chạy ca hồi quy phù hợp |
| Mang logic hoàn tiền/duyệt phiếu vào thay tiêu chí giao hàng | giữ các ca độc lập; không để tổng điểm bù vi phạm điều kiện bắt buộc |

Một hồ sơ nghiệm thu tốt cho thấy tại mốc nào hệ thống biết gì, nguồn nào quyết định điều gì, sự kiện nào còn thiếu hoặc trùng, và tác động nào đã thực sự được xác nhận. Nếu chưa đủ bằng chứng, ghi đúng trạng thái chưa biết cùng người nhận và bước tiếp theo. Đổi nhãn, xóa log hoặc thay expected không làm giao dịch nghiệp vụ trở nên hoàn tất.

## 12. Đo sau thay đổi và bàn giao kết quả

Để tiêu chí lựa chọn/rủi ro/phép đo kiểm tra lại được, hồ sơ có thể dùng các chỉ báo **đề xuất** sau, với nguồn và tập đo được xác nhận:

| Chỉ báo | Cách đọc và giới hạn |
|---|---|
| Lần nhận và sự kiện duy nhất | giúp phát hiện gửi lại; nhiều receipts không tự là lỗi tác động |
| Khoảng trống còn mở/đã đóng theo vận đơn | báo số vị trí và lịch sử; đóng gap không tự là thông báo đã phát |
| Vận đơn đủ điều kiện nhưng chưa có kết quả thông báo | phát hiện bỏ sót/chưa rõ sau đủ chuỗi; cần phân biệt chờ theo cơ chế với lỗi |
| Số tác động Đã giao từng vận đơn | expected một khi đủ điều kiện, không có trước đủ chuỗi; tổng hoặc distinct vận đơn không thay được chỉ báo này |
| Thông báo lặp | đếm tác động vượt một trên cùng vận đơn trong phạm vi; không lấy tỷ lệ nhỏ để chấp nhận vi phạm một lần |
| Thời gian đóng gap | đóng − phát hiện, nếu có đủ mốc cùng nghĩa/nguồn; đề chưa cho mọi thời điểm cần thiết để tính |
| Thời gian xác nhận kết quả thông báo | kết quả phát − lúc đủ điều kiện, theo hợp đồng; không dùng giờ nhận làm giờ phát khi chưa có log |
| Độ bao phủ bằng chứng | số đối tượng có đủ liên kết nguồn–bán hàng–thông báo trên tập cần kiểm tra; phần thiếu phải báo riêng |

Với tình huống giả lập, số đếm expected ở phần 10 kiểm tra được cách áp dụng quy tắc. Chúng chưa chứng minh một thay đổi đã giảm lỗi/chờ ở hệ thống thật. Muốn đánh giá sau thay đổi cần phiên bản chỉ số, dữ liệu và cách so sánh phù hợp với cùng định nghĩa, đồng thời xem số vận đơn, tỷ lệ replay và điều kiện vận hành. Mẫu số 0 không tự là 0% lỗi; thiếu log không tự là không có lỗi.

Khi bàn giao, nối từng tiêu chí chấm với phần phạm vi/quyết định, quy tắc/sơ đồ, ma trận ca/bằng chứng và rủi ro/phép đo. Ghi điểm 0/1/2 theo mức bằng chứng thật, kèm điểm cần sửa nếu chưa tối đa. Không có điểm tổng nào thay điều kiện bắt buộc không thông báo hai lần. Nếu lỗi xuất hiện, giữ run lỗi, sửa đúng phần liên quan và chạy lại ca đã để lọt cùng phần ảnh hưởng có lý do; chỉ kết luận đạt trong bản/phạm vi đã có actual phù hợp.
