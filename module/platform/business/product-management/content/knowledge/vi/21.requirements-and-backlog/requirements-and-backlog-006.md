# Chia nhỏ công việc theo lát cắt tạo giá trị có thể phát hành

> **Trọng tâm bài học:** Chia một mục backlog lớn thành các khả năng nhỏ nhưng đủ để người dùng hoàn thành một việc và nhóm quan sát được kết quả. **Nguyên tắc cốt lõi:** Thu hẹp đối tượng, tình huống hoặc quy tắc trước khi cắt mất đường đi xuyên suốt; không đổi tính đúng đắn, an toàn và khả năng phát hành lấy số lượng mục đã hoàn thành.

## Mục tiêu học tập

- Phân biệt lát cắt sản phẩm với tác vụ kỹ thuật, spike và thử nghiệm khám phá qua đầu ra có thể kiểm chứng.
- Phân rã một epic theo ít nhất hai chiều phạm vi mà mỗi lát vẫn đem lại kết quả sử dụng riêng.
- Viết phạm vi và tiêu chí chấp nhận cho một lát cắt, gồm luồng thuận lợi, lỗi và quyền truy cập.
- Kiểm tra phụ thuộc, điều kiện hoàn tất và phương án dừng trước khi quyết định phát hành giới hạn.
- Chọn phép đo và diễn giải dữ liệu sau phát hành để điều chỉnh thứ tự backlog, thay vì mặc định làm hết phần mở rộng.

Một backlog có nhiều mục nhỏ chưa chắc giúp sản phẩm đến tay người dùng sớm hơn. Nếu nhóm hoàn thành cơ sở dữ liệu trong tuần đầu, API trong tuần thứ hai và giao diện trong tuần thứ ba, người dùng vẫn phải chờ cả ba phần mới giải quyết được việc của mình. Ngược lại, một phiên bản giới hạn đúng đối tượng và tình huống có thể đem lại kết quả hữu ích ngay, dù chưa bao phủ mọi nhu cầu.

Trong quản lý sản phẩm, chia nhỏ theo lát cắt giá trị là cách biến một ý tưởng lớn thành các thay đổi có thể sử dụng, kiểm chứng và phát hành từng bước. Việc này nối đặc tả với quyết định ưu tiên: nhóm xác định vấn đề nào cần giải quyết trước, bảo vệ chất lượng tối thiểu, quan sát kết quả rồi mới đầu tư cho phần mở rộng.

## 1. Hiểu đúng “lát cắt tạo giá trị”

Một **lát cắt tạo giá trị** là phần phạm vi đủ nhỏ để triển khai và kiểm tra riêng, đồng thời đủ trọn vẹn để một nhóm người dùng xác định đạt được một kết quả có ý nghĩa trong một bối cảnh cụ thể.

Có thể diễn đạt một lát cắt bằng câu:

> Với [nhóm người dùng] trong [tình huống], sau thay đổi này họ có thể [hoàn thành việc gì], nhờ đó [lợi ích quan sát được].

Ví dụ: “Nhân viên tại cơ sở A có thể tự đăng ký một buổi đào tạo nội bộ còn chỗ và xem lại xác nhận, thay vì gửi tin nhắn nhờ điều phối viên giữ chỗ.” Người dùng đạt được kết quả giữ chỗ. Các lớp giao diện, xử lý nghiệp vụ và lưu trữ cùng tham gia để tạo kết quả đó.

### Bốn điều kiện cần kiểm tra

1. **Có người hưởng lợi rõ ràng:** không chỉ là “hệ thống” hoặc “đội phát triển”.
2. **Có kết quả khép kín trong phạm vi đã chọn:** người dùng không gặp một nút bấm dẫn tới chức năng chưa tồn tại.
3. **Có thể xác nhận đúng hoặc sai:** thông qua tiêu chí chấp nhận, thử nghiệm sử dụng hoặc dữ liệu vận hành.
4. **Có thể đưa đến đối tượng dự kiến một cách an toàn:** đã có điều kiện vận hành, hỗ trợ và kiểm soát cần thiết.

“Có thể phát hành” không đồng nghĩa với “phải mở cho mọi người ngay”. Một lát cắt có thể sẵn sàng để mở cho một nhóm thí điểm đã biết, nhưng chưa dành cho toàn bộ khách hàng. Đối tượng và điều kiện mở phải được ghi rõ; không dùng nhãn “thí điểm” để bỏ qua các yêu cầu bắt buộc về bảo mật, quyền riêng tư hoặc tính đúng đắn của nghiệp vụ.

### Giá trị không chỉ là doanh thu

Giá trị có thể là giảm thời gian hoàn thành việc, giảm lỗi, tăng độ tin cậy của quyết định hoặc giảm một công việc thủ công. Một lát cắt cũng có thể giúp kiểm chứng giả thuyết sản phẩm. Tuy nhiên, cần phân biệt:

| Loại công việc | Đầu ra | Cách đánh giá phù hợp |
| --- | --- | --- |
| Lát cắt sản phẩm | Một kết quả có thể sử dụng bởi đối tượng đã chọn | Mức hoàn thành việc và tác động tới kết quả sản phẩm |
| Công việc hỗ trợ kỹ thuật | Năng lực cần cho các lát cắt, như chuyển đổi dữ liệu | Điều kiện kỹ thuật đã đáp ứng, rủi ro hoặc phụ thuộc đã giảm |
| Thăm dò kỹ thuật, thường gọi là spike | Bằng chứng để quyết định cách làm hoặc tính khả thi | Câu hỏi đã được trả lời trong giới hạn thời gian |
| Thử nghiệm khám phá | Bằng chứng về nhu cầu hoặc hành vi | Độ tin cậy của học hỏi và quyết định có thể đưa ra |

Các loại công việc này đều có thể cần thiết. Không nên đổi tên một tác vụ kỹ thuật thành “giá trị người dùng” để làm đẹp backlog. Một bản mẫu chỉ dùng để nghiên cứu cũng không tự nhiên trở thành phần mềm sẵn sàng phát hành.

## 2. Cắt ngang kỹ thuật và cắt dọc giá trị

Giả sử nhóm muốn làm khả năng đăng ký đào tạo nội bộ.

### Cách chia theo lớp kỹ thuật

```text
Tạo bảng đăng ký
        ↓
Viết API đăng ký
        ↓
Xây màn hình đăng ký
        ↓
Kết nối và kiểm thử toàn bộ
        ↓
Nhân viên mới có thể giữ chỗ
```

Từng mục có thể nhỏ về khối lượng, nhưng riêng từng mục chưa tạo ra kết quả sử dụng. Nếu kiểm tra tích hợp bị dồn cuối, nhóm còn phát hiện muộn những hiểu nhầm như “hết chỗ có được đưa vào hàng đợi không?” hoặc “đã đăng ký rồi thì bấm lại sẽ xảy ra chuyện gì?”.

### Cách chia theo lát cắt dọc

```text
Lát cắt A: Tự đăng ký buổi còn chỗ và xem xác nhận
           [giao diện + quy tắc + dữ liệu + kiểm tra + vận hành]

Lát cắt B: Tự hủy đăng ký trong điều kiện được phép
           [giao diện + quy tắc + dữ liệu + kiểm tra + vận hành]

Lát cắt C: Nhận chỗ từ danh sách chờ khi buổi đã đầy
           [giao diện + quy tắc + dữ liệu + kiểm tra + vận hành]
```

