# Liên kết sáng kiến với mục tiêu, giả thuyết và chỉ số thành công

> **Trọng tâm bài học:** Nối một sáng kiến trên lộ trình với vấn đề người dùng, mục tiêu kết quả, giả thuyết tác động và bộ chỉ số có định nghĩa kiểm chứng được. **Nguyên tắc cốt lõi:** Chốt cách đo và điều kiện ra quyết định trước khi xem kết quả; phát hành tính năng hay tăng chỉ số bề mặt chưa đủ chứng minh sáng kiến tạo giá trị.

## Mục tiêu học tập

- Phân biệt vấn đề, mục tiêu kết quả, sáng kiến, phương án giải pháp và đầu ra trong một chuỗi lập luận.
- Viết giả thuyết có đối tượng, thay đổi, cơ chế tác động và bằng chứng có thể bác bỏ.
- Thiết kế bộ chỉ số chính, chẩn đoán, bảo vệ và hợp đồng đo lường có tử số, mẫu số, cửa sổ rõ ràng.
- Tính đúng chênh lệch điểm phần trăm, mức tăng tương đối và phân biệt kết quả mô tả với kết luận tác động.
- Soạn một cập nhật lộ trình có quyết định tiếp tục, chỉnh phương án, học thêm hoặc dừng dựa trên bằng chứng.

Một lộ trình sản phẩm chỉ liệt kê “làm tính năng A, tích hợp B, sửa màn hình C” chưa giải thích vì sao những việc đó đáng làm. Để dùng lộ trình như một công cụ ra quyết định, Product Manager cần nối mỗi sáng kiến với một vấn đề người dùng, một mục tiêu kết quả, giả thuyết về cơ chế tạo ra thay đổi và bằng chứng có thể kiểm tra.

Bài học này tập trung vào cách xây dựng mối liên kết đó trong quản lý sản phẩm: từ xác định vấn đề, kiểm chứng giả thuyết đến lựa chọn chỉ số và điều chỉnh lộ trình. Hoàn thành bài, bạn có thể viết một bản mô tả sáng kiến có căn cứ, định nghĩa rõ thành công và giải thích khi nào nên tiếp tục, thay đổi hoặc dừng đầu tư.

## 1. Từ danh sách công việc đến chuỗi lập luận có thể kiểm tra

Một chuỗi liên kết hữu ích gồm sáu mắt xích chính, kèm vòng phản hồi để ra quyết định:

```mermaid
flowchart TD
    A["Vấn đề của nhóm người dùng"] --> B["Mục tiêu kết quả cần thay đổi"]
    B --> C["Giả thuyết về cơ chế tác động"]
    C --> D["Sáng kiến và phương án thử"]
    D --> E["Hành vi có thể quan sát"]
    E --> F["Đo chỉ số chính, bảo vệ và chất lượng dữ liệu"]
    F --> G{"Bằng chứng đủ tin cậy và an toàn?"}
    G -->|Có| H["Đối chiếu tác động với ngưỡng đầu tư"]
    G -->|Chưa| I["Sửa cách đo, thu hẹp hoặc học thêm"]
    H --> J["Mở rộng, chỉnh phương án hoặc dừng"]
    I --> C
    J --> B
```

Đọc ngược chuỗi này cũng quan trọng. Khi một sáng kiến được đề xuất, hãy hỏi:

- Nếu triển khai thành công về kỹ thuật, người dùng sẽ làm gì khác đi?
- Vì sao hành vi đó giúp giải quyết vấn đề đã xác định?
- Hành vi đó đóng góp cho mục tiêu sản phẩm nào?
- Quan sát nào sẽ khiến nhóm thừa nhận cách giải quyết hiện tại không hiệu quả?

Nếu không trả lời được, sáng kiến chưa đủ rõ để được trình bày như một cam kết đầu tư. Nó có thể vẫn đáng dành một khoảng khám phá, nhưng không nên được che giấu dưới dạng một dự án đã chắc chắn tạo giá trị.

### Phân biệt các cấp độ

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Vấn đề người dùng | Ai đang gặp trở ngại gì? | Trưởng nhóm tạo không gian làm việc nhưng đồng đội chưa tham gia, khiến công việc vẫn diễn ra qua tin nhắn riêng. |
| Mục tiêu kết quả | Trạng thái nào cần tốt hơn? | Tăng tỷ lệ nhóm mới bắt đầu cộng tác thực chất trong bảy ngày đầu. |
| Sáng kiến | Nhóm đầu tư vào hướng tác động nào? | Giảm trở ngại đưa đồng đội vào công việc đầu tiên. |
| Phương án giải pháp | Có thể thay đổi sản phẩm bằng cách nào? | Đặt lời mời có ngữ cảnh sau khi người dùng hoàn thành nhiệm vụ đầu tiên. |
| Đầu ra | Nhóm đã giao cái gì? | Luồng mời mới đã được phát hành cho nhóm thử nghiệm. |
| Kết quả | Hành vi hoặc giá trị nào đã thay đổi? | Nhiều không gian mới có hai thành viên cùng hoàn thành công việc hơn. |

Một sáng kiến có thể gồm nhiều phương án hoặc thử nghiệm. Không cần đồng nhất sáng kiến với một tính năng cụ thể ngay từ đầu. Cách đặt tên theo vấn đề hoặc kết quả giữ được khả năng đổi giải pháp khi bằng chứng thay đổi.

## 2. Bắt đầu bằng mục tiêu đủ rõ để định hướng lựa chọn

Mục tiêu không chỉ là một con số. Nó cần xác định đối tượng, thay đổi mong muốn, mốc xuất phát và thời hạn. Một cách viết:

> Trong [khoảng thời gian], cải thiện [kết quả của nhóm người dùng] từ [mốc xuất phát] đến [mức mục tiêu], đồng thời không làm xấu đi [điều kiện cần bảo vệ].

Ví dụ xuyên suốt bài là tình huống giả định của **NhómViệc**, một sản phẩm quản lý công việc cho nhóm nhỏ. Tất cả số liệu dưới đây phục vụ học tập, không phải dữ liệu thị trường hay chuẩn ngành.

**Mục tiêu O-01:** Trong chu kỳ 12 tuần tiếp theo, tăng tỷ lệ không gian làm việc mới đạt cộng tác ban đầu trong bảy ngày từ 25% lên 35%, không làm giảm rõ rệt khả năng hoàn thành công việc đầu tiên và không tăng lời mời gây phiền vượt ngưỡng đã thống nhất.

Mốc 25% được tính từ 400 không gian đạt điều kiện trên 1.600 không gian hợp lệ trong một nhóm đăng ký đã đủ thời gian quan sát. Con số 35% là mục tiêu lập kế hoạch của sản phẩm, không phải một kết quả được đảm bảo bởi sáng kiến sắp làm.

### Kiểm tra chất lượng mục tiêu

1. **Có liên quan đến giá trị người dùng không?** “Cùng hoàn thành công việc” gần với lợi ích cộng tác hơn “mở màn hình mời”.
2. **Có thuộc phạm vi tác động của nhóm không?** Nhóm có thể thay đổi hành trình bắt đầu sử dụng; không thể tự kiểm soát mọi yếu tố ảnh hưởng đến doanh thu công ty.
3. **Có đủ hẹp không?** Một mục tiêu vừa tăng thu hút, kích hoạt, giữ chân và doanh thu thường không giúp phân xử đánh đổi.
4. **Có định nghĩa đo được không?** “Cộng tác thực chất” phải được chuyển thành một quy tắc đếm cụ thể.
5. **Có đánh đổi cần công khai không?** Tăng lời mời bằng cách ép gửi tới toàn bộ danh bạ có thể tăng một chỉ số nhưng phá hỏng niềm tin.

Nếu doanh nghiệp dùng mục tiêu và kết quả then chốt, sáng kiến nên chỉ rõ mình hỗ trợ kết quả then chốt nào. Không cần gắn mọi sáng kiến với tất cả mục tiêu để trông quan trọng. Một mục tiêu chính rõ ràng thường có ích hơn nhiều liên kết mơ hồ.

