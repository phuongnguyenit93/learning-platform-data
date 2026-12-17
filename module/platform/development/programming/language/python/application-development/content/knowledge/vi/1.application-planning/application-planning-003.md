# Chuyển yêu cầu nghiệp vụ thành trường hợp sử dụng và tiêu chí nghiệm thu

> **Trọng tâm bài học:** chuyển mong muốn nghiệp vụ thành trường hợp sử dụng có tác nhân, ranh giới, luồng chính, ngoại lệ và tiêu chí nghiệm thu quan sát được. **Nguyên tắc cốt lõi:** đặc tả kết quả nghiệp vụ trước khi chọn cách hiện thực bằng Python, rồi truy vết từng quy tắc đến chứng cứ kiểm thử, kể cả khi gửi lại, xử lý đồng thời hoặc phụ thuộc ngoài bị lỗi.

## Mục tiêu học tập

- Tách mục tiêu nghiệp vụ, chức năng, quy tắc nghiệp vụ và ràng buộc kỹ thuật.
- Xác định tác nhân, điều kiện đầu vào, luồng chính, luồng thay thế và kết quả của một trường hợp sử dụng.
- Viết tiêu chí nghiệm thu cụ thể cho cả thành công, từ chối và lỗi hệ thống.
- Dùng cùng một trường hợp sử dụng cho giao diện CLI và HTTP mà không làm lệch quy tắc nghiệp vụ.
- Truy vết từ yêu cầu đến tiêu chí, thiết kế và kiểm thử, đồng thời ghi rõ những điều chưa được quyết định.

Một ứng dụng Python có thể chạy đúng câu lệnh, trả về JSON hợp lệ và vẫn không giải quyết đúng công việc của người dùng. Nguyên nhân thường xuất hiện trước khi viết mã: nhóm hiểu khác nhau về người được phép thao tác, thế nào là thành công và phải làm gì khi một bước thất bại.

Bài học này trình bày cách biến một mong muốn nghiệp vụ thành trường hợp sử dụng có ranh giới rõ ràng và tiêu chí nghiệm thu có thể kiểm chứng. Cách làm áp dụng cho công cụ dòng lệnh, dịch vụ web và tác vụ nền. Mục tiêu không phải viết thật nhiều tài liệu, mà tạo một hợp đồng đủ rõ để người nghiệp vụ, người viết ứng dụng Python và người kiểm thử cùng đối chiếu.

## 1. Phân biệt các loại thông tin trước khi phân tích

Một câu như “làm hệ thống hỗ trợ nội bộ nhanh, dễ dùng và không bị trùng phiếu” chứa nhiều ý khác nhau. Không nên coi cả câu là một yêu cầu đã sẵn sàng để lập trình.

| Loại thông tin | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Mục tiêu nghiệp vụ | Vì sao cần ứng dụng? | Giảm việc nhân viên phải gửi yêu cầu hỗ trợ qua nhiều kênh rời rạc. |
| Nhu cầu của tác nhân | Ai muốn làm gì để đạt kết quả nào? | Nhân viên muốn gửi phiếu và nhận mã để theo dõi. |
| Yêu cầu chức năng | Hệ thống phải cho phép hành vi nào? | Tạo phiếu hỗ trợ và cấp mã phiếu. |
| Quy tắc nghiệp vụ | Điều gì phải luôn đúng trong miền nghiệp vụ? | Người gửi được ghi nhận từ danh tính đã xác thực, không lấy từ một tên tùy ý trong biểu mẫu. |
| Yêu cầu chất lượng | Hành vi phải tốt đến mức nào và trong điều kiện nào? | Thời gian phản hồi tạo phiếu phải đạt ngưỡng đã thống nhất dưới một tải kiểm thử cụ thể. |
| Ràng buộc | Nhóm bắt buộc phải tuân thủ điều gì? | Dùng cơ sở dữ liệu hiện có vì yêu cầu vận hành của tổ chức. |
| Quyết định thiết kế | Nhóm chọn cách hiện thực nào? | Dùng một bảng ghi thông báo chờ gửi cùng giao dịch tạo phiếu. |
| Giả định hoặc câu hỏi mở | Điều gì chưa được xác nhận? | “Không trùng” có nghĩa là chống gửi lại cùng yêu cầu hay cấm mọi phiếu có nội dung giống nhau? |

Một lựa chọn thiết kế không tự động trở thành yêu cầu nghiệp vụ. “Dùng hàng đợi” không thay thế cho việc xác định ai nhận thông báo và khi nào thông báo được xem là quá chậm. Tương tự, “dùng ASGI” không chứng minh được ứng dụng đáp ứng mục tiêu độ trễ.

### Từ ngữ cần làm rõ

Các từ “nhanh”, “an toàn”, “đầy đủ”, “tự động”, “không bao giờ lỗi” và “thân thiện” chưa đủ để nghiệm thu. Với mỗi từ, hỏi tiếp:

1. Ai quan sát hoặc chịu ảnh hưởng?
2. Quan sát bằng dữ liệu hay hành vi nào?
3. Trong điều kiện nào?
4. Ngưỡng hoặc kết quả nào được chấp nhận?
5. Khi không đạt thì hệ thống và người dùng cần biết gì?

Ví dụ, “gửi email ngay” có thể được làm rõ thành “phiếu đã được lưu vẫn được chấp nhận khi nhà cung cấp email tạm thời không hoạt động; hệ thống phải giữ công việc gửi thông báo để xử lý lại”. Đây là quyết định có tác động đến trải nghiệm và lưu trữ, cần được xác nhận chứ không âm thầm suy ra trong lúc viết mã.

## 2. Quy trình chuyển đổi từ mong muốn đến hợp đồng hành vi

Có thể đi theo chuỗi sau:

```mermaid
flowchart TD
    A["Mục tiêu và vấn đề hiện tại"] --> B["Tác nhân, phạm vi, thuật ngữ chung"]
    B --> C["Trường hợp sử dụng và quy tắc nghiệp vụ"]
    C --> D["Ví dụ, ngoại lệ, quyết định còn thiếu"]
    D --> E["Tiêu chí nghiệm thu đo hoặc quan sát được"]
    E --> F["Hợp đồng ứng dụng, kiểm thử, triển khai"]
    D -->|"Còn mơ hồ: hỏi người có thẩm quyền"| B
    F -->|"Thay đổi yêu cầu: phân tích lại tác động"| C
```

### Bước 1: Ghi lại vấn đề và kết quả mong muốn

Nêu tình trạng hiện tại, đối tượng gặp khó khăn và kết quả cần cải thiện. Tránh bắt đầu bằng danh sách màn hình hoặc tên thư viện.

- Chưa tốt: “Cần một trang dùng framework Python để nhập phiếu.”
- Tốt hơn: “Yêu cầu hỗ trợ đang nằm rải rác trong hội thoại. Nhân viên cần một mã phiếu để theo dõi, còn bộ phận hỗ trợ cần một danh sách tiếp nhận thống nhất.”

Kết quả này chưa chứng minh giải pháp sẽ làm giảm thời gian xử lý. Nếu đó là mục tiêu kinh doanh, cần một phép đo riêng, chẳng hạn so sánh thời gian từ lúc tiếp nhận đến lúc phân công trước và sau khi đưa ứng dụng vào dùng.

### Bước 2: Xác định tác nhân và ranh giới hệ thống

Tác nhân là vai trò tương tác với hệ thống, không nhất thiết là một người cụ thể. Một người có thể có nhiều vai trò.

- Nhân viên gửi yêu cầu.
- Kỹ thuật viên xử lý yêu cầu được phân công.
- Người điều phối phân công xử lý.
- Dịch vụ định danh cung cấp danh tính đã xác thực.
- Dịch vụ email nhận yêu cầu gửi thông báo.

Cơ sở dữ liệu do chính ứng dụng quản lý thường là thành phần bên trong ranh giới đang xét, không cần coi là một tác nhân nghiệp vụ chỉ vì ứng dụng gọi nó. Trái lại, nếu hệ thống chỉ đọc dữ liệu từ một dịch vụ tài sản độc lập, dịch vụ đó có thể là tác nhân ngoài.

### Bước 3: Lập danh sách trường hợp sử dụng theo mục tiêu

Đặt tên bằng động từ và kết quả nghiệp vụ: “Gửi phiếu hỗ trợ”, “Xem phiếu của mình”, “Đóng phiếu đã xử lý”. Không đặt tên bằng nút bấm như “Nhấn Submit” hay phương thức kỹ thuật như “Gọi POST”.

Một user story ngắn có thể mở đầu cuộc trao đổi:

> Là nhân viên, tôi muốn gửi yêu cầu hỗ trợ và nhận mã phiếu để theo dõi việc xử lý.

User story không thay thế toàn bộ đặc tả. Nó chưa nói độ dài nội dung, quyền tạo phiếu, xử lý gửi lại hoặc hậu quả của lỗi email. Trường hợp sử dụng và tiêu chí nghiệm thu sẽ làm rõ những phần đó.