Mỗi lát cắt tạo ra một khả năng mới có ý nghĩa. Sau A, nhóm có thể quan sát liệu nhân viên có tự đăng ký được không. Sau B, có thể quan sát lượng yêu cầu hỗ trợ hủy có giảm không. C chỉ đáng ưu tiên nếu tình trạng hết chỗ thực sự là vấn đề cần giải quyết.

Các tác vụ kỹ thuật vẫn tồn tại dưới mỗi lát cắt. Điểm khác biệt là nhóm ưu tiên và nghiệm thu theo kết quả, thay vì coi việc hoàn thành một lớp kỹ thuật là đã giao xong một phần giá trị tương ứng.

## 3. Bắt đầu bằng kết quả, không bắt đầu bằng danh sách màn hình

Trước khi tách một mục lớn, người quản lý sản phẩm cần làm rõ năm câu hỏi:

- Ai đang gặp khó khăn?
- Họ muốn hoàn thành việc gì, trong hoàn cảnh nào?
- Cách làm hiện tại vướng ở đâu?
- Kết quả nào đủ hữu ích để họ dùng một phiên bản giới hạn?
- Những ràng buộc nào không được phép giảm khi thu hẹp phạm vi?

Ví dụ, “làm cổng đào tạo hiện đại” quá rộng để chia hợp lý. Một mô tả tốt hơn là:

> Nhân viên mất công nhắn tin qua lại để biết mình đã được giữ chỗ hay chưa. Cần giúp họ tự đăng ký một buổi còn chỗ và thấy trạng thái đáng tin cậy, đồng thời điều phối viên không phải nhập lại yêu cầu.

Mục tiêu này ưu tiên sự rõ ràng của trạng thái đăng ký. Chưa có lý do để đưa chứng chỉ, đánh giá giảng viên, gợi ý khóa học hoặc trò chuyện vào cùng đợt đầu.

### Phân biệt kết quả và giải pháp được giả định

“Thêm lịch dạng tháng” là một phương án giải pháp. “Tìm được buổi phù hợp với thời gian rảnh” mới là kết quả. Nếu chỉ có vài buổi trong tháng, một danh sách sắp theo ngày có thể đã đủ hữu ích. Bắt đầu từ kết quả giúp nhóm tìm lát cắt nhỏ mà vẫn đúng nhu cầu.

Khi có giả thuyết chưa được kiểm chứng, ghi rõ nó. Chẳng hạn: “Giả định nhân viên có thể chọn buổi từ danh sách ngày giờ, chưa cần đồng bộ lịch cá nhân.” Đây là điều cần quan sát, không phải một sự thật đã được xác nhận.

## 4. Quy trình chia nhỏ một mục backlog lớn

### Bước 1: Vẽ hành trình ở mức vừa đủ

Ghi lại các bước chính để người dùng đạt kết quả. Với đăng ký đào tạo:

```mermaid
flowchart TD
    A["Biết các buổi đang mở"] --> B["Chọn buổi phù hợp"]
    B --> C["Xem điều kiện và số chỗ"]
    C --> D["Yêu cầu đăng ký"]
    D --> E{"Đã xác định kết quả?"}
    E -->|Thành công| F["Xem xác nhận đã lưu"]
    F --> G["Xem lại đăng ký của mình"]
    E -->|Hết chỗ hoặc không hợp lệ| H["Biết lý do và chọn buổi khác"]
    H --> B
    E -->|Chưa nhận phản hồi| I["Kiểm tra trạng thái trước khi thử lại"]
    I --> E
```

Nhánh kiểm tra trạng thái không hứa rằng cứ thử lại là thành công. Nó yêu cầu làm rõ kết quả đã lưu trước khi xác nhận hoặc gửi lại an toàn, để gián đoạn kết nối không biến thành hai đăng ký.

Không biến mỗi bước thành một đợt phát hành riêng một cách máy móc. Chỉ phát hành “xem các buổi đang mở” khi người dùng cần giữ chỗ vẫn có thể buộc họ quay lại quy trình nhắn tin cũ. Cần hỏi liệu chỉ xem lịch có một giá trị độc lập thật sự hay không, và có phù hợp mục tiêu hiện tại không.

### Bước 2: Chọn một đường đi đơn giản nhưng dùng được

Chọn một nhóm người dùng, một loại dữ liệu và một tình huống đủ hẹp để hoàn thành hành trình. Ví dụ: nhân viên đã có tài khoản, tại một cơ sở, đăng ký các buổi miễn phí còn chỗ và không có điều kiện tiên quyết.

Đường đi đơn giản vẫn cần xử lý những tình huống làm sai kết quả cốt lõi. Chỗ vừa hết, mất kết nối sau khi gửi yêu cầu hoặc gửi lặp không phải chi tiết trang trí nếu chúng khiến người dùng hiểu sai việc mình đã có chỗ hay chưa.

### Bước 3: Đặt ranh giới “có” và “chưa có”

Ghi cả phạm vi được hỗ trợ lẫn phần chưa hỗ trợ. Với phần chưa có, chỉ ra cách người dùng tiếp tục công việc, nếu cần. Nếu chưa có tự hủy, phải xác nhận một kênh hủy hiện hữu còn hoạt động và được hiển thị rõ. Nếu không có cách thay thế chấp nhận được, tự hủy có thể phải nằm trong lát cắt đầu.

### Bước 4: Kiểm tra đường đi xuyên suốt

Một người dùng thật trong nhóm đã chọn có thể đi từ nhu cầu đến kết quả mà không cần một thành phần “sẽ làm sau” hay không? Dữ liệu có thật không? Quyền truy cập đã đúng chưa? Có ai tiếp nhận khi thao tác lỗi không?

Nếu câu trả lời là chưa, lát cắt đang thiếu phần khép kín hoặc có phụ thuộc chưa được giải quyết.

### Bước 5: Viết tiêu chí chấp nhận và cách quan sát

Tiêu chí chấp nhận mô tả hành vi cần đúng. Chỉ số giúp đánh giá liệu hành vi đó có giải quyết vấn đề. Hai phần liên quan nhưng không thay thế nhau: một tính năng vượt qua toàn bộ ca kiểm thử vẫn có thể không được người dùng sử dụng.

### Bước 6: Ước lượng cùng nhóm thực hiện

Sau khi hiểu phạm vi, nhóm mới đánh giá độ lớn, điểm chưa biết và phụ thuộc. Nếu còn quá lớn để thực hiện và kiểm tra trong nhịp làm việc đã chọn, tiếp tục thu hẹp bằng một chiều sản phẩm phù hợp. Không có một số ngày hoặc số điểm cố định bảo đảm một mục là lát cắt tốt.

### Bước 7: Xếp thứ tự theo giá trị và rủi ro

Ưu tiên lát cắt vừa hữu ích vừa giúp giảm một điều chưa chắc quan trọng. Đôi khi nên chọn một tình huống khó về tính đúng đắn ngay từ đầu để kiểm tra khả thi, thay vì liên tục làm các phần dễ nhưng không chạm rủi ro chính.

## 5. Những chiều chia nhỏ thường dùng

Không có một cách chia đúng cho mọi sản phẩm. Có thể phối hợp các chiều sau, nhưng mỗi lần giới hạn đều phải được kiểm tra lại bằng kết quả sử dụng.