## 3. Viết giả thuyết như một lời giải thích có thể sai

Giả thuyết tốt chứa cả tác động kỳ vọng lẫn lý do tác động xảy ra:

> Với [đối tượng và bối cảnh], nếu [thay đổi sản phẩm], thì [hành vi hoặc kết quả] sẽ thay đổi, bởi vì [cơ chế]. Ta sẽ kiểm tra qua [bằng chứng], trong [cửa sổ quan sát].

Với NhómViệc:

> Với không gian làm việc mới dành cho nhóm nhỏ, nếu người tạo được gợi ý mời một đồng đội ngay sau khi hoàn thành công việc đầu tiên, kèm mô tả rõ người được mời sẽ cùng làm việc gì, thì nhiều không gian sẽ có hai thành viên hoàn thành công việc trong bảy ngày đầu hơn. Cơ chế kỳ vọng là người tạo đã hiểu giá trị ban đầu, còn người nhận lời mời nhìn thấy một công việc cụ thể thay vì một yêu cầu đăng ký chung chung.

Đây vẫn là giả thuyết, không phải kết luận. Có thể người dùng không mời đồng đội vì chính sách của công ty, thiếu quyền quyết định hoặc vì công việc chưa phù hợp để cộng tác. Thay đổi vị trí nút mời sẽ không tự giải quyết các nguyên nhân đó.

### Tách giả thuyết lớn thành các giả định

| Giả định | Nếu sai thì điều gì xảy ra? | Cách học phù hợp |
|---|---|---|
| Người tạo thật sự muốn cộng tác trong tuần đầu. | Lời mời xuất hiện đúng lúc nhưng không đáp ứng nhu cầu. | Phỏng vấn theo tình huống sử dụng, xem lại hành trình của người mới. |
| Sau công việc đầu tiên là thời điểm người tạo hiểu giá trị. | Gợi ý vẫn xuất hiện quá sớm hoặc quá muộn. | Quan sát phiên sử dụng và thử nguyên mẫu. |
| Người nhận hiểu lời mời và có quyền truy cập đúng công việc. | Có gửi lời mời nhưng không có cộng tác tiếp theo. | Kiểm tra khả dụng, quyền truy cập và nội dung lời mời. |
| Hệ thống ghi nhận đúng danh tính thành viên và sự kiện hoàn thành. | Nhóm tưởng có kết quả dù chỉ do lỗi đo lường. | Kiểm tra dữ liệu với các hành trình đã biết kết quả. |
| Cộng tác ban đầu phản ánh giá trị bền vững. | Chỉ số bảy ngày tăng nhưng người dùng không quay lại. | Theo dõi sử dụng và cộng tác ở tuần thứ tư. |

Ưu tiên kiểm tra giả định vừa thiếu bằng chứng vừa có khả năng làm sáng kiến thất bại. Không cần triển khai toàn bộ giải pháp để học rằng người nhận không hiểu lý do họ được mời.

### Tránh giả thuyết không thể bác bỏ

- **Yếu:** “Làm trải nghiệm mời tốt hơn sẽ cải thiện trải nghiệm.”
- **Rõ hơn:** “Đặt lời mời có ngữ cảnh sau công việc đầu tiên sẽ tăng tỷ lệ cộng tác bảy ngày ở không gian mới, mà không làm giảm tỷ lệ hoàn thành công việc đầu tiên quá hai điểm phần trăm.”

Cụm “tốt hơn” không có đối tượng, cách đo hay điều kiện thất bại. Một giả thuyết hữu ích phải cho phép nhóm gặp bằng chứng trái kỳ vọng.

## 4. Xây bộ chỉ số, không chỉ chọn một con số thuận tiện

### 4.1. Chỉ số kết quả chính

Chỉ số chính phản ánh kết quả trực tiếp mà sáng kiến có trách nhiệm cải thiện. Với ví dụ này, đó là **A7: tỷ lệ không gian mới đạt cộng tác ban đầu trong bảy ngày**.

Không chọn số lần hiển thị gợi ý hoặc số lượt bấm nút làm chỉ số thành công chính. Chúng giúp hiểu hành trình, nhưng chưa chứng minh rằng người dùng nhận được giá trị cộng tác.

Một sáng kiến nên có một chỉ số chính đủ rõ để phân xử kết quả. Có thể theo dõi nhiều chỉ số bổ sung, nhưng không nên chờ đến cuối rồi chọn chỉ số tăng đẹp nhất để tuyên bố thắng.

### 4.2. Chỉ số chẩn đoán

Chỉ số chẩn đoán giúp biết cơ chế đang hoạt động hoặc đứt ở đâu:

```text
Không gian mới hợp lệ
  → người tạo hoàn thành công việc đầu tiên
  → người tạo nhìn thấy gợi ý mời
  → gửi ít nhất một lời mời
  → có đồng đội tham gia
  → thành viên thứ hai hoàn thành công việc
  → đạt A7
```

Không phải mọi không gian đều đi qua đúng chuỗi này. Người dùng có thể mời đồng đội bằng đường khác; thành viên thứ hai có thể hoàn thành công việc trước người tạo. Vì vậy, phễu chẩn đoán mô tả một hành trình cụ thể, còn A7 cần được tính theo định nghĩa độc lập trên toàn bộ không gian hợp lệ.

Khi báo cáo tỷ lệ ở từng bước, ghi rõ mẫu số. “40% chấp nhận lời mời” có thể là tỷ lệ lời mời được chấp nhận trên số lời mời đã gửi, hoặc tỷ lệ không gian có người tham gia trên số không gian mới. Hai phép đo không thay thế nhau.

### 4.3. Chỉ số bảo vệ

Chỉ số bảo vệ đặt giới hạn cho các tác động không mong muốn. Trong tình huống NhómViệc:

- Tỷ lệ không gian có người tạo hoàn thành công việc đầu tiên trong 24 giờ không giảm quá 2 điểm phần trăm so với đối chứng.
- Số không gian phát sinh khiếu nại về lời mời không mong muốn trong bảy ngày, tính trên 1.000 không gian mới hợp lệ, không tăng quá 2 so với đối chứng.
- Không có sự cố nghiêm trọng về cấp quyền hoặc lộ thông tin công việc qua lời mời.

Các ngưỡng trên là lựa chọn minh họa của tình huống. Đội sản phẩm cần xác định ngưỡng theo mức rủi ro, lịch sử sản phẩm và khả năng quan sát thực tế. Chỉ số khiếu nại hiếm cần đủ thời gian và dữ liệu; “chưa thấy khiếu nại” không đồng nghĩa đã chứng minh an toàn.

### 4.4. Chỉ số dài hạn và chất lượng dữ liệu

Theo dõi thêm tỷ lệ không gian còn cộng tác ở tuần thứ tư để kiểm tra liệu A7 có dẫn tới sử dụng bền vững. Đây là tín hiệu đến chậm hơn, nên lộ trình phải ghi rõ thời điểm có thể đọc được.

Đồng thời kiểm tra tỷ lệ sự kiện thiếu mã không gian, sự kiện lặp và sai lệch giữa nhật ký nghiệp vụ với báo cáo. Nếu dữ liệu không đáng tin, kết luận phù hợp là **chưa đủ cơ sở đánh giá**, không phải sáng kiến thành công hoặc thất bại.

### Dẫn dắt và theo sau phụ thuộc vào mục tiêu

Lượt gửi lời mời có thể là chỉ số dẫn dắt đối với cộng tác bảy ngày; A7 lại có thể là chỉ số dẫn dắt đối với giữ chân. Tuy nhiên, tương quan giữa các chỉ số chưa đủ chứng minh quan hệ nhân quả. Tăng lời mời không đảm bảo tăng giá trị, và tăng A7 cũng chưa tự chứng minh doanh thu sẽ tăng.

## 5. Viết “hợp đồng đo lường” trước khi triển khai

