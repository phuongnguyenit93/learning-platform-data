# Mô hình hóa vòng đời đơn hàng từ đặt hàng đến trả hàng

Một đơn đã giao có thể tiếp tục phát sinh trả hàng và hoàn từng phần. Nếu chỉ có hai trạng thái “thành công” và “đã hoàn”, mô hình sẽ khó diễn đạt khoản nào đã hoàn, số dư còn bao nhiêu hoặc chuyện gì xảy ra khi thiết bị gửi lại cùng yêu cầu. Nếu dùng mỗi bản tin làm một giao dịch mới, mô hình còn có thể cho phép ghi tiền ra hai lần.

BA cần phân biệt **vòng đời đơn**, **xử lý trả hàng**, **yêu cầu hoàn**, **giao dịch hoàn** và **lần nhận bản tin**. Trong module BUSINESS_ANALYSIS, mô hình vòng đời giúp bổ sung cho BPMN, quy tắc DMN, user story, đặc tả và tiêu chí nghiệm thu. Dữ liệu cùng định danh còn là căn cứ đối soát bằng SQL và đánh giá kết quả sau thay đổi.

Sau bài học, bạn có thể:

- Xác định trạng thái, sự kiện và điều kiện chuyển của một đối tượng.
- Tách trạng thái giao hàng, trả hàng và tài chính để không gộp những kết quả khác nhau.
- Mô hình hóa hoàn từng phần, gửi lại cùng yêu cầu, xung đột nội dung và vượt số dư.
- Đối chiếu vòng đời với số tiền còn được hoàn sau từng sự kiện.
- Viết user story, ca nghiệm thu và điều kiện phát hành bảo vệ khỏi hoàn trùng.

## 1. Bắt đầu bằng đối tượng và ý nghĩa trạng thái

**Trạng thái** mô tả tình trạng có ý nghĩa của một đối tượng tại một thời điểm. **Sự kiện** là điều xảy ra có thể làm thay đổi trạng thái. **Điều kiện chuyển** cho biết khi nào việc chuyển được phép. **Hành động/kết quả** mô tả điều được thực hiện hoặc ghi nhận khi xử lý sự kiện.

| Thành phần | Ví dụ |
|---|---|
| Đối tượng | Đơn hàng DH-17 |
| Trạng thái | Đã giao, chưa hoàn; đã hoàn một phần; đã hoàn toàn bộ |
| Sự kiện | Giao dịch hoàn hợp lệ được xác nhận thành công |
| Điều kiện | Khoản hoàn không vượt số dư có thể hoàn và không tạo ghi tiền lặp cho cùng yêu cầu |
| Kết quả | Cập nhật tổng hoàn thành công, số dư và trạng thái tài chính của đơn |

Trạng thái không chỉ là tên cột. Mỗi tên cần có định nghĩa, nguồn xác nhận và điều kiện vào/ra phù hợp. “Đã xử lý” quá rộng nếu có thể nghĩa là đã nhận, đã kiểm tra, đã chuyển tiền hoặc đã thông báo.

### Đừng dùng một trạng thái cho mọi đối tượng

Một yêu cầu đang chờ kiểm tra xung đột có thể liên quan đơn đã hoàn một phần. Giao dịch gốc của yêu cầu đó vẫn thành công. Nếu đổi tất cả sang “chờ”, người đọc có thể tưởng tiền cũ chưa được hoàn hoặc cần thực hiện lại.

Cần nói rõ trạng thái thuộc **đơn**, **yêu cầu**, **lần gửi** hay **giao dịch**.

## 2. Nhìn vòng đời tổng thể và tách các chiều liên quan

Một khung tổng quan có thể là:

```text
Đặt hàng → Thanh toán → Chuẩn bị/giao hàng → Giao thành công
                                             ↓
                                   Phát sinh trả hàng hợp lệ
                                             ↓
                                   Hoàn một phần hoặc toàn bộ
```

Khung này giúp đặt câu hỏi, không phải chính sách đầy đủ cho mọi đơn hàng. Điều kiện nhận đơn, thanh toán, hủy, giao thất bại, nhận lại hàng hoặc từ chối trả cần được khảo sát theo phạm vi thực tế. Không tự thêm các nhánh đó thành quy tắc đã được xác nhận của bài.