| Chiều chia | Ví dụ lát cắt đầu | Phần mở rộng sau | Điều cần cảnh giác |
| --- | --- | --- | --- |
| Nhóm người dùng | Nhân viên tại một cơ sở đã có tài khoản | Nhiều cơ sở hoặc khách bên ngoài | Không chọn nhóm dễ tiếp cận nhưng không có nhu cầu cần kiểm chứng |
| Loại trường hợp | Buổi miễn phí, không có điều kiện tiên quyết | Buổi có điều kiện hoặc phê duyệt | Không để trường hợp chưa hỗ trợ lọt vào luồng đang mở |
| Mức độ phức tạp của quy tắc | Đăng ký trực tiếp khi còn chỗ | Hàng đợi, ưu tiên, đổi buổi | Quy tắc đơn giản vẫn phải đúng về sức chứa và đăng ký trùng |
| Kênh sử dụng | Giao diện web thích ứng cho nhóm thí điểm | Tích hợp lịch cá nhân hoặc ứng dụng riêng | Chỉ chọn kênh đầu nếu đối tượng thực sự dùng được |
| Khả năng trong hành trình | Đăng ký và xem xác nhận | Tự hủy, đổi lịch, nhắc lịch | Mỗi phần phải có kết quả riêng; không cắt giữa một thao tác chưa hoàn tất |
| Quy mô triển khai | Một đơn vị và lượng truy cập đã dự kiến | Mở rộng theo năng lực đã kiểm tra | Không hạ mức an toàn hoặc làm dữ liệu mất chính xác để đạt giới hạn nhỏ |
| Tự động hóa | Điều phối viên nhập buổi qua công cụ hiện có | Tự động đồng bộ lịch từ hệ thống khác | Việc thủ công phải có chủ sở hữu, năng lực và điều kiện dừng |

### Chia theo thao tác không phải lúc nào cũng tốt

Với quản lý tài liệu, “xem tài liệu đã công bố” có thể tự tạo giá trị trước khi có sửa tài liệu. Nhưng “tạo đơn đặt hàng” mà không thể gửi đơn hoặc biết đơn đã được tiếp nhận có thể chưa giải quyết nhu cầu mua hàng. Không áp dụng máy móc cách tách tạo, đọc, sửa, xóa mà bỏ qua công việc của người dùng.

### Chia theo quy tắc phải giữ tính nhất quán

Có thể chỉ hỗ trợ một loại biểu phí trong đợt đầu nếu giới hạn đó rõ ràng và hợp lệ. Không thể tính tiền sai cho các trường hợp ngoài phạm vi rồi ghi rằng sẽ sửa trong lát cắt sau. Trường hợp chưa hỗ trợ cần bị chặn hoặc được chuyển sang một luồng thay thế hợp lệ trước khi phát sinh cam kết.

### Công việc thủ công phía sau có thể chấp nhận được

Một phần quy trình được vận hành thủ công vẫn có thể tạo giá trị nếu trải nghiệm đã hứa được thực hiện đầy đủ. Tuy nhiên, nhóm cần biết:

- Ai chịu trách nhiệm và khối lượng tối đa họ xử lý được?
- Người dùng được thông báo điều gì về thời gian hoặc cách xử lý?
- Sai sót được phát hiện và sửa như thế nào?
- Khi nào tải vận hành vượt ngưỡng và phải dừng mở rộng?
- Dữ liệu nhạy cảm được bảo vệ như thế nào trong bước thủ công?

Không dùng cách làm thủ công để che giấu một luồng chưa hoạt động hoặc một lời hứa chưa có người thực hiện.

## 6. Sản phẩm mẫu: từ epic đến các lát cắt có thể phát hành

### Bối cảnh giả định

Các dữ kiện dưới đây là tình huống học tập, không phải số liệu nghiên cứu thực tế.

Một doanh nghiệp có cổng nội bộ với tài khoản đăng nhập sẵn. Điều phối viên đã có công cụ tạo buổi đào tạo, quản lý sức chứa và ghi nhận hủy đăng ký. Nhân viên hiện phải nhắn tin để nhờ giữ chỗ. Nhóm sản phẩm muốn thử khả năng đăng ký tự phục vụ tại cơ sở A trước khi mở rộng.

Các buổi trong thí điểm đều miễn phí, không có điều kiện tiên quyết và dùng cùng một quy tắc đăng ký. Kênh hỗ trợ hủy hiện có vẫn hoạt động, có người phụ trách và đáp ứng nhu cầu của quy mô thí điểm. Đây là điều kiện của ví dụ; nếu điều kiện đó không đúng, cần xem lại phạm vi lát cắt đầu.

**Epic ban đầu:** “Quản lý toàn bộ trải nghiệm đào tạo: tìm kiếm, đăng ký, hủy, danh sách chờ, nhắc lịch, điểm danh và báo cáo.”

**Kết quả ưu tiên:** nhân viên biết chắc mình đã có chỗ mà không cần nhắn tin qua lại.

### Các lát cắt đề xuất

| Mã | Khả năng có thể phát hành | Kết quả tạo ra | Phạm vi giới hạn và phụ thuộc |
| --- | --- | --- | --- |
| LC-1 | Tự đăng ký buổi còn chỗ, xem xác nhận và danh sách đăng ký của mình | Nhân viên tự giữ chỗ và kiểm tra lại được | Chỉ cơ sở A, buổi miễn phí không điều kiện; dùng danh mục và công cụ hủy sẵn có |
| LC-2 | Tự hủy đăng ký trước hạn và thấy trạng thái sau hủy | Nhân viên chủ động trả chỗ; điều phối viên giảm xử lý thủ công | Cần quy tắc hạn hủy rõ ràng; chỗ trống phải cập nhật nhất quán |
| LC-3 | Vào danh sách chờ và có cơ chế nhận chỗ khi có chỗ trống | Nhân viên có cơ hội tham gia buổi đã đầy | Cần chốt quy tắc thứ tự, thời hạn nhận chỗ và xử lý bỏ qua |
| LC-4 | Nhận nhắc lịch theo lựa chọn đã được xác nhận | Nhân viên ít quên buổi đã đăng ký | Cần kênh liên lạc hợp lệ, quản lý lựa chọn và quan sát gửi thất bại |

Đây là một phương án phân rã, không phải lộ trình đã cam kết. Nếu quan sát sau LC-1 cho thấy ít buổi bị đầy nhưng tỷ lệ vắng cao, LC-4 có thể đứng trước LC-3. Nếu hủy thủ công quá tải, LC-2 có thể trở thành điều kiện để tiếp tục mở thí điểm.

### Đặc tả ngắn cho LC-1

**Đối tượng:** nhân viên có tài khoản hợp lệ thuộc nhóm thí điểm tại cơ sở A.

**Nhu cầu:** giữ chỗ ở một buổi đang mở mà không cần nhờ điều phối viên nhập hộ.

**Giá trị:** biết trạng thái đăng ký đáng tin cậy và có thể xem lại khi cần.

**Trong phạm vi:**

- Xem các buổi thuộc phạm vi thí điểm với ngày giờ, địa điểm, trạng thái mở đăng ký và tình trạng chỗ.
- Xem thông tin cần thiết để quyết định tham gia.
- Đăng ký một buổi khi đáp ứng các điều kiện đã nêu.
- Nhận xác nhận gắn với đăng ký đã được lưu, không chỉ với việc đã bấm nút.
- Xem lại các đăng ký của chính mình và cách liên hệ để hủy theo quy trình hiện hữu.
- Thấy thông báo rõ khi đăng ký không thành công hoặc kết quả chưa xác định.

**Chưa hỗ trợ:** đăng ký hộ, danh sách chờ, đổi buổi, tích hợp lịch cá nhân và nhắc lịch tự động. Các buổi ngoài phạm vi thí điểm không được đưa vào luồng đăng ký này.

