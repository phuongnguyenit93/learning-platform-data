# Soạn PRD gồm luồng thành công, mất phản hồi, yêu cầu gửi lại và phần ngoài phạm vi

> **Trọng tâm bài học:** Soạn PRD kiểm thử được cho cả thành công, mất phản hồi, gửi lại và mở lại ứng dụng, với ranh giới trong và ngoài phạm vi rõ ràng. **Nguyên tắc cốt lõi:** Một quyền nhận hợp lệ chỉ tạo một lần cấp thưởng; mất phản hồi phải dẫn tới xác minh và khôi phục cùng kết quả, không phải cấp thêm.

PRD (Product Requirements Document) là tài liệu thống nhất vấn đề cần giải quyết, hành vi sản phẩm phải có và bằng chứng dùng để nghiệm thu. Một PRD tốt không chỉ mô tả lúc mọi thứ chạy đúng. Nó còn trả lời: nếu người dùng không biết thao tác đã thành công hay chưa thì giao diện nói gì, người dùng được làm gì tiếp theo và hệ thống phải bảo toàn điều gì?

Bài học dùng tình huống **Hành Trình Sao, mùa M01, phần thưởng Q01** để xây dựng một PRD có thể bàn giao cho thiết kế, kỹ thuật và kiểm thử. Trọng tâm là phạm vi yêu cầu sản phẩm, không phải thiết kế một hệ thống thanh toán hay viết đặc tả API chi tiết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển bằng chứng về sự bối rối của người dùng thành vấn đề và mục tiêu cụ thể.
- Mô tả đủ bốn luồng: thành công, mất phản hồi, gửi lại yêu cầu và mở lại ứng dụng.
- Viết tiêu chí nghiệm thu quan sát được, đồng thời tách chúng khỏi kiểm chứng sổ giao dịch.
- Phân biệt một lần nhấn, một yêu cầu truyền qua mạng và một quyền nhận thưởng.
- Ghi rõ việc bắt buộc có, việc được hoãn và những điều không thể suy ra từ UAT.

Trong quản lý sản phẩm, PRD nối phần xác định vấn đề và kiểm chứng giả thuyết với ưu tiên tính năng, kế hoạch bàn giao và đo lường sau ra mắt. Nó là thỏa thuận có thể kiểm tra, không phải danh sách mong muốn càng dài càng tốt.

## 1. Bắt đầu bằng vấn đề, không bắt đầu bằng nút bấm

### Dữ kiện của tình huống

Người chơi hoàn thành trận và Q01 đã hoàn thành trước khi họ chờ xác nhận. Máy chủ đã cấp **100 vàng** cho Q01 nhưng phản hồi bị mất. Ở giao diện cũ, người chơi vẫn có thể bấm lại khi chưa biết kết quả. Bản mới hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả.

**Một tài khoản chỉ được nhận thưởng Q01 một lần trong mùa M01.** Hoàn thành nhiệm vụ, ghi sổ thưởng và nhìn thấy xác nhận là ba việc có thể xảy ra ở ba thời điểm khác nhau.

| Mã bằng chứng | Điều đã biết | Không được suy diễn thành |
|---|---|---|
| PV01, phỏng vấn giả lập | Người chơi thấy nút vẫn sáng nên tưởng chưa nhận được | Máy chủ chắc chắn chưa cấp thưởng hoặc chắc chắn đã cấp trùng |
| PV02, phỏng vấn giả lập | Người chơi muốn xem số vàng đã cộng trước khi thoát màn | Mọi người chơi đều cần một trang lịch sử giao dịch đầy đủ |
| GD01, sổ giao dịch thử | Hai yêu cầu của P01 trỏ cùng quyền Q01; chỉ có một bút toán cộng 100 vàng | Mọi tình huống đồng thời, mọi tài khoản và mọi lần mở lại đều đã an toàn |
| DA01, thông báo dự án | Đối tác giao muộn 10 ngày làm việc; có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử | Được phép bỏ kiểm tra quyền nhận, trạng thái hoặc đối soát số dư để kịp ngày |

Phỏng vấn cho thấy **nhận thức của người chơi**. Sổ giao dịch cho thấy **hiệu ứng cấp thưởng trong trường hợp được quan sát**. PRD phải xử lý cả hai, nhưng không dùng loại bằng chứng này thay thế loại kia.

### Bản mô tả vấn đề ngắn để đưa vào PRD

> Khi nhận thưởng Q01 trong M01, người chơi có thể không nhìn thấy xác nhận dù máy chủ đã cấp 100 vàng. Nút còn khả dụng khiến họ không biết nên chờ, nhấn lại hay thoát màn. Sản phẩm cần cho người chơi biết trạng thái đang được xác minh và lấy lại kết quả đã có, trong khi bảo đảm một quyền nhận không tạo thêm lần cấp thưởng.

Đây là vấn đề về sự rõ ràng và khả năng phục hồi kết quả. Câu “cần thêm hoạt ảnh thành công” chỉ là một giải pháp ứng viên, không diễn đạt được toàn bộ vấn đề.

## 2. Những khái niệm phải khóa trước khi viết luồng

### 2.1. Điều kiện đủ quyền khác với trạng thái của giao diện

Trong phạm vi bài tập, người chơi đủ điều kiện khi tài khoản được hệ thống xác thực, đang xét đúng mùa M01 và Q01 được máy chủ xác nhận đã hoàn thành. Máy chủ là nguồn xác nhận quyền; việc nút đang sáng, một sự kiện trên giao diện hoặc một giá trị lưu cục bộ không tạo ra quyền mới.

| Trạng thái quyền | Hành vi sản phẩm cần có |
|---|---|
| Chưa hoàn thành Q01 hoặc không có quyền hợp lệ | Không cấp 100 vàng; hiển thị lý do phù hợp thay vì báo thành công |
| Đủ điều kiện, chưa có kết quả cấp thưởng | Có thể xử lý quyền nhận một lần |
| Quyền đã được xử lý | Trả lại kết quả tương ứng; không cấp thêm 100 vàng |
| Chưa xác minh được quyền hoặc kết quả do lỗi kết nối | Hiển thị chưa xác minh được; không kết luận rằng chưa cấp thưởng |

Tài liệu này không tự đặt thêm quy tắc hết hạn mùa, điều kiện chống gian lận hoặc chính sách chuyển quyền giữa các tài khoản. Nếu sản phẩm thực tế cần chúng, phải chốt bằng yêu cầu riêng trước khi đưa vào phạm vi bàn giao.

### 2.2. Ba danh tính khác nhau