### Bước 4: Dùng ví dụ để tìm chỗ mơ hồ

Thay vì chỉ hỏi “anh/chị muốn chống trùng không?”, hãy đặt các tình huống:

- Người dùng nhấn gửi hai lần vì phản hồi đầu tiên đến chậm.
- CLI mất kết nối sau khi máy chủ đã lưu phiếu rồi gửi lại.
- Hai nhân viên mô tả cùng một lỗi mạng bằng cùng một tiêu đề.
- Một nhân viên gặp lại cùng lỗi vào tuần sau.

Các tình huống này có thể cần những quy tắc khác nhau. Chống gửi lại một lệnh không đồng nghĩa với cấm hai phiếu có nội dung giống nhau.

### Bước 5: Ghi quyết định, chủ thể xác nhận và câu hỏi còn mở

Mỗi quyết định quan trọng nên có nguồn và trạng thái, ví dụ:

```text
Q-03: Hai phiếu có tiêu đề giống nhau có được tồn tại không?
Đề xuất: Có; chỉ chống tạo thêm do gửi lại cùng một lệnh.
Tác động: Cần một khóa gửi lại, không dùng tiêu đề làm khóa duy nhất.
Trạng thái: Chờ đại diện bộ phận hỗ trợ xác nhận.
```

Không đổi trạng thái thành “đã xác nhận” chỉ vì nhóm phát triển đồng ý với nhau. Nếu chưa có câu trả lời, có thể viết bản nháp và đánh dấu rõ phụ thuộc, nhưng không trình bày nó như một cam kết đã chốt.

## 3. Sản phẩm mẫu: hồ sơ nghiệp vụ cho ứng dụng phiếu hỗ trợ nội bộ

Toàn bộ dữ kiện và ngưỡng dưới đây là **giả định học tập**, không phải yêu cầu thực tế của một tổ chức. Trong tình huống này, giả sử các bên đã thống nhất các quyết định để có thể thực hành chuyển đổi.

### Bối cảnh và phạm vi phiên bản đầu

Ứng dụng Python nhận lệnh qua web API và CLI. Cả hai giao diện gọi cùng lớp ứng dụng. Dữ liệu phiếu được lưu bền vững. Thông báo cho bộ phận hỗ trợ được xử lý bằng tác vụ nền.

| Mã | Trường hợp sử dụng | Tác nhân chính | Kết quả |
|---|---|---|---|
| UC-01 | Gửi phiếu hỗ trợ | Nhân viên đang hoạt động | Có mã phiếu mới hoặc nhận lại kết quả của lần gửi trước. |
| UC-02 | Xem phiếu của mình | Nhân viên | Xem được phiếu thuộc về mình, không xem được phiếu của người khác. |
| UC-03 | Phân công phiếu | Người điều phối | Phiếu có kỹ thuật viên phụ trách. |
| UC-04 | Đóng phiếu đã xử lý | Kỹ thuật viên được phân công | Phiếu chuyển sang trạng thái đã đóng và có kết luận xử lý. |

Bài học sẽ đặc tả sâu UC-01. Các trường hợp còn lại chỉ giúp xác định phạm vi, không được xem là đã đủ chi tiết để triển khai.

**Ngoài phạm vi phiên bản đầu:** tệp đính kèm, cổng hỗ trợ khách hàng bên ngoài, tự phân loại bằng mô hình máy học, tích hợp thanh toán và tự gộp phiếu có nội dung giống nhau.

Một danh sách ngoài phạm vi có giá trị thực tế: khi ai đó đề xuất “thêm ảnh cho tiện”, nhóm có thể đánh giá đó là thay đổi phạm vi thay vì một chi tiết đã được hiểu ngầm.

### Thuật ngữ và quy tắc đã chọn cho UC-01

- **Phiếu:** bản ghi yêu cầu hỗ trợ, có mã định danh ổn định.
- **Người gửi:** nhân viên từ ngữ cảnh xác thực đáng tin cậy của ứng dụng.
- **Trạng thái ban đầu:** `NEW`.
- **Tiêu đề:** loại bỏ khoảng trắng ở hai đầu bằng `str.strip()`, rồi có độ dài từ 5 đến 120 ký tự theo `len()` của chuỗi Python.
- **Mô tả:** loại bỏ khoảng trắng ở hai đầu bằng `str.strip()`, rồi có độ dài từ 20 đến 5.000 ký tự theo cùng cách đếm. Không tự động đổi nội dung bên trong.
- **Nhóm yêu cầu:** một trong `ACCOUNT`, `DEVICE`, `SOFTWARE`.
- **Thời điểm tạo:** do máy chủ ghi nhận theo UTC; không lấy thời điểm do máy khách tự khai.
- **Khóa gửi lại:** một chuỗi không rỗng tối đa 128 ký tự ASCII, do máy khách tạo và giữ nguyên khi gửi lại cùng một lệnh.

Cách đếm ký tự ở đây là một quyết định hợp đồng, không phải một chân lý chung về văn bản. `len()` đếm phần tử chuỗi Unicode, không đếm byte UTF-8 và không bảo đảm bằng số ký tự người đọc cảm nhận khi có dấu kết hợp. Nếu giao diện muốn đếm theo cách khác, phải thay đổi và đồng bộ quy tắc ở mọi nơi, không để trình duyệt đếm một kiểu còn máy chủ đếm một kiểu.

### Làm rõ “không tạo trùng”

Trong ví dụ này, chống trùng được định nghĩa hẹp là chống thực hiện lại cùng một lệnh:

1. Phạm vi khóa là **người gửi + thao tác tạo phiếu + khóa gửi lại**. Hai nhân viên dùng cùng giá trị khóa không được nhận phiếu của nhau.
2. Trong 24 giờ từ lần chấp nhận đầu tiên, cùng khóa và cùng dữ liệu đã chuẩn hóa phải trả lại cùng mã phiếu, không tạo thêm phiếu hoặc thêm công việc thông báo.
3. Cùng khóa nhưng dữ liệu đã chuẩn hóa khác phải bị từ chối bằng lỗi xung đột; không thay thế phiếu cũ.
4. “Cùng dữ liệu” được so sánh trên tiêu đề và mô tả sau bước chuẩn hóa đã nêu, cùng mã nhóm yêu cầu. Không dùng thứ tự các trường trong JSON để quyết định.
5. Nếu hai lệnh cùng khóa đến đồng thời, chỉ một lần được chấp nhận là lần tạo mới. Lệnh còn lại phải được giải quyết theo quy tắc gửi lại hoặc xung đột sau khi biết kết quả lần thắng.
6. Tại hoặc sau mốc 24 giờ, ứng dụng không còn cam kết chống trùng bằng khóa đó. Máy khách phải dùng khóa mới cho ý định mới; không gửi lại một lệnh cũ đã quá hạn mà mặc định nó sẽ an toàn.

Khóa gửi lại không phải mật khẩu và không thay thế xác thực. Một yêu cầu có cùng nội dung nhưng dùng khóa mới là một ý định mới và có thể tạo một phiếu mới. Nếu nghiệp vụ muốn phát hiện các phiếu giống nhau, đó là một yêu cầu khác cần tiêu chí riêng.

### Một lượt xử lý đầu-cuối với dữ kiện cụ thể

Sản phẩm mẫu là **hồ sơ UC-01**, gồm phạm vi và quy tắc ở mục 3, đặc tả đầy đủ ở mục 4, bộ tiêu chí Given–When–Then ở mục 5 và bảng truy vết ở mục 7. Đây là đầu ra phân tích để nhóm triển khai và nghiệm thu, không phải một đoạn mã tuyên bố đã hiện thực việc lưu trữ.

Giả sử nhân viên `NV-12` đang hoạt động, chưa có kết quả cho khóa `req-001`; đồng hồ máy chủ ở `2026-06-01T08:00:00Z`. API nhận dữ liệu sau từ người gọi đã được xác thực:

```json
{
  "title": "  Máy in không hoạt động  ",
  "description": "Máy in tầng hai không nhận lệnh in từ sáng nay.",
  "category": "DEVICE",
  "idempotency_key": "req-001"
}
```

Ứng dụng lấy người gửi từ ngữ cảnh xác thực, chuẩn hóa hai đầu chuỗi rồi chấp nhận lệnh. Giả sử bộ cấp mã trả `T-001`; API trả HTTP `201` với toàn bộ kết quả tạo:

```json
{
  "ticket_id": "T-001",
  "status_at_creation": "NEW",
  "created_at": "2026-06-01T08:00:00Z",
  "replayed": false
}
```