**Ràng buộc giữ nguyên:** giới hạn sức chứa, phân quyền theo người dùng, bảo vệ dữ liệu cá nhân, khả năng tiếp cận phù hợp với người dùng dự kiến và tính nhất quán giữa xác nhận hiển thị với trạng thái lưu trữ.

### Tiêu chí chấp nhận mẫu

```text
Tình huống 1: Đăng ký thành công
Với nhân viên hợp lệ thuộc nhóm thí điểm,
và một buổi còn chỗ, còn mở đăng ký, chưa có đăng ký của người đó,
khi yêu cầu đăng ký được xử lý thành công,
thì hệ thống lưu đúng một đăng ký đang hiệu lực,
hiển thị xác nhận và cho phép người đó xem lại đăng ký sau khi tải lại trang.

Tình huống 2: Chỗ cuối cùng
Với một buổi chỉ còn một chỗ,
khi hai nhân viên khác nhau cùng yêu cầu đăng ký,
thì không được có hai đăng ký mới đang hiệu lực vượt sức chứa;
người không nhận được chỗ được biết là chưa đăng ký thành công.

Tình huống 3: Gửi lặp
Với một nhân viên đã đăng ký thành công,
khi họ gửi lại yêu cầu cho cùng buổi,
thì không tạo thêm đăng ký và không trừ thêm chỗ;
người đó thấy trạng thái đăng ký hiện có.

Tình huống 4: Chưa biết kết quả do gián đoạn kết nối
Khi người dùng chưa nhận được phản hồi của yêu cầu đã gửi,
thì giao diện không khẳng định đã thành công hoặc chắc chắn thất bại;
người dùng có cách kiểm tra trạng thái và thử lại mà không tạo đăng ký trùng.

Tình huống 5: Quyền xem đăng ký
Với một nhân viên không có quyền quản trị,
khi họ truy cập danh sách đăng ký,
thì họ chỉ xem được đăng ký của chính mình;
việc đổi tham số truy cập không được làm lộ đăng ký của người khác.
```

Các tiêu chí này bảo vệ kết quả cốt lõi. Chúng không ép nhóm kỹ thuật chọn một thiết kế cơ sở dữ liệu hay giao thức cụ thể. Cách thực hiện và các ca kiểm thử chi tiết cần được nhóm phát triển bổ sung theo kiến trúc thực tế.

### Vì sao chọn thiết kế phạm vi này?

1. **Giữ cả đăng ký và xem lại trong LC-1:** vấn đề cần giải quyết là không chắc mình có chỗ. Chỉ xây nút gửi yêu cầu sẽ bỏ dở kết quả đó; xác nhận phải dựa trên trạng thái đã lưu và vẫn kiểm tra lại được sau tải trang.
2. **Giới hạn cơ sở và loại buổi:** một cơ sở, miễn phí và không có điều kiện tiên quyết giúp giảm biến thể quy tắc mà vẫn giữ nguyên hành trình thật. LC-1 phải chặn buổi và người ngoài phạm vi, không âm thầm xử lý bằng quy tắc không phù hợp.
3. **Hoãn tự hủy nhưng giữ đường hủy hiện hữu:** điều kiện đã cho là có người xử lý và đủ năng lực cho thí điểm. Nếu kênh này quá tải hoặc không hoạt động, phải đưa tự hủy vào trước, giảm quy mô mở hoặc dừng mở rộng; không coi người dùng đã bị kẹt là chấp nhận được.

**Tự nghiệm thu đầu-cuối bằng dữ kiện giả định:** buổi DT-A-01 có sức chứa 20 và đã có 19 đăng ký hiệu lực. Hai nhân viên hợp lệ gửi yêu cầu chỗ cuối; kết quả phải chỉ có tổng cộng 20 đăng ký hiệu lực, một người thấy xác nhận đã lưu và người còn lại thấy không giữ được chỗ. Người đã có chỗ gửi lại hoặc tải lại vẫn chỉ thấy một đăng ký của mình. Nếu phản hồi bị mất, họ thấy trạng thái chưa xác định và có cách tra cứu, không bị buộc tạo một đăng ký mới. Cặp phạm vi cùng năm tiêu chí ở trên là sản phẩm đặc tả để nhóm phát triển và kiểm thử sử dụng, chưa phải bằng chứng tính năng đã triển khai.

### Tách tác vụ kỹ thuật bên trong LC-1

| Tác vụ có thể cần | Vai trò trong lát cắt |
| --- | --- |
| Thiết kế trạng thái buổi và đăng ký | Làm rõ quy tắc và trạng thái được hiển thị |
| Xử lý lưu đăng ký, chống trùng và kiểm soát sức chứa | Bảo đảm kết quả giữ chỗ đúng |
| Xây danh sách, chi tiết buổi và xác nhận | Cho phép hoàn thành hành trình |
| Kiểm tra quyền truy cập và tình huống lỗi | Bảo vệ dữ liệu và tránh xác nhận sai |
| Bổ sung quan sát vận hành, hướng dẫn hỗ trợ | Phát hiện vấn đề và phục vụ nhóm thí điểm |

Những tác vụ này có thể được phân công song song. Nhưng LC-1 chỉ được nghiệm thu là một khả năng dùng được khi đường đi xuyên suốt đạt điều kiện đã thống nhất. Hoàn thành phần giao diện với dữ liệu giả không đồng nghĩa LC-1 đã xong.

## 7. Độc lập để phát hành, không nhất thiết không có phụ thuộc

Một lát cắt có thể dùng đăng nhập, danh mục hoặc hạ tầng có sẵn. “Độc lập” nên được hiểu ở mức có thể quyết định phát hành và sử dụng riêng trong phạm vi đã chọn, thay vì buộc phải xây lại mọi thành phần từ đầu.

Để quản lý phụ thuộc, ghi rõ:

- **Thứ đã tồn tại:** có thể sử dụng ngay và ai xác nhận khả năng dùng.
- **Điều kiện phải có trước:** nếu chưa hoàn tất thì chưa thể phát hành.
- **Phần có thể thay thế tạm thời:** điều kiện vận hành và giới hạn của cách thay thế.
- **Phần không cần thiết cho kết quả hiện tại:** để ngoài phạm vi.

Ví dụ, nếu hệ thống cũ chưa có cách cập nhật sức chứa an toàn, đây là phụ thuộc bắt buộc của LC-1. Không thể phát hành phần đăng ký thật rồi hẹn sửa tình trạng vượt chỗ sau. Nhóm có thể đưa công việc hỗ trợ vào cùng kế hoạch hoặc hoàn thành nó trước, nhưng phải thể hiện rõ liên hệ với lát cắt sử dụng.

Nếu một câu hỏi kỹ thuật chưa rõ khiến mọi ước lượng thiếu cơ sở, tạo một spike có câu hỏi cụ thể, giới hạn thời gian và đầu ra ra quyết định. Ví dụ: “Cơ chế hiện tại có bảo đảm hai yêu cầu đồng thời không cùng nhận chỗ cuối không? Cần thay đổi tối thiểu nào?” Kết quả spike giúp định hình lát cắt; bản thân spike chưa giao khả năng đăng ký cho nhân viên.

## 8. Giữ chất lượng khi giảm phạm vi

Thu hẹp phạm vi là giảm số đối tượng, trường hợp hoặc khả năng được hỗ trợ. Không nên giảm những điều kiện cần để kết quả đã hứa là đúng và an toàn.