- **Lần nhấn:** hành động người chơi thực hiện trên màn hình. Một người có thể nhấn nhiều lần.
- **Yêu cầu:** thông điệp được gửi tới hệ thống. Một lần nhấn có thể dẫn tới nhiều lần truyền lại khi mạng chập chờn; mở lại ứng dụng cũng có thể phát sinh yêu cầu tra cứu.
- **Quyền nhận:** quyền duy nhất của một tài khoản đối với Q01 trong M01. Nhiều yêu cầu có thể cùng tham chiếu quyền này.

Có thể biểu diễn danh tính nghiệp vụ của quyền như sau:

Danh tính nghiệp vụ: `quyền nhận = (tài khoản, mùa M01, nhiệm vụ Q01)`.

```mermaid
flowchart TD
    A["Nhấn nhận hoặc mở lại ứng dụng"] --> B["Yêu cầu tham chiếu cùng quyền nhận"]
    B --> C{"Xác minh tài khoản, mùa và Q01"}
    C -->|Không hợp lệ| D["Từ chối; không cấp và không lộ dữ liệu khác"]
    C -->|Chưa xác minh được| E["Đang kiểm tra hoặc chưa thể xác minh"]
    E -->|Kiểm tra lại| B
    C -->|Hợp lệ| F{"Kết quả của quyền đã tồn tại?"}
    F -->|Có| G["Lấy lại cùng kết quả cấp thưởng"]
    F -->|Chưa có| H["Xử lý cùng quyền; tối đa một lần cấp 100 vàng"]
    H --> G
    G --> I{"Phản hồi tới ứng dụng?"}
    I -->|Bị mất| E
    I -->|Có| J["Hiển thị đã nhận và đối soát số dư"]
```

Đây là cách diễn đạt yêu cầu nghiệp vụ, không bắt buộc kỹ thuật dùng một cấu trúc khóa cơ sở dữ liệu cụ thể. Việc tạo mã yêu cầu mới cho lần nhấn mới **không được biến nó thành một quyền nhận mới**.

### 2.3. Lấy lại cùng kết quả nghĩa là gì?

Nếu quyền đã được cấp, mọi đường gửi lại và mở lại phải tìm về kết quả đã có của đúng quyền: cùng định danh kết quả cấp thưởng, cùng quyền và cùng khoản cộng **100 vàng**. Không tạo bút toán cộng mới chỉ để có một phản hồi thành công mới.

Số dư hiện tại có thể khác số dư tại lúc cấp thưởng nếu người chơi đã có giao dịch khác. Vì vậy:

- Kết quả cấp thưởng cũ phải giữ đúng danh tính và nội dung của nó.
- Số dư hiển thị phải có nguồn xác nhận phù hợp và được đối soát.
- Không yêu cầu mọi phản hồi có cùng số dư hiện tại bất chấp các giao dịch khác.
- Không cộng thêm 100 vào số dư cục bộ mỗi khi nhận lại cùng một phản hồi.

## 3. Cấu trúc PRD vừa đủ để làm việc

Một biểu mẫu không thay thế được suy nghĩ, nhưng giúp tránh bỏ sót các câu hỏi quan trọng.

```text
Tên tính năng / phiên bản tài liệu / trạng thái quyết định
1. Vấn đề, người dùng và bằng chứng
2. Mục tiêu, giả thuyết và cách đo
3. Điều kiện đủ quyền và các quy tắc bất biến
4. Trong phạm vi / ngoài phạm vi
5. Luồng chính, các nhánh lỗi và phục hồi
6. Tiêu chí nghiệm thu cùng bằng chứng kiểm tra
7. Sự kiện đo lường và cách nối với dữ liệu nghiệp vụ
8. Phụ thuộc, rủi ro, câu hỏi mở và điều kiện bàn giao
```

Mỗi yêu cầu nên có mã để người thiết kế, kỹ sư và người kiểm thử cùng tham chiếu. Tránh ghi một trường “xử lý lỗi tốt” rồi để mỗi bên hiểu theo một cách.

## 4. Sản phẩm mẫu: PRD xác nhận và phục hồi kết quả nhận thưởng Q01

**Tên:** Xác nhận nhận thưởng Q01 trong mùa M01.  
**Trạng thái:** Bản dự thảo phục vụ bài tập; chưa phải phê duyệt ra mắt.  
**Đối tượng:** Người chơi có tài khoản đang nhận hoặc kiểm tra lại kết quả Q01.  
**Vấn đề:** Người chơi không phân biệt được chưa cấp thưởng với đã cấp nhưng chưa thấy phản hồi.  
**Giá trị mong đợi:** Người chơi hiểu tình trạng nhận thưởng, có đường khôi phục kết quả và không bị cấp trùng khi thử lại.

### 4.1. Mục tiêu và giả thuyết

**Mục tiêu sản phẩm:** làm rõ kết quả nhận thưởng đã tồn tại hoặc đang được xác minh; không thay đổi điều kiện hoàn thành Q01 hay giá trị 100 vàng.

**Giả thuyết cần kiểm chứng:** trạng thái đang kiểm tra cùng đường lấy lại kết quả giúp nhiều tài khoản nhìn thấy xác nhận đúng hạn hơn giao diện cũ. Đây là giả thuyết, không phải kết luận rút ra chỉ từ PV01 và PV02.

Nếu thực hiện Product pilot theo dữ liệu bài tập, chỉ số chính là tỷ lệ tài khoản nhìn thấy xác nhận trong **60 giây từ lúc đủ điều kiện**. Mỗi tài khoản có một phiên đủ điều kiện, được đếm tối đa một lần; mẫu số là mọi tài khoản đã phân nhóm, không chỉ tài khoản có nhật ký hiển thị. Mức cải thiện tối thiểu có giá trị là **2 điểm phần trăm**. Đây là chỉ số về việc nhìn thấy xác nhận, không phải thời gian hoàn thành nhiệm vụ hay thời gian ghi sổ.

Các ngưỡng của pilot trong bài tập: dừng mở rộng nếu tỷ lệ phiên bị văng vượt **1%** hoặc phát hiện cấp trùng. Không dùng việc hoàn tất PRD hay UAT để bỏ qua các ngưỡng này.

### 4.2. Quy tắc bất biến

| Mã | Yêu cầu |
|---|---|
| R01 | Chỉ xử lý nhận thưởng khi máy chủ xác minh đúng tài khoản, M01 và điều kiện hoàn thành Q01 |
| R02 | Với một quyền hợp lệ, khi xử lý thành công chỉ có một bút toán cộng 100 vàng; yêu cầu lặp hoặc đồng thời không tạo bút toán cộng thứ hai |
| R03 | Mọi yêu cầu tới một quyền đã xử lý phải khôi phục kết quả của chính quyền đó, không tạo phần thưởng mới |
| R04 | Mất phản hồi hoặc hết thời gian chờ không đồng nghĩa với chưa cấp; giao diện phải giữ sự khác biệt này |
| R05 | Giao diện chỉ báo đã nhận dựa trên kết quả được hệ thống xác nhận; số dư phải được đối soát thay vì cộng lặp theo phản hồi |
| R06 | Mở lại ứng dụng hoặc màn hình không làm mất khả năng kiểm tra quyền và lấy lại kết quả đã có |