### Ba chiều nên được phân biệt

| Chiều | Câu hỏi | Ví dụ trạng thái cần xác nhận theo nghiệp vụ |
|---|---|---|
| Thực hiện đơn/giao hàng | Hàng được chuẩn bị và giao đến đâu? | Đã đặt, đã thanh toán, đang giao, đã giao |
| Trả hàng | Yêu cầu và hàng trả đang được xử lý đến đâu? | Đề nghị trả, đã xác nhận hợp lệ, đã nhận hàng trả nếu quy trình có |
| Tài chính hoàn tiền | Bao nhiêu tiền hoàn đã thành công? | Chưa hoàn, hoàn một phần, hoàn toàn bộ |

Một đơn vẫn có sự kiện đã giao trong lịch sử dù sau đó hoàn một phần. Không ghi “chưa giao” chỉ vì khách trả một mặt hàng. “Đã hoàn tiền” cũng chưa tự chứng minh hàng đã về kho; cần dữ kiện và quy trình riêng.

Với bài tập dưới đây, đơn đã thanh toán và giao thành công; tính hợp lệ của hai lần trả đầu được cung cấp. Bài không cho quy trình kiểm nhận vật lý, nên không tự khẳng định kho đã nhận lại hàng hoặc người kiểm nào đã duyệt.

## 3. Chọn mức mô hình phù hợp

Có thể dùng nhiều mức liên kết:

- **Tổng quan đơn hàng:** đặt bối cảnh từ đặt đến giao, trả và kết quả tài chính.
- **Vòng đời tài chính của đơn:** phân biệt chưa hoàn, hoàn một phần và hoàn toàn bộ theo tổng giao dịch thành công.
- **Vòng đời yêu cầu/giao dịch:** làm rõ nhận diện, kiểm tra, kết quả và xung đột.
- **Dòng thời gian một trường hợp:** đi qua từng lần nhận và số dư để kiểm tra mô hình.

Không cần một sơ đồ khổng lồ chứa mọi kết hợp trạng thái của đơn, hàng trả, yêu cầu và giao dịch. Có thể tách mô hình theo đối tượng, dùng định danh và quy tắc để nối lại.

### BPMN và mô hình trạng thái bổ sung cho nhau

BPMN làm rõ ai làm bước nào, thứ tự và bàn giao. Mô hình trạng thái làm rõ đối tượng có thể ở trạng thái nào và chuyển khi sự kiện/điều kiện nào xuất hiện. Bảng quyết định hoặc DMN có thể diễn đạt điều kiện xử lý mã gửi lại, xung đột và hạn mức khi phù hợp.

Không dùng ký hiệu đẹp để thay nội dung. Cần thử bằng dữ kiện và phản ví dụ trước khi coi mô hình nhất quán.

## 4. Phân biệt các đơn vị trong hoàn tiền

| Khái niệm | Nghĩa trong bài |
|---|---|
| Đơn hàng | Đối tượng gốc, có số tiền đã thanh toán làm giới hạn hoàn |
| Lần trả hàng hợp lệ | Sự kiện nghiệp vụ có mã yêu cầu riêng theo dữ kiện tình huống |
| Yêu cầu hoàn | Ý định hoàn một khoản tiền, được nhận diện bằng mã yêu cầu trong phạm vi đơn của bài |
| Lần nhận | Một lần hệ thống nhận nội dung; cùng yêu cầu có thể đến nhiều lần |
| Giao dịch hoàn | Bản ghi thao tác tài chính và kết quả; chỉ một lần ghi tiền ra cho cùng yêu cầu đã hoàn |
| Nội dung xung đột | Cùng mã nhưng dữ kiện khác; cần vận hành kiểm tra trước xử lý |
| Số dư có thể hoàn | Số tiền đã thanh toán trừ tổng tiền hoàn thành công trong tình huống |

Không dùng số tiền làm khóa nhận diện. Hai yêu cầu độc lập có thể cùng giá trị; cùng mã với giá trị khác là xung đột, không tự là một lần hoàn bổ sung.