| Có thể cân nhắc để sau | Không được tùy tiện đẩy sang sau |
| --- | --- |
| Bộ lọc nâng cao khi danh sách còn ít | Người dùng biết yêu cầu đăng ký có thành công hay không |
| Đồng bộ lịch cá nhân | Không vượt sức chứa đã cam kết |
| Gợi ý buổi phù hợp | Không xem được dữ liệu riêng của người khác |
| Tùy biến giao diện sâu | Luồng cốt lõi dùng được bởi đối tượng thí điểm, kể cả nhu cầu tiếp cận đã biết |
| Hỗ trợ nhiều cơ sở | Chặn đúng người và buổi nằm ngoài phạm vi được mở |

Không có một danh sách chất lượng tối thiểu giống nhau cho mọi sản phẩm. Với sản phẩm có thanh toán, sức khỏe hoặc quyết định có hậu quả lớn, các ràng buộc bắt buộc khác sẽ thay đổi ranh giới của lát cắt. Người quản lý sản phẩm cần làm rõ ràng buộc với nhóm có chuyên môn, thay vì tự coi chúng là phần cải tiến về sau.

### Điều kiện hoàn tất khác với tiêu chí chấp nhận

- **Tiêu chí chấp nhận** nói riêng về hành vi của một lát cắt, như không tạo đăng ký trùng.
- **Điều kiện hoàn tất dùng chung** nói về chuẩn phải đạt cho các công việc của nhóm, như kiểm tra cần thiết đã qua, quan sát lỗi đã có và hướng dẫn vận hành đã cập nhật khi liên quan.
- **Điều kiện phát hành** bổ sung bối cảnh mở cho người dùng, như nhóm thí điểm đã được xác định và kênh hỗ trợ đang sẵn sàng.

Một mục đạt tiêu chí hành vi nhưng chưa có điều kiện vận hành có thể chưa sẵn sàng phát hành. Ngược lại, việc đã đưa mã lên môi trường thật nhưng còn tắt với người dùng cũng chưa chứng minh giá trị đã được sử dụng.

## 9. Nối lát cắt với ưu tiên, lộ trình và đo lường

### Không xếp ưu tiên chỉ theo độ dễ

Có thể xem xét từng lát cắt bằng bốn câu hỏi:

1. Kết quả này quan trọng đến mức nào với mục tiêu hiện tại?
2. Có bao nhiêu người trong nhóm mục tiêu gặp tình huống đó và mức đau lớn đến đâu?
3. Làm nó giúp giảm điều chưa chắc nào trước khi đầu tư thêm?
4. Chi phí, phụ thuộc và rủi ro vận hành là gì?

Lát cắt dễ nhất chưa chắc nên đứng đầu. Ví dụ, thêm bộ lọc chủ đề có thể dễ, nhưng nếu vấn đề chính là không biết mình đã có chỗ thì nó không xử lý nút thắt ưu tiên.

### Thể hiện lộ trình theo kết quả

Thay vì chỉ viết “tháng tới xong API, tháng sau xong giao diện”, có thể diễn đạt:

- Bước đầu: nhóm thí điểm tự đăng ký được và xác nhận đáng tin cậy.
- Bước tiếp: giảm nhu cầu điều phối viên xử lý hủy thủ công nếu dữ liệu cho thấy đây là vấn đề nổi bật.
- Bước sau: cải thiện khả năng lấp đầy buổi hoặc giảm vắng, tùy điều đã học.

Các mốc thời gian chỉ được chốt khi nhóm đã đánh giá điều kiện thực tế. Cấu trúc theo kết quả giúp bên liên quan hiểu mỗi lần phát hành đem lại điều gì và vì sao thứ tự có thể đổi.

### Đặt phép đo gắn với giả thuyết

Với LC-1, giả thuyết có thể là: “Nhân viên sẽ tự hoàn thành đăng ký nếu thấy các buổi phù hợp và nhận được xác nhận rõ ràng.” Có thể theo dõi:

| Câu hỏi | Dữ liệu cần quan sát | Giới hạn diễn giải |
| --- | --- | --- |
| Người dùng có hoàn thành được không? | Tỷ lệ người bắt đầu đăng ký đạt trạng thái xác nhận trong một khoảng theo dõi đã định | Cần định nghĩa mẫu số, lượt thử lại và người dùng hợp lệ |
| Có giảm công việc thủ công không? | Số yêu cầu nhờ điều phối viên giữ chỗ trên cùng một quy mô đăng ký | Khối lượng đào tạo thay đổi có thể làm số tuyệt đối gây hiểu nhầm |
| Trải nghiệm có đáng tin không? | Đăng ký trùng, vượt chỗ, báo sai trạng thái và yêu cầu hỗ trợ | Số ít ở quy mô thí điểm không bảo đảm ổn định khi mở rộng |
| Vì sao người dùng bỏ dở? | Quan sát sử dụng, phản hồi và lỗi ở từng bước | Sự kiện bỏ dở không tự giải thích nguyên nhân |

Ví dụ minh họa phép tính: nếu trong một đợt thử nghiệm giả định có 80 nhân viên hợp lệ bắt đầu thao tác và 60 người được xác nhận trong khoảng theo dõi đã định, tỷ lệ hoàn thành là `60 / 80 = 75%`. Con số này chưa cho biết 20 người còn lại bị lỗi, đổi ý hay gặp buổi hết chỗ. Cần xem thêm trạng thái và phản hồi trước khi quyết định sửa gì.

Không lấy một ngưỡng minh họa thành chuẩn chung cho mọi sản phẩm. Nhóm cần thỏa thuận mức kỳ vọng dựa trên cách làm hiện tại, quy mô quan sát, mức rủi ro và mục tiêu của lần phát hành. Chỉ thu thập dữ liệu cần thiết và phù hợp với quyền truy cập, mục đích sử dụng đã xác định.

## 10. Phát hành từng bước và xử lý khi có vấn đề

Một lát cắt nhỏ giúp giới hạn phạm vi ảnh hưởng, nhưng không tự tạo ra một kế hoạch phát hành an toàn. Trước khi mở LC-1, cần xác nhận:

- Ai được truy cập và làm thế nào để ngăn truy cập ngoài nhóm đó?
- Dữ liệu nào được dùng; nếu có thay đổi dữ liệu thì đã có cách kiểm tra tương ứng chưa?
- Ai theo dõi các tín hiệu lỗi hoặc sai sức chứa?
- Nếu phải dừng tiếp nhận đăng ký mới, người đã có đăng ký xem trạng thái bằng cách nào?
- Ai xử lý các đăng ký đã được tạo và thông báo cần thiết cho người bị ảnh hưởng?
- Khi nào sẽ xem lại kết quả để mở rộng, điều chỉnh hoặc dừng?

Cờ bật/tắt tính năng có thể hỗ trợ giới hạn đối tượng hoặc ngăn thao tác mới. Nó không tự hoàn tác đăng ký đã lưu, thu hồi thông báo đã gửi hay sửa dữ liệu sai. Vì vậy, cách dừng phải bảo vệ cả trạng thái đã tồn tại và công việc của người dùng, thay vì chỉ giấu nút đăng ký.