Một tên chỉ số chưa phải một định nghĩa đo lường. “Tỷ lệ kích hoạt” có thể cho ra các kết quả khác nhau nếu các nhóm dùng cửa sổ, đối tượng hoặc điều kiện tính khác nhau.

### Định nghĩa A7 cho tình huống NhómViệc

| Thành phần | Quy định trong ví dụ |
|---|---|
| Đơn vị phân tích | Một không gian làm việc, định danh bằng `workspace_id`. |
| Đối tượng | Không gian nhóm mới được tạo trong thời gian tuyển vào thử nghiệm, thuộc các gói và thị trường đã xác định trước. |
| Loại trừ | Không gian nội bộ, tài khoản kiểm thử và hành vi tự động đã được nhận diện theo quy tắc có trước thử nghiệm. Không loại vì người dùng không nhìn thấy gợi ý hoặc không mời ai. |
| Thời điểm bắt đầu | Thời điểm tạo không gian, ghi nhận từ hệ thống phía máy chủ. |
| Cửa sổ A7 | Từ lúc tạo, kể cả thời điểm bắt đầu, đến trước thời điểm tròn 168 giờ. |
| Điều kiện đạt | Trong cửa sổ đó, ít nhất hai tài khoản thành viên thật khác nhau, mỗi tài khoản hoàn thành ít nhất một nhiệm vụ hợp lệ trong cùng không gian. |
| Nhiệm vụ hợp lệ | Nhiệm vụ công việc do người dùng tạo; không tính nhiệm vụ hướng dẫn, bản demo, thao tác của bot hoặc thao tác hoàn thành do hệ thống tự sinh. |
| Tử số | Số không gian hợp lệ đạt điều kiện A7, mỗi không gian được đếm tối đa một lần. |
| Mẫu số | Toàn bộ không gian hợp lệ thuộc nhóm đang phân tích và đã đủ 168 giờ quan sát. Không gian ngừng dùng vẫn ở mẫu số. |
| Xử lý thời gian | Dùng mốc thời gian UTC của sự kiện nghiệp vụ; hiển thị ngày địa phương chỉ phục vụ đọc báo cáo. |
| Xử lý sự kiện | Khử trùng theo mã sự kiện; chỉ chấp nhận hành động hoàn thành được máy chủ xác nhận. |
| Độ trễ báo cáo | Chờ đủ 168 giờ và thêm khoảng chốt dữ liệu đã thống nhất với nhóm dữ liệu; ví dụ thêm 24 giờ để xử lý sự kiện đến muộn. |
| Trách nhiệm | PM sở hữu quyết định; người phụ trách phân tích sở hữu truy vấn; kỹ sư phụ trách xác nhận sự kiện và tính toàn vẹn của dữ liệu. |

Công thức:

```text
A7 = số không gian đạt điều kiện cộng tác trong 168 giờ
     / số không gian hợp lệ đã đủ thời gian quan sát
```

Đây là một chỉ báo thay thế cho giá trị cộng tác, không phải định nghĩa hoàn hảo của mọi hành vi có giá trị. Nhóm cần tiếp tục đối chiếu với nghiên cứu người dùng và sử dụng dài hạn. Không nên điều chỉnh sản phẩm chỉ để người dùng hoàn thành những nhiệm vụ vô nghĩa cho đủ điều kiện A7.

### Những chi tiết dễ làm sai kết quả

**Nhóm mới chưa đủ tuổi quan sát.** Không trộn không gian mới tạo hôm qua với không gian đã có đủ bảy ngày. Nếu báo cáo khi nhóm chưa trưởng thành, A7 sẽ bị kéo xuống vì thiếu thời gian, không nhất thiết vì sản phẩm kém hơn.

**Một người có nhiều không gian.** Nếu cùng người dùng nhận cả hai trải nghiệm, họ có thể mang hành vi từ nhóm này sang nhóm khác. Thiết kế phân nhóm cần xem xét mức giao thoa này trước khi chốt đơn vị thử nghiệm.

**Thay đổi điều kiện đếm giữa chừng.** Nếu trước đây nhiệm vụ demo được tính nhưng nay bị loại, mốc 25% cũ không còn trực tiếp so sánh được. Cần tính lại mốc xuất phát theo định nghĩa mới hoặc công khai rằng chuỗi số liệu bị gián đoạn.

**Chỉ nhìn người đã tiếp xúc.** Nếu chỉ đo người đã thấy gợi ý, nhóm loại bỏ những người không đi tới bước đó. Kết quả không còn đại diện cho toàn bộ không gian mới mà mục tiêu đã nêu.

**Loại bỏ không gian đã rời bỏ.** Việc họ ngừng dùng là một phần kết quả, không phải lý do để làm nhỏ mẫu số. Cách lưu giữ dữ liệu và định danh phải tuân theo yêu cầu bảo vệ dữ liệu, nhưng không được âm thầm đổi định nghĩa chỉ số.

## 6. Sản phẩm mẫu: bản mô tả và quyết định cho sáng kiến I-04

Bản mô tả ngắn nên đủ để người đọc truy được từ công việc đến kết quả, thay vì phải tìm trong nhiều cuộc họp. Tình huống đầu-cuối dưới đây dùng NhómViệc: xuất phát từ A7 = 400/1.600 = 25%, đặt mục tiêu O-01 đạt 35% trong 12 tuần, chọn giả thuyết mời có ngữ cảnh, thiết kế cách kiểm chứng rồi cập nhật quyết định. Mọi dữ kiện và quy tắc quyết định của sản phẩm mẫu đều là minh họa học tập, không phải kết quả nghiên cứu đã diễn ra.

### Ví dụ: sáng kiến I-04

| Trường | Nội dung |
|---|---|
| Tên sáng kiến | Đưa đồng đội vào công việc đầu tiên. |
| Mục tiêu chính | O-01: tăng A7 từ 25% lên 35% trong chu kỳ 12 tuần. |
| Vấn đề và đối tượng | Người tạo không gian cho nhóm nhỏ hiểu lợi ích cá nhân ban đầu nhưng khó biến nó thành một hoạt động chung. |
| Bằng chứng cần xác nhận | Người dùng có nhu cầu cộng tác ngay tuần đầu; thời điểm và nội dung lời mời hiện tại là trở ngại đáng kể. Không coi đây là dữ kiện đã được chứng minh. |
| Giả thuyết | Lời mời gắn với công việc và xuất hiện sau thành công đầu tiên giúp người tạo mời đúng người, người nhận hiểu việc cần làm. |
| Phương án đầu tiên | Gợi ý mời sau lần hoàn thành nhiệm vụ đầu; nội dung nêu công việc liên quan; người dùng có thể bỏ qua. |
| Ngoài phạm vi | Đồng bộ toàn bộ danh bạ, tự động gửi hàng loạt, thiết kế lại toàn bộ phân quyền và mọi màn hình bắt đầu sử dụng. |
| Chỉ số chính | A7 theo định nghĩa thống nhất. |
| Kỳ vọng đóng góp | Tạo mức tăng đủ đáng kể để tiếp tục đầu tư; ví dụ chọn trước mức tăng hữu ích tối thiểu là 5 điểm phần trăm. Đây không phải cam kết đạt toàn bộ mục tiêu 35%. |
| Chẩn đoán | Tiếp xúc gợi ý, gửi lời mời, đồng đội tham gia, thời gian đến hành động công việc đầu tiên của người được mời. |
| Bảo vệ | Hoàn thành công việc đầu tiên, khiếu nại lời mời, sự cố quyền truy cập. |
| Phụ thuộc | Định danh không gian và người dùng nhất quán; sự kiện được kiểm tra; luồng cấp quyền lời mời hoạt động đúng. |
| Chủ sở hữu | Một PM chịu trách nhiệm quyết định; thiết kế, kỹ thuật và phân tích có phần việc, người phụ trách cụ thể trong kế hoạch thực thi. |
| Cửa ra quyết định | Rà soát giả định trước xây dựng; rà soát dữ liệu trước thử nghiệm; đọc kết quả khi nhóm đủ thời gian quan sát; kiểm tra tiếp ở tuần thứ tư. |