Cũng không dùng `SUM(DISTINCT amount)` để loại trùng: nó loại các giá trị tiền giống nhau, không xác định cùng giao dịch. Đối soát phải theo đúng định danh và trạng thái.

## 5. Quy tắc và bất biến cần giữ

Đối với tình huống thực hành:

- Số tiền cần được kiểm tra là số nguyên dương trước khi dùng để xét xử lý. Các số trong bộ dữ liệu đều đáp ứng điều kiện này.
- Khách được hoàn tối đa số tiền đã thanh toán.
- Mỗi lần trả hợp lệ có một mã yêu cầu riêng.
- Gửi lại **cùng mã, cùng nội dung** trả lại kết quả đã ghi; không tạo thêm lần ghi tiền ra.
- **Cùng mã, khác nội dung** phải chuyển vận hành kiểm tra trước khi xử lý.
- Trong bài, giao dịch hợp lệ được xác nhận ngay; không cần tự thêm độ trễ hoặc khoản đang chờ vào phép tính mẫu.

Một bất biến tài chính dùng để kiểm tra là:

```text
Tổng tiền hoàn thành công ≤ Số tiền đã thanh toán
Số dư có thể hoàn = Số tiền đã thanh toán − Tổng hoàn thành công
Số dư có thể hoàn ≥ 0
```

Một bất biến nhận diện là: gửi lại cùng yêu cầu đã thành công không làm tăng tổng hoàn thành công hoặc tạo mã giao dịch mới cho lần hoàn đó.

### Thứ tự nhận diện ảnh hưởng kết quả

Khi đã có kết quả cho một mã, lần nhận lại cùng nội dung cần trả kết quả cũ. Không xử lý nó như mã mới rồi chỉ kiểm tra số dư. Với cùng mã nhưng nội dung khác, phải nhận diện xung đột; không sửa khoản thành công cũ hoặc coi phần chênh là một yêu cầu mới.

Thiết kế thực tế cần bảo đảm các điều kiện này ngay cả khi nhiều lần gửi đến gần nhau hoặc phản hồi thất lạc. Bài chưa quy định kiến trúc thực thi, nên yêu cầu nêu hành vi và bằng chứng, không tự chọn một cơ chế kỹ thuật như thể đã được giao.

## 6. Thực hành — Đơn hàng được hoàn tiền hai lần

*Tình huống giả lập hoan-tien. Dùng đề bài và dữ liệu trước khi xem phần tự đối chiếu.*

### Đề bài và dữ kiện

Đơn **DH-17** đã thanh toán **900.000 đồng** và giao thành công. Khách được hoàn tối đa số tiền đã thanh toán. Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng. Khi gửi lại cùng mã và cùng nội dung, hệ thống trả lại kết quả đã ghi. Nếu cùng mã nhưng nội dung khác, bộ phận vận hành phải kiểm tra trước khi xử lý. Trong bài này, các giao dịch hợp lệ được xác nhận ngay.

| Thứ tự nhận | Mã yêu cầu | Số tiền, đồng | Tình huống |
|---|---|---:|---|
| 1 | HT-01 | 300.000 | Trả mặt hàng thứ nhất |
| 2 | HT-02 | 200.000 | Trả mặt hàng thứ hai |
| 3 | HT-02 | 200.000 | Thiết bị gửi lại do mất phản hồi |
| 4 | HT-02 | 250.000 | Cùng mã, khác số tiền |
| 5 | HT-03 | 400.001 | Yêu cầu mới |

Bài không cung cấp mã giao dịch cụ thể. Khi mô tả lần gửi lại, hãy ghi “cùng mã giao dịch đã ghi cho HT-02”, không tự tạo một mã mới rồi coi đó là kết quả cũ.

### Nhiệm vụ