Khóa nút trong lúc chờ có ích cho trải nghiệm nhưng không đủ để đáp ứng R02. Hai yêu cầu vẫn có thể tới hệ thống từ các lần truyền lại hoặc từ các phiên khác nhau. Yêu cầu chống cấp trùng phải đúng cả khi giao diện không chặn được lần gửi thứ hai.

### 4.3. Trong phạm vi và ngoài phạm vi

| Hạng mục | Quyết định phạm vi | Lý do |
|---|---|---|
| Kiểm tra điều kiện nhận và danh tính quyền | Bắt buộc | Không được cấp cho quyền không hợp lệ |
| Trạng thái đang kiểm tra, đã nhận, chưa thể xác minh | Bắt buộc | Giải quyết trực tiếp sự mơ hồ của PV01 |
| Lấy lại kết quả khi mất phản hồi, gửi lại hoặc mở lại app | Bắt buộc | Người chơi không phải đoán hoặc tìm cách nhận mới |
| Hiển thị khoản thưởng và đối soát số dư | Bắt buộc | Đáp ứng nhu cầu của PV02 và kiểm chứng nhất quán |
| Liên kết yêu cầu, kết quả và bằng chứng ghi sổ | Bắt buộc | Kiểm thử được R02–R05 và điều tra sai lệch |
| Hoạt ảnh ăn mừng | Ngoài phạm vi đợt bàn giao này, có thể hoãn | DA01 cho phép hoãn; không phải điều kiện biết mình đã nhận |
| Bộ lọc lịch sử | Ngoài phạm vi đợt bàn giao này, có thể hoãn | Không cần để khôi phục kết quả của Q01 |
| Đổi giá trị thưởng, điều kiện hoàn thành, mở rộng sang nhiệm vụ khác | Ngoài phạm vi | Không giải quyết vấn đề đang chọn; tăng rủi ro và phạm vi kiểm thử |

Ngoài phạm vi không có nghĩa là “không bao giờ làm”. Đó là ranh giới của phiên bản đang bàn giao. Việc hoãn hoạt ảnh không cho phép bỏ thông báo đã nhận; việc hoãn bộ lọc không cho phép bỏ khả năng đối soát.

### 4.4. Các trạng thái giao diện

| Trạng thái | Thông tin cho người chơi | Hành động tiếp theo |
|---|---|---|
| Chưa đủ điều kiện | Chưa thể nhận Q01, với lý do đã được xác minh | Quay về nhiệm vụ; không cho nhận thưởng trái quyền |
| Sẵn sàng nhận | Có thể nhận thưởng Q01 | Gửi yêu cầu nhận đúng quyền |
| Đang kiểm tra | Đang kiểm tra kết quả nhận thưởng | Chờ; không gợi ý đây là một phần thưởng mới |
| Chưa thể xác minh | Chưa xác minh được kết quả, có thể kiểm tra lại | Kiểm tra lại cùng quyền khi có kết nối |
| Đã nhận | Q01 đã được cộng 100 vàng; số dư đã được đối soát | Đóng màn hoặc tiếp tục chơi |

Ví dụ câu chữ, cần được thiết kế chốt trước UAT:

- Đang chờ: “Đang kiểm tra kết quả nhận thưởng…”
- Chưa xác minh được: “Chưa kiểm tra được kết quả. Bạn có thể kiểm tra lại.”
- Đã xác nhận: “Đã nhận 100 vàng cho Q01.”

Không hiển thị “Nhận thêm 100 vàng” cho đường lấy lại kết quả. Không hiện “Chưa nhận được thưởng” chỉ vì yêu cầu vừa hết thời gian chờ. Nếu đã biết kết quả cấp nhưng đối soát số dư chưa xong, phải nói rõ số dư đang cập nhật thay vì hiển thị một giá trị như thể đã xác minh.

### 4.5. Phân tích thiết kế của sản phẩm mẫu

1. **Khóa danh tính theo quyền, không theo lần nhấn:** bảng R01–R03 ngăn việc mã yêu cầu mới bị hiểu thành quyền mới. Thiết kế này giữ đúng GD01: hai yêu cầu có thể quy về một bút toán, thay vì coi mọi lần thử là một lần cấp.
2. **Tách sự thật nghiệp vụ khỏi điều giao diện đang biết:** trạng thái “chưa thể xác minh” cho phép người chơi thoát rồi quay lại mà không bị báo sai rằng chưa nhận. Nhánh mất phản hồi sau ghi sổ phải khôi phục kết quả đã có, không dùng một lệnh cấp bổ sung để chữa màn hình.
3. **Giữ tính đúng đắn khi giảm phạm vi:** hoãn hoạt ảnh và bộ lọc lịch sử giúp ứng phó DA01 nhưng không bỏ kiểm tra quyền, trạng thái và đối soát. Giá trị cốt lõi không phụ thuộc vào hiệu ứng ăn mừng.
4. **Tách bàn giao và mở rộng:** bằng chứng AC kiểm tra yêu cầu đã hứa; số liệu pilot kiểm tra giá trị và rủi ro thực tế. Hai quyết định riêng giúp tránh lấy UAT làm lý do bỏ qua ngưỡng phiên bị văng.

Mẫu PRD này đi từ PV01/PV02/GD01 tới vấn đề, giả thuyết, quy tắc R01–R06, phạm vi, trạng thái và các tiêu chí AC ở mục kế tiếp. Đây là bản dự thảo đầu-cuối để review, không phải xác nhận rằng hệ thống đã triển khai hoặc UAT đã đạt.

## 5. Đặc tả bốn luồng và tiêu chí nghiệm thu

Dùng cấu trúc **Cho trước / Khi / Thì** để viết điều kiện kiểm thử được. Mỗi ca phải có hai lớp bằng chứng: người chơi thấy gì và hệ thống đã tạo hiệu ứng gì.

### AC01. Thành công, phản hồi tới bình thường

**Cho trước:** tài khoản được xác thực, Q01 của M01 đã hoàn thành, quyền hợp lệ chưa có bút toán thưởng.  
**Khi:** người chơi chọn nhận thưởng và hệ thống xử lý thành công.  
**Thì:** giao diện chuyển qua trạng thái đang kiểm tra sang đã nhận, hiển thị khoản 100 vàng và số dư đã đối soát.

Bằng chứng cần lưu:

1. Quan sát giao diện cho đúng quyền, có xác nhận nhận thưởng, không chỉ có hiệu ứng trang trí.
2. Kết quả hệ thống gắn với quyền tương ứng.
3. Sổ giao dịch có đúng một bút toán cộng 100 vàng cho quyền đó.
4. Với dữ liệu thử không có giao dịch khác, số dư sau bằng số dư trước cộng 100; không dùng phép tính này thay cho kiểm tra bút toán.

