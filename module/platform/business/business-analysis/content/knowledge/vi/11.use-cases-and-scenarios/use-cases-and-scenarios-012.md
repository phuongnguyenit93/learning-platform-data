# Thực hành nghiệm thu đơn hàng có hai lần trả và một yêu cầu hoàn trùng

Bài thực hành thuộc chương **Kịch bản và chức năng** của module Business Analysis. Bạn sẽ chuyển một tình huống hoàn tiền thành mô hình vòng đời, quy tắc xử lý, hai user story và bộ bằng chứng nghiệm thu. Trọng tâm là chứng minh hệ thống xử lý đúng khi cùng một yêu cầu được gửi lại sau khi thiết bị mất phản hồi.

Một màn hình hiển thị “thành công” chưa đủ để kết luận nghiệm thu đạt. Cần đối chiếu trạng thái đơn, kết quả của yêu cầu, giao dịch tiền và số dư có thể hoàn. Bài dùng dữ liệu giả lập `hoan-tien`, không yêu cầu thao tác với tiền thật.

## 1. Mục tiêu và cách thực hiện

Sau bài này, bạn có thể:

- Phân biệt vòng đời đơn hàng, yêu cầu hoàn, lần gửi lại và giao dịch tiền.
- Diễn đạt quy tắc hoàn từng phần, kiểm soát hạn mức và xử lý cùng mã yêu cầu.
- Viết hai user story có thể nghiệm thu riêng nhưng cùng bảo vệ việc không hoàn trùng.
- Truy vết từng dòng dữ liệu đến ca nghiệm thu và bằng chứng cụ thể.
- Giải thích phần bắt buộc phải xử lý trước phát hành khi phát hiện rủi ro giữa sprint.

Hãy làm mục 2–4 trước, rồi mới mở phần tự đối chiếu từ mục 5. Không chỉ chép số dư cuối cùng; cần giải thích vì sao từng dòng tạo hoặc không tạo giao dịch mới.

## 2. Đề bài và dữ liệu được cung cấp

### 2.1. Đơn DH-17

Đơn `DH-17` đã thanh toán **900.000 đồng** và giao thành công. Khách được hoàn tối đa số tiền đã thanh toán. Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng.

Các quy tắc của tình huống:

| Mã | Quy tắc cần tôn trọng |
|---|---|
| R1 | Tổng tiền hoàn hợp lệ không được vượt 900.000 đồng đã thanh toán |
| R2 | Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng |
| R3 | Gửi lại cùng mã và cùng nội dung thì trả lại kết quả đã ghi |
| R4 | Cùng mã nhưng nội dung khác thì bộ phận vận hành phải kiểm tra trước khi xử lý |
| R5 | Trong bài này, giao dịch hợp lệ được xác nhận ngay |
| R6 | Khả năng ngăn ghi tiền hai lần phải được kiểm chứng trước khi mở luồng hoàn tiền cho khách hàng |

Kiểm tra số tiền là số nguyên dương khi tiếp nhận dữ liệu thực hành. Các số tiền trong bảng đều đáp ứng điều kiện đó; vấn đề cần phân tích tiếp là nhận diện yêu cầu và hạn mức. Không mang ngưỡng duyệt phiếu 20 triệu đồng vào tình huống hoàn tiền này, vì đó là quy tắc của một bài toán khác.

| Thứ tự nhận | Mã yêu cầu | Số tiền (đồng) | Tình huống |
|---|---|---:|---|
| 1 | HT-01 | 300.000 | Trả mặt hàng thứ nhất |
| 2 | HT-02 | 200.000 | Trả mặt hàng thứ hai |
| 3 | HT-02 | 200.000 | Thiết bị gửi lại do mất phản hồi |
| 4 | HT-02 | 250.000 | Cùng mã, khác số tiền |
| 5 | HT-03 | 400.001 | Yêu cầu mới |

Hai lần trả ở dòng 1 và 2 là các lần trả hợp lệ của đề bài. Dòng 3 là lần gửi lại yêu cầu thứ hai, không phải một lần trả hàng mới. Dòng 4 phải được xét theo quy tắc xung đột nội dung. Không tự bổ sung phí, tiền giữ lại, đơn khác hoặc khoản hoàn ngoài bảng.

### 2.2. Tác nhân và phạm vi

- **Khách hàng** có nhu cầu nhận đúng khoản hoàn cho từng lần trả hợp lệ.
- **Thiết bị hoặc ứng dụng gửi yêu cầu** có thể gửi lại khi mất phản hồi.
- **Hệ thống xử lý hoàn tiền** nhận diện yêu cầu, đối chiếu hạn mức và ghi kết quả.
- **Bộ phận vận hành** kiểm tra trường hợp cùng mã nhưng nội dung khác.
- **BA và người nghiệm thu** đối chiếu quy tắc với kết quả và bằng chứng.

Đề bài không chỉ định vai trò phê duyệt nội bộ cho mọi khoản hoàn, quy trình kho nhận hàng hoặc cách ngân hàng xử lý. Chỉ mô hình hóa phần cần thiết để giải bài; khi đề xuất mở rộng, ghi rõ đó là giả định cần xác nhận.

### 2.3. Nhiệm vụ