1. Vẽ vòng đời đơn từ đặt hàng đến hoàn tiền, có liên hệ trả hàng. Đánh dấu các giai đoạn trước trạng thái hiện tại là khung mô hình cần xác nhận, tránh tự thêm quy tắc chưa cho.
2. Ghi rõ trạng thái đơn, trạng thái từng giao dịch và số dư có thể hoàn sau mỗi dòng. Phân biệt trạng thái bản tin/yêu cầu xung đột với giao dịch đã thành công.
3. Viết hai user story có thể nghiệm thu riêng cho hoàn từng phần và gửi lại yêu cầu.
4. Truy vết quy tắc đến ca nghiệm thu, gồm cùng mã khác nội dung và yêu cầu vượt số dư.
5. Thử một yêu cầu mới đúng **400.000 đồng** để kiểm tra ranh giới chuyển sang hoàn toàn bộ. Đây là phép thử thêm, không thay dòng HT-03 đã cho hoặc sửa kết quả năm dòng.
6. Nếu phát hiện rủi ro hoàn trùng giữa sprint, chỉ ra phần bắt buộc xử lý trước phát hành và phần có thể để đợt sau.
7. Nêu cách đối soát và đo sau thay đổi; phân biệt chỉ số nhận yêu cầu với số giao dịch ghi tiền ra.

## 7. Tự đối chiếu: vòng đời và trạng thái

### 7.1. Khung vòng đời tổng thể

Có thể mô tả các giai đoạn như sau:

```text
Đặt hàng → Thanh toán thành công → Giao thành công
                                      ↓
                             Phát sinh trả hợp lệ
                                      ↓
                           Chưa hoàn → Hoàn một phần
                                             ↓
                                  Hoàn toàn bộ khi số dư = 0
```

Các chi tiết từ đặt, thanh toán đến giao trong bản tổng quan cần nguồn quy tắc riêng nếu dùng triển khai. Với DH-17, điểm bắt đầu có bằng chứng của bài là **đã thanh toán 900.000 đồng và giao thành công**. Mô hình không tự bổ sung quy tắc hủy, giao thất bại hoặc kiểm nhận hàng trả.

Vòng đời tài chính rút gọn, trong bối cảnh đơn đã giao:

```mermaid
stateDiagram-v2
    [*] --> ChuaHoan
    state "Chưa hoàn" as ChuaHoan
    state "Hoàn một phần" as HoanMotPhan
    state "Hoàn toàn bộ" as HoanToanBo
    ChuaHoan --> HoanMotPhan: Hoàn thành công, tổng hoàn nhỏ hơn 900.000
    ChuaHoan --> HoanToanBo: Hoàn thành công toàn bộ 900.000
    HoanMotPhan --> HoanMotPhan: Hoàn tiếp thành công, số dư còn dương
    HoanMotPhan --> HoanToanBo: Hoàn tiếp thành công, số dư bằng 0
```

Sơ đồ thể hiện chuyển trạng thái theo giao dịch thành công, không phải theo số lần nhận. Gửi lại cùng kết quả, xung đột chờ kiểm tra và bị từ chối không làm tăng tổng hoàn, nên không tạo chuyển trạng thái tài chính mới trong mẫu. Một đơn được hoàn toàn bộ không có nghĩa mọi công việc vận hành khác đã kết thúc; phạm vi của hình là kết quả hoàn tiền.

### 7.2. Bảng sau từng dòng

| Sau dòng | Kết quả lần nhận | Giao dịch của HT-01 | Giao dịch của HT-02 | HT-03 | Tổng hoàn thành công | Số dư có thể hoàn | Trạng thái tài chính đơn |
|---|---|---|---|---|---:|---:|---|
| Ban đầu | Đã thanh toán, giao thành công | Chưa có | Chưa có | Chưa có | 0 | 900.000 | Chưa hoàn |
| 1 | HT-01 hợp lệ, xác nhận ngay | Thành công 300.000 | Chưa có | Chưa có | 300.000 | 600.000 | Hoàn một phần |
| 2 | HT-02 hợp lệ, xác nhận ngay | Giữ thành công | Thành công 200.000 | Chưa có | 500.000 | 400.000 | Hoàn một phần |
| 3 | HT-02 cùng nội dung, trả kết quả cũ | Giữ thành công | Vẫn cùng giao dịch thành công 200.000 | Chưa có | 500.000 | 400.000 | Hoàn một phần |
| 4 | HT-02 khác số tiền, chuyển kiểm tra xung đột | Giữ thành công | Giao dịch gốc vẫn thành công 200.000; không ghi thêm | Chưa có | 500.000 | 400.000 | Hoàn một phần |
| 5 | HT-03 vượt số dư, bị từ chối | Giữ thành công | Giữ thành công | Yêu cầu bị từ chối; không có khoản hoàn thành công mới | 500.000 | 400.000 | Hoàn một phần |

