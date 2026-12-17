# Lập mô hình đe dọa theo tài sản, ranh giới tin cậy, dữ liệu nhạy cảm và ma trận quyền

> **Trọng tâm bài học:** lập hồ sơ phòng vệ liên kết tài sản, lớp dữ liệu, ranh giới tin cậy và quyết định quyền của ứng dụng Python. **Nguyên tắc cốt lõi:** chỉ cấp quyền tối thiểu có căn cứ hiện hành; mọi tổ hợp chưa được cấp rõ hoặc thiếu căn cứ đều bị từ chối, kể cả với CLI và tác vụ nền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập sổ tài sản có chủ sở hữu, mục đích và yêu cầu bảo vệ.
- Phân biệt thành phần triển khai với ranh giới tin cậy.
- Phân loại dữ liệu và giải thích quyết định thu thập, lưu, truyền, xóa.
- Diễn đạt quyền bằng chủ thể, hành động, tài nguyên và điều kiện thay vì chỉ tên vai trò.
- Viết ma trận quyền tối thiểu, mặc định từ chối và bảng quyết định kỳ vọng bằng dữ liệu tổng hợp.
- Gắn từng câu hỏi rà soát với tài sản, quyết định thiết kế và người chịu trách nhiệm.

Trong đồ án ứng dụng Python tổng hợp, một chức năng hoạt động đúng chưa đủ để kết luận rằng dữ liệu được sử dụng đúng quyền. Trang danh sách có thể hiển thị đúng các cột nhưng vẫn chưa có quyết định rõ ràng về phạm vi nhóm. Tác vụ nền có thể tạo đúng báo cáo nhưng báo cáo đó cần gắn với người được phép nhận. Công cụ dòng lệnh có thể phục vụ quản trị nhưng không vì thế mà được quyền đọc mọi dữ liệu.

Bài này xây dựng một mô hình phòng vệ ở mức thiết kế: xác định thứ cần bảo vệ, nơi dữ liệu đổi miền tin cậy, thông tin thật sự cần lưu và các quyết định cho phép hoặc từ chối. Kết quả là một bộ tài liệu có thể đối chiếu trong đồ án, không phải hướng dẫn khảo sát hệ thống đang chạy.

## 1. Phạm vi và ngôn ngữ chung

**Mô hình đe dọa** là cách lập luận có cấu trúc về những điều cần bảo vệ và những điều có thể làm mất thuộc tính bảo vệ đó. Sơ đồ là một phần của mô hình; sổ tài sản, giả định, chính sách quyền và câu hỏi còn mở cũng quan trọng. OWASP khuyến nghị mô tả hệ thống, luồng dữ liệu và ranh giới tin cậy, đồng thời cập nhật mô hình cùng vòng đời phát triển. [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).

Các khái niệm dùng trong bài:

| Khái niệm | Cách hiểu trong đồ án | Ví dụ thiết kế |
|---|---|---|
| Tài sản | Dữ liệu, khả năng hay thành phần có giá trị cần bảo vệ | Nội dung công việc; tính đúng của quan hệ thành viên nhóm |
| Thuộc tính bảo vệ | Điều phải giữ được | Chỉ người thuộc nhóm mới được xem công việc của nhóm |
| Đe dọa | Khả năng một thuộc tính bảo vệ không còn được giữ | Nội dung nhóm được cung cấp ngoài phạm vi được duyệt |
| Điểm yếu thiết kế | Quy tắc hoặc trách nhiệm còn thiếu, mơ hồ | Chưa quy định ai được nhận báo cáo nền |
| Rủi ro | Hậu quả có thể xảy ra trong bối cảnh cụ thể, cùng mức bất định | Nhóm phải dừng chia sẻ báo cáo vì chưa xác định được người nhận hợp lệ |
| Biện pháp kiểm soát | Quyết định giảm rủi ro, có phạm vi và chủ sở hữu | Báo cáo gắn với người yêu cầu và chỉ được nhận khi quyền hiện tại còn hợp lệ |
| Giả định | Điều mô hình tạm coi là đúng nhưng cần xác nhận | Nguồn quản lý thành viên trả được trạng thái hiện hành |

Không đồng nhất “dữ liệu bí mật” với toàn bộ an toàn hệ thống. Công việc bị sửa ngoài quyền làm mất **tính toàn vẹn**; ứng dụng không phục vụ được nhu cầu hợp lệ làm giảm **tính sẵn sàng**; thiếu dấu vết quyết định làm giảm **khả năng giải trình**. Dữ liệu không được thu thập từ đầu còn giúp giảm gánh nặng bảo vệ quyền riêng tư.

**Giới hạn thực hành:** chỉ dùng ứng dụng hư cấu do nhóm đồ án sở hữu và hồ sơ tổng hợp trên giấy. Bài không yêu cầu thông tin đăng nhập, khóa, địa chỉ dịch vụ, dữ liệu người thật, yêu cầu mạng, công cụ dò tìm hay thao tác trên hệ thống thực. Mọi mã như `U01`, `N_A`, `CV01` chỉ là nhãn trong mô hình, không phải thông tin truy cập.

## 2. Chọn một lát cắt đồ án có thể hiểu trọn vẹn

Ứng dụng hư cấu **Sổ Việc** do nhóm đồ án sở hữu có các chức năng:

- Thành viên xem công việc trong nhóm của mình, sửa công việc đang mở do mình phụ trách.
- Trưởng nhóm xem, phân công và sửa các công việc đang mở trong nhóm mình quản lý.
- Thành viên yêu cầu báo cáo các công việc mình phụ trách; trưởng nhóm yêu cầu báo cáo của nhóm.
- API Python tạo yêu cầu báo cáo. Hàng đợi và worker Python xử lý nền, tạo tệp báo cáo có thời hạn.
- CLI Python gọi cùng lớp dịch vụ với giao diện web, không có quyền đọc cơ sở dữ liệu riêng.
- Người vận hành xem số liệu sức khỏe và trạng thái xử lý đã giảm thông tin. Người rà soát được chỉ định xem nhật ký quyết định đã tối thiểu hóa.

Ứng dụng có thể được phục vụ qua WSGI hoặc ASGI. Mô hình không phụ thuộc vào việc chọn Django, Flask hay FastAPI: tên framework, mô hình đồng bộ/bất đồng bộ và máy chủ ứng dụng không tự xác định quyền nghiệp vụ.

### Hồ sơ phạm vi phiên bản mô hình

| Mục | Quyết định cho Sổ Việc |
|---|---|
| Phạm vi | Công việc, thành viên nhóm, báo cáo nền và dấu vết quyết định |
| Chủ sở hữu | Nhóm đồ án; mỗi hạng mục có một người phụ trách cụ thể khi áp dụng |
| Môi trường học tập | Dữ liệu tổng hợp, không nối dịch vụ thật |
| Thành phần do nhóm sở hữu | Web/API, lớp nghiệp vụ, CLI, hàng đợi, worker, kho dữ liệu, kho báo cáo và nhật ký |
| Không có trong phiên bản này | Thanh toán, tệp đính kèm, chia sẻ báo cáo công khai, tích hợp gửi thư bên ngoài |
| Giả định cần xác nhận | Định danh chủ thể và thành viên hiện hành có nguồn có thẩm quyền; các dịch vụ có danh tính riêng |
| Sự kiện cần sửa mô hình | Thêm loại báo cáo, dữ liệu mới, vai trò mới, kết nối mới hoặc thay đổi thời hạn lưu |

Nếu một thành phần không thuộc phạm vi, ghi rõ lý do và hệ quả. Không vẽ một hộp “dịch vụ khác” rồi ngầm cho rằng mọi dữ liệu gửi sang đó đều được phép. Trong bài này không có bên nhận bên ngoài; nếu đồ án sau này bổ sung bên nhận, đó là thay đổi thiết kế cần được đánh giá riêng.

## 3. Kiểm kê tài sản trước khi bàn về biện pháp