### Phân biệt ba loại ngưỡng

- **Mục tiêu sản phẩm:** A7 đạt 35% trong chu kỳ. Có thể cần nhiều sáng kiến và chịu ảnh hưởng của thay đổi cơ cấu người dùng.
- **Mức tác động đáng đầu tư:** Ví dụ sáng kiến cần tạo ít nhất 5 điểm phần trăm cải thiện để bù chi phí và rủi ro. Đây là ngưỡng giá trị kinh tế hoặc chiến lược do nhóm lựa chọn.
- **Ngưỡng an toàn:** Ví dụ không chấp nhận sự cố lộ dữ liệu dù A7 tăng. Đây không phải thứ được bù trừ bằng một chỉ số tăng trưởng tốt.

Không gộp cả ba thành “KPI tăng”. Chúng phục vụ những quyết định khác nhau.

### Bộ quy tắc nghiệm thu và ra quyết định hoàn chỉnh

Bảng dưới là phần bàn giao cùng bản mô tả I-04. “Cho phép đánh giá mở rộng” vẫn cần PM phê duyệt theo kế hoạch thử nghiệm đã chốt; bảng không thay thế thiết kế thống kê hoặc quy trình xử lý sự cố của tổ chức.

| Mã | Điều kiện đầu vào | Hành động và đầu ra bắt buộc |
|---|---|---|
| R1 | Chưa có bằng chứng người tạo muốn cộng tác sớm hoặc người nhận hiểu lời mời. | Giữ trạng thái **Khám phá**; thiết kế và PM xác nhận trở ngại qua quan sát, nguyên mẫu và dữ liệu hành trình trước khi chốt xây dựng. |
| R2 | Phương án đủ rõ nhưng chưa nghiệm thu định danh, sự kiện, phân nhóm hoặc quyền truy cập. | Chưa mở thử nghiệm tác động; kỹ thuật và phân tích đối soát các hành trình đã biết kết quả, xác nhận hợp đồng A7 ở mục 5. |
| R3 | Có sự cố nghiêm trọng về cấp quyền hoặc lộ thông tin công việc. | Tạm dừng thay đổi, ngăn tiếp tục cấp quyền sai và chuyển quy trình ứng phó; ghi nhận sự cố, không bù trừ bằng A7 tăng. |
| R4 | Dữ liệu thiếu, lặp, phân nhóm sai hoặc chưa đủ cửa sổ A7 và độ trễ chốt. | Chặn kết luận tác động; ghi cụ thể lỗi hoặc phần dữ liệu còn chờ và người chịu trách nhiệm kiểm tra lại. Không âm thầm bỏ các không gian bất lợi. |
| R5 | Dữ liệu tin cậy nhưng hoàn thành việc đầu giảm quá 2 điểm phần trăm hoặc khiếu nại tăng quá 2 không gian trên 1.000 so với đối chứng. | Không mở rộng; PM và thiết kế điều tra tác hại, quyết định thu hẹp hoặc sửa phương án. Khi dữ liệu hiếm còn bất định, ghi “chưa xác nhận an toàn”, không coi là đạt. |
| R6 | Qua các cửa an toàn và chất lượng, nhưng tác động A7 chưa đủ rõ để đối chiếu mức hữu ích 5 điểm phần trăm. | Ghi **Chờ bằng chứng**; PM và phân tích đánh giá chi phí học thêm theo kế hoạch đã chốt, không kéo dài đến khi có kết quả đẹp. |
| R7 | Chất lượng và bảo vệ đạt; phân tích theo kế hoạch cung cấp đủ bằng chứng tác động A7 đáng đầu tư. | Cho phép đánh giá mở rộng có kiểm soát; PM ghi lý do, phạm vi, người theo dõi và mốc kiểm tra cộng tác tuần thứ tư. Nếu tác động rõ là không đáng đầu tư, dừng hoặc đổi phương án thay vì mở rộng. |

Áp dụng theo thứ tự: sự cố R3 được xử lý ngay ở bất kỳ giai đoạn nào; lỗi dữ liệu R4 chặn diễn giải tăng trưởng; chỉ xét R6–R7 sau khi qua các cửa trước đó. Định nghĩa “đủ bằng chứng” phải được thống nhất trong kế hoạch phân tích trước thử nghiệm, không chọn sau khi thấy kết quả.

**Bản cập nhật đầu ra khi nhận bảng minh họa ở mục 8:**

| Trường bàn giao | Giá trị đã điền |
|---|---|
| Liên kết truy vết | I-04 → O-01 → giả thuyết lời mời có ngữ cảnh → A7 theo hợp đồng mục 5. |
| Kết quả mô tả | Đối chứng 250/1.000 = 25%; trải nghiệm mới 310/1.000 = 31%; chênh lệch +6 điểm phần trăm, tương đối +24%. |
| Khoảng cách mục tiêu | 31% vẫn thấp hơn mục tiêu 35% của chu kỳ 4 điểm phần trăm. Không quy toàn bộ mục tiêu cho I-04. |
| Bằng chứng còn thiếu | Độ bất định của tác động, chất lượng phân nhóm/sự kiện, chỉ số bảo vệ và kết quả cộng tác tuần thứ tư. |
| Quyết định hiện tại | **Chờ bằng chứng, chưa phê duyệt mở rộng** theo R4–R6; +6 điểm phần trăm là ước lượng mô tả, chưa chứng minh tác động thật vượt 5 điểm phần trăm. |
| Trách nhiệm và mốc | Phân tích đối soát dữ liệu và đánh giá độ bất định; kỹ thuật xác nhận sự kiện/quyền truy cập; PM ra quyết định sau chốt cửa sổ A7 cộng độ trễ, rồi rà soát tuần thứ tư khi nhóm đủ tuổi. |

### Vì sao chọn thiết kế này?

1. **Mã ổn định và một mục tiêu chính:** I-04 vẫn truy về O-01 khi đổi tên hoặc đổi giao diện. Nhóm có thể bỏ gợi ý mời để thử cách khác mà không đánh mất vấn đề cần giải quyết.
2. **Đo trên toàn bộ không gian được phân nhóm:** Tránh chọn riêng những người đã thấy gợi ý, vì việc đi tới gợi ý có thể chính là kết quả của thay đổi. Phễu mời vẫn được giữ để giải thích cơ chế, không thay A7.
3. **Tách giá trị, an toàn và độ tin cậy:** Mức +5 điểm phần trăm quyết định giá trị đầu tư; các ngưỡng bảo vệ giới hạn tác hại; chất lượng dữ liệu quyết định có được đọc kết quả hay không. Tách riêng giúp không lấy tăng trưởng che lỗi quyền truy cập.
4. **Tách giao hàng khỏi chứng minh kết quả:** Có thể nghiệm thu luồng mời nhưng kết quả vẫn đang chờ đủ cửa sổ. Lộ trình vì vậy hiển thị được cả tiến độ thực thi lẫn phần chưa biết.

**Nhánh ngoại lệ:** Một người có thể thuộc nhiều không gian, nhận cả luồng cũ và mới. Trước thử nghiệm, nhóm phải đánh giá giao thoa, chọn cấp phân nhóm phù hợp như tổ chức nếu cần và cập nhật kế hoạch phân tích. Nếu phát hiện sau khi chạy, gắn cờ giới hạn, nhờ phân tích đánh giá lại tính hợp lệ; không tự loại những người này sau khi biết kết quả để làm đẹp A7. Với không gian chưa đủ 168 giờ, giữ trạng thái “chưa trưởng thành”, chờ đúng mốc và độ trễ thay vì coi là không đạt.

## 7. Thiết kế cách kiểm chứng phù hợp với độ chắc chắn hiện tại

### 7.1. Khám phá trước khi xây dựng rộng

Khi chưa biết trở ngại thật sự, ưu tiên thu thập bằng chứng về vấn đề và cơ chế:

- Quan sát người tạo tìm cách đưa đồng đội vào một công việc thật.
- Kiểm tra người nhận có hiểu lời mời và biết bước tiếp theo không.
- Thử nguyên mẫu để phát hiện nhầm lẫn về quyền truy cập hoặc lý do gửi lời mời.
- Đối chiếu các hành trình với dữ liệu định lượng để xem trở ngại có xuất hiện ở nhóm đủ lớn không.

Phỏng vấn và thử khả dụng có thể giải thích cơ chế, nhưng không tự cho biết một thay đổi sẽ nâng A7 thêm bao nhiêu trên toàn bộ người dùng mới.

### 7.2. Thử nghiệm tác động khi đã có phương án đủ rõ

Nếu điều kiện phù hợp, có thể phân ngẫu nhiên không gian mới hợp lệ vào trải nghiệm hiện tại và trải nghiệm mới. Việc phân nhóm xảy ra trước khi người dùng có cơ hội tiếp xúc thay đổi, không phải sau khi họ đã bấm mời.

Cần thống nhất trước:

1. Đối tượng, đơn vị phân nhóm và cách xử lý người dùng xuất hiện ở nhiều không gian.
2. Chỉ số chính, chỉ số bảo vệ và các phân tích phụ đã dự kiến.
3. Mức tác động cần phát hiện, lượng dữ liệu và thời gian cần thiết với sự hỗ trợ của người có chuyên môn phân tích.
4. Cách chốt dữ liệu sau khi đủ cửa sổ A7, thay vì dừng khi đường biểu diễn vừa thuận lợi.
5. Điều kiện dừng vì sự cố, sai dữ liệu hoặc ảnh hưởng xấu đáng kể.
6. Cách xử lý các thay đổi sản phẩm khác chạy đồng thời.

Phân tích chính nên giữ các không gian trong nhóm đã được phân, kể cả khi người dùng không đi tới gợi ý mời. Đó là cách đánh giá tác động của việc cung cấp trải nghiệm mới trên đúng tập đối tượng ban đầu. Phân tích riêng người đã thấy gợi ý vẫn có ích để chẩn đoán, nhưng không được trình bày thay cho tác động chung.

Ngẫu nhiên hóa theo không gian không tự loại bỏ mọi giao thoa. Nếu nhiều không gian cùng thuộc một tổ chức hoặc cùng một nhóm người, cần cân nhắc phân nhóm ở cấp tổ chức hoặc phương án khác, rồi điều chỉnh cách phân tích tương ứng.

### 7.3. Khi chưa thể thử nghiệm ngẫu nhiên

Có thể triển khai theo đợt và so sánh với một nhóm tương đồng, hoặc xem chuỗi số liệu trước và sau thay đổi. Tuy nhiên, cần ghi nhận các nguồn nhiễu như chiến dịch thu hút mới, mùa vụ, thay đổi giá hoặc thay đổi phân khúc.

Kết quả trước và sau không tự chứng minh nguyên nhân. Hãy trình bày đúng mức độ chắc chắn: “A7 tăng sau triển khai và phù hợp với giả thuyết” khác với “sáng kiến gây ra toàn bộ mức tăng”. Lộ trình nên phản ánh sự bất định đó bằng phạm vi đầu tư và điều kiện kiểm tra tiếp.

## 8. Đọc kết quả mà không đánh tráo câu hỏi ban đầu

Giả sử một thử nghiệm minh họa có hai nhóm đã đủ thời gian quan sát:

| Nhóm | Không gian hợp lệ | Đạt A7 | A7 |
|---|---:|---:|---:|
| Trải nghiệm hiện tại | 1.000 | 250 | 25% |
| Trải nghiệm mới | 1.000 | 310 | 31% |

Phép tính mô tả:

```text
Chênh lệch tuyệt đối = 31% - 25% = 6 điểm phần trăm

Mức tăng tương đối = (31% - 25%) / 25% = 24%
```

Không viết “tăng 6%” khi muốn nói tăng 6 điểm phần trăm. Cũng không viết “đạt mục tiêu 35%” vì tỷ lệ ở nhóm mới chỉ là 31%.

Bảng này chỉ minh họa phép tính, không cung cấp kế hoạch cỡ mẫu hay đủ thông tin để kết luận triển khai rộng. Còn phải xem độ bất định của ước lượng, chất lượng phân nhóm, chỉ số bảo vệ và tác động dài hạn. Một ước lượng trung tâm vượt mức hữu ích tối thiểu chưa đảm bảo tác động thật cũng vượt ngưỡng đó.

### Ma trận diễn giải

| Quan sát | Cách hiểu cần kiểm tra | Hành động hợp lý |
|---|---|---|
| Gửi lời mời tăng, A7 không đổi. | Có thể cải thiện thao tác mời nhưng chưa tạo cộng tác. | Xem bước người nhận tham gia và hoàn thành công việc; không tuyên bố thành công theo lượt gửi. |
| A7 tăng, khiếu nại vượt ngưỡng. | Có lợi ích nhưng cách tạo lợi ích gây tác hại không chấp nhận được. | Tạm dừng hoặc thu hẹp thay đổi; xử lý nguyên nhân gây phiền trước khi mở rộng. |
| A7 tăng nhưng dữ liệu sự kiện bị lặp. | Mức tăng có thể là lỗi đo lường. | Sửa dữ liệu và tính lại; chưa quyết định dựa trên báo cáo lỗi. |
| A7 tăng có căn cứ, bảo vệ đạt, tuần thứ tư không cải thiện. | Có thể mới thúc đẩy hành vi ngắn hạn; chỉ báo A7 cần được xem xét lại. | Kiểm tra giá trị thật, phân khúc và chất lượng nhiệm vụ; không mặc định chuỗi nhân quả đã đúng. |
| Kết quả chưa rõ do dữ liệu ít. | Chưa đủ bằng chứng, không đồng nghĩa tác động bằng không. | Đánh giá giá trị của việc học thêm so với chi phí; không kéo dài vô hạn hoặc đổi mục tiêu sau thử nghiệm. |
| Kết quả chính không tăng nhưng một phân khúc nhỏ tăng. | Có thể là cơ hội thật hoặc phát hiện ngẫu nhiên do xem nhiều nhóm. | Ghi nhận là giả thuyết tiếp theo nếu chưa dự kiến trước; kiểm chứng riêng trước khi cam kết. |

Một sáng kiến có thể tạo ra một quyết định dừng rất có giá trị. Điều đó không biến chỉ số thất bại thành thành công sản phẩm; nó có nghĩa nhóm đã thu được bài học giúp tránh khoản đầu tư lớn hơn.

## 9. Đưa liên kết lên lộ trình và duy trì khi kế hoạch thay đổi

Lộ trình không cần chứa toàn bộ truy vấn dữ liệu, nhưng người đọc phải tìm được chuỗi lập luận. Một dòng lộ trình có thể hiển thị:

| Sáng kiến | Mục tiêu liên kết | Giả thuyết cốt lõi | Bằng chứng cần có tiếp theo | Trạng thái |
|---|---|---|---|---|
| I-04: Đưa đồng đội vào công việc đầu tiên | O-01: cải thiện A7 | Lời mời đúng thời điểm và có ngữ cảnh tạo cộng tác sớm. | Xác nhận trở ngại bằng nghiên cứu; sau đó đo tác động và bảo vệ. | Khám phá, chưa cam kết giải pháp cuối. |

Trang chi tiết của sáng kiến lưu định nghĩa chỉ số, giả định, chủ sở hữu và quyết định. Liên kết bằng mã ổn định như O-01 và I-04 giúp tránh mất dấu khi tên gọi thay đổi.

### Cập nhật theo mốc học được, không chỉ theo ngày giao hàng