### AC02. Đã cấp thưởng nhưng mất phản hồi

**Cho trước:** máy chủ đã ghi thành công một bút toán cộng 100 vàng cho quyền Q01 của tài khoản trong M01, nhưng phản hồi không tới ứng dụng.  
**Khi:** ứng dụng vẫn đang chờ hoặc hết thời gian chờ.  
**Thì:** ứng dụng hiển thị đang kiểm tra hoặc chưa thể xác minh; không thông báo chắc chắn rằng chưa cấp thưởng, không tự cộng thêm vàng và có đường kiểm tra lại.

**Khi tiếp theo:** kết nối phục hồi và ứng dụng lấy lại kết quả.  
**Thì tiếp theo:** ứng dụng hiển thị kết quả đã tồn tại của quyền đó; không tạo một bút toán cấp mới.

Ca này phải thực sự đặt việc mất phản hồi **sau khi ghi sổ thành công**. Nếu chỉ ngắt mạng trước lúc yêu cầu tới máy chủ, bạn đang thử một nhánh khác và chưa kiểm tra được rủi ro trọng tâm của tình huống.

### AC03. Người chơi nhấn lại hoặc yêu cầu được gửi lại

**Cho trước:** nhiều yêu cầu, kể cả gần như đồng thời, cùng tham chiếu quyền của một tài khoản đối với Q01 trong M01.  
**Khi:** chúng được xử lý, dù kết quả trước đã tới giao diện hay chưa.  
**Thì:** hệ thống chỉ cấp quyền đó một lần; mọi kết quả thành công hoặc kết quả khôi phục đều quy về cùng kết quả cấp thưởng đã có.

Nếu yêu cầu trước còn đang xử lý, yêu cầu sau có thể nhận trạng thái đang kiểm tra. Khi kết quả cuối cùng được xác định, nó phải trở về cùng kết quả của quyền, không tạo một kết quả cấp thứ hai.

Bằng chứng giao diện: không hiện hai khoản thưởng mới và không tăng số dư hai lần do hai phản hồi. Bằng chứng sổ: đúng một bút toán +100 cho quyền, không phải hai khoản +100 rồi một khoản trừ bù. Chặn nhấn đúp ở nút không được dùng làm bằng chứng duy nhất cho ca này.

### AC04. Mở lại ứng dụng

**Cho trước:** người chơi thoát hoặc ứng dụng đóng sau khi đã gửi yêu cầu, trong lúc chưa biết kết quả.  
**Khi:** họ mở lại ứng dụng bằng cùng tài khoản và truy cập trạng thái Q01 trong M01.  
**Thì:** ứng dụng xác minh lại quyền và kết quả từ nguồn có thẩm quyền; không coi dữ liệu cục bộ trống là một quyền nhận mới.

- Nếu quyền đã cấp: hiển thị cùng kết quả cấp thưởng, đối soát số dư và không cấp thêm.
- Nếu quyền hợp lệ thực sự chưa được cấp: cho phép tiếp tục xử lý cùng quyền, vẫn chỉ một lần cấp.
- Nếu chưa truy cập được hệ thống: hiển thị chưa xác minh được và cho kiểm tra lại; không giả báo thành công hoặc giả báo chưa nhận.
- Nếu đổi tài khoản: chỉ hiển thị quyền và kết quả thuộc tài khoản hiện tại; không dùng kết quả lưu của tài khoản trước.

Nhánh chưa được cấp là trường hợp kiểm thử bổ sung. Nó không thay đổi dữ kiện gốc rằng trong ca mất phản hồi đã nêu, máy chủ **đã cấp** 100 vàng.

### AC05. Ca chặn quyền không hợp lệ

Bốn luồng phục hồi không đủ nếu bỏ điều kiện đủ quyền. Kiểm thử thêm tài khoản chưa hoàn thành Q01, yêu cầu tham chiếu sai mùa và yêu cầu không thuộc tài khoản đang đăng nhập. Kết quả mong đợi: không cấp thưởng trái quyền, không tiết lộ kết quả tài khoản khác và không hiển thị thành công sai.

Với một quyền không hợp lệ, tiêu chí là **không có bút toán cấp mới**, chứ không phải lúc nào cũng phải có một bút toán. Với quyền hợp lệ đã xử lý thành công, tiêu chí là **đúng một bút toán**.

### Kịch bản xuyên suốt và ngoại lệ cần giữ

Với P01 đủ điều kiện Q01/M01, bắt đầu từ quyền chưa được cấp và không có giao dịch khác: nhấn nhận → hệ thống ghi đúng một bút toán +100 → phản hồi bị mất → giao diện báo đang kiểm tra hoặc chưa thể xác minh → P01 nhấn lại → yêu cầu tìm về cùng kết quả đã cấp → P01 đóng và mở lại ứng dụng → xác minh lại đúng quyền → hiển thị đã nhận 100 vàng và số dư đã đối soát. Cuối kịch bản vẫn chỉ có một bút toán cho quyền P01/M01/Q01; hiển thị lại không làm số dư tăng thêm.

**Ngoại lệ:** nếu sau khi mở lại vẫn mất kết nối, giữ trạng thái chưa xác minh được và cho kiểm tra lại khi kết nối trở lại. Nếu đổi sang tài khoản khác không có quyền hợp lệ, không trả kết quả của P01 và không cấp thưởng. Nếu quyền hợp lệ thật sự chưa được cấp, tiếp tục xử lý cùng quyền theo AC04; không áp dụng nhánh này để sửa lại dữ kiện của ca đã ghi sổ nhưng mất phản hồi.

## 6. Nối hành vi giao diện với bằng chứng cấp thưởng

Tên trường dưới đây là đề xuất cho PRD để nhóm thống nhất, không phải mô tả một hệ thống nhật ký đã triển khai sẵn.

| Trường / dấu mốc | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| `account_ref` | Định danh tài khoản đã được xử lý phù hợp trong dữ liệu phân tích | Những quan sát này thuộc cùng tài khoản nào? |
| `season_id`, `quest_id`, `entitlement_ref` | Mùa, nhiệm vụ và danh tính quyền đã được máy chủ xác minh | Các yêu cầu có cùng quyền Q01/M01 không? |
| `interaction_ref` | Một lần người chơi nhấn hoặc yêu cầu kiểm tra từ giao diện | Người chơi thử bao nhiêu lần? |
| `request_ref` và dấu vết lần gửi | Liên kết từng yêu cầu truyền qua hệ thống | Phản hồi nào bị mất, lần truyền lại nào nối với lần trước? |
| `grant_ref` | Danh tính kết quả cấp thưởng và bút toán tương ứng | Các yêu cầu có trở về cùng một kết quả đã cấp không? |
| `eligible_at` | Mốc tài khoản đủ điều kiện theo định nghĩa đã thống nhất | Bắt đầu cửa sổ quan sát 60 giây từ lúc nào? |
| `confirmation_visible_at` | Mốc giao diện thực sự hiển thị xác nhận | Người chơi có thấy xác nhận đúng hạn không? |