1. Vẽ vòng đời đơn từ đặt hàng đến hoàn tiền. Thể hiện được hoàn từng phần và ranh giới chuyển sang hoàn toàn bộ.
2. Ghi trạng thái đơn, trạng thái từng giao dịch và số dư có thể hoàn sau mỗi dòng nhận yêu cầu.
3. Viết hai user story có thể nghiệm thu riêng: hoàn từng phần và gửi lại yêu cầu.
4. Viết các ca nghiệm thu cho dữ liệu đã cho, trường hợp đúng số dư và trường hợp cùng mã khác nội dung.
5. Nếu phát hiện rủi ro hoàn trùng giữa sprint, xác định phần bắt buộc xử lý trước phát hành và phần có thể chuyển sang đợt sau.
6. Giải thích cách đo sau thay đổi để phát hiện sai lệch giữa yêu cầu, giao dịch và số dư.

Đối với ranh giới hoàn toàn bộ, hãy bổ sung một **yêu cầu mới** với số tiền đúng bằng số dư sau năm dòng. Ghi rõ mã mới do bạn đặt và điều kiện trả hàng hợp lệ của ca bổ sung. Không sửa số tiền của HT-02 để tạo ca này.

## 3. Mẫu làm bài trước khi tự đối chiếu

### 3.1. Bảng xử lý theo thứ tự nhận

| Dòng | Đơn ở trạng thái nào? | Kết quả yêu cầu/lần gửi | Giao dịch tiền mới hay kết quả cũ? | Số dư sau dòng | Quy tắc và bằng chứng |
|---|---|---|---|---:|---|
| 1 | Tự điền | Tự điền | Tự điền | Tự tính | Tự điền |
| 2 | Tự điền | Tự điền | Tự điền | Tự tính | Tự điền |
| 3 | Tự điền | Tự điền | Tự điền | Tự tính | Tự điền |
| 4 | Tự điền | Tự điền | Tự điền | Tự tính | Tự điền |
| 5 | Tự điền | Tự điền | Tự điền | Tự tính | Tự điền |

Không dùng một ô “lỗi” cho cả dòng 4 và dòng 5. Hãy phân biệt xung đột phải kiểm tra với yêu cầu mới vượt hạn mức; hai kết quả đó dẫn đến trách nhiệm xử lý khác nhau.

### 3.2. Mẫu user story

```text
Mã story:
Là ...
Tôi muốn ...
Để ...

Phạm vi:
Quy tắc liên quan:
Tiêu chí chấp nhận:
Bằng chứng cần thu:
Phụ thuộc trước khi phát hành:
```

Mỗi tiêu chí cần có điều kiện ban đầu, thao tác và kết quả quan sát được. Tránh dùng các cụm như “hệ thống xử lý đúng” hoặc “không có lỗi” mà không chỉ ra dữ liệu để kiểm tra.

### 3.3. Mẫu ca nghiệm thu

| Mã ca | Điều kiện ban đầu | Thao tác | Kết quả mong đợi | Bằng chứng cần thu | Story/quy tắc |
|---|---|---|---|---|---|
| Tự đặt | Đơn, yêu cầu cũ, số dư | Một hành động rõ ràng | Trạng thái, mã giao dịch, số dư | Phản hồi và dữ liệu đối soát | Tự nối |

Với ca gửi lại, nêu rõ bản ghi nào đã tồn tại và phản hồi nào đã bị mất. Với ca hạn mức, nêu số dư ngay trước thao tác. Nếu chạy từng ca độc lập, phải chuẩn bị dữ liệu tương ứng; nếu chạy liên tiếp năm dòng, phải giữ đúng thứ tự.

## 4. Sản phẩm cần nộp

Bộ bài làm gồm một sơ đồ vòng đời, bảng kết quả năm dòng, hai user story, bộ ca nghiệm thu và quyết định xử lý rủi ro trước phát hành. Kèm một bảng truy vết ngắn nối quy tắc → story → ca nghiệm thu → bằng chứng.

Có thể dùng tên trạng thái khác phần tham khảo nếu ý nghĩa rõ và các quy tắc vẫn nhất quán. Phải phân biệt giao dịch đã xác nhận với một lần nhận thông điệp; không tạo thêm giao dịch chỉ để biểu diễn rằng đã nhận thêm một dòng.

## 5. Tự đối chiếu: tách đúng các đối tượng

### 5.1. Bốn lớp thông tin

| Lớp | Ví dụ trong bài | Ý nghĩa |
|---|---|---|
| Đơn hàng | DH-17 | Nơi theo dõi khoản đã thanh toán và mức hoàn lũy kế |
| Yêu cầu hoàn | HT-01, HT-02, HT-03 | Nhận diện một yêu cầu nghiệp vụ, không phải một lần truyền qua mạng |
| Lần gửi/tiếp nhận | Năm dòng dữ liệu | Một yêu cầu có thể xuất hiện trong nhiều lần gửi |
| Giao dịch tiền | Giao dịch xác nhận cho HT-01 hoặc HT-02 | Bằng chứng khoản hoàn đã được ghi nhận |

Dòng 2, 3 và 4 cùng nhắc HT-02 nhưng không được biến thành ba khoản tiền ra. Dòng 3 là gửi lại nội dung đã ghi; dòng 4 là nội dung xung đột cần vận hành kiểm tra.

Một trạng thái duy nhất trên đơn không đủ mô tả cả bốn lớp. Nếu đơn vẫn hiển thị “hoàn một phần”, điều đó chưa chứng minh không có khoản hoàn trùng: một giao dịch trùng cũng có thể vẫn để tổng tiền dưới mức toàn bộ. Vì vậy, nghiệm thu phải kiểm tra đến từng yêu cầu và giao dịch.

### 5.2. Công thức dùng trong phạm vi bài

```text
Tổng đã hoàn
= Tổng các khoản hoàn đã xác nhận cho các yêu cầu hợp lệ khác nhau

Số dư có thể hoàn
= Số tiền đã thanh toán − Tổng đã hoàn
```