- **Trước đưa vào lộ trình:** xác định mục tiêu, vấn đề và giả định có rủi ro cao.
- **Trước bắt đầu xây dựng:** có đủ bằng chứng để chọn phương án thử; có cách đo và điều kiện quyết định.
- **Trước phát hành thử:** sự kiện, phân nhóm và chỉ số bảo vệ đã được kiểm tra.
- **Sau đủ cửa sổ đo:** đối chiếu kết quả với kỳ vọng ban đầu, không đổi câu hỏi để làm đẹp báo cáo.
- **Sau cửa sổ dài hạn:** xem lại giá trị bền vững và quyết định có cần đổi chỉ báo thay thế hay không.

Ghi lại quyết định bằng một cấu trúc ngắn:

```text
Ngày rà soát:
Sáng kiến và mục tiêu liên quan:
Giả thuyết đã kiểm tra:
Kết quả chính và độ bất định:
Chỉ số bảo vệ:
Giới hạn của dữ liệu:
Quyết định: tiếp tục / chỉnh phương án / thu hẹp / dừng / học thêm
Lý do và bằng chứng:
Người chịu trách nhiệm, mốc kiểm tra tiếp:
```

“Đã phát hành” chỉ xác nhận đầu ra. Có thể kết thúc công việc triển khai nhưng vẫn để kết quả ở trạng thái chờ đo lường. Tách hai trạng thái này giúp lộ trình không biến mọi lần phát hành thành một chiến thắng chưa được chứng minh.

### Khi nhiều sáng kiến cùng hỗ trợ một mục tiêu

Không cộng cơ học mức tăng dự kiến. Hai sáng kiến cùng cải thiện lời mời có thể tác động lên cùng một nhóm người hoặc cùng một trở ngại. Tổng hiệu quả không nhất thiết bằng tổng các ước lượng riêng.

Tương tự, nếu một sáng kiến có nhiều lợi ích, chọn mục tiêu chính để ra quyết định và ghi các lợi ích phụ. Một kết quả phụ không nên âm thầm thay thế mục tiêu chính sau khi thử nghiệm không đạt kỳ vọng.

## Lỗi thường gặp và cách sửa

### Gắn mục tiêu sau khi đã chọn giải pháp

**Dấu hiệu:** Bất kỳ dự án nào cũng được giải thích là “tăng tăng trưởng”.

**Nguyên nhân / hệ quả:** Nhóm hợp thức hóa danh sách việc đã chọn; không biết giải pháp nào nên bỏ khi mục tiêu thay đổi.

**Cách sửa:** Viết rõ hành vi trung gian và vấn đề mà giải pháp tác động. Nếu chuỗi lập luận yếu, đưa sáng kiến trở lại khám phá hoặc loại khỏi nhóm ưu tiên hiện tại. **Sai → Đúng:** “Đổi màn hình để tăng trưởng” → “Kiểm tra liệu lời mời thiếu ngữ cảnh có ngăn đồng đội tham gia công việc đầu tiên, rồi mới chọn thay đổi màn hình”.

### Dùng chỉ số dễ tăng thay cho giá trị

**Dấu hiệu:** Thêm thông báo làm lượt quay lại tăng nhưng công việc không được hoàn thành nhiều hơn.

**Nguyên nhân / hệ quả:** Chọn thứ dễ đo thay vì kết quả cần cải thiện; lộ trình có thể đầu tư thêm vào việc gây phiền mà không tạo giá trị.

**Cách sửa:** Giữ chỉ số hành vi bề mặt ở vai trò chẩn đoán; đo kết quả có ý nghĩa và tác động gây phiền. **Sai → Đúng:** “Lượt mời tăng nên thành công” → “Lượt mời là chẩn đoán; quyết định dựa trên A7 cùng các ngưỡng bảo vệ”.

### Không phân biệt mức xuất phát, mục tiêu và dự báo

**Dấu hiệu:** Mục tiêu 35% được trình bày như lời hứa rằng một tính năng chắc chắn tạo thêm 10 điểm phần trăm.

**Nguyên nhân / hệ quả:** Trộn mong muốn với bằng chứng; bên liên quan coi giải pháp chưa kiểm chứng là cam kết và khó chấp nhận đổi hướng.

**Cách sửa:** Ghi riêng số đang có, trạng thái mong muốn, ước lượng tác động và mức độ tin cậy của ước lượng. **Sai → Đúng:** “I-04 chắc chắn đưa A7 lên 35%” → “Mốc hiện tại 25%, mục tiêu 35%; tác động I-04 chưa được kiểm chứng”.

### Mỗi đội dùng một định nghĩa thành công

**Dấu hiệu:** PM đếm không gian, marketing đếm người dùng, kỹ thuật đếm sự kiện, nhưng cả ba đều gọi là “kích hoạt”.

**Nguyên nhân / hệ quả:** Thiếu hợp đồng đo lường; các báo cáo có vẻ mâu thuẫn và không còn so sánh được trước/sau.

**Cách sửa:** Thống nhất đơn vị phân tích, mẫu số, cửa sổ và điều kiện đếm; quản lý thay đổi định nghĩa có ghi nhận. **Sai → Đúng:** “Kích hoạt = số sự kiện hoàn thành” → “A7 = tỷ lệ không gian hợp lệ có hai thành viên thật mỗi người hoàn thành nhiệm vụ hợp lệ trước 168 giờ”.

### Đặt chỉ số nhưng không đặt quyết định

**Dấu hiệu:** Có bảng số liệu rất đầy đủ nhưng không ai biết khi nào phải dừng.

**Nguyên nhân / hệ quả:** Nhóm chưa thống nhất đánh đổi trước thử nghiệm; kết quả dễ bị diễn giải theo người có tiếng nói mạnh nhất hoặc thử kéo dài vô hạn.

**Cách sửa:** Ghi trước điều kiện mở rộng, điều kiện cần học thêm và điều kiện dừng. Nếu kết quả nằm trong vùng chưa chắc chắn, nói rõ ai quyết định và dựa trên chi phí cơ hội nào. **Sai → Đúng:** “Theo dõi thêm” → “PM giữ chưa mở rộng đến khi phân tích xác nhận dữ liệu và đánh giá tác động theo kế hoạch; có sự cố quyền truy cập thì tạm dừng ngay”.

### Chỉ giữ các sáng kiến cho thấy tác động ngắn hạn

**Dấu hiệu:** Công việc tin cậy, bảo vệ dữ liệu hoặc nền tảng bị ép phải hứa tăng kích hoạt ngay.

**Nguyên nhân / hệ quả:** Áp một loại thước đo cho mọi loại đầu tư; rủi ro tích lũy và công việc duy trì chất lượng bị gạt khỏi lộ trình.

**Cách sửa:** Gắn đúng loại mục tiêu. Một sáng kiến về độ tin cậy có thể hướng tới giảm lỗi, giảm rủi ro hoặc duy trì khả năng phục vụ. Không cần bịa một mức tăng doanh thu trực tiếp để biện minh, nhưng vẫn cần nêu cơ chế, tiêu chí nghiệm thu và cách quan sát kết quả phù hợp. **Sai → Đúng:** “Sửa quyền truy cập phải tăng A7” → “Sửa quyền truy cập để ngăn truy cập sai, nghiệm thu bằng kiểm thử ma trận quyền và theo dõi sự cố”.

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định. Có thể giải từng bài mà không cần kết quả của bài trước.

### Bài 1. Viết liên kết từ mục tiêu đến chỉ số

**Đầu vào:** NhómViệc có 400/1.600 không gian mới hợp lệ đạt A7, tức hai thành viên thật khác nhau, mỗi người hoàn thành ít nhất một nhiệm vụ hợp lệ trong 168 giờ từ lúc tạo không gian. Mục tiêu O-01 là đạt 35% trong 12 tuần. Nhóm cân nhắc I-04: gợi ý mời có ngữ cảnh sau công việc đầu tiên; chưa có bằng chứng xác nhận cơ chế. Quy tắc bảo vệ minh họa: hoàn thành việc đầu trong 24 giờ không giảm quá 2 điểm phần trăm, khiếu nại trên 1.000 không gian không tăng quá 2 so với đối chứng.