Luồng liên kết mong muốn:

```mermaid
flowchart LR
    A["Lần nhấn hoặc mở lại màn"] --> B["interaction_ref"]
    B --> C["request_ref và dấu vết truyền lại"]
    C --> D["Quyền đã xác minh: tài khoản, M01, Q01"]
    D --> E["grant_ref của kết quả cấp thưởng"]
    E --> F["Bút toán thưởng của grant_ref"]
    E --> G["Phản hồi chứa kết quả đã xác nhận"]
    G --> H["Xác nhận thực sự hiển thị"]
    H --> I["confirmation_visible_at"]
```

Các sự kiện như `claim_requested`, `claim_check_pending`, `claim_result_received` và `claim_confirmation_visible` có thể giúp dựng lại hành trình. Phải thống nhất chính xác lúc nào sự kiện được phát: nhận phản hồi chưa đồng nghĩa với đã hiển thị; hiển thị lặp chưa đồng nghĩa với có thêm một người nhận.

Không dùng số lượt `claim_requested` làm số quyền nhận. Không dùng hai bản ghi hiển thị để kết luận có hai bút toán. Khi người chơi báo “tôi chưa nhận”, người điều tra cần nối lần nhấn với quyền, kết quả và sổ thưởng trước khi kết luận.

Nếu đo pilot, cần liên kết thêm phân nhóm và phiên đủ điều kiện. Thiếu sự kiện hiển thị không phải lý do tự loại tài khoản khỏi mẫu số. Trước khi diễn giải tác động, phải kiểm tra mất bản ghi, gán sai nhóm và khả năng nối dữ liệu. Chỉ thu thập các định danh cần thiết, giới hạn người được xem dữ liệu chi tiết và không đưa thông tin đăng nhập vào nhật ký.

## 7. Bàn giao dự án không đồng nghĩa với quyết định mở rộng sản phẩm

### Project UAT: có đáp ứng yêu cầu đã chốt không?

UAT là kiểm thử chấp nhận theo phạm vi bàn giao. Với PRD này, gói bằng chứng tối thiểu gồm:

- Các ca AC01–AC05 và các điều kiện thử đã dùng.
- Ảnh hoặc bản ghi trạng thái giao diện, dấu vết yêu cầu và kết quả cấp thưởng liên quan.
- Đối chiếu sổ thưởng theo quyền, bao gồm ca mất phản hồi và ca yêu cầu lặp.
- Bằng chứng mở lại ứng dụng khôi phục đúng kết quả; không chỉ thử lại trong một màn chưa đóng.
- Danh sách lỗi còn mở, ảnh hưởng và quyết định chấp nhận hoặc chặn bàn giao của người có trách nhiệm.

DA01 cho biết đối tác chậm **10 ngày làm việc**. Phản ứng phạm vi phù hợp là hoãn hoạt ảnh và bộ lọc lịch sử, nhưng giữ kiểm tra quyền, hiển thị trạng thái và đối soát số dư trước ra mắt. PRD cần ghi phụ thuộc nào đang chặn yêu cầu nào, ai cần xác nhận và mốc quyết định kế hoạch; dữ liệu đề bài chưa cung cấp tên người phụ trách hoặc ngày lịch cụ thể để điền thay họ.

Nếu một yêu cầu bắt buộc chưa kiểm chứng được vì phụ thuộc trễ, phải ghi rõ chưa đủ điều kiện nghiệm thu phần đó. Không đánh dấu hoàn tất chỉ vì màn hình đã dựng xong.

### Product pilot: có nên mở rộng giao diện mới không?

Pilot dùng để kiểm chứng giá trị và rủi ro trên nhóm người dùng theo thiết kế thử nghiệm. Nó trả lời câu hỏi khác với UAT. Một bản giao diện có thể đáp ứng các ca nghiệm thu nhưng vẫn không nên mở rộng nếu vượt ngưỡng an toàn trong pilot.

Trong bộ dữ liệu thực hành, đợt A và B là hai đợt độc lập. Không cộng dồn để làm bằng chứng nghiệm thu PRD. Riêng đợt B, giao diện mới có tỷ lệ phiên bị văng **1,4%**, vượt ngưỡng **1%**; vì vậy việc tăng tỷ lệ thấy xác nhận không đủ để cho phép mở rộng. Hướng xử lý của tình huống là dừng mở rộng, quay về giao diện ổn định trong khi xác minh nguyên nhân, chỉ thử lại sau khi kiểm tra bản sửa, luồng nhận lại và sổ thưởng.

Kết quả này không thay thế kiểm thử AC01–AC05. Ngược lại, các ca UAT đạt cũng không phủ nhận kết quả pilot. PRD cần giữ hai loại bằng chứng ở hai mục quyết định riêng.

Dữ liệu để tự kiểm chứng quyết định pilot, giữ nguyên hai đợt độc lập:

| Đợt | Nhóm | Tài khoản đã phân nhóm | Có bản ghi hiển thị | Xác nhận trong 60 giây | Phiên bị văng |
|---|---|---:|---:|---:|---:|
| A | Cũ | 6000 | 5900 | 4200 | 42 |
| A | Mới | 4000 | 3900 | 3200 | 28 |
| B | Cũ | 5000 | 4950 | 3500 | 30 |
| B | Mới | 5000 | 4940 | 3750 | 70 |

Thiết kế dự kiến chia 50/50 theo tài khoản; mỗi tài khoản có đúng một phiên đủ điều kiện. Đợt A kết thúc khi phát hiện bất thường phân nhóm. Đợt B dùng tập tài khoản khác sau khi sửa phân nhóm và xác minh lại nhật ký, đã đủ thời gian theo dõi; cả hai đợt không phát hiện cấp trùng. Không dùng số tài khoản có bản ghi hiển thị làm mẫu số, không cộng A vào B để tăng cỡ mẫu.