Sau phát hành, xem lại cả giá trị và chi phí vận hành. Nếu người dùng hoàn thành tốt nhưng điều phối viên đang quá tải vì hủy thủ công, đó là bằng chứng để đổi ưu tiên, thu hẹp thí điểm hoặc đưa tự hủy lên trước. Một lát cắt tốt tạo ra khả năng ra quyết định tiếp theo, không chỉ tạo thêm mục đã đánh dấu hoàn thành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi màn hình là một story phát hành riêng | Nhầm thành phần giao diện với kết quả. Danh sách, chi tiết và xác nhận có thể cùng cần cho một việc; ba màn hình chưa tạo ba lần giá trị. | Đánh dấu điểm người dùng hoàn thành việc rồi giữ đủ đường đi tới đó. Sai: phát hành riêng màn hình gửi yêu cầu; đúng: đăng ký được và xem lại xác nhận đã lưu. |
| Làm luồng thuận lợi trước, để mọi lỗi sang sau | Nhầm ngoại lệ ngoài phạm vi với lỗi có thể gặp ngay trong luồng thật. Hết chỗ hoặc gửi lặp có thể làm sai kết quả giữ chỗ. | Ghi tiêu chí cho chỗ cuối, trùng và chưa nhận phản hồi ngay trong LC-1. Chỉ hoãn tình huống thật sự chưa hỗ trợ và chặn nó trước khi phát sinh cam kết. |
| Chia nhỏ để mọi người đều bắt đầu cùng lúc | Tối ưu việc ai cũng bận thay vì hoàn thành kết quả. Nhiều tác vụ đang làm nhưng không tích hợp được khiến người dùng tiếp tục chờ. | Cùng hoàn thành một đường đi dùng được; làm song song ở phần ít gây chờ và kiểm tra tích hợp sớm. Không mở thêm lát cắt chỉ để lấp thời gian của từng người. |
| Mọi công việc đều phải viết thành câu chuyện người dùng | Áp mẫu câu máy móc làm chuyển đổi dữ liệu, hạ tầng hoặc spike bị gắn với nhân vật giả và mất mục đích kiểm chứng. | Ghi đúng loại công việc hỗ trợ, liên kết lát cắt cần nó và điều kiện đạt. Ví dụ: spike kiểm tra giữ chỗ đồng thời có câu hỏi, giới hạn thời gian, đầu ra quyết định; chưa được tính là giao khả năng đăng ký. |
| Đã lên môi trường thật tức là đã tạo giá trị | Nhầm triển khai với được sử dụng và tạo tác động. Mã có thể còn tắt, không ai tìm thấy hoặc người dùng không hoàn thành được việc. | Theo dõi riêng triển khai, mở cho nhóm mục tiêu, hoàn thành hành trình và kết quả sản phẩm. Demo bản đã bật bằng dữ liệu thật không thay cho phép đo sau phát hành. |
| Lát cắt đầu phải chứa toàn bộ sản phẩm tối thiểu | Gom mọi phần có vẻ cần thiết thành một mục lớn khiến mất cơ hội phát hành và học từng bước. Chiều ngược lại là gọi tác vụ chuẩn bị nội bộ thành giá trị độc lập. | Tách các kết quả có thể kiểm tra và phát hành riêng; một sản phẩm đủ dùng có thể gồm nhiều lát cắt. Với mỗi phần, nêu rõ ai dùng được gì hoặc thừa nhận đây chỉ là bước hỗ trợ. |

## Bài thực hành

Các bài dưới đây là bốn tình huống giả định độc lập; không cộng dữ kiện giữa các bài. Làm bài trước khi mở phần đáp án.

### Bài 1. Phân biệt lát cắt và thành phần

Một thư viện đã có tài khoản bạn đọc, danh mục sách và quầy xử lý giữ sách. Mục tiêu là giúp bạn đọc giữ một bản sách còn sẵn mà không phải gọi điện. Nhóm đề xuất bốn mục: (A) tạo bảng giữ sách; (B) làm API giữ sách; (C) cho bạn đọc chọn sách còn sẵn, gửi giữ và xem mã xác nhận từ dữ liệu thật; (D) làm màn hình xác nhận dùng dữ liệu giả, chưa kết nối. Mỗi bản sách chỉ được giữ cho một người tại một thời điểm.

**Đầu ra:** phân loại bốn mục thành lát cắt có tiềm năng phát hành hoặc tác vụ/thành phần; viết lại mục có tiềm năng thành một câu kết quả kèm hai điều kiện cần kiểm chứng trước phát hành. Không giả định rằng C đã đủ chất lượng chỉ dựa vào tên gọi.

### Bài 2. Không cắt mất trường hợp biên

Một phòng tư vấn đã có đăng nhập và lịch trống. Lát cắt dự kiến chỉ cho người dùng đã xác thực đặt một lịch miễn phí, nhận và xem lại xác nhận; lịch trả phí bị chặn. Một khung giờ chỉ nhận một người. Có thể có hai yêu cầu đồng thời hoặc mất phản hồi sau khi yêu cầu đã tới hệ thống. Mỗi người chỉ được có một đăng ký hiệu lực cho cùng khung giờ.

**Đầu ra:** nêu phạm vi hoãn được và ba ràng buộc phải giữ; viết bốn tiêu chí Given–When–Then cho thành công, cạnh tranh chỗ cuối, gửi lặp và mất phản hồi. Với mỗi tiêu chí, chỉ ra kết quả người dùng quan sát được, không chỉ trạng thái nội bộ.

### Bài 3. Chọn bước tiếp bằng bằng chứng vận hành

Một thư viện khác đã phát hành khả năng tự đặt giữ sách và xác nhận lấy sách tại quầy. Trong tuần thí điểm có 100 lượt giữ thành công. Có 25 yêu cầu gia hạn giữ phải xử lý thủ công và 3 yêu cầu hỏi về danh sách chờ; bộ phận quầy chỉ xử lý bền vững tối đa 15 yêu cầu gia hạn thủ công mỗi tuần. Không có lỗi giữ trùng đã ghi nhận. Hai phần mở rộng được ước lượng tương đương: tự gia hạn trước hạn theo quy tắc thư viện, hoặc bộ lọc sách nâng cao. Nhu cầu gia hạn và số liệu ghi nhận vẫn cần xác minh, chưa có nghiên cứu cho bộ lọc.

**Đầu ra:** đề xuất bước tiếp có điều kiện, giải thích vì sao; ghi một biện pháp vận hành ngay khi phần mở rộng chưa xong, hai tiêu chí chấp nhận cho tự gia hạn và một phép đo sau phát hành có mẫu số rõ ràng. Nêu ít nhất một kết luận không được rút ra chỉ từ dữ kiện tuần này.

### Bài 4. Tổng hợp đặc tả lát cắt xuất báo cáo

Đây là tình huống độc lập với ví dụ đào tạo và ba bài trên.

Một ứng dụng quản lý chi tiêu cho phép người dùng xem giao dịch của chính mình sau khi đăng nhập. Nhóm muốn làm epic: “Xuất báo cáo để tự rà soát chi tiêu, hỗ trợ nhiều định dạng, khoảng thời gian tùy chọn, nhiều tài khoản, phân loại nâng cao và gửi báo cáo định kỳ.”

Qua trao đổi ban đầu, nhóm ghi nhận một nhu cầu cần kiểm chứng: người dùng muốn lấy giao dịch của **một tài khoản trong một tháng đã kết thúc** để mở bằng bảng tính và tự rà soát. Dữ liệu giao dịch và quyền sở hữu tài khoản đã có. Chưa có bộ xuất tệp. Chưa biết người dùng có thực sự cần gửi báo cáo tự động hay không.

Hãy thực hiện:

1. Đề xuất lát cắt đầu có thể sử dụng và giải thích kết quả người dùng đạt được.
2. Nêu phần trong phạm vi, ngoài phạm vi và các ràng buộc không được giảm.
3. Viết ít nhất bốn tiêu chí chấp nhận, gồm một trường hợp lỗi và một trường hợp liên quan quyền truy cập.
4. Đề xuất hai lát cắt tiếp theo, mỗi lát có kết quả riêng.
5. Nêu một chỉ số quan sát và một câu hỏi định tính để quyết định có nên mở rộng không.
6. Phân biệt một tác vụ kỹ thuật bên trong lát cắt với chính lát cắt sản phẩm.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do lựa chọn</summary>