**Đầu ra:** Viết một giả thuyết có đối tượng, thay đổi, kết quả và cơ chế; lập bảng một chỉ số chính, hai chỉ số chẩn đoán và hai chỉ số bảo vệ kèm vai trò. Nêu một giả định phải kiểm tra trước xây dựng, không trình bày giả định như dữ kiện đã chứng minh.

### Bài 2. Kiểm tra mẫu số và mốc thời gian

**Đầu vào:** Tại thời điểm báo cáo, có 100 không gian đã qua bộ lọc hợp lệ: 80 đã đủ 168 giờ quan sát và độ trễ chốt 24 giờ, 20 còn lại mới tạo được 72 giờ. Trong 80 không gian đã chốt, có 24 đạt điều kiện A7; 10 không gian khác đã ngừng dùng và không đạt A7; chỉ 50 không gian đã nhìn thấy gợi ý. Một đồng đội đề nghị báo cáo 24/50 hoặc loại 10 không gian ngừng dùng. Riêng không gian X, thành viên thứ nhất hoàn thành nhiệm vụ hợp lệ ở giờ 10, thành viên thứ hai hoàn thành lần đầu đúng mốc 168 giờ.

**Đầu ra:** Viết tử số, mẫu số, đơn vị phân tích và cửa sổ A7; tính tỷ lệ có thể báo cáo hiện tại; giải thích cách xử lý 20 không gian chưa trưởng thành, 10 không gian ngừng dùng và không gian X. Không suy ra thay đổi sản phẩm gây ra kết quả chỉ từ tỷ lệ này.

### Bài 3. Đọc tác động và điều kiện dừng

**Đầu vào:** Một thử nghiệm có 250/1.000 không gian đạt A7 ở đối chứng, 310/1.000 ở trải nghiệm mới; toàn bộ đã đủ cửa sổ và được đối soát dữ liệu. Mục tiêu chu kỳ là 35%, mức tác động hữu ích tối thiểu là 5 điểm phần trăm. Chưa có đánh giá độ bất định của tác động. Hoàn thành công việc đầu trong 24 giờ là 60% ở đối chứng và 57% ở nhóm mới; giới hạn giảm cho phép là 2 điểm phần trăm, theo quy tắc bảo vệ đã chốt. Lượt gửi lời mời tăng.

**Đầu ra:** Tính A7 từng nhóm, chênh lệch tuyệt đối, tăng tương đối và khoảng cách đến mục tiêu. Viết quyết định ba câu, nêu vì sao lượt mời tăng chưa đủ để mở rộng và điều gì cần điều tra trước.

### Bài 4. Soạn bản cập nhật lộ trình có thể bàn giao

**Đầu vào:** I-04 liên kết O-01 tăng A7 từ 25% lên 35% trong 12 tuần. Thử nghiệm minh họa đã đủ tuổi cho thấy đối chứng 250/1.000 và nhóm mới 310/1.000. Mức tác động hữu ích tối thiểu là 5 điểm phần trăm. Chưa có thông tin về độ bất định, chất lượng phân nhóm, chỉ số bảo vệ và cộng tác tuần thứ tư. Có hai phương án khác cùng cải thiện luồng mời; chưa biết mức giao nhau của người chịu tác động. Vai trò hiện có: PM, phân tích, kỹ thuật và thiết kế.

**Đầu ra:** Viết cập nhật lộ trình không quá năm câu, gồm mã liên kết, kết quả mô tả, điều chưa biết, quyết định hiện tại, người chịu trách nhiệm và mốc kiểm tra. Sau đó ghi hai điều kiện khiến nhóm đổi hướng hoặc dừng dù gửi lời mời tăng; giải thích có được cộng cơ học tác động dự kiến của ba phương án hay không.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Giả thuyết gợi ý: “Với không gian nhóm mới, nếu gợi ý người tạo mời một đồng đội sau công việc đầu tiên kèm ngữ cảnh công việc, thì tỷ lệ đạt A7 sẽ tăng, vì người tạo đã thấy giá trị ban đầu và người nhận hiểu việc cần cùng làm; kiểm tra bằng A7 trên toàn bộ không gian hợp lệ sau đủ 168 giờ.” Cơ chế này có thể sai nếu người tạo không có nhu cầu cộng tác tuần đầu; cần quan sát tình huống và thử nguyên mẫu để kiểm tra trước khi đầu tư rộng.

| Loại | Chỉ số lựa chọn | Vì sao dùng |
|---|---|---|
| Chính | A7 trên toàn bộ không gian hợp lệ đủ cửa sổ. | Bám mục tiêu cộng tác thay vì chỉ đo thao tác mời. |
| Chẩn đoán 1 | Tỷ lệ không gian có ít nhất một lời mời được gửi trên toàn bộ không gian hợp lệ đủ cửa sổ. | Xem người tạo có thực hiện bước mời không. |
| Chẩn đoán 2 | Tỷ lệ không gian có đồng đội tham gia trên toàn bộ không gian hợp lệ đủ cửa sổ. | Phát hiện điểm đứt giữa gửi lời mời và người nhận tham gia. |
| Bảo vệ 1 | Tỷ lệ hoàn thành việc đầu trong 24 giờ; không giảm quá 2 điểm phần trăm so với đối chứng. | Ngăn luồng mời cản trở giá trị ban đầu. |
| Bảo vệ 2 | Số không gian khiếu nại về lời mời trên 1.000 không gian hợp lệ trong bảy ngày; không tăng quá 2 so với đối chứng. | Giới hạn ảnh hưởng gây phiền, không lấy tăng A7 bù trừ. |

Mốc xuất phát là 25%. Mục tiêu 35% không phải dự báo chắc chắn về tác động của I-04; lượt chấp nhận lời mời cũng có thể dùng để chẩn đoán nếu mẫu số được ghi riêng rõ ràng.

### Bài 2

Tử số là số không gian hợp lệ có ít nhất hai thành viên thật khác nhau, mỗi người hoàn thành một nhiệm vụ hợp lệ trong khoảng từ lúc tạo, bao gồm đầu mốc, đến **trước** 168 giờ. Mẫu số là tất cả không gian hợp lệ đã đủ cửa sổ và độ trễ chốt; đơn vị là không gian, đếm tối đa một lần. Báo cáo hiện tại: **24/80 = 30%**.

Giữ 10 không gian ngừng dùng trong 80 vì ngừng dùng là một kết quả, không phải tiêu chí loại. Chưa gộp 20 không gian 72 giờ vào mẫu số đã chốt vì chúng còn cơ hội đạt A7. Không dùng 24/50 vì việc thấy gợi ý là điều kiện sau phân nhóm, có thể làm sai đối tượng đánh giá. Không gian X không đạt theo dữ kiện đã cho: lần hoàn thành thứ hai đúng 168 giờ nằm ngoài cửa sổ; chờ thêm độ trễ không kéo dài cửa sổ hành vi. Tỷ lệ 30% chỉ mô tả nhóm đã chốt, chưa xác định tác động nhân quả.

### Bài 3

Đối chứng: 25%; nhóm mới: 31%; chênh lệch = 31% − 25% = **+6 điểm phần trăm**; tăng tương đối = 6/25 = **24%**. Nhóm mới còn cách mục tiêu 35% **4 điểm phần trăm**. Hoàn thành việc đầu giảm 57% − 60% = **−3 điểm phần trăm**, vượt giới hạn giảm 2 điểm phần trăm.

Quyết định gợi ý, ba câu: “Chưa mở rộng I-04, vì chỉ số hoàn thành việc đầu giảm 3 điểm phần trăm, vi phạm quy tắc bảo vệ đã chốt dù A7 tăng mô tả 6 điểm phần trăm. PM, thiết kế và kỹ thuật cần kiểm tra luồng gợi ý có gây cản trở công việc đầu tiên hay không, rồi sửa hoặc thu hẹp phương án theo kết quả điều tra. Phân tích vẫn cần đánh giá độ bất định của A7; lượt gửi lời mời tăng không chứng minh giá trị đủ bù tác hại và không thay thế được mục tiêu 35%.”