| Bước quan sát | Trạng thái hoặc kết quả phải có |
|---|---|
| Sau khi xác nhận lưu trữ | Một phiếu `T-001`, người gửi `NV-12`, tiêu đề `Máy in không hoạt động`, mô tả như đầu vào, nhóm `DEVICE`, trạng thái `NEW`, thời điểm UTC như trên. |
| Cùng lần xác nhận | Một kết quả gửi lại cho phạm vi `NV-12 + tạo phiếu + req-001`, dữ liệu đã chuẩn hóa và kết quả tạo; một công việc thông báo gắn `T-001`. Khóa còn trong cam kết chống trùng trước `2026-06-02T08:00:00Z`. |
| Bộ xử lý nền gặp lỗi email tạm thời | Phiếu không mất và không mở thêm giao dịch tạo phiếu; công việc được giữ để thử lại. Khi nhà cung cấp chấp nhận ở lần thứ ba, công việc chuyển hoàn tất theo AC-Q3. |
| Máy khách mất phản hồi rồi gửi lại sau hai phút | Cùng dữ liệu sau chuẩn hóa và cùng khóa trả HTTP `200`, cùng mã, trạng thái lúc tạo và thời điểm trên, nhưng `replayed: true`; vẫn chỉ một phiếu và một công việc. |
| Cùng người gửi đổi nhóm thành `SOFTWARE` nhưng giữ khóa trong thời hạn | Trả HTTP `409`; không sửa phiếu `T-001`, không thêm phiếu hoặc công việc. Muốn tạo ý định mới phải dùng khóa mới. |

Bốn điểm thiết kế cần phân tích khi dùng hồ sơ này:

1. **Danh tính thuộc ngữ cảnh tin cậy:** không thêm trường `employee_id` tùy ý vào JSON tạo phiếu, vì người gọi có thể giả danh người khác. Tiêu chí quyền phải kiểm tra độc lập với dữ liệu hợp lệ.
2. **Kết quả nghiệp vụ có ranh giới xác nhận rõ:** phiếu, kết quả gửi lại và công việc thông báo phải được lưu nhất quán; gửi email là bước sau. Vì thế lỗi email không biến một phiếu đã lưu thành thất bại tạo phiếu.
3. **Gửi lại không phải ý định mới:** so sánh dữ liệu đã chuẩn hóa trong phạm vi người gửi để chấp nhận lần thử lại an toàn mà không tiết lộ phiếu của người khác. Nhánh đổi nhóm cùng khóa phải bị từ chối thay vì ghi đè dữ liệu.
4. **Hợp đồng tách khỏi kênh truy cập:** CLI cũng phải trả cùng mã và giữ cùng quy tắc; HTTP `201/200/409` chỉ là biểu diễn của kết quả. Điều này cho phép tái sử dụng quy tắc thay vì sao chép logic giữa hai giao diện.

## 4. Viết đặc tả trường hợp sử dụng đủ để triển khai

Một mẫu gọn gồm: mã, mục tiêu, tác nhân, sự kiện khởi phát, điều kiện trước, đầu vào, luồng chính, luồng thay thế, điều kiện sau và các quyết định liên quan.

### UC-01: Gửi phiếu hỗ trợ

**Mục tiêu:** nhân viên ghi nhận được một yêu cầu hỗ trợ và có mã phiếu để theo dõi.

**Tác nhân chính:** nhân viên đã xác thực và có tài khoản đang hoạt động.

**Sự kiện khởi phát:** nhân viên gửi lệnh tạo phiếu qua API hoặc CLI.

**Điều kiện trước của luồng chính:** danh tính đã được xác thực; ứng dụng có thể kiểm tra trạng thái hoạt động của tài khoản; yêu cầu có khóa gửi lại đúng định dạng. Điều kiện trước mô tả hoàn cảnh cho luồng thành công, không miễn cho hệ thống trách nhiệm từ chối người gọi không đáp ứng điều kiện.

**Đầu vào:** tiêu đề, mô tả, mã nhóm yêu cầu và khóa gửi lại. Danh tính người gửi đi qua ngữ cảnh xác thực, không phải trường tùy ý trong dữ liệu tạo phiếu.

#### Luồng chính

1. Ứng dụng kiểm tra danh tính và quyền tạo phiếu của người gọi.
2. Ứng dụng chuẩn hóa và kiểm tra đầu vào theo các quy tắc đã thống nhất.
3. Ứng dụng kiểm tra việc gửi lại trong phạm vi của người gọi.
4. Nếu đây là lệnh mới, ứng dụng lưu phiếu với mã mới, người gửi thật, trạng thái `NEW` và thời điểm tạo UTC.
5. Ứng dụng ghi nhận đúng một công việc thông báo gắn với phiếu.
6. Các dữ liệu cần thiết để bảo đảm phiếu, kết quả gửi lại và công việc thông báo được xác nhận bền vững cùng nhau.
7. Ứng dụng trả mã phiếu và trạng thái ban đầu. Việc trả thành công không phải đợi email được gửi xong.
8. Tác vụ nền xử lý công việc thông báo sau đó.

Bước 6 diễn đạt một yêu cầu về tính nhất quán. Với cơ sở dữ liệu quan hệ, một lựa chọn thiết kế là dùng chung một giao dịch cho phiếu, thông tin gửi lại và bản ghi thông báo chờ xử lý. Bài học không bắt buộc một thư viện hoặc một sản phẩm hàng đợi cụ thể.

#### Luồng thay thế và lỗi

| Điểm rẽ | Tình huống | Hành vi quan sát được | Dữ liệu sau xử lý |
|---|---|---|---|
| Bước 1 | Chưa xác thực | Từ chối và yêu cầu xác thực. | Không tạo phiếu, không tạo công việc thông báo. |
| Bước 1 | Tài khoản không còn hoạt động | Từ chối vì không có quyền tạo phiếu. | Không có phiếu mới. |
| Bước 2 | Thiếu trường, sai nhóm hoặc vượt giới hạn | Trả lỗi trường và nguyên nhân có thể sửa được. | Không có phiếu hay công việc thông báo mới. |
| Bước 3 | Khóa còn hiệu lực, cùng dữ liệu | Trả lại mã phiếu, trạng thái và thời điểm tạo trong kết quả tạo ban đầu. | Không thêm phiếu hay công việc thông báo. |
| Bước 3 | Khóa còn hiệu lực, khác dữ liệu | Trả lỗi xung đột khóa gửi lại. | Không đổi phiếu ban đầu, không tạo phiếu mới. |
| Bước 4–6 | Giao dịch lưu trữ thất bại và được xác nhận đã hủy | Trả lỗi hệ thống, không báo đã tạo thành công. | Không để lại phiếu, thông tin gửi lại hoặc công việc thông báo ở trạng thái dở dang của giao dịch đó. |
| Sau bước 6 | Mất kết nối trước khi máy khách nhận phản hồi | Máy khách có thể gửi lại cùng dữ liệu và khóa còn hiệu lực. | Nhận lại kết quả, không tạo thêm phiếu. |
| Bước 8 | Nhà cung cấp email lỗi | Phiếu vẫn hợp lệ; công việc thông báo giữ trạng thái cần xử lý lại hoặc cần can thiệp. | Không xóa phiếu chỉ vì gửi email thất bại. |

Trường hợp mất kết nối khi đang xác nhận giao dịch có thể khiến ứng dụng chưa biết giao dịch đã thành công hay chưa. Không được khẳng định “chắc chắn chưa tạo phiếu” trong phản hồi lỗi không rõ kết quả. Khi gửi lại, cơ chế gửi lại phải tra kết quả bền vững trước khi tạo mới. Tiêu chí không tạo trùng cần bao phủ tình huống này, không chỉ lỗi xảy ra trước khi ghi dữ liệu.

**Điều kiện sau khi tạo thành công:** có đúng một phiếu được lưu, có kết quả gửi lại tương ứng và đúng một công việc thông báo bền vững. Máy khách có mã phiếu để tiếp tục công việc.

**Điều kiện sau khi bị từ chối nghiệp vụ:** dữ liệu phiếu không bị thay đổi bởi lệnh bị từ chối. Nhật ký bảo mật hoặc đo đạc kỹ thuật vẫn có thể ghi nhận lần gọi theo chính sách riêng.

**Quyền riêng tư:** không ghi toàn bộ mô tả phiếu hoặc thông tin xác thực vào nhật ký ứng dụng. Nhật ký phục vụ truy vết có thể dùng mã phiếu, mã tương quan và mã lỗi thay vì sao chép nội dung người dùng.

## 5. Biến luồng hành vi thành tiêu chí nghiệm thu

Tiêu chí nghiệm thu trả lời: “Dựa trên quan sát nào, các bên đồng ý rằng yêu cầu đã được đáp ứng?” Một tiêu chí nên có hoàn cảnh, hành động và kết quả đủ cụ thể để người khác kiểm chứng mà không cần đoán ý tác giả.

Mẫu thường dùng là **Given – When – Then**, tương ứng với **Cho trước – Khi – Thì**. Đây là cách diễn đạt, không bắt buộc phải dùng công cụ chạy kịch bản tự động.