Số dư sau năm dòng lần lượt là **600.000, 400.000, 400.000, 400.000 và 400.000 đồng**. Hai lần hoàn hợp lệ có tổng **500.000 đồng**. Lịch sử giao hàng vẫn là giao thành công; không đổi thành chưa giao khi có khoản hoàn.

Dòng 4 không sửa HT-02 đã ghi từ 200.000 thành 250.000, không ghi thêm 50.000 hoặc 250.000. Phần xung đột thuộc lần nhận có nội dung khác và cần vận hành kiểm tra; giao dịch gốc không mất kết quả.

Dòng 5 là từ chối vì vượt hạn mức, không phải lỗi kỹ thuật hoặc giao dịch thành công bị đổi trạng thái. Nếu hệ thống thật lưu bản ghi theo dõi từ chối, cần phân biệt nó với một giao dịch ghi tiền ra.

### 7.3. Ca biên bổ sung

Sau dòng 5, gửi một **mã yêu cầu mới chưa sử dụng** với số tiền đúng 400.000 đồng, trong điều kiện trả hợp lệ của phép thử. Khoản này được xác nhận ngay theo giả định bài, tổng hoàn thành công thành 900.000 đồng, số dư bằng 0 và trạng thái tài chính đơn chuyển **hoàn toàn bộ**.

Không dùng lại HT-02 hoặc sửa HT-03 thành 400.000 trong phép thử này. Đề yêu cầu một mã mới; dùng mã đã có với nội dung khác sẽ tạo câu hỏi xung đột, không kiểm tra đúng trường hợp yêu cầu mới tại ranh giới số dư.

## 8. Tự đối chiếu: hai user story có thể nghiệm thu riêng

### US-REFUND-PARTIAL — Hoàn từng phần theo số dư

> Là khách hàng có lần trả hàng hợp lệ, tôi muốn nhận khoản hoàn tương ứng trong số dư còn được hoàn của đơn, để được xử lý phần hàng trả mà không cần hoàn toàn bộ đơn.

Phạm vi story gồm kiểm tra khoản yêu cầu mới với số dư, ghi kết quả giao dịch hợp lệ và cập nhật trạng thái tài chính. Tính hợp lệ trả hàng được cung cấp trong tình huống; không tự thêm quy trình kiểm nhận kho vào story này.

Tiêu chí trọng yếu:

- Với DH-17 ban đầu, HT-01 thành công 300.000 đồng, số dư còn 600.000.
- Tiếp theo HT-02 thành công 200.000 đồng, tổng hoàn 500.000, số dư 400.000; đơn hoàn một phần.
- Với số dư 400.000, mã mới yêu cầu 400.001 bị từ chối vì vượt hạn mức; tổng và số dư giữ nguyên.
- Với số dư 400.000, mã mới hợp lệ yêu cầu đúng 400.000 thành công; số dư 0, đơn hoàn toàn bộ.

Story có thể kiểm thử phần quy tắc số dư riêng. Khi mở luồng cho khách, nó phải hoạt động cùng khả năng ngăn ghi tiền hai lần; tách story không làm điều kiện đó thành tùy chọn.

### US-REFUND-RETRY — Nhận lại kết quả của cùng yêu cầu

> Là khách hàng chưa nhận được phản hồi rõ về một yêu cầu hoàn, tôi muốn gửi lại cùng yêu cầu và nhận kết quả đã ghi, để biết kết quả mà không bị tạo thêm khoản hoàn.

Tiêu chí trọng yếu:

- Cho trước HT-02 đã hoàn 200.000 đồng, gửi lại cùng mã/nội dung trả cùng kết quả và cùng mã giao dịch đã ghi.
- Chỉ một lần ghi nhận tiền ra cho HT-02; tổng của DH-17 vẫn 500.000 và số dư 400.000 sau lần nhận lại.
- Cùng HT-02 nhưng số tiền 250.000 được chuyển vận hành kiểm tra xung đột trước xử lý; không tạo giao dịch mới và không sửa kết quả thành công cũ.
- Kết quả phải được đối soát bằng định danh và bằng chứng giao dịch, không chỉ bằng một thông báo “đã nhận”.