### Bài 4

Cập nhật gợi ý, năm câu: “I-04 hỗ trợ O-01 tăng A7 từ 25% lên 35% trong chu kỳ 12 tuần. Bảng mô tả cho thấy A7 nhóm mới 31% so với 25% ở đối chứng, chênh lệch 6 điểm phần trăm và tăng tương đối 24%, nhưng chưa đạt mục tiêu 35%. Chưa đủ bằng chứng kết luận tác động thật đạt mức hữu ích 5 điểm phần trăm vì thiếu đánh giá độ bất định, chất lượng phân nhóm và chỉ số bảo vệ. Giữ trạng thái chờ bằng chứng, chưa chốt mở rộng; phân tích đối soát phân nhóm và ước lượng tác động, kỹ thuật kiểm tra sự kiện/quyền truy cập, thiết kế rà soát điểm gây phiền. PM quyết định sau khi các kiểm tra này hoàn tất theo mốc chốt dữ liệu, rồi rà soát cộng tác tuần thứ tư khi nhóm đủ thời gian.”

Hai điều kiện đổi hướng có thể là khiếu nại lời mời vượt ngưỡng đã chốt hoặc phát hiện sự cố cấp quyền/lộ thông tin nghiêm trọng. A7 không tăng dù mời tăng cũng là căn cứ xem lại cơ chế, thay vì tuyên bố thành công theo số lượt gửi. Không cộng cơ học tác động của ba phương án: chúng có thể trùng đối tượng, tác động cùng trở ngại hoặc tương tác; cần kế hoạch đánh giá phối hợp phù hợp trước khi dự báo tổng đóng góp.

</details>

## Câu hỏi tự kiểm tra

1. “Đã phát hành luồng mời mới” là đầu ra hay kết quả? Còn cần gì để nói sáng kiến đóng góp mục tiêu?
2. Vì sao “tăng trải nghiệm người dùng” chưa phải giả thuyết có thể kiểm chứng?
3. Chỉ số dẫn dắt có đồng nghĩa với nguyên nhân gây ra kết quả theo sau không? Tại sao?
4. Nếu định nghĩa A7 đổi từ tính nhiệm vụ demo sang loại nhiệm vụ demo, có được so trực tiếp với mốc cũ không?
5. Chưa thấy khiếu nại trong một nhóm nhỏ có đủ để xác nhận đạt chỉ số bảo vệ không?
6. Một sáng kiến giảm rủi ro độ tin cậy có cần hứa tăng kích hoạt ngay để được đưa lên lộ trình không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đó là **đầu ra**. Cần đo thay đổi hành vi/kết quả trên đúng đối tượng, kiểm tra chất lượng dữ liệu, độ bất định và bảo vệ để đánh giá đóng góp; giao hàng chưa chứng minh cộng tác tăng.
2. Câu này thiếu đối tượng, thay đổi cụ thể, cơ chế, cửa sổ và bằng chứng bác bỏ. Cần viết điều gì sẽ khác đi, vì sao và quan sát nào cho thấy giả thuyết không đúng.
3. Không. Một chỉ số có thể xuất hiện sớm và tương quan với kết quả do nhu cầu sẵn có hoặc yếu tố khác; cần thiết kế kiểm chứng phù hợp để phân biệt tương quan với tác động nhân quả.
4. Không nên so trực tiếp. Phải tính lại mốc cũ theo cùng định nghĩa nếu dữ liệu cho phép, hoặc công khai việc đứt chuỗi; nếu không, mức thay đổi có thể chỉ do cách đếm mới.
5. Không. Sự kiện hiếm có thể chưa xuất hiện vì ít dữ liệu hoặc thu thập thiếu; cần kiểm tra khả năng ghi nhận, lượng quan sát và mức bất định theo ngưỡng đã chốt, chứ không coi số không là chứng minh an toàn.
6. Không. Nên liên kết với mục tiêu giảm lỗi, rủi ro hoặc duy trì khả năng phục vụ, kèm tiêu chí nghiệm thu và cách quan sát phù hợp; bịa mức tăng kích hoạt sẽ làm sai quyết định đầu tư.

</details>

## Checklist nghiệm thu

- [ ] Mỗi sáng kiến có mã ổn định, mục tiêu chính và vấn đề/đối tượng truy vết được.
- [ ] Mục tiêu ghi mốc xuất phát, mức đích, thời hạn và điều kiện cần bảo vệ; không trình bày mức đích như dự báo chắc chắn.
- [ ] Giả thuyết nêu thay đổi, cơ chế tác động, kết quả mong đợi và bằng chứng có thể bác bỏ.
- [ ] Giả định rủi ro cao chưa có bằng chứng được ghi rõ cùng cách kiểm tra trước khi đầu tư rộng.
- [ ] Chỉ số chính tách khỏi chỉ số chẩn đoán và bảo vệ; mỗi tỷ lệ có mẫu số xác định.
- [ ] Hợp đồng đo ghi đơn vị, bộ lọc hợp lệ, tử số, mẫu số, cửa sổ, độ trễ và quy tắc khử trùng.
- [ ] Nhóm chưa đủ tuổi không trộn vào kết quả đã chốt; không loại người ngừng dùng hoặc chưa thấy gợi ý để làm đẹp số.
- [ ] Kế hoạch kiểm chứng xem xét phân nhóm, giao thoa nhiều không gian, cỡ mẫu và độ bất định với người phụ trách phân tích.
- [ ] Điều kiện dừng vì quyền truy cập, dữ liệu lỗi hoặc vi phạm bảo vệ có người xử lý và không bị bù trừ bằng tăng trưởng.
- [ ] Báo cáo ghi đúng điểm phần trăm/tăng tương đối và không cộng cơ học tác động các sáng kiến trùng nhau.
- [ ] Dòng lộ trình tách trạng thái giao hàng khỏi kết quả; có quyết định, giới hạn bằng chứng, người chịu trách nhiệm và mốc kiểm tra tiếp.
- [ ] Thay đổi định nghĩa chỉ số được ghi phiên bản hoặc tính lại mốc để tránh so sánh sai; chỉ lưu dữ liệu cần thiết, đúng quyền truy cập.

## Kết luận

Mối liên kết giữa sáng kiến, mục tiêu, giả thuyết và chỉ số là một cam kết về cách học và ra quyết định, không phải một câu chuyện trang trí cho lộ trình. Mỗi sáng kiến cần trả lời được: đang giải quyết vấn đề nào, kỳ vọng thay đổi điều gì, vì sao cách làm có thể hiệu quả, sẽ đo thế nào và sẽ làm gì khi bằng chứng khác kỳ vọng.

Khi chuỗi đó được viết rõ, nhóm có thể thay giải pháp mà không mất mục đích, dừng một phương án mà không coi đó là thất bại cá nhân, và điều chỉnh lộ trình theo giá trị thực thay vì theo số lượng tính năng đã giao.

## Tài liệu tham khảo

- [Atlassian: Product Roadmap Guide](https://www.atlassian.com/agile/product-management/product-roadmaps)  
  Tra cứu vai trò của lộ trình trong kết nối công việc ưu tiên với mục tiêu, chỉ số và trao đổi với các bên liên quan.
- [Google re:Work: Set goals with OKRs](https://rework.withgoogle.com/intl/en/guides/set-goals-with-okrs)  
  Tra cứu cách viết mục tiêu và kết quả then chốt đo được; phân biệt mục tiêu định hướng với danh sách việc thực hiện.
- [Microsoft Research: Patterns of Trustworthy Experimentation, Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/)  
  Tra cứu chuẩn bị thử nghiệm, lựa chọn bộ chỉ số và kiểm tra độ tin cậy trước khi đọc tác động của giả thuyết sản phẩm.
- [Microsoft Research: Patterns of Trustworthy Experimentation, During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)  
  Tra cứu vai trò chỉ số bảo vệ, chỉ số chất lượng dữ liệu và cách theo dõi tác hại trong khi thử nghiệm.