Chuỗi kiểm tra trước khi diễn giải: đối chiếu danh sách phân nhóm với tỷ lệ dự kiến → xác minh tài khoản không thuộc cả hai nhóm → nối phiên đủ điều kiện với đúng nhóm → nối yêu cầu, quyền, kết quả cấp và sự kiện hiển thị → kiểm tra mất bản ghi và mốc thời gian → đếm mỗi tài khoản tối đa một lần. Đợt A lệch 60/40 ngay từ đầu nên phải điều tra cơ chế phân nhóm; chỉ quan sát chênh lệch kết quả không sửa được lỗi thiết kế này. Thiếu bản ghi hiển thị có thể liên quan lỗi ứng dụng, nên tự loại các tài khoản đó sẽ thiên về những người đã có trải nghiệm được ghi nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Nếu lỗi thì cho nhận lại” | Không phân biệt lỗi phản hồi với lỗi cấp; có thể yêu cầu cấp thêm sau khi đã ghi sổ | Viết “Kiểm tra lại cùng quyền; nếu đã cấp thì trả kết quả đã có, không tạo bút toán mới” |
| Chỉ ghi “ẩn nút sau khi nhận” | Chỉ kiểm soát một màn hình, bỏ sót truyền lại, đồng thời hoặc mở lại ứng dụng | Yêu cầu mọi đường xử lý cùng quyền tuân thủ R02–R06; thử cả khi gửi hai yêu cầu cùng lúc |
| Hiển thị thành công khi gửi yêu cầu xong | Nhầm thông điệp đã gửi với kết quả cấp đã được xác nhận, gây thành công giả | Chỉ báo đã nhận khi có kết quả được hệ thống xác nhận; chưa biết thì báo đang kiểm tra |
| “Số dư phải tăng 100 ở mọi lần thử” | Đồng nhất mỗi lần nhấn với một quyền; dễ cộng lặp khi nhận lại phản hồi | Đúng một lần cấp +100 cho quyền; lấy lại cùng kết quả không tạo thay đổi thưởng mới |
| “Không cần lịch sử nên không cần đối soát” | Nhầm giao diện phụ trợ với tính đúng đắn của số dư | Hoãn bộ lọc lịch sử nhưng vẫn nối quyền, grant_ref và bút toán; đối soát số dư trước khi báo đã xác minh |
| “UAT đạt, mở cho tất cả” | Nhầm kiểm thử bàn giao với bằng chứng giá trị và an toàn, bỏ qua rủi ro pilot | Ghi hai quyết định riêng; pilot vượt 1% phiên bị văng thì dừng mở rộng dù AC đạt |
| Gộp A và B hoặc chỉ chia cho số có bản ghi hiển thị | Trộn hai tập thử độc lập và điều kiện hóa trên dữ liệu sau phân nhóm, che mất bất thường | Điều tra phân nhóm A; phân tích B riêng trên mọi tài khoản đã phân nhóm và báo cả dữ liệu thiếu |

## Bài thực hành

Bốn bài độc lập, tăng từ nhận diện bằng chứng đến xử lý biên và tổng hợp. Dùng dữ liệu giả lập của Hành Trình Sao, không gửi bản nháp ra ngoài.

### Bài 1. Viết vấn đề thay vì kết luận quá mức

**Đầu vào:** PV01 cho biết nút vẫn sáng làm người chơi tưởng chưa nhận; PV02 muốn xem số vàng đã cộng; GD01 có hai yêu cầu của P01 trỏ cùng quyền Q01/M01, chỉ một bút toán +100. Phản hồi sau khi cấp đã bị mất.

**Đầu ra:** viết đoạn vấn đề tối đa 100 từ, một giả thuyết cần kiểm chứng và hai kết luận chưa thể suy ra. Chỉ rõ bằng chứng nào nói về trải nghiệm, bằng chứng nào nói về sổ thưởng.

### Bài 2. Kiểm thử khôi phục và đủ quyền

**Đầu vào:** P01 đã đủ điều kiện Q01/M01 và đã được cấp 100 vàng nhưng mất phản hồi. P01 nhấn lại hai lần rồi đóng, mở lại ứng dụng khi vẫn mất mạng; sau đó có mạng trở lại. Không có giao dịch khác. Ca biên độc lập: tài khoản P02 chưa hoàn thành Q01 yêu cầu nhận thưởng.

**Đầu ra:** lập bảng cho bốn mốc “mất phản hồi / nhấn lại / mở lại khi mất mạng / kết nối trở lại”, mỗi mốc có trạng thái giao diện, kết quả cần tìm và số bút toán mong đợi cho P01. Viết thêm một tiêu chí Cho trước–Khi–Thì cho P02. Không suy ra số dư ban đầu vì đề không cho.

### Bài 3. Thu hẹp phạm vi mà không bỏ an toàn

**Đầu vào:** DA01 báo đối tác trễ 10 ngày làm việc. Nhóm có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử; kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư bắt buộc trước ra mắt. Chưa có ngày lịch hoặc người phụ trách được xác nhận; bằng chứng UAT mở lại ứng dụng chưa có.

**Đầu ra:** bảng năm hạng mục ghi bắt buộc/hoãn và điều kiện chấp nhận; một quyết định bàn giao nêu phần chưa đủ bằng chứng; hai câu hỏi cần chốt với nhóm, không tự gán người hoặc ngày. Giải thích vì sao bỏ bộ lọc không đồng nghĩa bỏ bằng chứng giao dịch.

### Bài 4. Tổng hợp PRD và bản nháp khuyến nghị

**Đầu vào:** PV01/PV02/GD01/DA01, các quy ước Q01/M01 và bảng hai đợt thử ở mục 7. Giữ 50/50 dự kiến, mẫu số mọi tài khoản đã phân nhóm, xác nhận trong 60 giây từ lúc đủ điều kiện, cải thiện tối thiểu 2 điểm phần trăm; dừng mở rộng nếu phiên bị văng vượt 1% hoặc phát hiện cấp trùng.

**Đầu ra:** một PRD ngắn gồm đủ sáu phần:

1. Vấn đề, mục tiêu và giả thuyết, phân biệt người chơi quan sát với giao dịch đã xác nhận.
2. Phạm vi bắt buộc và việc hoãn được khi đối tác trễ 10 ngày làm việc.
3. Bốn luồng thành công, mất phản hồi sau ghi sổ, gửi lại và mở lại; mỗi luồng có điều kiện, kết quả quan sát và bằng chứng sổ thưởng.
4. Quy tắc đủ quyền, chỉ một lần cấp, khôi phục cùng kết quả và ca không hợp lệ.
5. Sơ đồ nối lần nhấn, yêu cầu, quyền, kết quả cấp và hiển thị; chỉ rõ vì sao không đếm lần nhấn thành quyền.
6. Hai quyết định riêng: nghiệm thu Project UAT và mở rộng Product pilot. Đính kèm tính chênh lệch tuyệt đối, khoảng tin cậy 95% xấp xỉ cho hai tỷ lệ độc lập và tỷ lệ phiên bị văng từng nhóm ở B; giải thích bất thường A và không gộp đợt. Kết thúc bằng **bản nháp** gửi nhóm dự án nêu giao diện nên dùng và điều kiện thử lại, không thực hiện gửi.

Tự thử phản biện bằng P01: đã cấp +100, mất phản hồi, nhấn lại rồi đóng và mở lại ứng dụng, không có giao dịch khác. Bản PRD phải khiến người review biết cần quan sát gì để không nhầm “chưa nhìn thấy” với “chưa cấp”.