Một bản gửi lại cùng mã, cùng nội dung không được tạo thêm một số hạng trong tổng đã hoàn. Yêu cầu bị từ chối hoặc một lần gửi có nội dung đang chờ kiểm tra không được tính như khoản tiền đã hoàn.

R5 cho phép xác nhận ngay nên bài không có giai đoạn giao dịch hợp lệ đang chờ ngân hàng xác nhận. Nếu hệ thống thật có khoản đang xử lý, BA phải xác nhận thêm cách tính tiền đã hoàn, tiền đang giữ để hoàn và số dư có thể nhận yêu cầu mới. Không tự áp công thức đơn giản của bài cho một vòng đời khác.

Số dư có thể hoàn là hạn mức còn lại cho hoàn tiền, không phải lợi nhuận hoặc số dư tài khoản ngân hàng của doanh nghiệp.

## 6. Tự đối chiếu: vòng đời đơn và quy tắc chuyển

### 6.1. Vòng đời trong phạm vi đề

```mermaid
stateDiagram-v2
    state "Đã đặt hàng" as DaDat
    state "Đã thanh toán" as DaThanhToan
    state "Đã giao, chưa hoàn" as DaGiao
    state "Hoàn một phần" as HoanMotPhan
    state "Hoàn toàn bộ" as HoanToanBo

    [*] --> DaDat
    DaDat --> DaThanhToan: Xác nhận thanh toán
    DaThanhToan --> DaGiao: Xác nhận giao thành công
    DaGiao --> HoanMotPhan: Xác nhận hoàn [0 < tổng dự kiến < tiền đã thanh toán]
    DaGiao --> HoanToanBo: Xác nhận hoàn [tổng dự kiến = tiền đã thanh toán]
    HoanMotPhan --> HoanMotPhan: Xác nhận hoàn mới [tổng dự kiến < tiền đã thanh toán]
    HoanMotPhan --> HoanToanBo: Xác nhận hoàn mới [tổng dự kiến = tiền đã thanh toán]
```

Trong nhãn trên, `tổng dự kiến = tổng đã hoàn trước giao dịch + số tiền của yêu cầu mới`. Mọi chuyển xác nhận hoàn còn phải thỏa điều kiện yêu cầu mới hợp lệ, số tiền nguyên dương và chưa được ghi nhận trước đó. Sơ đồ rút gọn điều kiện để dễ đọc; bảng quy tắc và tiêu chí nghiệm thu vẫn là phần bắt buộc đi kèm.

Đoạn từ đặt hàng đến giao thành công là khung vòng đời để đặt tình huống vào bối cảnh. DH-17 đã đi qua các bước đó trước khi nhận dòng 1. Bài chưa đặc tả hủy đơn, thanh toán thất bại hoặc giao thất bại.

“Hoàn một phần” và “hoàn toàn bộ” ở đây biểu diễn tình trạng tài chính của đơn trong phạm vi hoàn tiền. Lịch sử đã giao thành công vẫn được giữ. Nếu hệ thống lưu riêng trạng thái giao hàng và trạng thái hoàn tiền, việc hoàn tiền không được tự ý xóa hoặc đảo trạng thái giao hàng.

### 6.2. Sự kiện nào không làm đổi trạng thái đơn?

| Trường hợp | Xử lý | Ảnh hưởng tài chính |
|---|---|---|
| Cùng mã, cùng nội dung đã xử lý | Trả kết quả đã ghi, liên kết giao dịch cũ | Không có khoản hoàn mới |
| Cùng mã, khác nội dung | Chuyển vận hành kiểm tra trước khi xử lý | Chưa ghi khoản hoàn mới từ nội dung xung đột |
| Yêu cầu mới vượt số dư | Từ chối vì vượt hạn mức | Không giảm số dư |

Không cần vẽ một vòng quay lại trạng thái “hoàn một phần” với hành động ghi tiền cho bản gửi trùng. Điều cần đặc tả là nhận thêm thông điệp nhưng giữ nguyên tác động tiền của yêu cầu đã xử lý.

Cũng không đưa đơn sang một trạng thái tài chính “xung đột 250.000 đồng” làm mất kết quả đã xác nhận trước đó. Có thể gắn cờ vận hành hoặc lưu hồ sơ kiểm tra cho lần gửi xung đột, đồng thời giữ chính xác trạng thái tài chính của đơn.

## 7. Tự đối chiếu: xử lý năm dòng

Trong bảng tham khảo, `GD-01` và `GD-02` là nhãn giao dịch **đặt thêm để minh họa truy vết**, không phải mã có sẵn trong đề. Hệ thống thật có thể dùng định dạng khác, nhưng bản gửi lại phải trả đúng giao dịch đã ghi.

| Dòng | Kết quả yêu cầu/lần gửi | Trạng thái các giao dịch tiền | Trạng thái đơn sau dòng | Số dư có thể hoàn |
|---|---|---|---|---:|
| 1 | HT-01 hợp lệ, được xác nhận 300.000 đồng | GD-01 đã xác nhận, gắn HT-01, 300.000 đồng | Hoàn một phần | 600.000 đồng |
| 2 | HT-02 hợp lệ, được xác nhận 200.000 đồng | GD-01 giữ nguyên; GD-02 đã xác nhận, gắn HT-02, 200.000 đồng | Hoàn một phần | 400.000 đồng |
| 3 | HT-02 cùng nội dung: trả lại kết quả đã ghi ở dòng 2 | GD-01 và GD-02 giữ nguyên; không có giao dịch mới | Hoàn một phần | 400.000 đồng |
| 4 | HT-02 khác số tiền: lần gửi chuyển kiểm tra xung đột | GD-01 và GD-02 giữ nguyên; không tạo giao dịch 250.000 đồng | Hoàn một phần | 400.000 đồng |
| 5 | HT-03 mới nhưng 400.001 đồng vượt số dư: bị từ chối | GD-01 và GD-02 giữ nguyên; không có giao dịch tiền cho HT-03 | Hoàn một phần | 400.000 đồng |