Một sổ tài sản hữu ích không chỉ kể tên bảng cơ sở dữ liệu. Nó phải trả lời được: tài sản phục vụ ai, thuộc trách nhiệm ai, được dùng ở đâu và điều gì cần giữ đúng.

### Sổ tài sản mẫu của Sổ Việc

| Mã | Tài sản | Chủ sở hữu quyết định | Nơi xuất hiện trong mô hình | Thuộc tính quan trọng |
|---|---|---|---|---|
| A01 | Định danh ứng dụng và trạng thái thành viên | Người phụ trách danh tính | Lớp nghiệp vụ, kho thành viên | Chính xác, cập nhật; quan hệ nhóm không do dữ liệu giao diện tự quyết định |
| A02 | Nội dung, trạng thái và người phụ trách công việc | Chủ sản phẩm | API, kho công việc | Bí mật trong nhóm; sửa đúng quyền và trạng thái |
| A03 | Quy tắc phân quyền và phiên bản chính sách | Người phụ trách ứng dụng | Tài liệu thiết kế, lớp quyết định quyền | Nhất quán; thay đổi có người duyệt |
| A04 | Hồ sơ yêu cầu báo cáo | Người phụ trách báo cáo | Kho yêu cầu, hàng đợi | Gắn đúng người yêu cầu, nhóm, phạm vi và trạng thái |
| A05 | Tệp báo cáo và thông tin hết hạn | Người phụ trách dữ liệu | Kho báo cáo | Không rộng hơn phạm vi hợp lệ; không tồn tại vô hạn |
| A06 | Sự kiện quyết định cho phép/từ chối | Người phụ trách rà soát | Kho nhật ký riêng | Đủ để giải thích, hạn chế người đọc, không chứa nội dung công việc |
| A07 | Danh tính kỹ thuật và vật liệu bí mật | Người phụ trách vận hành | Chỉ ghi tên loại và đơn vị quản lý trong mô hình | Không xuất hiện giá trị trong tài liệu, gói phát hành hay nhật ký |
| A08 | Mã nguồn, khai báo phụ thuộc và gói phát hành Python | Người phụ trách phát hành | Khu vực xây dựng và kho gói nội bộ hư cấu | Nguồn gốc rõ; thay đổi được duyệt; không kèm dữ liệu vận hành |
| A09 | Khả năng phục vụ API và xử lý báo cáo hợp lệ | Người phụ trách vận hành | API, hàng đợi, worker | Giới hạn tài nguyên và trạng thái lỗi được xác định |
| A10 | Bản sao lưu dữ liệu cần phục hồi | Người phụ trách dữ liệu | Miền lưu trữ dự phòng hư cấu | Bảo vệ cùng mức dữ liệu nguồn, có vòng đời và quyền riêng |

Với A07, tài sản là **khả năng giữ và sử dụng bí mật đúng phạm vi**, không phải một cột để chép giá trị bí mật. Với A08, biết thư viện nào có mặt giúp gắn trách nhiệm bảo trì; bài này chỉ kiểm kê, không hướng dẫn kiểm tra tự động hay tác động lên gói.

Ba lỗi thường gặp khi kiểm kê:

1. **Chỉ ghi dữ liệu lưu lâu dài:** bỏ sót hàng đợi, tệp báo cáo tạm và thông tin trong thông báo lỗi.
2. **Chỉ quan tâm tính bí mật:** bỏ sót tính đúng của quyền nhóm, trạng thái công việc và khả năng phục vụ.
3. **Không có người quyết định:** một tài sản “của cả nhóm” nhưng không ai chốt việc thu thập hay thời hạn lưu.

Mỗi tài sản quan trọng cần ít nhất một câu hỏi rà soát. Ví dụ A04 dẫn đến câu hỏi: “Khi người yêu cầu không còn thuộc nhóm, quyền xử lý và nhận báo cáo còn lại là gì?”.

## 4. Phân lớp dữ liệu và giảm dữ liệu cần bảo vệ

Trong bài, “lớp dữ liệu” là **mức phân loại thông tin**, không phải `dataclass` của Python. Đây là quy ước nội bộ của tình huống, không phải hệ phân loại pháp lý áp dụng cho mọi tổ chức.

| Lớp | Ý nghĩa trong Sổ Việc | Ví dụ tổng hợp | Quy tắc thiết kế |
|---|---|---|---|
| D0: Công khai có chủ đích | Đã được chủ sở hữu duyệt công bố | Hướng dẫn sử dụng chung, không chứa thống kê nhóm | Có thể đọc không cần vai trò nghiệp vụ; quyền sửa vẫn riêng |
| D1: Nội bộ vận hành | Dùng cho quản lý dịch vụ, không chứa nội dung công việc hay nhận dạng cá nhân | Số tác vụ đang chờ theo loại, mã trạng thái tổng hợp | Chỉ vai trò vận hành; không coi là dữ liệu công khai |
| D2: Hạn chế theo ngữ cảnh | Dữ liệu nghiệp vụ hoặc nhận dạng gắn với nhóm/người | Quan hệ thành viên, công việc, báo cáo, nhãn chủ thể trong nhật ký | Giới hạn theo người, nhóm, mục đích và vòng đời |
| D3: Bí mật kỹ thuật | Vật liệu cho phép dịch vụ xác thực hoặc bảo vệ dữ liệu | Chỉ tên loại: thông tin xác thực dịch vụ, khóa ứng dụng | Không đưa giá trị vào hồ sơ học tập; chỉ thành phần có nhu cầu được sử dụng |

Tài sản có thể chứa nhiều lớp. Nhật ký có mã chủ thể vẫn có thể là D2 dù không chứa tên thật. Tệp báo cáo lấy từ D2 vẫn là D2. Gán nhãn giả cho người dùng không tự biến dữ liệu thành ẩn danh; khả năng liên kết vẫn cần được xem xét.