**Bài 1.** A và B là tác vụ kỹ thuật: riêng bảng hay API chưa giúp bạn đọc hoàn thành việc. D là thành phần bản mẫu, chưa xử lý dữ liệu thật nên chưa phải lát cắt phát hành. C có tiềm năng là lát cắt, nhưng tên mô tả chưa chứng minh đã đạt chất lượng. Có thể viết: “Bạn đọc đã đăng nhập giữ được một bản sách còn sẵn và xem lại mã xác nhận để nhận sách tại quầy, không cần gọi điện.” Hai điều kiện kiểm chứng: (1) hai yêu cầu cho bản cuối chỉ tạo một lượt giữ hiệu lực và người không có chỗ biết kết quả; (2) sau tải lại, bạn đọc chỉ xem được xác nhận của mình, quầy tra được lượt giữ để giao sách. Các điều kiện này bảo vệ cả kết quả lẫn bước vận hành tiếp theo.

**Bài 2.** Có thể hoãn đặt lịch trả phí hoặc nhắc lịch tự động vì đầu bài không cần chúng để giữ một lịch miễn phí. Ba ràng buộc phải giữ: không vượt một người mỗi khung giờ; không tạo trùng cho cùng người/khung giờ; không xác nhận sai khi chưa biết kết quả. Phân quyền vẫn là điều kiện bắt buộc của dữ liệu cá nhân, không bị thay thế bởi ba ràng buộc nghiệp vụ này.

- **Thành công:** Given người đã xác thực và khung miễn phí còn trống; When xử lý đặt lịch thành công; Then có đúng một lịch đã lưu, người đó thấy thời gian và xác nhận, vẫn xem lại được sau tải trang.
- **Cạnh tranh:** Given khung chỉ còn một chỗ; When hai người cùng yêu cầu; Then chỉ một người có lịch hiệu lực, người kia nhận thông báo không đặt được và có thể chọn khung khác. Thông báo phải dựa trên kết quả thật chứ không chỉ kiểm tra lịch lúc mở trang.
- **Gửi lặp:** Given người đã đặt khung thành công; When gửi lại cho cùng khung; Then vẫn chỉ một lịch hiệu lực, hiển thị xác nhận đã có và không báo đã giữ thêm một chỗ.
- **Mất phản hồi:** Given yêu cầu đã gửi nhưng chưa nhận kết quả; When người dùng quay lại; Then hiển thị trạng thái chưa xác định cho tới khi kiểm tra được, cho tra cứu hoặc thử lại an toàn; nếu lịch đã lưu thì thấy xác nhận cũ, nếu chưa có thì không hiển thị thành công. Mất phản hồi không đủ bằng chứng để kết luận đặt lịch thất bại.

**Bài 3.** Ưu tiên làm rõ và triển khai tự gia hạn trước bộ lọc nếu xác minh 25 yêu cầu là nhu cầu hợp lệ và quy tắc cho phép. Lý do là khối lượng hiện tại vượt năng lực thủ công 10 yêu cầu/tuần, có nguy cơ làm hỏng trải nghiệm đã hứa; độ dễ tương đương không làm bộ lọc trở nên quan trọng hơn. Trong lúc chưa có tự gia hạn, thu hẹp hoặc tạm dừng mở thêm thí điểm để bộ phận quầy xử lý các lượt hiện có; chỉ bổ sung người xử lý nếu đã xác nhận được năng lực, không hứa quá mức 15.

Hai tiêu chí mẫu: (1) Given lượt giữ thuộc người dùng, còn trước hạn và thỏa quy tắc gia hạn đã thống nhất; When gia hạn thành công; Then ngày hết hạn mới được lưu và xem lại được. (2) Given lượt giữ quá hạn hoặc không đủ điều kiện; When yêu cầu gia hạn; Then giữ nguyên trạng thái có hiệu lực theo quy tắc hiện hành, báo rõ không gia hạn được và cách nhờ hỗ trợ; không xác nhận ngày mới không được lưu. Các quy tắc chi tiết cần được thư viện chốt trước khi mở, không tự bịa thời hạn.

Phép đo: số lượt giữ hợp lệ đã bắt đầu tự gia hạn và có hạn mới được xác nhận / tổng số lượt giữ hợp lệ đã bắt đầu tự gia hạn trong cùng tuần, gộp các lần thử lại của cùng lượt giữ; báo riêng lỗi và tỷ lệ phải nhờ quầy. Không suy ra rằng người không gửi yêu cầu không cần gia hạn, bộ lọc vô giá trị hoặc không còn rủi ro giữ trùng chỉ vì chưa ghi nhận lỗi trong một tuần.

**Bài 4.** Một phương án đặc tả đáp ứng sáu yêu cầu như sau.

**Lát cắt đầu:** người dùng chọn một tài khoản thuộc sở hữu của mình và một tháng đã kết thúc, tải tệp CSV với các trường thiết yếu để mở bằng bảng tính. Giá trị là có dữ liệu sử dụng được để tự rà soát, không phải chỉ nhìn thấy nút “Xuất”.

**Trong phạm vi:** chọn tài khoản được phép xem, chọn tháng đã kết thúc, tạo và tải tệp từ dữ liệu thật, thông báo không có giao dịch hoặc lỗi xuất theo quy ước rõ ràng. Cần thống nhất tháng được tính theo múi giờ nào, trường dữ liệu nào xuất ra, cách biểu diễn ngày, số và ký tự để người dùng sử dụng được. Tên định dạng CSV tự nó chưa bảo đảm tệp mở đúng và an toàn trong mọi công cụ bảng tính.

**Ngoài phạm vi:** PDF, gộp nhiều tài khoản, khoảng ngày tùy ý, gửi định kỳ và phân loại nâng cao. Không cần làm các phần này để kiểm chứng nhu cầu rà soát một tháng của một tài khoản.

**Các ràng buộc cần giữ:** chỉ xuất dữ liệu được phép truy cập; không làm lộ giao dịch qua đường tải tệp; số liệu phải khớp với nguồn đã xác định; cách xử lý dữ liệu văn bản khi mở bằng bảng tính phải được đánh giá để tránh nội dung bị diễn giải ngoài ý muốn. Không đẩy những điều này sang “bản nâng cấp bảo mật”.

**Tiêu chí chấp nhận có thể gồm:**

- Với tài khoản thuộc sở hữu người dùng và tháng có giao dịch, tệp tải được chứa đúng các giao dịch trong ranh giới thời gian đã thống nhất, với cấu trúc và số liệu đúng.
- Tháng không có giao dịch tạo ra kết quả đúng theo quy ước đã chọn và không khiến người dùng tưởng bị mất dữ liệu.
- Người dùng không thể xuất giao dịch từ tài khoản không được phép truy cập, kể cả khi sửa thông tin yêu cầu tải.
- Khi việc xuất thất bại, người dùng không nhận một tệp thiếu nhưng được báo là hoàn chỉnh; họ có thông báo và cách thử lại phù hợp.
- Tệp được kiểm tra trong các công cụ bảng tính thuộc phạm vi hỗ trợ; dữ liệu có dấu, dấu phân cách và nội dung đặc biệt vẫn đúng theo quy ước đã công bố.