### 7.1. Đối chiếu phép tính

```text
Sau dòng 1: 900.000 − 300.000 = 600.000 đồng
Sau dòng 2: 900.000 − 300.000 − 200.000 = 400.000 đồng
Sau dòng 3: không có khoản hoàn mới → vẫn 400.000 đồng
Sau dòng 4: chưa xử lý khoản xung đột → vẫn 400.000 đồng
Sau dòng 5: từ chối khoản vượt số dư → vẫn 400.000 đồng
```

Tổng đã hoàn sau năm dòng là **500.000 đồng**, đơn vẫn **hoàn một phần**. Có hai giao dịch tiền được xác nhận, không phải năm giao dịch tiền theo năm dòng tiếp nhận.

### 7.2. Không ghi đè kết quả HT-02

Sau dòng 4, kết quả gốc của HT-02 vẫn là giao dịch đã xác nhận 200.000 đồng. Điều đang cần kiểm tra là một lần gửi có cùng mã nhưng đề nghị 250.000 đồng.

Không đổi giao dịch cũ thành 250.000 đồng, không trừ thêm 50.000 đồng và không ghi thêm một khoản 250.000 đồng. Đề bài chưa cho phép vận hành quyết định thay đổi khoản đã hoàn theo cách nào. Hồ sơ kiểm tra phải giữ được nội dung cũ, nội dung mới và liên kết đến HT-02 để người có trách nhiệm xử lý tiếp.

Một kết quả “đang chờ kiểm tra” của dòng 4 không có nghĩa giao dịch 200.000 đồng đã xác nhận ở dòng 2 quay lại trạng thái chờ. Nếu hệ thống có trạng thái cho từng lần tiếp nhận, nó cần được tách khỏi trạng thái giao dịch đã ghi.

### 7.3. Kiểm tra ranh giới hoàn toàn bộ

Bổ sung một ca độc lập sau dòng 5: yêu cầu mới `HT-04`, trả hàng hợp lệ, số tiền **400.000 đồng**. HT-04 là mã minh họa mới, chưa được dùng trước đó.

```text
Tổng đã hoàn mới = 500.000 + 400.000 = 900.000 đồng
Số dư mới = 900.000 − 900.000 = 0 đồng
Trạng thái đơn = Hoàn toàn bộ
```

Dùng mã mới vì sửa HT-02 thành 400.000 đồng sẽ tạo xung đột với nội dung đã ghi. Việc sửa HT-03 từ 400.001 thành 400.000 đồng dưới cùng mã cũng cần chính sách riêng về sử dụng lại mã sau từ chối; bài không cung cấp chính sách đó. Chọn mã mới giúp ca biên chỉ kiểm tra đúng hạn mức, không trộn thêm câu hỏi chưa được đặc tả.

## 8. Tự đối chiếu: hai user story có thể nghiệm thu riêng

### 8.1. US-HT-01 — Hoàn từng phần theo lần trả hợp lệ

> Là khách hàng đã trả hàng hợp lệ, tôi muốn được hoàn tiền theo từng lần trả để nhận đúng khoản hoàn mà không phải đợi hoàn toàn bộ đơn.

**Phạm vi:** tiếp nhận yêu cầu mới, kiểm tra hạn mức, xác nhận giao dịch hợp lệ và cập nhật tình trạng hoàn của đơn. Mỗi lần trả hợp lệ dùng mã yêu cầu riêng. Story này không tự quyết định cách giải quyết một mã đã có nhưng nội dung xung đột.

Tiêu chí chấp nhận:

1. Với DH-17 đã thanh toán 900.000 đồng, đã giao và chưa hoàn, HT-01 hợp lệ 300.000 đồng được xác nhận một lần; số dư còn 600.000 đồng và đơn hoàn một phần.
2. Sau HT-01, HT-02 mới hợp lệ 200.000 đồng được xác nhận một lần; tổng đã hoàn 500.000 đồng, số dư còn 400.000 đồng và đơn hoàn một phần.
3. Khi còn 400.000 đồng, yêu cầu mới 400.001 đồng bị từ chối vì vượt hạn mức; không tạo giao dịch tiền và số dư giữ nguyên.
4. Khi còn 400.000 đồng, yêu cầu mới hợp lệ đúng 400.000 đồng được xác nhận; số dư bằng 0 và đơn chuyển sang hoàn toàn bộ.
5. Mỗi giao dịch xác nhận truy được về đúng đơn, đúng yêu cầu và đúng số tiền; tổng các khoản đã xác nhận khớp số đã hoàn trên đơn.

Có thể kiểm thử story này bằng các yêu cầu mới có mã khác nhau. Tuy nhiên, nghiệm thu các đường đi đó chưa chứng minh an toàn khi thiết bị gửi lại. Trước khi phát hành luồng thật, còn phải đáp ứng R6 và bộ ca của story tiếp theo.

### 8.2. US-HT-02 — Gửi lại yêu cầu mà không hoàn thêm lần nữa