## Câu hỏi tự kiểm tra

1. Vì sao một mã yêu cầu mới không làm phát sinh quyền nhận mới?
2. Sự kiện “đã nhận phản hồi” khác sự kiện “xác nhận đã hiển thị” ở điểm nào khi đo 60 giây?
3. Vì sao khóa nút trong lúc chờ chưa chứng minh được không cấp trùng?
4. Nếu số dư hiện tại thay đổi do một giao dịch khác, “lấy lại cùng kết quả” có bắt buộc trả số dư cũ không? Vì sao?
5. Vì sao không nên chỉ phân tích những tài khoản có bản ghi hiển thị, ngay cả khi hai nhóm có số bản ghi gần bằng nhau?
6. Một PRD đã đạt các ca UAT có tự cho phép mở rộng pilot khi vượt ngưỡng phiên bị văng không? Phân biệt hai câu hỏi quyết định.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

**Vấn đề mẫu:** “Khi nhận Q01/M01, người chơi không thấy xác nhận dù máy chủ đã cấp 100 vàng, nên không biết nên chờ, nhấn lại hay thoát. Cần hiển thị trạng thái xác minh và cho lấy lại kết quả mà không cấp thêm.” PV01/PV02 mô tả nhận thức và nhu cầu; GD01 chứng minh một trường hợp có hai yêu cầu nhưng chỉ một bút toán. Giả thuyết: trạng thái đang kiểm tra và đường lấy lại kết quả sẽ tăng tỷ lệ thấy xác nhận đúng hạn. Chưa thể kết luận mọi lần thử đều an toàn hoặc vấn đề gốc là cấp trùng, vì dữ liệu hiện có không bao phủ các kết luận đó.

### Bài 2

| Mốc | Giao diện mong đợi | Kết quả của quyền P01/M01/Q01 | Bút toán thưởng |
|---|---|---|---|
| Mất phản hồi sau ghi sổ | Đang kiểm tra hoặc chưa thể xác minh, không báo chưa cấp | Đã có kết quả +100; ứng dụng chưa biết không xóa kết quả đó | Đúng một +100 |
| Nhấn lại hai lần | Tiếp tục kiểm tra; không mô tả một phần thưởng mới | Mọi lần gửi đều tìm cùng quyền, cùng kết quả cấp thưởng | Vẫn một +100 |
| Mở lại khi mất mạng | Chưa thể xác minh; có đường kiểm tra lại | Không lấy dữ liệu cục bộ trống làm căn cứ tạo quyền mới | Vẫn một +100 |
| Kết nối trở lại | Hiển thị đã nhận 100 vàng, đối soát số dư | Khôi phục đúng kết quả đã tồn tại | Vẫn một +100 |

Do không có giao dịch khác, sau đối soát số dư bằng số dư trước cộng 100; không bịa con số ban đầu và không cộng thêm mỗi lần hiển thị. Tiêu chí P02: **Cho trước** P02 chưa hoàn thành Q01/M01; **Khi** gửi yêu cầu nhận; **Thì** hệ thống từ chối đúng quyền, không có bút toán cấp mới, không hiển thị thành công và không tiết lộ kết quả của P01. Kiểm tra quyền là điều kiện bắt buộc chứ không chỉ là trạng thái của nút.

### Bài 3

| Hạng mục | Quyết định | Điều kiện chấp nhận |
|---|---|---|
| Kiểm tra quyền nhận | Bắt buộc | Xác minh đúng tài khoản/M01/Q01; chặn quyền không hợp lệ |
| Hiển thị trạng thái | Bắt buộc | Phân biệt đang kiểm tra, chưa xác minh và đã nhận; có luồng phục hồi |
| Đối soát số dư | Bắt buộc | Nối được quyền với cùng kết quả và đúng một bút toán khi đã cấp |
| Hoạt ảnh ăn mừng | Hoãn được | Không bỏ xác nhận thành công cần thiết |
| Bộ lọc lịch sử | Hoãn được | Vẫn giữ đường đối soát và bằng chứng sổ thưởng |

Có thể thống nhất phạm vi rút gọn hoặc bàn giao bản dự thảo; **chưa kết luận đủ điều kiện ra mắt/nghiệm thu toàn bộ**, vì thiếu bằng chứng mở lại ứng dụng. Hai câu hỏi cần chốt: “Ai chịu trách nhiệm xác nhận bằng chứng AC04 và phụ thuộc nào đang chặn?”; “Mốc quyết định kế hoạch nào khả thi sau khi xác minh tác động trễ 10 ngày làm việc?”. Bộ lọc chỉ là cách tìm trên giao diện; bằng chứng giao dịch vẫn cần để kiểm tra không cấp trùng và đối soát.

### Bài 4

PRD đạt khi có: vấn đề như Bài 1; phạm vi như Bài 3; R01–R06; đủ bốn AC01–AC04 cùng ca chặn quyền AC05; và sơ đồ liên kết như mục 6. Đặc biệt AC02 phải mất phản hồi **sau** một lần ghi sổ, AC03 phải thử cả gửi đồng thời, AC04 phải lấy lại kết quả sau đóng/mở và xử lý khi còn mất mạng. Mỗi ca tách bằng chứng giao diện khỏi kiểm tra bút toán; không chỉ so ảnh số dư hoặc kiểm tra nút đã bị ẩn. Các điểm này tạo thành một đặc tả kiểm thử được thay vì lời hứa “xử lý lỗi tốt”.

Với B, tính trên mọi tài khoản đã phân nhóm:

- Cũ: `p_c = 3500/5000 = 0,70`; mới: `p_m = 3750/5000 = 0,75`.
- Thay đổi tuyệt đối: `d = p_m - p_c = 0,05`, tức **5 điểm phần trăm**, không phải 5% tương đối.
- Sai số chuẩn cho chênh lệch hai tỷ lệ độc lập: `SE = sqrt(0,75 × 0,25/5000 + 0,70 × 0,30/5000) ≈ 0,008916`.
- Khoảng tin cậy 95% xấp xỉ: `d ± 1,96 × SE ≈ [0,0325; 0,0675]`, tức **[3,25; 6,75] điểm phần trăm**. Dưới giả định so sánh hợp lệ của B, cận dưới vượt mức giá trị tối thiểu 2 điểm; đây là bằng chứng cải thiện xác nhận, không phải bằng chứng an toàn toàn diện.
- Phiên bị văng: cũ `30/5000 = 0,6%`; mới `70/5000 = 1,4%`. Mới vượt ngưỡng 1%, nên **dừng mở rộng** dù không phát hiện cấp trùng.