### Bộ tiêu chí chức năng cho UC-01

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | Nhân viên A đang hoạt động, đầu vào hợp lệ, khóa mới | A gửi lệnh tạo phiếu | Nhận mã phiếu, trạng thái `NEW`, thời điểm UTC; tồn tại đúng một phiếu của A và đúng một công việc thông báo. |
| AC-02 | Không có danh tính hợp lệ | Gửi cùng dữ liệu hợp lệ | Bị từ chối do chưa xác thực; không tạo phiếu hoặc công việc thông báo. |
| AC-03 | Tài khoản A không hoạt động | A gửi lệnh tạo phiếu | Bị từ chối do không có quyền; không có phiếu mới. |
| AC-04 | Danh tính và khóa hợp lệ | Gửi tiêu đề hoặc mô tả không đạt giới hạn, hoặc nhóm không được hỗ trợ | Nhận lỗi chỉ rõ trường sai; không tạo dữ liệu nghiệp vụ mới. |
| AC-05 | Một lệnh đã được chấp nhận cách đây ít hơn 24 giờ | Cùng người gửi dùng cùng khóa và cùng dữ liệu sau chuẩn hóa | Nhận lại kết quả tạo ban đầu; số phiếu và số công việc thông báo không tăng. |
| AC-06 | Có kết quả tạo bằng khóa K còn hiệu lực | Cùng người gửi dùng K với dữ liệu đã chuẩn hóa khác | Nhận lỗi xung đột; phiếu đã có không bị sửa. |
| AC-07 | Hai lệnh hợp lệ cùng người gửi, cùng khóa và dữ liệu đến đồng thời | Cả hai được xử lý | Chỉ có một phiếu và một công việc thông báo; cả hai kết quả thành công cùng tham chiếu mã phiếu đó. |
| AC-08 | Dữ liệu hợp lệ, giao dịch lưu trữ bị buộc thất bại và hủy | Gửi lệnh tạo phiếu | Không có phản hồi thành công và không có bản ghi dở dang của giao dịch. |
| AC-09 | Phiếu đã được lưu nhưng phản hồi đầu tiên bị mất | Máy khách gửi lại trong thời hạn bằng cùng khóa và dữ liệu | Nhận lại mã phiếu đã lưu; không tạo bản ghi nghiệp vụ thứ hai. |
| AC-10 | Nhà cung cấp email tạm ngừng hoạt động | Tạo phiếu hợp lệ | Tạo phiếu vẫn thành công; công việc thông báo còn được theo dõi và có thể xử lý lại. |
| AC-11 | A đã tạo phiếu bằng khóa K | Nhân viên B tạo bằng cùng chuỗi K | B không nhận dữ liệu phiếu của A; lệnh của B được xét trong phạm vi B. |

AC-05 và AC-07 đều liên quan đến chống trùng nhưng không thừa: một tiêu chí kiểm tra gửi lại tuần tự, tiêu chí kia kiểm tra cạnh tranh đồng thời.

### Ví dụ cụ thể cho giới hạn dữ liệu

Không nên chỉ kiểm tra một tiêu đề hợp lệ ở giữa khoảng. Với giới hạn tiêu đề từ 5 đến 120, cần thử:

| Độ dài sau `strip()` | Kết quả mong đợi |
|---|---|
| 0, 4 | Từ chối |
| 5, 120 | Chấp nhận nếu các trường khác hợp lệ |
| 121 | Từ chối |

Với mô tả, dùng các mốc 0, 19, 20, 5.000 và 5.001. Bổ sung trường hợp đầu vào chỉ có khoảng trắng, trường hợp không phải chuỗi và trường hợp Unicode. Không tự cắt ngắn dữ liệu để biến một yêu cầu sai thành hợp lệ nếu các bên chưa đồng ý hành vi đó.

Một kịch bản có dữ kiện cụ thể có thể viết như sau:

```gherkin
Tình huống: Gửi lại sau khi mất phản hồi
  Cho trước nhân viên A đang hoạt động
  Và lệnh có khóa "req-001" đã tạo phiếu T-001 cách đây 2 phút
  Và tiêu đề đã lưu là "Máy in không hoạt động"
  Và mô tả đã lưu là "Máy in tầng hai không nhận lệnh in từ sáng nay."
  Và nhóm yêu cầu là "DEVICE"
  Khi A gửi lại cùng khóa, cùng nhóm và cùng nội dung sau chuẩn hóa
  Thì kết quả tham chiếu phiếu T-001
  Và số phiếu tạo bởi lệnh này vẫn là 1
  Và số công việc thông báo tạo bởi lệnh này vẫn là 1
```

`T-001` là nhãn cố định trong dữ liệu kiểm thử, không áp đặt thuật toán sinh mã cho hệ thống thật. Một kịch bản tốt mô tả hành vi ổn định thay vì buộc triển khai phải dùng một giá trị nội bộ ngẫu nhiên cụ thể.

### Tiêu chí chất lượng cần điều kiện đo

Sau đây tiếp tục là các ngưỡng giả định cho bài tập. Không sao chép chúng sang dự án thật mà không đánh giá nhu cầu và chi phí.

**AC-Q1 – Độ trễ tạo phiếu:** trên môi trường nghiệm thu được ghi nhận cấu hình ứng dụng, cơ sở dữ liệu và tài nguyên, chuẩn bị 100.000 phiếu. Gửi 10 lệnh hợp lệ mỗi giây, cho phép tối đa 20 lệnh đồng thời, trong 10 phút sau 2 phút làm nóng. Mỗi lệnh dùng khóa mới. Phân vị 95 của thời gian từ lúc lớp HTTP nhận yêu cầu đến khi gửi xong phản hồi không vượt quá 500 ms; tỷ lệ lỗi hệ thống không vượt quá 0,1%. Phép đo này không tính độ trễ mạng từ máy người dùng và không chờ gửi email.

Nếu bộ phát tải không duy trì được tốc độ vì đã chạm giới hạn đồng thời, phải báo rõ tải thực tế và xem phép đo chưa chứng minh được mục tiêu ở tải yêu cầu. Không kết luận đạt chỉ vì giảm được lưu lượng.

**AC-Q2 – Độ trễ thông báo:** khi bộ xử lý nền và nhà cung cấp email hoạt động bình thường, ở tải tối đa 10 phiếu mới mỗi giây trong 10 phút, ít nhất 99% công việc thông báo được nhà cung cấp xác nhận tiếp nhận trong 60 giây từ lúc phiếu được lưu. Đây là xác nhận tiếp nhận gửi, không phải cam kết thư đã vào hộp thư đến hoặc được con người đọc.

**AC-Q3 – Phục hồi gửi thông báo:** trong bài kiểm thử, nhà cung cấp email trả lỗi tạm thời ở hai lần đầu và chấp nhận ở lần thứ ba. Công việc thông báo phải được thử lại, gắn đúng mã phiếu và chuyển sang trạng thái hoàn tất sau lần được chấp nhận. Nếu năm lần thử đều thất bại, công việc chuyển sang trạng thái cần can thiệp và xuất hiện trong danh sách lỗi vận hành; phiếu gốc không bị xóa.

Không suy ra rằng email bên ngoài sẽ được gửi đúng một lần chỉ vì có đúng một công việc nội bộ. Nếu dịch vụ email đã nhận thư nhưng phản hồi bị mất, việc gửi lại có thể tạo thư lặp. Muốn có bảo đảm mạnh hơn cần hợp đồng chống trùng của nhà cung cấp hoặc biện pháp bổ sung được đánh giá riêng.

**AC-Q4 – Nhật ký không lộ dữ liệu:** với một phiếu thử chứa một chuỗi nhận diện trong mô tả, nhật ký ứng dụng thu được trong kiểm thử không chứa chuỗi đó, token xác thực hoặc toàn bộ nội dung yêu cầu. Nhật ký vẫn có mã tương quan để tìm lần xử lý. Phép thử này chỉ chứng minh chính sách nhật ký trong phạm vi kiểm tra, không thay thế toàn bộ đánh giá bảo mật.

## 6. Ánh xạ sang ứng dụng Python mà không trộn các tầng

Một trường hợp sử dụng là hợp đồng hành vi của ứng dụng. CLI và HTTP là hai cách đưa đầu vào vào hợp đồng đó.

```mermaid
flowchart LR
    CLI["CLI"] --> UC["Trường hợp sử dụng"]
    HTTP["HTTP qua WSGI hoặc ASGI"] --> UC
    UC --> DB["Kho dữ liệu phiếu"]
    UC --> JOB["Công việc thông báo bền vững"]
    JOB --> WORKER["Bộ xử lý nền"]
    WORKER --> EMAIL["Dịch vụ email"]
```

Việc ứng dụng được phục vụ qua WSGI hay ASGI là một quyết định triển khai. Nó không làm thay đổi quy tắc về người gửi, độ dài tiêu đề hay kết quả gửi lại. Cơ chế đồng bộ hoặc bất đồng bộ cũng không tự tạo ra tính nhất quán dữ liệu.