> Là người gửi yêu cầu hoàn tiền qua ứng dụng, tôi muốn khi gửi lại một yêu cầu sau khi mất phản hồi vẫn nhận được kết quả đã ghi để biết kết quả mà không gây thêm khoản hoàn.

**Phạm vi:** nhận diện yêu cầu đã có, phân biệt cùng nội dung với xung đột, trả kết quả cũ hoặc chuyển vận hành kiểm tra. Có thể chuẩn bị trước HT-02 đã xác nhận để nghiệm thu riêng, không cần chạy lại toàn bộ luồng đặt hàng.

Tiêu chí chấp nhận:

1. Khi HT-02 đã xác nhận 200.000 đồng, gửi lại HT-02 cùng nội dung phải trả cùng kết quả và cùng mã giao dịch của lần đã ghi.
2. Sau lần gửi lại, chỉ có một lần ghi nhận tiền ra cho HT-02; số dư hiện tại của DH-17 không bị giảm thêm.
3. Khi gửi HT-02 với 250.000 đồng, hệ thống nhận diện khác nội dung và chuyển bộ phận vận hành kiểm tra trước khi xử lý; không tạo khoản hoàn mới và không sửa giao dịch 200.000 đồng đã ghi.
4. Có bằng chứng liên kết lần gửi lại hoặc lần xung đột với yêu cầu gốc; không tạo một yêu cầu nghiệp vụ mới chỉ vì nhận thêm thông điệp.
5. Khi phản hồi của lần đã xác nhận bị mất, lần gửi lại vẫn đáp ứng các tiêu chí trên. Không chỉ kiểm tra trường hợp ứng dụng đã nhận được phản hồi thành công rồi mới bấm gửi lại.

Trong hai story, “có thể nghiệm thu riêng” nghĩa là mỗi story có điều kiện chuẩn bị và kết quả kiểm tra rõ. Điều đó không loại bỏ phụ thuộc về độ an toàn khi đưa cả luồng ra cho khách hàng.

## 9. Tự đối chiếu: bộ ca nghiệm thu và bằng chứng

### 9.1. Các ca bám sát dữ liệu

| Mã ca | Điều kiện ban đầu | Thao tác | Kết quả chấp nhận | Bằng chứng chính |
|---|---|---|---|---|
| AC-01 | DH-17 đã thanh toán 900.000 đồng, đã giao, chưa có khoản hoàn | Gửi HT-01 hợp lệ 300.000 đồng | Một giao dịch xác nhận; số dư 600.000 đồng; hoàn một phần | Phản hồi, giao dịch HT-01, dữ liệu đơn |
| AC-02 | AC-01 đã hoàn tất | Gửi HT-02 hợp lệ 200.000 đồng | Một giao dịch mới cho HT-02; số dư 400.000 đồng; tổng đã hoàn 500.000 đồng | Phản hồi và hai giao dịch phân biệt |
| AC-03 | HT-02 đã xác nhận; thiết bị chưa nhận được phản hồi | Gửi lại HT-02 cùng nội dung 200.000 đồng | Cùng kết quả, cùng mã giao dịch; chỉ một lần tiền ra cho HT-02; số dư 400.000 đồng | Hai lần gửi, liên kết cùng giao dịch, lịch sử tiền |
| AC-04 | HT-02 đã xác nhận 200.000 đồng | Gửi HT-02 với 250.000 đồng | Chuyển kiểm tra xung đột; khoản đã ghi không đổi; số dư 400.000 đồng | Nội dung cũ/mới, hồ sơ chuyển kiểm tra, giao dịch cũ |
| AC-05 | Số dư 400.000 đồng | Gửi mới HT-03 với 400.001 đồng | Từ chối vượt hạn mức; không có giao dịch tiền; số dư giữ nguyên | Kết quả từ chối, số dư trước/sau, đối soát giao dịch |
| AC-06 | Số dư 400.000 đồng, HT-04 chưa tồn tại | Gửi HT-04 hợp lệ với 400.000 đồng | Một giao dịch mới; số dư 0; hoàn toàn bộ | Giao dịch HT-04, tổng đã hoàn, trạng thái đơn |

AC-06 là ca bổ sung sau năm dòng, không nằm trong tổng 500.000 đồng của bộ dữ liệu gốc. Khi báo kết quả, không cộng lẫn giao dịch của ca bổ sung vào lời giải năm dòng.

### 9.2. Kiểm chứng rủi ro trước khi phát hành

Các ca sau là **đề xuất kiểm chứng bổ sung** cho R6. Chúng mô phỏng cách rủi ro có thể xuất hiện, không bổ sung giao dịch vào bảng năm dòng:

| Mã ca | Mô phỏng | Kết quả phải bảo vệ |
|---|---|---|
| AC-07 | Sau khi hệ thống đã xác nhận HT-02, làm mất phản hồi rồi gửi lại | Không có lần tiền ra thứ hai; kết quả cũ vẫn tra được |
| AC-08 | Hai bản HT-02 cùng nội dung đến gần như đồng thời | Cuối cùng chỉ một giao dịch tiền cho HT-02; các phản hồi không mâu thuẫn về kết quả nghiệp vụ |
| AC-09 | Hệ thống khởi động lại sau khi đã ghi nhận HT-02, sau đó nhận bản gửi lại | Kết quả đã ghi vẫn được nhận diện; không dựa riêng vào dữ liệu tạm của một phiên chạy |
| AC-10 | Còn 400.000 đồng, hai yêu cầu mới có mã khác nhau cùng đến; mỗi yêu cầu 300.000 đồng và đều có căn cứ trả hợp lệ | Không được xác nhận cả hai làm tổng hoàn vượt tiền đã thanh toán; kết quả xử lý mỗi yêu cầu phải truy vết được |