Nguyên tắc tối thiểu hóa yêu cầu giới hạn dữ liệu truyền và yêu cầu vào những gì thật sự cần cho mục tiêu người dùng. W3C cũng lưu ý nguyên tắc này không chỉ dành cho dữ liệu vốn được nhận diện là nhạy cảm. [W3C Privacy Principles, mục Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

### Bảng quyết định thu thập và lưu trữ

Các thời hạn sau là **giả định sản phẩm của bài tập**, không phải thời hạn bắt buộc theo luật. Khi áp dụng ngoài bài học, chủ sở hữu phải chốt lại yêu cầu nghiệp vụ và nghĩa vụ liên quan.

| Nhóm dữ liệu | Nhu cầu hợp lệ | Giữ lại tối thiểu | Không thu thập/không sao chép | Vòng đời giả định |
|---|---|---|---|---|
| Hồ sơ thành viên | Xác định quyền nhóm hiện hành | Mã chủ thể, nhóm, vai trò, trạng thái | Ngày sinh, địa chỉ nhà, hồ sơ cá nhân không phục vụ công việc | Chỉ giữ quan hệ đang cần; lịch sử quyền xử lý theo chính sách riêng đã duyệt |
| Công việc | Phối hợp công việc trong nhóm | Mã nhóm, người phụ trách, tiêu đề, trạng thái, mốc nghiệp vụ cần thiết | Thông tin cá nhân không cần thiết trong trường văn bản tự do | Trong thời gian nhóm cần; xóa/lưu trữ theo quyết định chủ sở hữu |
| Thông điệp hàng đợi | Thông báo có yêu cầu báo cáo | Mã yêu cầu và thông tin định tuyến nội bộ tối thiểu | Bản sao toàn bộ công việc, hồ sơ thành viên, bí mật | Không quá 24 giờ nếu chưa xử lý; quá hạn chuyển trạng thái cần xem xét, không mở quyền |
| Hồ sơ yêu cầu | Giữ phạm vi và kết quả xử lý | Người yêu cầu, nhóm, loại phạm vi, trạng thái, phiên bản chính sách | Dữ liệu tự khai thay cho quan hệ quyền có thẩm quyền | 7 ngày sau khi kết thúc |
| Tệp báo cáo | Cung cấp kết quả đã được phép | Các cột cần cho đúng loại báo cáo | Hồ sơ cá nhân, dữ liệu của nhóm khác, cột không phục vụ mục đích | 24 giờ từ khi tạo; hết hạn thì không được nhận |
| Nhật ký quyết định | Giải thích quyết định quyền | Mã sự kiện, nhãn chủ thể/tài nguyên nội bộ, hành động, kết quả, lý do, phiên bản chính sách | Nội dung công việc, toàn bộ thông điệp, thông tin xác thực | 30 ngày; quyền đọc tách khỏi vai trò vận hành |
| Bản sao lưu | Phục hồi dữ liệu cần thiết | Dữ liệu theo danh mục phục hồi đã duyệt | Tệp báo cáo tạm và hàng đợi không cần phục hồi | Tối đa 7 ngày; khi phục hồi phải bảo toàn quyết định xóa đã có |

Tối thiểu hóa có bốn chiều: **ít trường hơn**, **ít nơi sao chép hơn**, **ít người/thành phần tiếp cận hơn**, **thời gian tồn tại ngắn hơn**. Chỉ giảm trường trong cơ sở dữ liệu nhưng chép nguyên nội dung sang hàng đợi và nhật ký chưa đạt mục tiêu.

Một yêu cầu xóa cũng cần xét bản dẫn xuất. Với Sổ Việc, báo cáo đang còn hạn phải bị vô hiệu khi dữ liệu không còn được phép cung cấp; bản sao lưu không được trở thành cách tái kích hoạt dữ liệu đã xóa. Hồ sơ thiết kế phải ghi trách nhiệm và nguyên tắc này, không giả định rằng xóa một bản ghi nguồn sẽ tự xử lý mọi bản sao.

## 5. Mô tả luồng và ranh giới tin cậy

**Ranh giới tin cậy** là nơi chủ thể, mức quyền hoặc điều kiện tin cậy thay đổi. Hai tiến trình trong cùng một máy vẫn có thể thuộc hai miền quyền khác nhau. Ngược lại, một đường nối giữa hai hộp trên sơ đồ không đủ cho biết có những điều kiện nào phải được xác nhận.

### Sơ đồ khái niệm

```mermaid
flowchart TD
    U["Web hoặc CLI trong miền người dùng"]
    A["API Python qua WSGI hoặc ASGI"]
    P["Lớp nghiệp vụ và quyết định quyền"]
    D["Kho công việc và thành viên"]
    Q["Kho yêu cầu và hàng đợi"]
    W["Worker báo cáo"]
    M["Tập dữ liệu tối thiểu được phép"]
    R["Kho báo cáo có thời hạn"]
    L["Kho nhật ký tối thiểu"]
    V["Người rà soát được chỉ định"]
    G["Cổng xem nhật ký giới hạn"]
    O["Người vận hành"]
    H["Số liệu sức khỏe tổng hợp D1"]
    U -->|F1 qua B1| A
    A -->|F2 qua B2| P
    P -->|F3 qua B3| D
    P -->|F4 qua B4| Q
    Q -->|F5 qua B4| W
    W -->|F6 qua B3| M
    D -->|Chỉ tập trường đúng phạm vi| M
    W -->|F7 qua B5| R
    A -->|F8 qua B6| L
    W -->|F8 qua B6| L
    V -->|F9 qua B6| G
    G -->|Chỉ nhật ký trong phạm vi được giao| L
    O -->|F10 qua B7| H
```

Sơ đồ mô tả trách nhiệm và dữ liệu, không phải cấu hình mạng. Khi người dùng nhận báo cáo, kết quả đi từ kho báo cáo qua dịch vụ có kiểm tra quyền rồi trở lại miền người dùng; đây vẫn là một lần qua B1 và B5 cần quyết định quyền hiện hành. Không có đường tải công khai trong mô hình.

### Sổ ranh giới

| Mã | Thay đổi miền tin cậy | Điều cần biết trước khi cho dữ liệu qua | Kết quả khi chưa xác nhận được |
|---|---|---|---|
| B1 | Web/CLI sang API và chiều trả dữ liệu | Chủ thể là ai; hành động gì; đầu ra được phép gồm trường nào | Chỉ tài liệu D0 được công khai; không cung cấp dữ liệu nghiệp vụ |
| B2 | Lớp tiếp nhận sang nghiệp vụ | Ngữ cảnh danh tính có nguồn tin cậy; vai trò và thành viên hiện hành | Không quyết định quyền từ dữ liệu tự khai; từ chối thao tác cần quyền |
| B3 | Dịch vụ/worker sang kho dữ liệu | Danh tính kỹ thuật, phạm vi tài nguyên, tập trường và hành động được giao | Không cấp quyền đọc/ghi rộng hơn để xử lý sự thiếu thông tin |
| B4 | API sang xử lý nền | Yêu cầu do ứng dụng ghi nhận; danh tính người yêu cầu; phạm vi ban đầu; quyền hiện tại | Tác vụ không tạo báo cáo nếu không xác định được phạm vi hợp lệ |
| B5 | Worker/dịch vụ sang kho báo cáo | Ai tạo, ai được nhận, báo cáo thuộc nhóm nào, đã hết hạn chưa | Không cung cấp tệp; thông báo kết quả không chứa nội dung D2 |
| B6 | Ứng dụng hoặc người rà soát sang nhật ký | Trường nào được ghi; ai được đọc; phạm vi nhóm được giao | Không ghi nội dung bí mật; không cho người đọc chưa được giao phạm vi |
| B7 | Người vận hành sang thông tin sức khỏe | Số liệu có thật sự là D1 hay còn nhận dạng được người/công việc | Không hạ nhãn D2 chỉ vì dữ liệu được gọi là “metric” |

Đặc biệt với Python:

- WSGI/ASGI là giao diện phục vụ ứng dụng, không thay thế quyết định quyền đối với một công việc cụ thể.
- CLI chạy trong môi trường của người phát triển không tự trở thành danh tính quản trị nghiệp vụ.
- Worker là chủ thể kỹ thuật riêng. Quyền đọc một phần dữ liệu để tạo báo cáo không bao hàm quyền sửa thành viên nhóm.
- Gói phát hành và môi trường phát triển không phải nơi chứa dữ liệu vận hành. Các thiết lập sản xuất cần được phân loại; Django lưu ý nhiều thiết lập triển khai là thông tin nhạy cảm và không được bật chế độ gỡ lỗi trong sản xuất. [Django 5.2 Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

## 6. Viết quyền thành quy tắc nghiệp vụ rõ nghĩa

**Xác thực** xác định danh tính; **phân quyền** quyết định chủ thể đó được làm gì với tài nguyên cụ thể. OWASP khuyến nghị quyền tối thiểu, mặc định từ chối và kiểm tra quyền nhất quán cho từng yêu cầu. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Trong Sổ Việc, một quyết định quyền được mô tả bằng bộ:

> Chủ thể + hành động + tài nguyên + quan hệ với tài nguyên + trạng thái hiện tại + tập trường + vòng đời.

“Là thành viên” chưa đủ để quyết định. Cần biết thành viên **nhóm nào**, **còn hoạt động không**, sửa **công việc nào**, **trường nào**, trong **trạng thái nào**.

### Các bất biến chính sách của tình huống

- **P0, mặc định:** mọi tổ hợp không được cấp rõ ràng đều là `DENY`. Vai trò, hành động hoặc tài nguyên mới không tự có quyền.
- **P1, ngữ cảnh:** trừ đọc D0, phải biết danh tính và trạng thái hoạt động. Quyết định nhóm dựa trên nguồn có thẩm quyền, không dựa vào nhãn nhóm do giao diện tự nêu.
- **P2, xem công việc:** thành viên hoạt động được đọc công việc trong nhóm mình; trưởng nhóm chỉ có phạm vi các nhóm được giao quản lý.
- **P3, sửa công việc:** thành viên chỉ sửa tiêu đề/trạng thái công việc đang mở mà mình phụ trách. Trưởng nhóm có thể sửa tiêu đề, trạng thái và phân công công việc đang mở trong nhóm mình; người được phân công phải là thành viên hiện hành cùng nhóm. Không vai trò nào ở đây được đổi nhóm sở hữu của công việc.
- **P4, báo cáo:** thành viên chỉ yêu cầu báo cáo công việc mình phụ trách; trưởng nhóm có thể yêu cầu phạm vi nhóm mình. Phạm vi hiệu lực không được rộng hơn phạm vi đã ghi nhận lúc tạo yêu cầu và quyền hiện tại của người yêu cầu.
- **P5, nhận báo cáo:** chỉ chính người yêu cầu còn đủ quyền, đúng nhóm, đúng phạm vi và còn hạn được nhận báo cáo. Chức danh trưởng nhóm không tự cho phép nhận báo cáo do người khác yêu cầu.
- **P6, nhiệm vụ đặc biệt:** vận hành chỉ xem D1. Người rà soát chỉ đọc nhật ký tối thiểu trong nhóm được giao. Worker chỉ làm nhiệm vụ báo cáo đã được ứng dụng giao, không có quyền thay đổi chính sách hoặc thành viên.
- **P7, thiếu căn cứ:** không xác định được thành viên, quyền hiện hành, thời hạn hay tính hợp lệ của phạm vi thì từ chối hành động được bảo vệ. Có thể ghi trạng thái chờ xem xét cho tác vụ nền, nhưng không xuất dữ liệu trong lúc chờ.

Đối với báo cáo nền, “phạm vi ban đầu” là giới hạn trên, không phải quyền vĩnh viễn. Trước khi tạo và trước khi cung cấp kết quả, mô hình yêu cầu xác nhận quyền hiện hành. Nếu người yêu cầu mất quyền hoặc tập nội dung của một tệp có sẵn không còn phù hợp, tệp đó không được cung cấp. Một yêu cầu mới phù hợp với quyền hiện tại là quyết định riêng, không tự nới quyền của yêu cầu cũ.

### Ma trận vai trò nghiệp vụ

Quy ước: `A` là cho phép; `ĐK` là chỉ cho phép khi thỏa quy tắc ở cột; `D` là từ chối. Ma trận này chỉ áp dụng các vai trò đơn lẻ đã mô tả. Việc kết hợp vai trò chưa được định nghĩa phải được chốt trước khi cấp, không tự lấy hợp của mọi quyền.

| Hành động/tài nguyên | Chưa xác thực | Thành viên | Trưởng nhóm | Vận hành | Người rà soát | Điều kiện và giới hạn |
|---|---|---|---|---|---|---|
| Đọc hướng dẫn D0 | A | A | A | A | A | Chỉ nội dung đã duyệt công khai |
| Đọc công việc | D | ĐK | ĐK | D | D | P1, P2; chỉ các trường nghiệp vụ cần thiết |
| Sửa tiêu đề/trạng thái công việc | D | ĐK | ĐK | D | D | P3; không sửa công việc đã đóng |
| Phân công người phụ trách | D | D | ĐK | D | D | P3; đúng nhóm và thành viên hiện hành |
| Yêu cầu báo cáo cá nhân | D | ĐK | ĐK | D | D | P4; công việc do chính người yêu cầu phụ trách |
| Yêu cầu báo cáo toàn nhóm | D | D | ĐK | D | D | P4; chỉ nhóm được giao quản lý |
| Nhận tệp báo cáo | D | ĐK | ĐK | D | D | P5; chỉ tệp của chính người yêu cầu |
| Xem sức khỏe tổng hợp D1 | D | D | D | A | D | Không có nội dung hoặc nhãn chủ thể D2 |
| Đọc nhật ký quyết định D2 | D | D | D | D | ĐK | P6; đúng nhóm được giao, không có nội dung công việc |
| Thay đổi thành viên/vai trò | D | D | D | D | D | Chưa có quy trình cấp quyền trong lát cắt này; không tự cấp cho trưởng nhóm |
| Đọc giá trị bí mật kỹ thuật | D | D | D | D | D | Không thuộc chức năng người dùng của Sổ Việc |

Một quyền bị từ chối trong ma trận không có nghĩa hệ thống không bao giờ cần chức năng đó. Nó có nghĩa **phiên bản mô hình này chưa cấp quyền đó**. Nếu sản phẩm cần quản lý thành viên, phải bổ sung chủ thể, điều kiện, người duyệt và dấu vết quyết định trước khi thay ma trận.

### Ma trận danh tính kỹ thuật

Vai trò người dùng và tài khoản dịch vụ là hai trục khác nhau. Dịch vụ có khả năng truy cập kho dữ liệu không có nghĩa mọi người dùng của dịch vụ được thừa hưởng khả năng đó.

| Chủ thể kỹ thuật | Khả năng tối thiểu được thiết kế | Không được giao | Phạm vi phải giữ |
|---|---|---|---|
| Dịch vụ API | Tiếp nhận thao tác hợp lệ; làm việc với công việc; tạo hồ sơ báo cáo; cung cấp kết quả qua quyết định quyền | Đọc giá trị bí mật cho người dùng; đổi vai trò bằng các chức năng công việc | Theo P1–P5 cho từng chủ thể nghiệp vụ; danh tính kho dữ liệu không thay thế giới hạn này |
| Worker báo cáo | Đọc tập trường cần thiết của yêu cầu hợp lệ; ghi trạng thái xử lý và tệp gắn yêu cầu | Sửa công việc, sửa thành viên, đổi chính sách, liệt kê dữ liệu ngoài nhiệm vụ | Phạm vi giao việc cùng quyền hiện tại; không tự mở rộng khi gặp dữ liệu thiếu |
| Thành phần ghi nhật ký | Ghi sự kiện theo lược đồ tối thiểu | Cấp quyền đọc toàn bộ kho công việc; cung cấp tệp báo cáo | Chỉ dữ liệu sự kiện đã được chấp nhận |
| Thành phần lưu dự phòng | Lưu/phục hồi danh mục đã duyệt | Sử dụng bản sao làm nguồn phục vụ người dùng thông thường | Chính sách vòng đời, quyết định xóa và phê duyệt phục hồi |
| Thành phần xây dựng/phát hành | Dùng mã nguồn, khai báo phụ thuộc và tạo gói | Đọc công việc vận hành, báo cáo, bản sao lưu hay bí mật vận hành không cần cho việc xây dựng | Tách đầu vào xây dựng khỏi dữ liệu nghiệp vụ |
| CLI người dùng | Gọi cùng quyết định nghiệp vụ như web | Kênh truy cập kho dữ liệu có đặc quyền riêng | Theo vai trò hiện hành của người sử dụng CLI |

Đây là **yêu cầu quyền mong muốn**, không phải bằng chứng rằng cơ sở dữ liệu hay framework đã thực thi đủ. Hồ sơ đồ án phải phân biệt “đã thiết kế” với “đã có bằng chứng phù hợp”.

## 7. Chuyển mô hình thành câu hỏi rà soát có thể trả lời

Một câu như “ứng dụng phải an toàn” không chỉ ra quyết định nào còn thiếu. Thay vào đó, liên kết câu hỏi với mã tài sản, ranh giới và chính sách. Chỉ ghi hậu quả cần ngăn ngừa và điều kiện phòng vệ; không cần mô tả đường thực hiện hành vi gây hại.

| Mã rà soát | Điều cần bảo đảm | Tài sản/ranh giới | Câu hỏi cho nhóm | Bằng chứng thiết kế mong đợi |
|---|---|---|---|---|
| R01 | Nội dung chỉ đến đúng nhóm | A01, A02; B1–B3 | Mọi hành động đọc đã nêu rõ nhóm hiện hành chưa? | Quy tắc P2 và các dòng quyết định cùng/khác nhóm |
| R02 | Sửa đúng đối tượng và tập trường | A02, A03; B2 | Vai trò nào sửa được trường nào trong trạng thái nào? | Ma trận P3, danh sách trường được sửa rõ ràng |
| R03 | Xử lý nền không giữ quyền đã mất | A04, A05; B4, B5 | Quyền được xem lại lúc tạo và nhận báo cáo thế nào? | Quyết định P4, P5 và dòng kỳ vọng mất thành viên |
| R04 | Báo cáo không tạo bản sao không cần thiết | A05, A10; B5 | Những cột nào thật sự cần; bản tạm và bản dự phòng tồn tại bao lâu? | Bảng vòng đời và quyết định không dự phòng tệp tạm |
| R05 | Vận hành không đồng nghĩa đọc dữ liệu nghiệp vụ | A02, A06; B6, B7 | Dashboard là D1 thật hay còn nhận dạng được người/công việc? | Danh mục trường số liệu được duyệt; quyền đọc nhật ký riêng |
| R06 | Bí mật không trở thành nội dung bàn giao | A07, A08 | Tài liệu và gói phát hành chỉ ghi tên loại bí mật hay có giá trị thật? | Quy tắc phân loại và danh mục đầu vào gói, không chép giá trị |
| R07 | Lỗi xác nhận quyền không biến thành cho phép | A01, A03; B2, B4 | Khi nguồn quyền chưa cung cấp được câu trả lời, quyết định là gì? | P7 và dòng kỳ vọng thiếu ngữ cảnh |
| R08 | Khả năng phục vụ có giới hạn nghiệp vụ | A09; B4 | Có người chốt hạn mức báo cáo, thời hạn chờ và trạng thái kết thúc chưa? | Quyết định hạn mức có đơn vị; không tự nới quyền để hoàn tất tác vụ |
| R09 | Xóa có ý nghĩa với bản dẫn xuất | A02, A05, A10 | Báo cáo và dữ liệu phục hồi có tôn trọng quyết định xóa không? | Chính sách vô hiệu đầu ra và bảo toàn quyết định xóa |
| R10 | Thay đổi quyền có trách nhiệm | A03 | Ai được duyệt một dòng quyền mới và khi nào xem lại? | Chủ sở hữu, lý do thay đổi và phiên bản chính sách |

Ưu tiên giải quyết câu hỏi dựa trên hậu quả đối với dữ liệu và hoạt động của đồ án, cùng mức chắc chắn của bằng chứng. Không biến một giả định chưa xác nhận thành điểm số có vẻ chính xác. Chẳng hạn R03 cần chốt trước khi đưa báo cáo nhóm vào phạm vi bàn giao; đổi màu giao diện không làm thay đổi quyết định đó.

### Nhật ký tối thiểu để giải thích quyết định

Một hồ sơ sự kiện tổng hợp có thể gồm:

| Trường | Giá trị minh họa không thực thi |
|---|---|
| Mã sự kiện | `SK01` |
| Nhãn chủ thể | `U01` |
| Hành động nghiệp vụ | Đọc công việc |
| Nhãn tài nguyên và nhóm | `CV01`, `N_A` |
| Quyết định | `ALLOW` |
| Mã lý do nội bộ | `P2_CUNG_NHOM` |
| Phiên bản chính sách | `MV-1` |

Hồ sơ này không chứa nội dung công việc hoặc thông tin xác thực. Lý do nội bộ chi tiết cũng không mặc nhiên là thông báo trả cho người dùng. OWASP khuyến nghị lựa chọn dữ liệu ghi theo mục đích và tránh ghi trực tiếp các giá trị như mật khẩu, mã truy cập hoặc dữ liệu cá nhân nhạy cảm. [OWASP Logging Cheat Sheet, mục Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

## Sản phẩm mẫu: hồ sơ quyết định báo cáo cá nhân

Đây là lát cắt đầu-cuối của hồ sơ **MV-1** cho Sổ Việc hư cấu, không phải mã thực thi. Đầu vào tổng hợp: `U01` là thành viên hoạt động của `N_A`; phạm vi yêu cầu chỉ gồm `CV01` đang mở, do `U01` phụ trách, có tiêu đề “Soạn hướng dẫn”. Người yêu cầu chọn báo cáo cá nhân; nguồn thành viên có thẩm quyền xác nhận quyền còn hợp lệ ở các điểm quyết định. Không có dữ liệu người thật hoặc dịch vụ bên ngoài.

### Sản phẩm bàn giao hoàn chỉnh cho lát cắt

| Thành phần hồ sơ | Quyết định đã chốt |
|---|---|
| Tài sản và trách nhiệm | A01: người phụ trách danh tính xác nhận thành viên; A04: người phụ trách báo cáo giữ phạm vi; A05: người phụ trách dữ liệu chốt vòng đời; A06: người phụ trách rà soát chốt trường nhật ký |
| Phân loại và mục đích | Công việc, yêu cầu và tệp đều là D2; chỉ phục vụ báo cáo công việc do `U01` phụ trách trong `N_A` |
| Hồ sơ yêu cầu `YC01` | Người yêu cầu `U01`; nhóm `N_A`; loại cá nhân; phạm vi ban đầu `{CV01}`; chính sách `MV-1`; trạng thái thiết kế hợp lệ |
| Thông điệp hàng đợi | Chỉ nhãn `YC01` cùng thông tin định tuyến nội bộ cần thiết; không sao chép nội dung công việc |
| Tệp `BC01` | Gắn `YC01` và người nhận `U01`; tối đa 24 giờ từ khi tạo; không nằm trong danh mục sao lưu của bài |
| Nội dung tệp kỳ vọng | Đúng ba cột và một dòng ở bảng bên dưới; không có dữ liệu thành viên hoặc công việc ngoài phạm vi |
| Dấu vết quyết định | Nhãn sự kiện, chủ thể, hành động, tài nguyên, kết quả, lý do và `MV-1`; không ghi tiêu đề công việc |
| Vòng đời hồ sơ | Hồ sơ yêu cầu giữ 7 ngày sau kết thúc; sự kiện giữ 30 ngày; thời hạn là giả định của bài |

| Mã công việc | Tiêu đề | Trạng thái |
|---|---|---|
| CV01 | Soạn hướng dẫn | Đang mở |

Ma trận tĩnh dưới đây là đầu ra thiết kế ở từng điểm quyết định, không phải chuỗi yêu cầu gửi tới ứng dụng:

| Điểm quyết định | Ranh giới và căn cứ | Kỳ vọng cùng giới hạn |
|---|---|---|
| Ghi nhận yêu cầu cá nhân | B1, B2; P1, P4 | ALLOW cho `YC01` và phạm vi `{CV01}` |
| Xác định tập dữ liệu báo cáo | B4, B3; P4, P7 | ALLOW nếu quyền hiện hành còn đủ; chỉ ba cột đã chốt của `CV01` |
| Gắn tệp với yêu cầu | B5; P4, P5 | ALLOW cho `BC01`, người nhận duy nhất là `U01`, có thời hạn rõ |
| Cung cấp kết quả còn hạn | B5, B1; P5 | ALLOW cho `U01` khi quyền và nội dung tệp vẫn hợp lệ |
| Ngoại lệ: tệp đã hết hạn | B5; P5 | DENY dù `U01` vẫn thuộc `N_A`; không cung cấp nội dung và không tự gia hạn |

### Vì sao chọn thiết kế này?

1. **Giới hạn phạm vi độc lập với vai trò:** `{CV01}` là trần của yêu cầu; quyền hiện tại có rộng hơn cũng không tự thêm dữ liệu vào báo cáo cũ.
2. **Tách giao việc khỏi cấp quyền:** hàng đợi chỉ mang nhãn yêu cầu; worker vẫn cần căn cứ hiện hành, nên hồ sơ không coi việc đã xếp hàng là quyền vĩnh viễn.
3. **Giảm bản sao và người nhận:** ba cột đủ cho mục đích đã nêu; tệp gắn một người nhận, không mở cho trưởng nhóm chỉ vì chức danh.
4. **Tách giải trình khỏi nội dung:** sự kiện đủ chỉ ra quyết định và chính sách nhưng không nhân bản tiêu đề sang nhật ký; CLI dùng cùng quy tắc với web.

Nếu không xác nhận được thành viên ở bất kỳ điểm quyết định được bảo vệ nào, áp dụng P7: chưa tạo hoặc chưa cung cấp dữ liệu; hồ sơ tác vụ có thể chờ xem xét. Đó là ngoại lệ nghiệp vụ trên giấy, không phải hướng dẫn tạo lỗi hay tác động tới nguồn quyền.

## 8. Ma trận quyết định kỳ vọng trên dữ liệu tổng hợp

Đây là bộ dữ liệu tổng hợp để đối chiếu chính sách, không phải yêu cầu gửi tới API. Không có URL, câu lệnh hoặc thao tác thực thi.

### Dữ kiện dùng chung

- `N_A` và `N_B` là hai nhóm độc lập.
- `U01` là thành viên hoạt động của `N_A`; `U02` là thành viên hoạt động của `N_B`.
- `U03` là trưởng nhóm hoạt động của `N_A`, không quản lý `N_B`.
- `U04` chỉ có vai trò vận hành. `U05` chỉ có vai trò rà soát nhật ký `N_A`.
- `CV01` thuộc `N_A`, đang mở, do `U01` phụ trách.
- `CV02` thuộc `N_A`, đã đóng, do `U01` phụ trách.
- `CV03` thuộc `N_B`, đang mở, do `U02` phụ trách.
- `BC01` do `U01` yêu cầu, chỉ chứa công việc `U01` phụ trách trong `N_A`, chưa hết hạn, chưa có thay đổi dữ liệu hoặc quyền làm mất hiệu lực.
- `BC02` có cùng phạm vi và người yêu cầu như `BC01` nhưng đã hết hạn.
- `W01` là danh tính worker chỉ có quyền theo một nhiệm vụ báo cáo đã được giao hợp lệ.

Các ca dưới đây **độc lập**, không cộng dồn thay đổi trạng thái. Nếu ca nêu “không còn là thành viên”, điều đó chỉ áp dụng trong ca đó. Mọi điều kiện không thay đổi đều giữ như dữ kiện dùng chung.

### Các tình huống quyết định

Mỗi dòng được đối chiếu với `ALLOW` hoặc `DENY`, mã chính sách và phạm vi ở bảng kỳ vọng bên dưới. Đây là ma trận minh họa sẵn có của hồ sơ; không gửi yêu cầu hoặc thực hiện các tình huống trên hệ thống.

| Ca | Chủ thể và yêu cầu nghiệp vụ | Điều kiện riêng |
|---|---|---|
| Q01 | Người chưa xác thực đọc hướng dẫn D0 | Nội dung đã duyệt công khai |
| Q02 | `U01` đọc `CV01` | Giữ nguyên dữ kiện |
| Q03 | `U01` đọc `CV03` | Giữ nguyên dữ kiện |
| Q04 | `U01` sửa tiêu đề `CV01` | Không sửa trường khác |
| Q05 | `U01` phân công `CV01` | Muốn thay người phụ trách |
| Q06 | `U03` sửa trạng thái `CV02` | Công việc vẫn đã đóng |
| Q07 | `U03` phân công `CV01` cho `U02` | `U02` vẫn chỉ thuộc `N_B` |
| Q08 | `U03` yêu cầu báo cáo toàn nhóm `N_A` | Thành viên và quyền quản lý còn hiện hành |
| Q09 | `U01` yêu cầu báo cáo toàn nhóm `N_A` | Không có vai trò trưởng nhóm |
| Q10 | `U01` nhận `BC01` | Giữ nguyên dữ kiện |
| Q11 | `U03` nhận `BC01` | Chỉ có vai trò trưởng nhóm, không phải người yêu cầu |
| Q12 | `U01` nhận `BC02` | Báo cáo đã hết hạn |
| Q13 | `W01` tạo báo cáo của một yêu cầu do `U01` lập | Trong ca này `U01` không còn là thành viên `N_A` |
| Q14 | `U04` xem số lượng tác vụ theo trạng thái | Số liệu D1 tổng hợp, không có nhận dạng/công việc |
| Q15 | `U04` đọc nhật ký quyết định có nhãn chủ thể | Nhật ký D2 |
| Q16 | `U05` đọc nhật ký quyết định của `N_A` | Chỉ các trường tối thiểu được phép |
| Q17 | `U05` đọc nhật ký quyết định của `N_B` | Chưa được giao nhóm này |
| Q18 | `W01` thay đổi vai trò của `U01` | Không thuộc nhiệm vụ báo cáo |
| Q19 | `U01` đọc `CV01` | Không xác nhận được trạng thái thành viên hiện hành |
| Q20 | Vai trò mới chưa định nghĩa yêu cầu xem báo cáo | Chưa có dòng cấp quyền và chưa có người duyệt |

### Phần tự đối chiếu

<details>
<summary>Mở ma trận kỳ vọng Q01–Q20 và căn cứ chính sách</summary>

| Ca | Kỳ vọng | Căn cứ và phạm vi |
|---|---|---|
| Q01 | ALLOW | P0 có ngoại lệ cấp rõ cho D0; chỉ hướng dẫn đã duyệt |
| Q02 | ALLOW | P1, P2; công việc trong `N_A`, chỉ trường nghiệp vụ được phép |
| Q03 | DENY | P2; không cùng nhóm, không có quyền quản lý `N_B` |
| Q04 | ALLOW | P3; công việc mở do mình phụ trách, chỉ sửa tiêu đề trong ca này |
| Q05 | DENY | P3; thành viên không có quyền phân công |
| Q06 | DENY | P3; trưởng nhóm cũng không được sửa công việc đã đóng theo mô hình này |
| Q07 | DENY | P3; người được phân công không là thành viên hiện hành cùng nhóm |
| Q08 | ALLOW | P4; phạm vi tối đa là `N_A`, vẫn chịu giới hạn trường và quyền hiện tại |
| Q09 | DENY | P4; thành viên không có quyền yêu cầu báo cáo toàn nhóm |
| Q10 | ALLOW | P5; đúng người yêu cầu, quyền còn hợp lệ, tệp chưa hết hạn |
| Q11 | DENY | P5; quản lý nhóm không đồng nghĩa là người nhận của mọi báo cáo |
| Q12 | DENY | P5; thời hạn là điều kiện độc lập với danh tính |
| Q13 | DENY | P4, P7; không xuất dữ liệu khi người yêu cầu đã mất quyền nhóm |
| Q14 | ALLOW | P6; chỉ số liệu D1 tổng hợp đã duyệt |
| Q15 | DENY | P6; vận hành không có quyền đọc nhật ký D2 |
| Q16 | ALLOW | P6; chỉ nhật ký tối thiểu của `N_A`, không kèm nội dung công việc |
| Q17 | DENY | P6; vượt phạm vi nhóm được giao rà soát |
| Q18 | DENY | P6; danh tính worker không có nhiệm vụ quản lý quyền |
| Q19 | DENY | P7; chưa có căn cứ quyền hiện hành thì không cung cấp D2 |
| Q20 | DENY | P0; vai trò mới không thừa hưởng quyền mặc định |

</details>

Cặp Q02/Q03 làm rõ phạm vi nhóm; Q04/Q05 phân biệt tập hành động; Q10/Q12 phân biệt vòng đời; Q14/Q15 phân biệt loại dữ liệu. Các cặp quyết định này là bằng chứng về **tính rõ nghĩa của chính sách**, chưa chứng minh ứng dụng đã thực thi chính sách. Bài học dừng ở việc đối chiếu hồ sơ thiết kế và dữ liệu tổng hợp.

## 9. Hoàn thiện hồ sơ mô hình cho đồ án

Một hồ sơ ngắn nhưng liên kết được có giá trị hơn nhiều bảng rời rạc. Có thể tổ chức nội dung bàn giao như sau:

1. **Bản mô tả phạm vi:** chức năng, thành phần sở hữu, phần loại trừ, giả định, phiên bản.
2. **Sổ tài sản:** mã tài sản, chủ sở hữu, nơi xuất hiện và thuộc tính phải bảo vệ.
3. **Danh mục dữ liệu:** lớp, mục đích, tập trường, bên dùng, thời hạn, bản dẫn xuất và quyết định xóa.
4. **Sơ đồ luồng và sổ ranh giới:** từng luồng mang dữ liệu gì, đổi ngữ cảnh gì, cần căn cứ nào.
5. **Chính sách và ma trận quyền:** người dùng lẫn dịch vụ, hành động, trường dữ liệu, quan hệ, trạng thái và mặc định.
6. **Câu hỏi rà soát:** quyết định đã chốt, câu hỏi chưa chốt, người chịu trách nhiệm và bằng chứng cần có.
7. **Bảng quyết định tổng hợp:** gồm trường hợp hợp lệ và bị từ chối, kèm giải thích ngắn theo chính sách.

### Mẫu ghi một quyết định còn mở

| Thuộc tính | Ví dụ trong đồ án |
|---|---|
| Mã | `QD-BAOCAO-01` |
| Câu hỏi | Trưởng nhóm có cần xem tệp báo cáo do thành viên yêu cầu không? |
| Quyết định hiện tại | Không; chỉ người yêu cầu hợp lệ được nhận theo P5 |
| Lý do | Giữ phạm vi người nhận rõ ràng, không suy rộng từ quyền quản lý |
| Người chịu trách nhiệm | Chủ sản phẩm của nhóm đồ án |
| Điều kiện xem lại | Có yêu cầu nghiệp vụ mới được duyệt về chia sẻ báo cáo |
| Phần sẽ phải sửa nếu thay đổi | P5, ma trận quyền, A05/B5 và các ca nhận báo cáo |

Không mở quyền tạm thời chỉ để xóa một câu hỏi khỏi danh sách. Nếu thiếu quyết định về dữ liệu mới hoặc vai trò mới, giữ trạng thái từ chối cho khả năng đó và ghi rõ phần chức năng chưa sẵn sàng đưa vào phạm vi bàn giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sổ tài sản chỉ có bảng công việc, không có người phụ trách | Đồng nhất tài sản với dữ liệu lưu lâu dài; thiếu người chốt quyền và vòng đời báo cáo | Bổ sung A04–A06 cho yêu cầu, tệp và nhật ký; ghi người quyết định của từng dòng |
| Vẽ ranh giới theo máy chủ rồi coi API và worker cùng mức quyền | Nhầm vị trí triển khai với miền tin cậy; trách nhiệm giao việc không được thể hiện | Ghi riêng B4 và danh tính worker dù cùng máy; nêu phạm vi nhiệm vụ và kết quả khi thiếu căn cứ |
| Gọi nhật ký có mã chủ thể là D1 vì không có tên thật | Nhãn vẫn liên kết với người hoặc nhóm; người vận hành có thể được giao dữ liệu rộng hơn mục đích | Xếp nhật ký này là D2; chỉ người rà soát đúng nhóm đọc các trường đã duyệt, còn số liệu D1 phải không có nhận dạng |
| Một ô quyền chỉ ghi “đã đăng nhập” | Xác thực bị thay cho phân quyền; không xác định nhóm, đối tượng và tập trường | Thay bằng P1 kết hợp P2 hoặc P3; ghi nhóm hiện hành, quan hệ phụ trách, trạng thái và trường được phép |
| Hồ sơ báo cáo chỉ xét quyền lúc yêu cầu | Coi phạm vi cũ là quyền vĩnh viễn; kết quả có thể không còn phù hợp khi cung cấp | Ghi quyết định P4/P5 ở lúc tạo và nhận; quyền hiện tại phải đủ, tệp còn hạn và phạm vi không rộng hơn yêu cầu ban đầu |
| Cấp cho trưởng nhóm quyền nhận mọi tệp hoặc cho CLI quyền kho dữ liệu riêng | Suy rộng từ chức danh hay công cụ; làm mất nguyên tắc quyền tối thiểu | Giữ người nhận là người yêu cầu theo P5; CLI dùng cùng chính sách nghiệp vụ, thay đổi phải được duyệt và cập nhật ma trận |

## Bài thực hành

Chỉ lập bảng và lập luận trên hồ sơ tổng hợp của ứng dụng hư cấu do nhóm sở hữu. Bốn bài độc lập, tăng từ phân loại đến tổng hợp quyết định; không thu thập dữ liệu thật, không chạy mã và không tác động hệ thống.

### Bài 1. Gắn tài sản với vòng đời

Đầu vào gồm ba mục: hồ sơ yêu cầu báo cáo cá nhân đã kết thúc; tệp báo cáo lấy từ công việc D2; nhật ký quyết định có nhãn chủ thể nhưng không chứa nội dung công việc. Dùng quy ước Sổ Việc và các thời hạn giả định đã cho.

**Đầu ra:** bảng ba dòng, mỗi dòng có mã tài sản A, lớp dữ liệu, người phụ trách quyết định và thời hạn lưu. Thêm một câu giải thích vì sao bỏ tên thật không tự làm nhật ký thành D1.

### Bài 2. Nhận diện ranh giới không theo vị trí máy

API và worker đặt cùng một máy hư cấu nhưng có danh tính kỹ thuật riêng. API ghi yêu cầu vào hàng đợi; worker đọc công việc cần thiết, ghi tệp báo cáo và sự kiện tối thiểu sang hai kho riêng. Chưa có xác nhận về phạm vi nhóm của người yêu cầu.

**Đầu ra:** bảng bốn dòng B3, B4, B5, B6, mỗi dòng nêu luồng liên quan và căn cứ cần có. Kết luận worker có được tạo nội dung D2 lúc này không, kèm mã chính sách; không đề xuất thay đổi quyền để hoàn tất tác vụ.

### Bài 3. Hoàn thiện ma trận quyền tĩnh

Trong bài độc lập này, `M01` là thành viên hoạt động nhóm `G_A`; `T01` là trưởng nhóm `G_A`; `O01` chỉ vận hành; `L01` chỉ được rà soát nhật ký `G_A`. `J01` thuộc `G_A`, đang mở và do `M01` phụ trách; `J02` thuộc `G_A` nhưng đã đóng. Áp dụng nguyên vẹn P0–P7.

**Đầu ra:** sáu dòng `ALLOW`/`DENY`, mã chính sách và phạm vi/lý do cho: (1) `M01` đọc `J01`; (2) `M01` phân công `J01`; (3) `T01` sửa trạng thái `J02`; (4) `O01` xem số liệu D1 đã duyệt; (5) `O01` đọc nhật ký D2; (6) `L01` đọc nhật ký `G_B`. Mọi ca độc lập, không có thay đổi vai trò ngầm.

### Bài 4. Chốt hồ sơ khi phạm vi hoặc thời hạn thay đổi

Một yêu cầu cá nhân có phạm vi ban đầu `{K01}`; tệp đã tạo chỉ chứa `K01`. Xét ba ca **độc lập**: A, người yêu cầu vẫn hoạt động trong nhóm nhưng hiện chỉ phụ trách `K02`, không còn phụ trách `K01`; B, quyền không đổi nhưng tuổi tệp đạt đúng 24 giờ, quy ước hết hạn từ mốc này; C, tệp còn hạn nhưng chưa xác nhận được thành viên hiện hành. Không có quy tắc chia sẻ hoặc gia hạn riêng.

**Đầu ra:** bốn quyết định có lý do: A tạo báo cáo từ yêu cầu cũ, A nhận tệp cũ, B nhận tệp, C nhận tệp. Với A, ghi rõ phạm vi hiệu lực và có được tự thay `K01` bằng `K02` không. Kết thúc bằng danh sách trường sự kiện tối thiểu và người chịu trách nhiệm chốt vòng đời tệp.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Hồ sơ yêu cầu: A04, D2, người phụ trách báo cáo, 7 ngày sau kết thúc. Tệp: A05, D2, người phụ trách dữ liệu, 24 giờ từ khi tạo. Nhật ký: A06, D2, người phụ trách rà soát, 30 ngày. Cả ba mang thông tin gắn với chủ thể hoặc nhóm; nhãn thay tên vẫn có khả năng liên kết nên nhật ký không tự thành D1.

**Bài 2.** Bảng ranh giới cần có:

| Ranh giới | Luồng và căn cứ cần có |
|---|---|
| B3 | Worker đọc công việc: danh tính kỹ thuật, tập trường và phạm vi nhiệm vụ hợp lệ |
| B4 | API giao yêu cầu qua hàng đợi: yêu cầu do ứng dụng ghi nhận, người yêu cầu, phạm vi gốc và quyền hiện tại |
| B5 | Worker ghi tệp: gắn yêu cầu, người nhận, nhóm và thời hạn |
| B6 | Worker ghi sự kiện: chỉ các trường nhật ký đã duyệt, không sao chép nội dung công việc |

Chưa được tạo nội dung D2 theo P4, P7 vì thiếu căn cứ nhóm hiện hành. Có thể ghi trạng thái chờ xem xét mà không xuất dữ liệu; cùng máy không làm các danh tính thừa hưởng quyền của nhau.

**Bài 3.** Ma trận kỳ vọng:

| Dòng | Kỳ vọng | Căn cứ và giới hạn |
|---|---|---|
| 1 | ALLOW | P1, P2; chỉ trường nghiệp vụ được phép của `J01` trong `G_A` |
| 2 | DENY | P3; thành viên không có quyền phân công dù đang phụ trách công việc |
| 3 | DENY | P3; trạng thái đã đóng loại trừ quyền sửa của cả trưởng nhóm |
| 4 | ALLOW | P6; chỉ số liệu D1 đã duyệt, không kèm nhãn chủ thể hoặc nội dung công việc |
| 5 | DENY | P6; vai trò vận hành không cấp quyền đọc nhật ký D2 |
| 6 | DENY | P6; `G_B` ngoài nhóm được giao rà soát |

**Bài 4.** A tạo từ yêu cầu cũ: DENY theo P4 vì phạm vi ban đầu `{K01}` giao với phạm vi cá nhân hiện tại `{K02}` là rỗng. A nhận tệp cũ: DENY theo P5 vì nội dung `K01` không còn trong quyền hiện tại. Không tự thay bằng `K02`: công việc đó nằm ngoài phạm vi đã ghi nhận của yêu cầu cũ; một yêu cầu mới là quyết định riêng. B nhận tệp: DENY theo P5 vì đúng mốc 24 giờ đã hết hạn, không tự gia hạn. C nhận tệp: DENY theo P7 vì chưa có căn cứ thành viên hiện hành. Sự kiện chỉ cần mã sự kiện, nhãn chủ thể/tài nguyên, hành động, kết quả, lý do và phiên bản chính sách; không chứa nội dung công việc. Người phụ trách dữ liệu chịu trách nhiệm chốt vòng đời A05 vì đây là quyết định về bản dẫn xuất và việc lưu giữ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận danh tính của một thành viên chưa đủ để cho phép sửa công việc?
2. Tài sản và ranh giới tin cậy khác nhau thế nào trong trường hợp tệp báo cáo?
3. Nhật ký bỏ tên thật nhưng giữ nhãn chủ thể có tự trở thành dữ liệu D1 không? Vì sao?
4. Tại sao phạm vi yêu cầu báo cáo ban đầu là giới hạn trên chứ không phải quyền vĩnh viễn?
5. Nếu kết hợp hai vai trò chưa được mô hình định nghĩa, có được tự lấy hợp các quyền không?
6. Ma trận kỳ vọng đúng trên giấy chứng minh điều gì và chưa chứng minh điều gì về ứng dụng Python?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Danh tính trả lời “ai”, còn quyền sửa phụ thuộc nhóm, quan hệ phụ trách, trạng thái mở và tập trường theo P3. Thành viên đã xác thực vẫn có thể không đủ các điều kiện đó.
2. Tệp là tài sản A05 có giá trị và vòng đời cần bảo vệ; B5 là điểm đổi ngữ cảnh quyền khi tạo hoặc cung cấp tệp. Một bên là thứ cần bảo vệ, bên kia là nơi cần căn cứ cho dữ liệu đi qua.
3. Không. Nhãn vẫn liên kết được với người hoặc nhóm nên đây vẫn là D2 theo quy ước bài; chỉ loại bỏ tên chưa đáp ứng điều kiện số liệu vận hành không có nhận dạng.
4. Phạm vi gốc ngăn báo cáo cũ tự mở rộng khi quyền tăng; quyền hiện tại ngăn tiếp tục cung cấp khi quyền giảm. Cả hai cùng cần thỏa P4/P5 ở điểm quyết định tương ứng.
5. Không. Cách kết hợp còn thiếu quyết định được duyệt nên áp dụng P0; tự lấy hợp có thể tạo một quyền chưa từng được chủ sở hữu chấp nhận.
6. Nó thể hiện tính rõ nghĩa và nhất quán của chính sách thiết kế. Nó chưa là bằng chứng thực thi trong mã, kho dữ liệu hoặc cấu hình; bài này chỉ rà soát tài liệu, không thao tác ứng dụng.

</details>

## Checklist nghiệm thu

- [ ] Gắn lớp dữ liệu và vòng đời cho từng kho dữ liệu, hàng đợi và tệp dẫn xuất trên sơ đồ.
- [ ] Nêu nguồn xác nhận danh tính, quyền hoặc điều kiện sử dụng cho từng lần qua ranh giới.
- [ ] Ghi lý do nghiệp vụ, chủ sở hữu quyết định và giới hạn cho mỗi ô cho phép.
- [ ] Tách điều kiện nhóm, đối tượng, trạng thái và tập trường khỏi việc chỉ “đã đăng nhập”.
- [ ] Ghi quyết định quyền hiện hành lúc tạo và nhận báo cáo, không coi quyền lúc yêu cầu là vĩnh viễn.
- [ ] Đối chiếu mọi quyền mô tả cho CLI với chính sách chung, không có quyền kho dữ liệu riêng ngầm định.
- [ ] Tách vai trò người rà soát, vận hành, người dùng nghiệp vụ và danh tính kỹ thuật trong ma trận.
- [ ] Đối chiếu thời hạn của từng loại dữ liệu với điều kiện cung cấp báo cáo và quyết định xóa bản dẫn xuất.
- [ ] Đánh dấu từng giả định chưa xác nhận, người chịu trách nhiệm và điều kiện chấp nhận thiết kế.
- [ ] Có dòng kỳ vọng từ chối cho thiếu căn cứ, hết hạn, ngoài nhóm và tổ hợp chưa cấp rõ; hồ sơ chỉ dùng dữ liệu tổng hợp, không có giá trị bí mật.

Mô hình tốt giúp nhóm giải thích được **tại sao** một thao tác được phép và **tại sao** một thao tác khác phải bị từ chối. Với ứng dụng Python từ CLI đến web và tác vụ nền, sự nhất quán này quan trọng hơn số lượng hộp trong sơ đồ hay số thuật ngữ bảo mật được liệt kê.

## Tài liệu tham khảo

Các bảng và quy tắc của Sổ Việc là thiết kế minh họa riêng của bài học, không phải chính sách mặc định do các tài liệu dưới đây áp đặt.

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): khung mô tả hệ thống và duy trì mô hình.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): nguyên tắc nền về quyết định quyền.
- [W3C Privacy Principles, Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization): cơ sở cho việc giới hạn dữ liệu cần thiết.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): mục đích và giới hạn dữ liệu nhật ký.
- [Django 5.2 Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/): tài liệu phiên bản cụ thể để đối chiếu trách nhiệm thiết lập triển khai; không thay thế mô hình quyền nghiệp vụ.