Hai story có mục tiêu và bộ tiêu chí riêng, nhưng có phụ thuộc về nhận diện yêu cầu và tính đúng của ghi tiền. Một bộ kiểm thử story không thay kiểm tra xuyên luồng với năm dòng của bài.

## 9. Truy vết quy tắc đến ca nghiệm thu

| Quy tắc | Ca kiểm tra | Bằng chứng chấp nhận |
|---|---|---|
| Yêu cầu hợp lệ hoàn trong số dư | Dòng 1–2 | Hai giao dịch thành công 300.000/200.000; tổng và số dư đúng |
| Cùng mã/nội dung dùng kết quả cũ | Dòng 3 | Cùng mã giao dịch HT-02 đã ghi; chỉ một lần tiền ra cho yêu cầu |
| Cùng mã/nội dung khác cần kiểm tra | Dòng 4 | Dấu vết xung đột và chuyển vận hành; không có ghi tiền mới/đổi khoản cũ |
| Không hoàn vượt tiền đã trả | Dòng 5 | Từ chối 400.001 khi còn 400.000; không thay số dư |
| Số dư bằng 0 là hoàn toàn bộ | Phép thử mã mới đúng 400.000 | Tổng 900.000, số dư 0, trạng thái tài chính đúng |

Một cách đối soát là nhóm các lần nhận theo mã đơn và mã yêu cầu, kiểm tra nội dung, rồi nối đúng quan hệ với giao dịch thành công duy nhất. Nếu nguồn lưu nhiều phiên bản trạng thái, phải xác định bản ghi phù hợp trước khi cộng. Không cộng trực tiếp tiền trên mọi dòng nhận.

Cũng cần kiểm tra phép nối không làm giao dịch HT-02 lặp theo các lần nhận. Có thêm dòng theo dõi xung đột không được làm tăng tổng hoàn thành công.

## 10. Rủi ro phát hiện giữa sprint: điều kiện trước phát hành

Nếu phát hiện cùng yêu cầu có thể ghi tiền ra hai lần, phải xử lý và kiểm chứng khả năng ngăn ghi lặp **trước khi mở luồng hoàn tiền cho khách hàng**. Không coi đây chỉ là một story cải tiến có thể để sau vì phần hoàn từng phần đã hoạt động ở ca thuận lợi.

Bằng chứng tối thiểu phải cho thấy ca HT-02 gửi lại cùng nội dung trả cùng kết quả/mã giao dịch và chỉ một lần tiền ra; ca cùng mã khác nội dung không tự xử lý tiếp; giới hạn số dư vẫn được giữ. Với triển khai thực tế, cần bổ sung những điều kiện làm rủi ro xuất hiện, chẳng hạn phản hồi thất lạc hoặc các lần gửi gần nhau, theo phạm vi kỹ thuật được xác nhận.

Có thể tách **tra cứu lịch sử** và **cảnh báo cho nhân viên** sang đợt sau nếu quyết định phạm vi cho phép và vẫn có cách vận hành phù hợp. Chúng không thay khả năng ngăn ghi tiền hai lần. Một cảnh báo xuất hiện sau khi đã trả tiền trùng không đáp ứng điều kiện bảo vệ này.

Khi điều chỉnh kế hoạch, BA cần nêu phần bị ảnh hưởng, phụ thuộc, ca phải kiểm tra lại và lựa chọn phát hành. Người có thẩm quyền quyết định kế hoạch theo cơ chế của nhóm; không ghi rủi ro đã được giải quyết chỉ vì đã có một công việc trong backlog.

## 11. Đo và theo dõi sau thay đổi

Có thể chuẩn bị các đại lượng theo mục đích:

| Đại lượng | Đơn vị và cách hiểu | Lưu ý |
|---|---|---|
| Lần nhận yêu cầu | Số dòng nhận có định danh lần nhận | Không tự là số yêu cầu hoặc giao dịch |
| Yêu cầu khác nhau | Số khóa yêu cầu trong phạm vi đơn/nguồn đã thống nhất | Cùng mã khác nội dung cần thể hiện xung đột, không gộp mất dấu vết |
| Giao dịch thành công | Giao dịch tài chính theo định danh/trạng thái phù hợp | Không đếm lặp do lịch sử hoặc phép nối |
| Trường hợp cùng mã ghi tiền hơn một lần | Đối soát theo quy tắc nhận diện và bằng chứng tiền ra | Cần điều tra từng sai lệch, không chỉ nhìn tỷ lệ tổng |
| Xung đột nội dung | Yêu cầu/lần nhận có xung đột theo định nghĩa | Phân biệt số lần nhận xung đột và số mã bị ảnh hưởng |
| Thời gian làm rõ trạng thái | Từ mốc cần biết đến mốc kết quả đúng được xác nhận theo định nghĩa | Bài chưa cho thời điểm, nên chưa tính được số mẫu |

Không tự đặt mục tiêu tỷ lệ hoặc thời gian từ bộ dữ liệu năm dòng. Các số dư và trạng thái kiểm chứng được trong bài; thời gian xử lý vận hành, mức phổ biến và tác động diện rộng cần dữ liệu khác.

Đối với rủi ro hoàn trùng, không dùng một tỷ lệ thấp để cho phép ca cụ thể ghi tiền hai lần. Nếu ca kiểm tra lọt sai, sửa quy tắc/hành vi và chạy lại chính ca đó cùng phần bị ảnh hưởng.

## 12. Tự chấm và rà soát mô hình

Mỗi tiêu chí cho **0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng, 2 điểm nếu kiểm tra lại được**. Với tiêu chí chưa tối đa, ghi một điểm cần sửa cụ thể.

| Tiêu chí | Bằng chứng cần tìm |
|---|---|
| 1. Đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | Mục tiêu khách hàng, vai trò vận hành kiểm tra xung đột, ranh giới trạng thái/hoàn và quyết định phát hành |
| 2. Quy tắc và mô hình nhất quán, gồm biên | Bảng sau năm dòng, số dư đúng, trạng thái từng đối tượng và ca đúng 400.000 |
| 3. Truy vết yêu cầu đến nghiệm thu và bằng chứng | Hai story liên kết dòng 1–5/ca biên, cùng mã giao dịch và đối soát chỉ một lần tiền ra |
| 4. Giải thích lựa chọn, rủi ro và cách đo | Tách phần có thể hoãn, bảo vệ ngăn ghi lặp trước mở luồng và kế hoạch dữ liệu sau thay đổi |

Tổng điểm cao không bù cho lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền. Trong bài này, phải sửa mọi quy tắc để lọt hoàn trùng và chạy lại đúng ca liên quan. Không thay điều kiện đạt bằng một nhận xét chung rằng đa số trường hợp đã đúng.

Trước khi bàn giao, kiểm tra:

- Mỗi trạng thái có đối tượng và nghĩa rõ không?
- Đã phân biệt giao hàng, trả hàng và tài chính chưa?
- Lần nhận, yêu cầu và giao dịch có giữ đúng định danh không?
- Gửi lại có dùng cùng kết quả/mã giao dịch và không tăng tiền không?
- Xung đột có giữ nguyên giao dịch cũ, chờ kiểm tra trước xử lý không?
- Vượt số dư có bị từ chối, đúng số dư có chuyển hoàn toàn bộ không?
- Các bước trước trạng thái đã cho và ngoại lệ chưa có quy tắc có được đánh dấu chưa xác nhận không?
- Bằng chứng có kiểm tra kết quả tiền ra thay vì chỉ giao diện không?

Vòng đời dùng được cho biết đối tượng đang ở đâu, sự kiện nào làm nó thay đổi và điều gì phải giữ nguyên. Khi đi qua từng lần nhận cùng số dư và giao dịch, BA có thể phát hiện mâu thuẫn sớm và chuyển mô hình thành story, đặc tả cùng ca nghiệm thu đủ rõ để bảo vệ kết quả nghiệp vụ.