AC-10 kiểm tra một rủi ro khác với trùng mã: hai yêu cầu khác nhau cùng tranh hạn mức. Đề bài không quy định yêu cầu nào thắng khi đến đồng thời; tiêu chí tối thiểu là không vượt hạn mức và phản hồi nhất quán. Trước khi dùng ca này làm hợp đồng nghiệm thu chi tiết, cần chốt chính sách chấp nhận, từ chối hoặc chờ cho yêu cầu còn lại.

Không dùng một lần thử thuận lợi để khẳng định mọi tình huống đồng thời đã được chứng minh. Kết quả ca kiểm tra cần ghi rõ cách tạo điều kiện, phiên bản được kiểm tra và bằng chứng đã thu. Bài học yêu cầu xây bộ nghiệm thu; không mặc nhiên khẳng định một hệ thống cụ thể đã chạy đạt các ca này.

### 9.3. Bằng chứng nào đủ để kết luận không hoàn trùng?

Với HT-02, nên thu ít nhất:

- Nội dung hai lần gửi giống nhau và cùng mã yêu cầu.
- Kết quả trả lại có cùng mã giao dịch đã được ghi lần đầu.
- Dữ liệu giao dịch cho thấy chỉ một lần tiền ra 200.000 đồng gắn với HT-02.
- Số dư trước và sau lần gửi lại không giảm thêm.
- Dấu vết cho biết lần gửi lại đã liên kết kết quả cũ, không tạo một yêu cầu mới.

Chỉ kiểm tra số dư cuối cùng là chưa đủ: một hệ thống có thể ghi tiền hai lần rồi bù trừ ở nơi khác. Đề yêu cầu chỉ một lần ghi nhận tiền ra cho HT-02, nên phải kiểm tra cả số lần và liên kết giao dịch, không chỉ tổng thuần.

Cũng không chỉ kiểm tra mã giao dịch trả về. Một lỗi vẫn có thể trả mã cũ nhưng phía xử lý lại phát sinh tác động mới. Phản hồi, dữ liệu giao dịch và số dư cần đối soát cùng nhau.

## 10. Tự đối chiếu: trình tự quyết định và dữ liệu truy vết

### 10.1. Không kiểm tra bản gửi lại như một yêu cầu mới

Một cách diễn đạt logic nghiệp vụ cho các trường hợp trong bài:

```text
Nhận dữ liệu, kiểm tra số tiền là số nguyên dương và nhận diện mã yêu cầu.

Nếu mã đã có:
    Nếu cùng nội dung:
        Trả kết quả đã ghi; không tạo khoản hoàn mới.
    Nếu khác nội dung:
        Chuyển vận hành kiểm tra; chưa xử lý thêm tiền.

Nếu là mã mới:
    Xác định các điều kiện hoàn hợp lệ.
    So số tiền với số dư có thể hoàn.
    Nếu vượt số dư: từ chối, không ghi tiền.
    Nếu hợp lệ và trong số dư: xác nhận ngay theo đề bài.
```

Đây là mô tả các quyết định cần bảo vệ, không chỉ định ngôn ngữ lập trình hay cấu trúc cơ sở dữ liệu. Trường hợp đầu vào không hợp lệ đồng thời xung đột mã cần có quy tắc phản hồi chi tiết nếu mở rộng bộ ca; dữ liệu năm dòng không có tình huống kết hợp đó.

Điểm quan trọng là hạn mức của một khoản hoàn **mới** không được dùng để thực hiện lại khoản hoàn **cũ**. Sau khi đơn đã hoàn hết, một bản gửi lại cùng mã và cùng nội dung của khoản đã ghi vẫn phải được nhận diện là tra lại kết quả. Không được từ chối như thể khách đang xin thêm tiền chỉ vì số dư hiện tại đã bằng 0.

Nếu phản hồi gốc chứa số dư tại thời điểm giao dịch, cần phân biệt dữ liệu lịch sử đó với số dư hiện tại khi tra cứu. Hợp đồng phản hồi cụ thể cần được xác nhận; bảo đảm cốt lõi của bài là cùng kết quả nghiệp vụ, cùng giao dịch và không có tác động tiền mới.

### 10.2. Dữ liệu tối thiểu đề xuất cho đối soát

| Nhóm dữ liệu | Nội dung cần nhận diện | Mục đích |
|---|---|---|
| Đơn | Mã đơn, tiền đã thanh toán, trạng thái giao hàng | Kiểm tra đúng đơn và hạn mức gốc |
| Yêu cầu | Mã yêu cầu, nội dung được ghi nhận, kết quả xử lý | So sánh bản gửi lại và phát hiện xung đột |
| Giao dịch | Mã giao dịch, yêu cầu liên quan, số tiền, trạng thái xác nhận | Chứng minh số lần và số tiền đã hoàn |
| Lần tiếp nhận | Dấu vết mỗi lần gửi, nội dung, kết quả hoặc tham chiếu kết quả cũ | Giải thích vì sao có nhiều thông điệp mà không có nhiều khoản tiền |
| Xung đột | Nội dung cũ và mới, liên kết yêu cầu, bên chịu trách nhiệm kiểm tra | Không bỏ mất công việc vận hành |
| Số dư | Giá trị trước/sau và căn cứ tính | Đối chiếu chuyển trạng thái tài chính của đơn |