**Hai phần mở rộng có giá trị riêng:** khoảng thời gian tùy chọn cho nhu cầu rà soát không theo tháng; gộp các tài khoản được phép xem để đối chiếu tổng chi tiêu. Thứ tự phụ thuộc nhu cầu được quan sát, không mặc định phải làm hết. Gửi định kỳ vẫn là một giả thuyết cần kiểm chứng.

**Phép đo:** theo dõi tỷ lệ người hợp lệ bắt đầu xuất và tải thành công, với cách tính lượt và thời gian rõ ràng. Bổ sung câu hỏi: “Sau khi tải tệp, bạn có hoàn thành việc rà soát dự định không, và còn phải chỉnh gì?” Tải thành công chỉ phản ánh một phần hành trình, chưa chứng minh báo cáo hữu ích.

**Tác vụ kỹ thuật:** xây bộ chuyển đổi dữ liệu sang CSV là một phần thực hiện. Nó chưa phải lát cắt sản phẩm nếu người dùng chưa chọn được tài khoản, tải dữ liệu được phép xem và mở tệp để làm việc.

</details>

## Câu hỏi tự kiểm tra

1. Hai tác vụ đều rất nhỏ và hoàn thành được trong một ngày có chắc là hai lát cắt giá trị không? Vì sao?
2. Lát cắt phụ thuộc vào dịch vụ đăng nhập sẵn có có mất tính độc lập để phát hành không?
3. Tại sao thu hẹp đối tượng được hỗ trợ khác với bỏ kiểm tra quyền truy cập cho nhóm thí điểm?
4. Tiêu chí chấp nhận, điều kiện hoàn tất dùng chung và điều kiện phát hành khác nhau ở điểm nào?
5. Vì sao một spike trả lời được câu hỏi kỹ thuật vẫn chưa chứng minh người dùng nhận được giá trị của lát cắt?
6. Điều gì xảy ra nếu dùng cờ tính năng để dừng đăng ký mới nhưng không có cách xử lý đăng ký đã lưu?

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Độ nhỏ phản ánh khối lượng, còn lát cắt cần người hưởng lợi và kết quả khép kín. Một bảng dữ liệu và một API rất nhỏ vẫn có thể chỉ là hai tác vụ hỗ trợ cho cùng khả năng sử dụng.
2. **Không nhất thiết.** Độc lập ở đây là có thể quyết định mở và dùng riêng trong phạm vi đã chọn. Phụ thuộc sẵn có phải được xác nhận đáp ứng yêu cầu; nếu chưa sẵn sàng thì nó là điều kiện chặn, không bị bỏ qua chỉ vì được gọi là dịch vụ dùng chung.
3. **Thu hẹp đối tượng vẫn phải thực thi ranh giới đó.** Bỏ phân quyền khiến người ngoài nhóm hoặc người khác có thể thấy dữ liệu không được phép, làm sai cả phạm vi lẫn chất lượng đã cam kết. Thí điểm giảm quy mô ảnh hưởng, không xóa nghĩa vụ bảo vệ dữ liệu.
4. **Tiêu chí chấp nhận** xác định hành vi riêng, như không đăng ký trùng. **Điều kiện hoàn tất** là chuẩn chất lượng chung, như kiểm tra đã qua. **Điều kiện phát hành** xác nhận sẵn sàng mở trong bối cảnh thực tế, như nhóm thí điểm và hỗ trợ đã sẵn sàng. Đạt một loại không tự động thay thế hai loại còn lại.
5. **Spike tạo bằng chứng để quyết định cách làm hoặc tính khả thi.** Nó có thể giảm rủi ro quan trọng nhưng chưa cho người dùng hoàn thành hành trình thật. Cần ghi nhận đúng đầu ra học hỏi, rồi kiểm chứng lát cắt khi được xây và mở cho đối tượng dự kiến.
6. **Người đã đăng ký có thể bị bỏ rơi và dữ liệu sai vẫn tồn tại.** Cờ tính năng không tự hoàn tác dữ liệu hoặc thông báo đã gửi. Kế hoạch dừng phải giữ cách tra cứu trạng thái, người xử lý các cam kết đã có và biện pháp đối soát khi cần.

</details>

## Checklist nghiệm thu

- [ ] Nêu được một nhóm người dùng, tình huống và kết quả hoàn thành cụ thể cho từng lát cắt.
- [ ] Kiểm tra đường đi từ nhu cầu đến kết quả với dữ liệu thật, không phụ thuộc màn hình hoặc bước “sẽ làm sau”.
- [ ] Ghi rõ phạm vi hỗ trợ, ngoài phạm vi và cách chặn hoặc chuyển tiếp hợp lệ cho trường hợp chưa hỗ trợ.
- [ ] Giữ tiêu chí tính đúng đắn và an toàn; đã xét cạnh tranh tài nguyên, gửi lặp và phản hồi chưa xác định khi liên quan.
- [ ] Kiểm chứng quyền đọc, thao tác và xem lại trạng thái, kể cả khi người dùng sửa tham số truy cập.
- [ ] Liệt kê phụ thuộc đã có, điều kiện chặn và người xác nhận khả năng dùng; spike có câu hỏi và đầu ra quyết định riêng.
- [ ] Phân biệt tác vụ kỹ thuật bên trong với kết quả được nghiệm thu; không tính dữ liệu giả là khả năng đã phát hành.
- [ ] Có tiêu chí chấp nhận riêng và kiểm tra điều kiện hoàn tất dùng chung trước quyết định mở.
- [ ] Xác nhận nhóm được mở, người theo dõi/hỗ trợ, năng lực vận hành và cách dừng vẫn bảo vệ các cam kết đã lưu.
- [ ] Chốt cách tính chỉ số, mẫu số, xử lý thử lại và câu hỏi định tính để xem lại thứ tự backlog sau phát hành.

## Kết luận

Một lát cắt tốt cho phép một nhóm người dùng đạt kết quả thật trong phạm vi hẹp, với chất lượng đủ để phát hành theo điều kiện đã xác định. Hãy giảm phạm vi đối tượng và tình huống trước khi giảm tính đúng đắn, an toàn hoặc độ trọn vẹn của kết quả.

Khi làm rõ backlog, luôn hỏi: **“Nếu chỉ có phần này được mở hôm nay, ai hoàn thành được việc gì, và nhóm sẽ quan sát điều gì để quyết định bước tiếp?”** Câu trả lời cụ thể là cơ sở để đặc tả rõ hơn, ưu tiên có lý do và xây lộ trình dựa trên giá trị thay vì danh sách thành phần cần xây.

## Tài liệu tham khảo

1. [The 2020 Scrum Guide — Scrum Guides](https://scrumguides.org/scrum-guide.html). Tra các mục Product Backlog, Increment và Definition of Done để phân biệt refinement, phần tăng trưởng dùng được và chuẩn chất lượng; Scrum không quy định mọi mục backlog đều phải dùng khuôn câu chuyện người dùng.
2. [Story Splitting — Agile Alliance](https://agilealliance.org/glossary/story-splitting/). Tra định nghĩa chia một story thành các story nhỏ hơn nhưng vẫn giữ giá trị nghiệp vụ đo được cho từng phần; cách chia cần phù hợp lĩnh vực.
3. [Breaking Down Product Backlog Items — Scrum.org](https://www.scrum.org/resources/breaking-down-product-backlog-items). Tra cách chia mục lớn thành phần giá trị nhỏ để làm rõ hiểu biết chung, ưu tiên và lấy phản hồi sớm; có ví dụ giới hạn phương thức thanh toán thay vì tách theo lớp kỹ thuật.