A có 6000/10000 và 4000/10000, tức 60/40 thay vì 50/50; phải điều tra trước khi diễn giải tác động. B là tập tài khoản khác sau sửa phân nhóm; không cộng đợt. Ở B còn 50 tài khoản cũ và 60 tài khoản mới không có bản ghi hiển thị. Giữ họ trong mẫu số và điều tra khả năng thiếu nhật ký; chia 3500/4950 hay 3750/4940 sẽ trả lời một câu hỏi khác và có thể chọn lọc theo kết quả sau phân nhóm. Cần đối chiếu từ danh sách phân nhóm tới phiên, quyền, kết quả và hiển thị; không xem bản ghi thiếu là bằng chứng chắc chắn người chơi không thấy.

**Bản nháp khuyến nghị cho nhóm dự án, chưa gửi:** “Đề xuất chốt PRD rút gọn cho Q01/M01: hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử; giữ kiểm tra quyền, trạng thái, phục hồi kết quả và đối soát số dư. Chỉ nghiệm thu Project UAT khi đủ bằng chứng AC01–AC05 và xử lý lỗi chặn. Với Product pilot, phân tích B riêng cho thấy xác nhận trong 60 giây tăng 70% lên 75% nhưng phiên bị văng của giao diện mới là 1,4%, vượt 1%. Đề xuất dừng mở rộng, quay về giao diện ổn định trong khi xác minh nguyên nhân. Chỉ mở lại thử nghiệm sau khi kiểm tra bản sửa, luồng nhận lại và sổ thưởng; xác minh lại phân nhóm và nhật ký, áp dụng lại ngưỡng phiên bị văng và cấp trùng. Chưa có người phụ trách hoặc ngày lịch được xác nhận để cam kết thay nhóm.”

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Mã yêu cầu mô tả một lần truyền thông điệp; quyền dựa trên tài khoản, mùa và nhiệm vụ. Nhiều yêu cầu phải quay về cùng quyền, nên đổi mã yêu cầu không được cấp thêm.
2. Nhận phản hồi chưa bảo đảm người chơi nhìn thấy thông báo. Chỉ số 60 giây cần thời điểm xác nhận thực sự hiển thị so với lúc đủ điều kiện, đếm tối đa một lần mỗi tài khoản.
3. Truyền lại tự động, yêu cầu đồng thời hoặc phiên khác có thể vượt qua khóa nút. Phải kiểm tra hiệu ứng ghi sổ theo cùng quyền ở hệ thống, không chỉ hành vi một màn hình.
4. Không. Cần giữ cùng danh tính cấp thưởng và khoản +100; số dư hiện tại có thể đã thay đổi hợp lệ. Trả số dư cũ như số dư hiện tại hoặc cộng lại 100 đều sai, nên phải đối soát nguồn có thẩm quyền.
5. Sự thiếu bản ghi có thể liên quan lỗi hoặc trải nghiệm xấu sau phân nhóm; bỏ họ tạo chọn lọc. Số thiếu gần nhau không chứng minh việc thiếu là ngẫu nhiên, nên vẫn giữ mẫu số mọi tài khoản đã phân nhóm và điều tra.
6. Không. UAT hỏi có đáp ứng phạm vi và tiêu chí đã thống nhất không; pilot hỏi có tạo giá trị đủ lớn trong giới hạn rủi ro để mở rộng không. Vượt ngưỡng phiên bị văng chặn mở rộng dù nghiệm thu chức năng đạt.

</details>

## Checklist nghiệm thu

- [ ] Vấn đề dựa trên PV01/PV02; GD01 chỉ được dùng chứng minh giao dịch đã quan sát, không suy diễn toàn hệ thống.
- [ ] Quyền gắn đúng tài khoản/M01/Q01; điều kiện hoàn thành được hệ thống xác minh, có ca từ chối quyền không hợp lệ.
- [ ] Bốn luồng thành công, mất phản hồi sau ghi sổ, gửi lại và mở lại ứng dụng đều có điều kiện cùng kết quả quan sát được.
- [ ] AC mất phản hồi được thử sau khi cấp +100 thành công; chưa biết kết quả không bị viết thành chưa cấp.
- [ ] Yêu cầu lặp/đồng thời và mở lại lấy cùng kết quả; quyền đã cấp có đúng một bút toán, quyền không hợp lệ không có cấp mới.
- [ ] Trạng thái đang kiểm tra, chưa thể xác minh và đã nhận phân biệt rõ; mở lại khi mất mạng có đường kiểm tra lại.
- [ ] Lần nhấn, request_ref, quyền, grant_ref và sự kiện hiển thị nối được; kết quả tài khoản trước không lộ khi đổi tài khoản.
- [ ] Số dư được đối soát; hiển thị lại kết quả không làm tăng số dư lần nữa và không coi hai ảnh số dư là đủ bằng chứng sổ.
- [ ] Hoạt ảnh và bộ lọc lịch sử có thể hoãn nhưng kiểm tra quyền, trạng thái và đối soát vẫn bắt buộc trước ra mắt.
- [ ] Project UAT và Product pilot có hai mục quyết định riêng; không ghi UAT đạt nếu thiếu bằng chứng AC hoặc còn lỗi chặn.
- [ ] Phân tích B dùng mọi tài khoản đã phân nhóm, đếm tối đa một lần; không gộp A/B và không bỏ qua bất thường 60/40 của A.
- [ ] Mở rộng bị chặn khi phiên bị văng vượt 1% hoặc phát hiện cấp trùng; người phụ trách và ngày chưa xác nhận vẫn ghi là câu hỏi mở.

## Ghi nhớ

PRD tốt không chỉ nói người dùng sẽ bấm gì. Nó mô tả điều sản phẩm phải giữ đúng khi người dùng bấm lại, không thấy phản hồi hoặc rời đi rồi quay lại. Với Q01, trải nghiệm có thể thay đổi, nhưng một quyền nhận vẫn chỉ có một lần cấp 100 vàng và một kết quả có thể khôi phục.

## Tài liệu tham khảo

- [Atlassian: Product requirements document](https://www.atlassian.com/agile/product-management/requirements). Hướng dẫn chính thức về cấu trúc PRD, mục tiêu, giả định và yêu cầu; dùng để tổ chức tài liệu thống nhất giữa sản phẩm, thiết kế và kỹ thuật.
- [IREB: Certified Professional for Requirements Engineering](https://www.ireb.org/). Tra cứu giáo trình Foundation Level và thuật ngữ requirements engineering của IREB để làm rõ yêu cầu, ranh giới phạm vi và tiêu chí chất lượng yêu cầu.
- [ISTQB: International Software Testing Qualifications Board](https://www.istqb.org/). Tra cứu giáo trình Acceptance Testing về tiêu chí chấp nhận, kiểm thử theo yêu cầu và bằng chứng hỗ trợ quyết định nghiệm thu; không dùng nghiệm thu chức năng thay quyết định mở rộng pilot.