Trong bài, mọi dòng thuộc DH-17; có thể dùng mã đơn cùng mã yêu cầu để truy vết dễ đọc. Đề chưa quy định phạm vi duy nhất của mã yêu cầu trên toàn hệ thống, theo cửa hàng hay theo khách. BA cần hỏi rõ trước khi đặc tả khóa nhận diện cho hệ thống thật.

Không dùng riêng số tiền để phát hiện trùng: hai lần trả hợp lệ khác nhau có thể có số tiền bằng nhau. Mã yêu cầu biểu diễn nhận diện nghiệp vụ; số tiền là một phần nội dung cần so sánh.

## 11. Tự đối chiếu: truy vết quy tắc đến nghiệm thu

| Quy tắc hoặc yêu cầu | Story | Ca liên quan | Bằng chứng để kết luận |
|---|---|---|---|
| Không vượt tiền đã thanh toán | US-HT-01 | AC-01, AC-02, AC-05, AC-06; bổ sung AC-10 | Tổng các giao dịch xác nhận không vượt 900.000 đồng, số dư đúng |
| Hoàn từng phần theo yêu cầu riêng | US-HT-01 | AC-01, AC-02 | Hai yêu cầu khác nhau, hai giao dịch đúng số tiền, đơn hoàn một phần |
| Cùng mã cùng nội dung trả kết quả đã ghi | US-HT-02 | AC-03, AC-07, AC-08, AC-09 | Cùng kết quả, cùng giao dịch, không có khoản tiền ra mới |
| Cùng mã khác nội dung cần vận hành kiểm tra | US-HT-02 | AC-04 | Có dấu vết xung đột; giao dịch cũ và số dư không bị sửa |
| Đúng số dư thì hoàn toàn bộ | US-HT-01 | AC-06 | Số dư 0, tổng đã hoàn bằng tiền đã thanh toán |
| Ngăn hoàn trùng trước khi mở luồng | Phụ thuộc phát hành của cả hai story | Nhóm ca gửi lại và ca rủi ro đã thống nhất | Báo cáo kiểm chứng kèm bằng chứng, không chỉ đánh dấu story hoàn thành |

Truy vết không có nghĩa một quy tắc chỉ được xuất hiện trong một story. R6 là điều kiện an toàn chung cho luồng phát hành, trong khi từng story vẫn có phạm vi nghiệm thu riêng.

## 12. Tự đối chiếu: xử lý rủi ro phát hiện giữa sprint

### 12.1. Rủi ro cụ thể

Giả sử đội phát triển nhận ra: hệ thống có thể đã hoàn tiền nhưng thiết bị không nhận được phản hồi; khi thiết bị gửi lại, hệ thống tạo thêm giao dịch. Đây chính là nguy cơ của dòng 3, không phải một cải tiến chỉ liên quan đến giao diện.

BA cần mô tả lại lỗi bằng chuỗi sự kiện có thể kiểm tra: HT-02 được xác nhận → phản hồi bị mất → thiết bị gửi lại HT-02 cùng nội dung → xuất hiện nguy cơ ghi tiền lần nữa. Gắn rủi ro đó với R3, R6 và AC-03/AC-07, thay vì chỉ ghi “cần xử lý ngoại lệ”.

### 12.2. Phần bắt buộc trước phát hành

Trước khi mở luồng hoàn tiền cho khách hàng, phải có bằng chứng hệ thống:

1. Nhận diện được yêu cầu đã ghi và trả kết quả cũ khi cùng mã, cùng nội dung.
2. Không ghi tiền hai lần cho cùng yêu cầu, kể cả tình huống mất phản hồi đã được mô phỏng.
3. Chặn xử lý thêm đối với cùng mã khác nội dung và giữ nguyên giao dịch cũ để vận hành kiểm tra.
4. Giữ đúng hạn mức và có đủ dữ liệu để đối soát kết quả của các ca bắt buộc.

Các ca đồng thời và khởi động lại ở mục 9 là đề xuất cụ thể để đội thống nhất phạm vi kiểm chứng phù hợp với cách hệ thống hoạt động. Không chỉ viết thêm tiêu chí rồi đánh dấu đã xong; cần thực hiện và ghi bằng chứng trước quyết định mở luồng.

Nếu chưa chứng minh được việc ngăn ghi tiền hai lần, chưa mở luồng hoàn tiền có rủi ro đó cho khách hàng. Có thể thu hẹp phạm vi phát hành hoặc giữ chức năng chưa mở trong khi hoàn thiện; phương án thay thế cần được chủ sản phẩm và người chịu trách nhiệm nghiệp vụ quyết định trên bằng chứng cụ thể.

### 12.3. Phần có thể chia sang đợt sau

Theo đề bài, có thể tách **tra cứu lịch sử** và **cảnh báo cho nhân viên** sang đợt sau. Cần hiểu phạm vi tách đúng:

- Có thể hoãn một màn hình tra cứu lịch sử thuận tiện cho nhân viên; dữ liệu nhận diện kết quả cũ và bằng chứng ngăn hoàn trùng vẫn phải có.
- Có thể hoãn một cơ chế cảnh báo tự động; việc phát hiện xung đột, không xử lý thêm tiền và có cách chuyển vận hành kiểm tra vẫn phải được bảo đảm.
- Không dùng việc hoãn giao diện để bỏ luôn khả năng đối soát phục vụ nghiệm thu.

Một cách chia việc là giữ chức năng hoàn từng phần và kiểm soát gửi lại trong phạm vi cần phát hành, chuyển phần tiện ích vận hành sang hạng mục có người phụ trách và thời điểm xem xét. Cách chia cụ thể là đề xuất quản lý phạm vi, không thay đổi R6.