### Hợp đồng dữ liệu minh họa

Ví dụ sau dùng cú pháp Python 3.10 trở lên. Đây là phác thảo hợp đồng, không phải phần hiện thực đã đủ xác thực, lưu dữ liệu hoặc xử lý đồng thời.

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

Category = Literal["ACCOUNT", "DEVICE", "SOFTWARE"]


@dataclass(frozen=True)
class CreateTicketCommand:
    title: str
    description: str
    category: Category
    idempotency_key: str


@dataclass(frozen=True)
class Caller:
    employee_id: str
    # Caller được tạo từ cơ chế xác thực đáng tin cậy,
    # không dựng trực tiếp từ dữ liệu do máy khách gửi.


@dataclass(frozen=True)
class CreateTicketResult:
    ticket_id: str
    status_at_creation: Literal["NEW"]
    created_at: datetime
    replayed: bool


class CreateTicket(Protocol):
    def execute(
        self,
        command: CreateTicketCommand,
        caller: Caller,
    ) -> CreateTicketResult:
        raise NotImplementedError
```

Một số điểm cần đọc đúng:

- `Literal` giúp mô tả kiểu cho công cụ phân tích tĩnh, không tự kiểm tra dữ liệu JSON ở thời gian chạy. Bộ chuyển đổi và lớp ứng dụng vẫn phải kiểm tra đầu vào.
- `Caller` không chứa một cờ `is_active` do người dùng tự gửi. Ứng dụng phải kiểm tra trạng thái tài khoản từ nguồn đáng tin cậy theo chính sách đã chọn.
- `created_at` phải là thời điểm có thông tin múi giờ và được chuẩn hóa UTC theo hợp đồng. Chú thích kiểu `datetime` tự nó chưa bảo đảm điều này.
- `status_at_creation` là kết quả lúc tạo. Một lần gửi lại không được vô tình biến nó thành trạng thái hiện tại nếu phiếu đã được xử lý sau đó. Muốn xem trạng thái hiện tại, máy khách dùng UC-02.
- Danh sách lỗi nghiệp vụ như `InvalidInput`, `PermissionDenied` và `IdempotencyConflict` cần được quy định tiếp. Không trả lỗi cơ sở dữ liệu thô cho người dùng.

### Mỗi giao diện có hợp đồng biểu diễn riêng

Trong tình huống học tập, nhóm có thể chốt bảng ánh xạ sau:

| Kết quả của trường hợp sử dụng | API HTTP | CLI |
|---|---|---|
| Tạo mới thành công | `201`, có mã phiếu và `replayed: false` | Mã thoát `0`, in mã phiếu |
| Gửi lại thành công | `200`, cùng mã phiếu, `replayed: true` | Mã thoát `0`, cho biết dùng lại kết quả |
| Chưa xác thực | `401` | Mã thoát khác `0`, hướng dẫn xác thực |
| Không có quyền | `403` | Mã thoát khác `0`, báo không có quyền |
| Đầu vào không hợp lệ | `422` theo hợp đồng API này | Mã thoát khác `0`, nêu trường sai |
| Khóa gửi lại xung đột | `409` | Mã thoát khác `0`, báo xung đột khóa |
| Lỗi lưu trữ tạm thời | `503`, thông báo an toàn | Mã thoát khác `0`, báo chưa thể xác nhận thành công |

Đây là quyết định giao diện của ví dụ, không phải yêu cầu mọi ứng dụng phải dùng cùng mã lỗi. CLI cần chốt mã thoát cụ thể và cấu trúc đầu ra nếu có chương trình khác gọi nó. Nếu CLI hỗ trợ gửi lại, phải có cách giữ hoặc cung cấp khóa cũ; sinh khóa mới ở mỗi lần thử sẽ làm mất ý nghĩa chống trùng.

Một hợp đồng tốt cho phép kiểm thử quy tắc một lần tại lớp ứng dụng và kiểm thử ánh xạ riêng ở từng bộ chuyển đổi. Không sao chép toàn bộ logic kiểm tra vào cả lệnh CLI lẫn hàm xử lý HTTP.

## 7. Truy vết và chọn cấp kiểm thử phù hợp

Truy vết không nhất thiết cần một công cụ quản lý phức tạp. Một bảng có mã ổn định đã giúp tránh hai lỗi: có yêu cầu nhưng không có cách kiểm tra, hoặc có tính năng được xây mà không phục vụ yêu cầu nào.

| Nguồn yêu cầu | Quy tắc hoặc trường hợp sử dụng | Tiêu chí | Kiểm thử phù hợp |
|---|---|---|---|
| Nhân viên cần mã để theo dõi | UC-01, tạo phiếu `NEW` | AC-01 | Kiểm thử lớp ứng dụng và một đường đi tích hợp qua API/CLI |
| Không nhận dữ liệu sai | Quy tắc độ dài và nhóm | AC-04 | Kiểm thử đơn vị theo bảng biên; kiểm thử ánh xạ lỗi đầu vào |
| Không tạo thêm do gửi lại | Quy tắc khóa gửi lại | AC-05, AC-06, AC-09 | Kiểm thử tích hợp lưu trữ, đồng hồ điều khiển được, mô phỏng mất phản hồi |
| Không tạo trùng khi đồng thời | Quy tắc cạnh tranh | AC-07 | Kiểm thử tích hợp với cơ sở dữ liệu có cùng cơ chế khóa và ràng buộc dự kiến sử dụng |
| Gửi thông báo không cản tạo phiếu | Luồng nền của UC-01 | AC-10, AC-Q2, AC-Q3 | Kiểm thử tích hợp và kiểm thử bộ xử lý nền |
| Chấp nhận được khi có tải | Mục tiêu hiệu năng | AC-Q1 | Kiểm thử tải với điều kiện đo được ghi lại |
| Hạn chế lộ nội dung | Chính sách nhật ký | AC-Q4 | Kiểm thử nhật ký và rà soát cấu hình ghi nhận |

Không thể dùng một đối tượng giả trong bộ nhớ để chứng minh cơ sở dữ liệu sẽ chống trùng đúng khi hai giao dịch chạy đồng thời. Ngược lại, không cần khởi động toàn bộ dịch vụ web để kiểm tra một hàm chuẩn hóa tiêu đề.

### Các kiểm tra nên xuất phát từ rủi ro

- **Dữ liệu:** chuỗi rỗng, khoảng trắng, sai kiểu, biên độ dài, mã nhóm không hỗ trợ.
- **Danh tính:** không xác thực, tài khoản ngừng hoạt động, cùng khóa giữa hai người gửi.
- **Tính nhất quán:** lỗi trước khi lưu, lỗi giữa các thao tác trong giao dịch, mất phản hồi sau khi lưu.
- **Thời gian:** trước, đúng và sau mốc hết hiệu lực khóa; dùng đồng hồ điều khiển được thay vì bắt bài kiểm thử chờ 24 giờ.
- **Đồng thời:** hai lệnh giống nhau và hai lệnh khác dữ liệu nhưng cùng khóa.
- **Phụ thuộc ngoài:** gửi email lỗi rồi phục hồi, liên tục lỗi, phản hồi gửi bị mất.
- **Kênh truy cập:** cùng dữ liệu qua CLI và HTTP phải tuân theo cùng quy tắc nghiệp vụ.

Với trường hợp hai lệnh khác dữ liệu dùng cùng khóa, phải có đúng một lần tạo thắng và một kết quả xung đột. Không cần quy định lệnh nào thắng nếu thứ tự đó không có ý nghĩa nghiệp vụ; ép một thứ tự ngẫu nhiên vào tiêu chí sẽ tạo ra kiểm thử dễ thất bại không cần thiết.

### Nghiệm thu không phải là kiểm tra mọi chi tiết nội bộ

Tiêu chí “dùng một class tên `TicketService`” thường là một ràng buộc thiết kế, không phải kết quả nghiệp vụ. Tiêu chí “chỉ có một phiếu sau hai lệnh cùng khóa” mới là điều các bên muốn bảo đảm.

Một số điều kiện như tính nguyên tử của dữ liệu cần quan sát bằng công cụ kiểm thử tích hợp, không nhất thiết qua giao diện người dùng. Điều quan trọng là chứng cứ gắn với yêu cầu và có cách lặp lại, không phải mọi tiêu chí đều phải thể hiện bằng một ảnh chụp màn hình.

## 8. Kiểm tra độ sẵn sàng và kiểm soát thay đổi

Trước khi nhận triển khai một trường hợp sử dụng, cả người nghiệp vụ và nhóm phát triển nên trả lời được:

- Ai có quyền thực hiện, với dữ liệu nào?
- Thành công tạo ra kết quả bền vững gì?
- Đầu vào bị từ chối theo quy tắc nào?
- Những phụ thuộc nào có thể lỗi, và người dùng nhìn thấy điều gì?
- Gửi lại hoặc chạy đồng thời có làm thay đổi kết quả không?
- Có tiêu chí chức năng và chất lượng nào chưa đo được?
- Điều gì là ngoài phạm vi hoặc còn chờ xác nhận?
- Có thể chỉ ra cách kiểm tra cho từng tiêu chí quan trọng không?

Đây là cách kiểm tra độ sẵn sàng của một hạng mục. Nó khác với quy ước hoàn thành chung của nhóm, chẳng hạn mã đã được rà soát, kiểm thử đã chạy, gói ứng dụng đã tạo được và hướng dẫn vận hành đã cập nhật. Hạng mục có thể đáp ứng quy trình chung mà vẫn sai nghiệp vụ nếu thiếu tiêu chí riêng.

### Khi xuất hiện yêu cầu mới

Giả sử có đề nghị “cho phép đính kèm ảnh”. Không chỉ thêm một trường vào biểu mẫu. Cần phân tích lại:

1. Mục tiêu nào cần ảnh và tác nhân nào được tải lên hoặc xem ảnh?
2. Định dạng, kích thước, số lượng và cách xử lý tệp nguy hiểm là gì?
3. Tệp được lưu trước hay sau phiếu; nếu một bên thất bại thì xử lý ra sao?
4. Gửi lại cùng một lệnh có tạo thêm tệp hoặc phí lưu trữ không?
5. Tệp được giữ bao lâu và ai được quyền xóa?
6. Tiêu chí nào của UC-01 cần sửa và kiểm thử nào phải chạy lại?

Cập nhật quyết định và mã tiêu chí thay vì chỉ sửa một đoạn mô tả rồi để nhóm kiểm thử dùng bản cũ. Giữ một phiên bản được các bên cùng đối chiếu cho lần triển khai hiện tại.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Viết tiêu chí bằng “hoạt động tốt” | Không thể thống nhất đạt hay chưa đạt. | Nêu đầu vào, điều kiện và kết quả quan sát được: thay “tạo tốt” bằng “một lệnh hợp lệ tạo một phiếu và một công việc như AC-01”. |
| Chỉ mô tả luồng thành công | Lỗi mạng hoặc lỗi phụ thuộc dẫn đến mất dữ liệu hay tạo trùng. | Bổ sung luồng từ chối, lỗi hệ thống, gửi lại và đồng thời; dùng AC-08/09 để kiểm tra hủy lưu trữ và mất phản hồi là hai tình huống khác nhau. |
| Trộn mọi yêu cầu vào một trường hợp sử dụng | Khó ước lượng và nghiệm thu từng phần. | Tách theo mục tiêu tác nhân, giữ liên kết bằng mã. |
| Để giả định trở thành yêu cầu ngầm | Nhóm xây đúng điều mình nghĩ nhưng sai nhu cầu. | Ghi rõ giả định, người xác nhận và trạng thái. |
| Viết theo màn hình hoặc framework | Đổi kênh từ web sang CLI làm vỡ đặc tả. | Mô tả kết quả nghiệp vụ trước, ánh xạ giao diện sau. |
| Cam kết email “đúng một lần” chỉ nhờ hàng đợi | Không bao phủ lỗi phản hồi từ nhà cung cấp. | Tách số công việc nội bộ khỏi số lần gửi thực tế và nói rõ giới hạn bảo đảm. |
| Dùng kết quả kiểm thử làm bằng chứng cho điều chưa được thử | Tạo cảm giác chắc chắn sai. | Ghi điều kiện, phạm vi và giới hạn của chứng cứ; không dùng kiểm thử tuần tự với kho giả để tuyên bố đã chứng minh AC-07 về cạnh tranh cơ sở dữ liệu. |

## Bài thực hành

### Bài 1. Phân loại yêu cầu và bỏ từ mơ hồ

**Đầu vào:** một đại diện nghiệp vụ đưa ra bốn phát biểu: (a) “Nhân viên cần mã phiếu để theo dõi yêu cầu”; (b) “Ứng dụng phải dùng PostgreSQL vì đội vận hành chỉ hỗ trợ hệ quản trị này”; (c) “Chỉ tài khoản đang hoạt động được tạo phiếu”; (d) “Ứng dụng phải trả lời nhanh”. Chưa có ngưỡng hiệu năng nào được xác nhận.

**Đầu ra yêu cầu:** lập bảng bốn dòng gồm loại thông tin, cách kiểm chứng hoặc câu hỏi làm rõ, và trạng thái đã rõ/chờ xác nhận. Với (d), viết một khuôn tiêu chí có đủ điều kiện tải, điểm bắt đầu/kết thúc phép đo và ngưỡng cần được chốt; không tự bịa con số rồi coi là đã xác nhận.

### Bài 2. Thiết kế tiêu chí cho biên đầu vào

**Đầu vào:** một thao tác tạo phiếu độc lập có người gọi đang hoạt động, khóa mới đúng định dạng, mô tả hợp lệ và nhóm `DEVICE`. Tiêu đề phải được `strip()` rồi có từ 5 đến 120 ký tự theo `len()`. Bộ dữ liệu tiêu đề gồm chuỗi chỉ có khoảng trắng, các chuỗi sau chuẩn hóa có độ dài 4, 5, 120, 121 và giá trị JSON `null`.

**Đầu ra yêu cầu:** lập bảng sáu kết quả chấp nhận/từ chối; viết ít nhất ba tiêu chí Given–When–Then nhóm các trường hợp tương đương nhưng chỉ rõ biên. Mọi trường hợp bị từ chối phải nêu trường lỗi và xác nhận không tạo phiếu/công việc thông báo. Phân biệt sai kiểu với chuỗi quá ngắn, không biến `null` thành chữ `"None"`.

### Bài 3. Phân tích gửi lại, xung đột và phạm vi người gửi

**Đầu vào:** bắt đầu từ kho rỗng; nhân viên A và B đều đang hoạt động. `P` gồm ba trường tiêu đề, mô tả và nhóm hợp lệ đã chuẩn hóa của sản phẩm mẫu, không bao gồm khóa gửi lại; `P2` chỉ khác `P` ở nhóm `SOFTWARE`. Năm lệnh sau được xử lý **tuần tự**, cách nhau một phút: (1) A dùng khóa K với P, lưu thành công nhưng phản hồi bị mất; (2) A gửi lại K với P; (3) A dùng K với P2; (4) B dùng cùng chuỗi K với P; (5) A dùng khóa mới K2 với P. Nhà cung cấp email đang ngừng hoạt động nên công việc chỉ được lưu chờ xử lý.

**Đầu ra yêu cầu:** lập bảng năm dòng ghi kết quả nghiệp vụ, tổng số phiếu và tổng số công việc thông báo sau mỗi lệnh. Sau đó viết một tiêu chí riêng cho hai lệnh đồng thời của cùng người gửi, cùng khóa nhưng khác dữ liệu, từ một trạng thái ban đầu độc lập chưa có khóa đó; chỉ rõ số lần tạo và số lần xung đột, không áp đặt lệnh nào phải thắng.

### Bài 4. Tổng hợp đặc tả hành vi đóng phiếu

Dùng tiếp ứng dụng phiếu hỗ trợ trong bài. Chỉ áp dụng các dữ kiện sau cho trường hợp sử dụng đóng phiếu; không suy ra rằng mọi chi tiết của UC-04 đã được quyết định ở phần trước.

- Phiếu `T-204` đang ở trạng thái `IN_PROGRESS` và được phân công cho kỹ thuật viên `KT-07`.
- Kỹ thuật viên khác là `KT-09` có tài khoản đang hoạt động nhưng không được phân công phiếu này.
- Chỉ kỹ thuật viên đang hoạt động và đang được phân công cho phiếu mới được đóng phiếu.
- Kết luận xử lý sau `str.strip()` phải có từ 10 đến 2.000 ký tự theo `len()` của chuỗi Python.
- Đóng thành công chuyển phiếu sang `CLOSED`, lưu kết luận, người đóng và thời điểm UTC do máy chủ tạo.
- Nhân viên gửi phiếu được thông báo bằng công việc nền. Lỗi gửi thông báo không làm phiếu mở lại.
- Với phiếu đã `CLOSED`, mọi lệnh đóng tiếp đều bị từ chối là chuyển trạng thái không hợp lệ, không ghi đè kết luận trước và không tạo thêm công việc thông báo.
- Ứng dụng chưa có quyết định về việc kỹ thuật viên được phân công lại trong lúc một lệnh đóng đang xử lý. Không tự chọn chính sách cho xung đột này.

Hãy thực hiện:

1. Viết mục tiêu, tác nhân, điều kiện trước và điều kiện sau cho trường hợp sử dụng đóng phiếu.
2. Viết luồng chính và tối thiểu bốn luồng thay thế.
3. Viết tiêu chí nghiệm thu cho quyền đóng, giới hạn kết luận, đóng thành công, đóng lại và lỗi gửi thông báo.
4. Đặt một câu hỏi cần làm rõ về thay đổi người được phân công đồng thời. Nêu hai chính sách có thể chọn và hệ quả của mỗi chính sách.
5. Lập ít nhất ba dòng truy vết từ quy tắc đến tiêu chí và cấp kiểm thử. Không cần viết mã hay chọn framework.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1

| Phát biểu | Loại thông tin | Kiểm chứng hoặc câu hỏi làm rõ | Trạng thái |
|---|---|---|---|
| (a) Cần mã để theo dõi | Nhu cầu tác nhân | Khi gửi hợp lệ có mã ổn định; cần đặc tả tiếp quyền xem và cách dùng mã để theo dõi. | Mục tiêu đã rõ, hành vi theo dõi chưa đủ chi tiết. |
| (b) PostgreSQL | Ràng buộc kỹ thuật từ vận hành | Xác nhận phiên bản, môi trường và người có thẩm quyền; không suy ra tự động rằng nó giải quyết chống trùng. | Ràng buộc đã nêu, chi tiết hỗ trợ cần xác nhận. |
| (c) Tài khoản hoạt động | Quy tắc nghiệp vụ về quyền | Tài khoản không hoạt động bị từ chối, không có phiếu mới; tra trạng thái từ nguồn tin cậy. | Quy tắc đã rõ theo dữ kiện. |
| (d) Trả lời nhanh | Yêu cầu chất lượng chưa đo được | Chốt tải, dữ liệu nền, cấu hình, phân vị độ trễ, tỷ lệ lỗi và phạm vi đo. | Chờ xác nhận. |

Khuôn tiêu chí (d): “Trên môi trường và dữ liệu nền được ghi nhận, dưới tốc độ và giới hạn đồng thời đã thống nhất, trong khoảng đo đã chốt, phân vị độ trễ và tỷ lệ lỗi không vượt ngưỡng được duyệt; độ trễ đo từ lúc HTTP nhận yêu cầu đến khi gửi xong phản hồi, không chờ gửi email.” Các đại lượng chưa có giá trị phải nằm trong danh sách câu hỏi mở, vì một khuôn đo chưa điền đủ chưa phải tiêu chí sẵn sàng nghiệm thu.

### Bài 2

| Đầu vào tiêu đề | Kết quả | Lý do |
|---|---|---|
| Chỉ có khoảng trắng | Từ chối | Sau `strip()` độ dài là 0. |
| Độ dài 4 | Từ chối | Thấp hơn mốc 5. |
| Độ dài 5 | Chấp nhận | Đúng biên dưới và các đầu vào khác hợp lệ. |
| Độ dài 120 | Chấp nhận | Đúng biên trên. |
| Độ dài 121 | Từ chối | Vượt biên trên, không tự cắt ngắn. |
| `null` | Từ chối | Sai kiểu chuỗi; phải kiểm tra kiểu trước khi gọi phương thức chuỗi. |

Ba tiêu chí có thể là:

1. **Cho trước** danh tính, khóa và các trường khác hợp lệ, **khi** gửi tiêu đề chuỗi có độ dài sau chuẩn hóa là 0, 4 hoặc 121, **thì** nhận lỗi trường `title` và không có phiếu/công việc mới. Nhóm này kiểm chứng khoảng độ dài nhưng vẫn giữ từng dữ liệu biên làm ca riêng.
2. **Cho trước** các điều kiện hợp lệ trên, **khi** tiêu đề có độ dài sau chuẩn hóa là 5 hoặc 120, **thì** tạo đúng một phiếu và một công việc, trả mã phiếu cùng kết quả tạo. Hai mốc cho thấy khoảng hợp lệ có bao gồm hai đầu.
3. **Cho trước** các điều kiện hợp lệ trên, **khi** tiêu đề là `null`, **thì** trả lỗi kiểu của `title` và không có dữ liệu nghiệp vụ mới. Không gọi `strip()` trên giá trị đó rồi để lỗi nội bộ rò ra ngoài.

### Bài 3

| Lệnh | Kết quả | Tổng phiếu | Tổng công việc |
|---|---|---:|---:|
| 1 | Đã tạo một phiếu của A; máy khách chưa biết vì mất phản hồi. | 1 | 1 |
| 2 | Trả lại mã của lệnh 1, không tạo mới. | 1 | 1 |
| 3 | Xung đột khóa của A vì dữ liệu khác; phiếu trước không đổi. | 1 | 1 |
| 4 | Tạo mới cho B vì phạm vi khóa độc lập với A. | 2 | 2 |
| 5 | Tạo mới cho A vì K2 biểu thị ý định mới, dù nội dung giống P. | 3 | 3 |

Tất cả lệnh nằm trong thời hạn 24 giờ. Email lỗi không làm giảm số công việc đã lưu và không làm mất phiếu; đây là sự tách biệt giữa chấp nhận nghiệp vụ và xử lý phụ thuộc ngoài.

Tiêu chí đồng thời: **Cho trước** A hợp lệ, khóa J chưa tồn tại và hai dữ liệu hợp lệ khác nhau; **khi** hai lệnh của A cùng dùng J đến đồng thời; **thì** đúng một lệnh tạo mới, một lệnh nhận xung đột, có đúng một phiếu và một công việc, dữ liệu thuộc về lệnh thắng. Không cố định lệnh thắng vì đề không quy định thứ tự nghiệp vụ; kiểm thử tích hợp phải kiểm tra ràng buộc và tính nhất quán của cơ chế lưu trữ thực tế.

### Bài 4

Một phương án hợp lý cần có các điểm sau:

- **Mục tiêu:** hoàn tất xử lý một phiếu với kết luận có thể truy vết, không chỉ thay đổi một nhãn trạng thái.
- **Tác nhân và điều kiện trước:** kỹ thuật viên đã xác thực, đang hoạt động, được phân công cho phiếu ở trạng thái `IN_PROGRESS`; kết luận đáp ứng quy tắc đầu vào. Người không đạt điều kiện vẫn phải có luồng từ chối rõ ràng, không được coi là tình huống không cần xử lý.
- **Điều kiện sau:** khi thành công, phiếu ở `CLOSED`, có kết luận, người đóng, thời điểm UTC và một công việc thông báo được lưu nhất quán; khi từ chối nghiệp vụ, phiếu và kết luận cũ không đổi, không thêm công việc. Điều này giúp kiểm tra cả kết quả lẫn tác dụng phụ.
- **Luồng chính:** xác thực người gọi; kiểm tra quyền theo phân công và trạng thái phiếu; chuẩn hóa, kiểm tra kết luận; lưu trạng thái `CLOSED`, người đóng, thời điểm và công việc thông báo nhất quán; trả kết quả thành công; xử lý thông báo sau đó.
- **Quyền:** `KT-07` có thể đóng `T-204` khi các điều kiện khác đạt; `KT-09` bị từ chối và phiếu không đổi. Tài khoản không hoạt động bị từ chối dù trước đó được phân công.
- **Biên dữ liệu:** kết luận dài 9 hoặc 2.001 ký tự sau chuẩn hóa bị từ chối; 10 hoặc 2.000 được chấp nhận nếu các điều kiện khác đạt.
- **Đóng lại:** lần thứ hai không sửa kết luận ban đầu và không thêm thông báo. Không áp dụng ngầm quy tắc trả lại thành công của thao tác tạo phiếu cho thao tác đóng phiếu.
- **Lỗi gửi thông báo:** phiếu giữ `CLOSED`; công việc thông báo vẫn có trạng thái để theo dõi và xử lý lại.
- **Lỗi lưu dữ liệu:** không để trạng thái đã đóng được lưu mà kết luận hoặc công việc thông báo lại mất; không báo thành công khi chưa xác nhận được kết quả lưu.

Các tiêu chí có thể ghi thành bảng sau; mỗi dòng kiểm tra từ một dữ liệu nền độc lập, trừ dòng đóng lại chủ động dùng kết quả của lần đóng đầu:

| Cho trước | Khi | Thì |
|---|---|---|
| `T-204` được phân công `KT-07`, đang `IN_PROGRESS`, kết luận hợp lệ | `KT-09` gửi lệnh đóng, hoặc tài khoản `KT-07` đã ngừng hoạt động gửi lệnh | Bị từ chối quyền, phiếu không đổi và không thêm công việc; phân công cũ không cấp quyền cho tài khoản đã bị khóa. |
| `KT-07` có quyền, phiếu chưa đóng | Gửi kết luận sau chuẩn hóa dài 9 hoặc 2.001; kiểm tra riêng mốc 10 và 2.000 | Hai độ dài ngoài khoảng bị từ chối, không đổi dữ liệu; hai biên được chấp nhận khi các điều kiện khác đạt, vì khoảng bao gồm hai đầu. |
| `KT-07` có quyền và kết luận hợp lệ | Đóng phiếu và xác nhận lưu thành công | Lưu `CLOSED`, đúng kết luận, người đóng `KT-07`, thời điểm UTC do máy chủ tạo và đúng một công việc thông báo. |
| Phiếu đã đóng thành công | Gửi lệnh đóng lần nữa với kết luận khác hợp lệ | Báo chuyển trạng thái không hợp lệ, giữ kết luận/người đóng/thời điểm ban đầu, không thêm công việc. Đây là từ chối, không phải trả lại thành công như lệnh tạo. |
| Phiếu đã lưu `CLOSED`, công việc thông báo chờ gửi | Nhà cung cấp email lỗi | Phiếu vẫn `CLOSED`, công việc còn được theo dõi để xử lý lại; không mở lại phiếu vì lỗi của bước sau. |

Câu hỏi đồng thời có thể là: “Quyền đóng được quyết định theo phân công tại lúc bắt đầu nhận lệnh, hay theo phân công được xác nhận tại thời điểm ghi thay đổi?”

- Nếu chọn thời điểm bắt đầu, kỹ thuật viên cũ có thể hoàn tất một lệnh đã được cho phép dù phiếu vừa chuyển người phụ trách. Cần xác định chính xác mốc chấp nhận và lưu chứng cứ phù hợp.
- Nếu chọn thời điểm ghi, việc đổi người phụ trách có thể khiến lệnh đang xử lý bị từ chối. Cần phát hiện thay đổi phiên bản hoặc bảo vệ thao tác kiểm tra và ghi trong cùng cơ chế nhất quán.

Cả hai đều là lựa chọn nghiệp vụ có hệ quả kỹ thuật. Khi chưa xác nhận, ghi đây là câu hỏi mở và chưa tuyên bố trường hợp sử dụng đã sẵn sàng triển khai đầy đủ.

Ví dụ truy vết:

| Quy tắc | Tiêu chí ví dụ | Cấp kiểm thử |
|---|---|---|
| Chỉ người được phân công được đóng | `KT-09` đóng `T-204` bị từ chối, dữ liệu phiếu không đổi. | Lớp ứng dụng và kiểm thử tích hợp quyền |
| Kết luận có giới hạn | Độ dài 9 bị từ chối; 10 được chấp nhận. | Đơn vị theo bảng biên |
| Không đóng lại phiếu đã đóng | Lệnh đóng thứ hai không đổi kết luận và không thêm thông báo. | Tích hợp lưu trữ |
| Email không quyết định trạng thái phiếu | Email lỗi nhưng phiếu vẫn `CLOSED` và công việc gửi còn được theo dõi. | Tích hợp bộ xử lý nền |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một user story có tác nhân và mong muốn vẫn chưa đủ để bắt đầu triển khai UC-01?
2. Điều kiện trước “người gọi đã xác thực” có cho phép ứng dụng bỏ qua hành vi từ chối người chưa xác thực không? Vì sao?
3. Tiêu chí “dùng class `TicketService`” khác tiêu chí “hai lệnh cùng khóa chỉ tạo một phiếu” ở điểm nào?
4. Có đúng một công việc thông báo nội bộ có bảo đảm bên nhận chỉ nhận đúng một email không? Tình huống nào làm bảo đảm đó thất bại?
5. Tại sao kiểm thử gửi lại bằng kho giả trong bộ nhớ không chứng minh được tính đúng khi hai giao dịch cơ sở dữ liệu chạy đồng thời?
6. Khi phiếu đã chuyển từ `NEW` sang `IN_PROGRESS`, một lần gửi lại hợp lệ của lệnh tạo phải trả trạng thái nào theo hợp đồng bài này? Muốn xem trạng thái hiện tại thì làm gì?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. User story nêu giá trị mong muốn nhưng chưa chốt quyền, biên dữ liệu, điều kiện sau và ngoại lệ. Cần đặc tả luồng và tiêu chí cụ thể để hai người kiểm thử có thể kết luận giống nhau.
2. Không. Điều kiện trước mô tả hoàn cảnh của luồng chính, không bảo đảm mọi yêu cầu thực tế đều đạt nó; ứng dụng phải từ chối người gọi không hợp lệ và không tạo dữ liệu nghiệp vụ.
3. Tên class ràng buộc cách tổ chức mã, còn số phiếu là kết quả quan sát được phục vụ yêu cầu chống trùng. Hai cách thiết kế khác nhau vẫn có thể cùng đáp ứng kết quả đó.
4. Không. Nhà cung cấp có thể đã nhận yêu cầu gửi nhưng phản hồi bị mất; thử lại có thể sinh email lặp. Cần hợp đồng chống trùng của nhà cung cấp hoặc biện pháp bổ sung, không được suy từ số công việc nội bộ.
5. Kho giả thường không có cùng giao dịch, khóa và ràng buộc duy nhất như cơ sở dữ liệu. Nó hữu ích cho logic tuần tự nhưng có thể che lỗi cạnh tranh; cần kiểm thử tích hợp với cơ chế lưu trữ dự kiến dùng.
6. Trả `status_at_creation: NEW` cùng mã và thời điểm tạo ban đầu, vì đây là việc nhận lại kết quả lệnh tạo, không phải đọc trạng thái hiện tại. Dùng UC-02 để xem trạng thái mới và áp dụng quyền xem tương ứng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi trường hợp sử dụng có mã ổn định, tên theo mục tiêu tác nhân và phần ngoài phạm vi rõ ràng.
- [ ] Tác nhân và nguồn danh tính được chỉ ra; tài khoản không hoạt động/chưa xác thực có hành vi từ chối không tạo phiếu.
- [ ] Kiểu, chuẩn hóa và giới hạn từng trường được chốt; có ca kiểm tra đúng biên, vượt biên, khoảng trắng và sai kiểu.
- [ ] Luồng chính nêu kết quả bền vững; luồng lỗi chỉ rõ dữ liệu nào giữ nguyên, được hủy hoặc cần tra lại khi chưa rõ kết quả xác nhận.
- [ ] Quy tắc gửi lại chốt phạm vi người gửi, dữ liệu so sánh và thời hạn; phân biệt ý định mới với thử lại cùng lệnh.
- [ ] Có tiêu chí riêng cho cạnh tranh đồng thời và mất phản hồi; cấp kiểm thử đủ quan sát ràng buộc lưu trữ thực tế.
- [ ] Thông báo nền có tiêu chí thử lại/cần can thiệp; không cam kết gửi email đúng một lần khi chưa có cơ chế chứng minh.
- [ ] API và CLI có bảng ánh xạ thành công/lỗi nhưng không mâu thuẫn quy tắc nghiệp vụ; lần gửi lại trả đúng kết quả lúc tạo.
- [ ] Mỗi tiêu chí chất lượng ghi điều kiện tải, dữ liệu nền, điểm đo và ngưỡng được xác nhận; tải thực đạt được phải được báo cáo.
- [ ] Bảng truy vết nối từng quy tắc quan trọng với tiêu chí và cấp kiểm thử; giả định, câu hỏi mở và người xác nhận không bị trình bày như quyết định đã chốt.
- [ ] Tiêu chí nhật ký kiểm tra không lộ mô tả hoặc token, đồng thời giữ mã tương quan phục vụ truy vết.

## Kết luận

Một yêu cầu tốt không dừng ở việc mô tả màn hình hoặc chọn thư viện Python. Nó nối được mục tiêu của tác nhân với hành vi, quy tắc, dữ liệu bền vững và chứng cứ nghiệm thu. Hãy làm rõ từ mơ hồ bằng ví dụ, viết cả thất bại và gửi lại, tách kết quả nghiệp vụ khỏi giao diện, rồi truy vết từng tiêu chí đến cách kiểm tra phù hợp. Đó là nền tảng để triển khai, kiểm thử, đóng gói và phát hành một ứng dụng thực sự làm đúng điều các bên đã thống nhất.

## Tài liệu tham khảo

- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): tra cứu cấu trúc `Feature`, `Scenario`, `Given`, `When`, `Then` và bảng ví dụ khi chuyển tiêu chí hành vi thành kịch bản kiểm thử. Cách viết Given–When–Then trong bài không bắt buộc phải chạy bằng Cucumber.
- [OMG — Unified Modeling Language 2.5.1](https://www.omg.org/spec/UML/2.5.1): tra cứu khái niệm tác nhân, trường hợp sử dụng và ranh giới chủ thể trong đặc tả UML; không cần vẽ toàn bộ UML để có một hồ sơ hành vi hữu ích.
- [IREB — Certified Professional for Requirements Engineering](https://cpre.ireb.org/en): từ cổng chính thức, tra cứu syllabus và glossary về khai thác, đặc tả, xác nhận và quản lý yêu cầu; hữu ích khi phân biệt yêu cầu, ràng buộc, giả định và quyết định.
- [Python — Built-in Types, Text Sequence Type](https://docs.python.org/3/library/stdtypes.html#text-sequence-type-str): tra cứu chuỗi Unicode và `str.strip()` để ghi quy tắc chuẩn hóa đầu vào chính xác; quy tắc nghiệp vụ vẫn phải quyết định cách đếm và giới hạn chấp nhận.