### 12.4. Mẫu ghi quyết định

```text
Rủi ro: gửi lại HT-02 sau mất phản hồi có thể tạo khoản hoàn thứ hai.
Ảnh hưởng: tiền ra sai, số dư sai, khó đối soát với khách hàng.
Quy tắc bị đe dọa: R3 và R6; có thể ảnh hưởng R1.
Điều kiện mở luồng: bộ ca gửi lại đã thống nhất chạy đạt, có bằng chứng
cùng giao dịch và chỉ một lần ghi nhận tiền ra cho HT-02.
Phần có thể lùi: tiện ích tra cứu lịch sử và cảnh báo tự động,
miễn dữ liệu cốt lõi và việc chuyển kiểm tra xung đột vẫn hoạt động.
Người quyết định và bằng chứng: điền theo dự án thực tế.
```

Mẫu không khẳng định đã được ai phê duyệt. Khi dùng trong dự án, cần ghi người quyết định, phạm vi phiên bản và kết quả kiểm chứng thực tế.

## 13. Đề xuất đo sau thay đổi

Ngoài nghiệm thu trước phát hành, có thể đề xuất các phép theo dõi sau. Đây là cách đo bổ sung cần chốt với đội vận hành, không phải dữ kiện số liệu đã có của DH-17.

| Phép theo dõi | Cách hiểu cần thống nhất | Công dụng |
|---|---|---|
| Số yêu cầu có nhiều hơn một lần tiền ra ngoài dự kiến | Đối chiếu theo nhận diện yêu cầu đã thống nhất | Phát hiện khả năng hoàn trùng |
| Tỷ lệ bản gửi lại cùng nội dung được xử lý đúng | Số bản trả kết quả cũ và không có tác động mới / tổng bản gửi lại cùng nội dung trong kỳ | Đánh giá hành vi gửi lại |
| Số xung đột đang chờ và tuổi chờ | Tính từ lúc nhận nội dung xung đột đến thời điểm chốt hoặc hoàn tất kiểm tra | Theo dõi trách nhiệm vận hành |
| Số đơn có tổng hoàn vượt tiền thanh toán | So tổng khoản hoàn xác nhận với hạn mức gốc | Phát hiện vi phạm hạn mức |
| Chênh lệch số đã hoàn trên đơn với dữ liệu giao dịch | Đối chiếu cùng phạm vi, cùng thời điểm chốt | Phát hiện lỗi đồng bộ hoặc tổng hợp |

Một bản gửi lại được nhận diện và trả kết quả an toàn là hành vi dự kiến, không tự động là lỗi. Ngược lại, chỉ một lần tiền ra trùng cũng cần điều tra dù tỷ lệ tổng thể nhỏ.

Khi mẫu số của tỷ lệ bằng 0, báo chưa có dữ liệu để đánh giá thay vì tự cho 100% hoặc 0%. Khi thiếu bằng chứng để nhận diện yêu cầu, tách thành dữ liệu chưa đối soát được; không gán mặc định là xử lý đúng.

## 14. Cách chấm bài thực hành

Chấm bốn tiêu chí dưới đây. Mỗi tiêu chí có **0 điểm nếu thiếu**, **1 điểm nếu có nhưng chưa đủ bằng chứng**, **2 điểm nếu kiểm tra lại được**. Tổng tối đa 8 điểm. Người chấm ghi rõ một điểm cần sửa cho từng tiêu chí chưa đạt tối đa.

| Tiêu chí | Dấu hiệu để đạt 2 điểm |
|---|---|
| Xác định nhu cầu, phạm vi, tác nhân và người ra quyết định | Phân biệt khách hàng, hệ thống, bên gửi lại và vận hành kiểm tra; không tự thêm quy trình ngoài đề |
| Quy tắc và mô hình nhất quán, có ca biên | Năm dòng đúng; tách trạng thái đơn/giao dịch; có 400.001 đồng bị từ chối và 400.000 đồng hợp lệ chuyển hoàn toàn bộ |
| Truy vết yêu cầu đến ca nghiệm thu và bằng chứng | Hai story có tiêu chí riêng; HT-02 có bằng chứng cùng giao dịch và một lần tiền ra; quy tắc nối được đến ca kiểm tra |
| Giải thích lựa chọn, rủi ro còn lại và đo sau thay đổi | Giữ việc ngăn hoàn trùng trước phát hành; chia đúng phần có thể lùi; nêu cách theo dõi và giới hạn số liệu |

Không chấp nhận lời giải cho phép hoàn tiền trùng dù tổng điểm cao. Khi một ca để lọt sai sót, cần sửa quy tắc hoặc mô hình liên quan và chạy lại đúng ca đó để kiểm chứng. Không chỉ sửa con số trên bảng đáp án.

## 15. Dùng bài thực hành trong hồ sơ năng lực BA

Có thể đưa bộ sản phẩm của bài vào hồ sơ năng lực dưới dạng tình huống giả lập. Nêu rõ dữ liệu DH-17 là dữ liệu học tập, phần nào do đề cung cấp và phần nào là ca kiểm chứng do bạn bổ sung.

Khi trình bày, chọn HT-02 làm trục giải thích: một yêu cầu có nhiều lần gửi, một giao dịch đã xác nhận và một lần nội dung xung đột cần kiểm tra. Sau đó nối tới user story, ca nghiệm thu, bằng chứng và quyết định phát hành. Cách trình bày này cho thấy bạn có thể biến một rủi ro nghiệp vụ thành điều kiện kiểm tra được, đồng thời giữ đúng phạm vi của từng quyết định.