# Ranh giới giữa năng lực quan sát và các sản phẩm bảo mật mở rộng

Datadog có thể giúp nhóm vận hành hiểu độ trễ, lỗi và sức khỏe hạ tầng, đồng thời cung cấp những khả năng phục vụ công việc bảo mật. Hai hướng sử dụng này cùng dựa vào dữ liệu về hệ thống, nhưng khác nhau về câu hỏi, cách phân tích, quyền truy cập và hành động sau khi phát hiện vấn đề.

Một dashboard hiển thị số lần đăng nhập thất bại có ích cho cả vận hành và bảo mật. Tuy nhiên, việc có dashboard đó chưa chứng minh rằng tổ chức đã có quy tắc phát hiện tấn công, quy trình xử lý sự kiện bảo mật hoặc cơ chế ngăn chặn. Hiểu ranh giới này giúp triển khai đúng mục tiêu và tránh nhầm lẫn giữa “đã nhìn thấy tín hiệu” với “đã có biện pháp bảo vệ”.

Bài học tập trung vào cách xác định phạm vi quan sát, nhận diện những nhóm chức năng bảo mật mở rộng và thiết kế điểm phối hợp giữa chúng. Các nhóm chức năng trong bài mang ý nghĩa kiến trúc; phạm vi sản phẩm, điều kiện sử dụng và cách triển khai cụ thể cần được xác định theo môi trường của tổ chức.

## 1. Hai nhóm câu hỏi khác nhau

### 1.1. Câu hỏi của vận hành và độ tin cậy

Một nhóm sử dụng Datadog để quan sát ứng dụng thường cần biết:

- Người dùng có thực hiện được chức năng chính không?
- Dịch vụ nào đang có lỗi hoặc độ trễ tăng?
- Hạ tầng có thiếu tài nguyên không?
- Đợt triển khai mới ảnh hưởng đến hành vi hệ thống như thế nào?
- Bước xử lý hoặc dịch vụ phụ thuộc nào đang gây chậm?

Metrics, logs và traces cung cấp các góc nhìn bổ sung để trả lời những câu hỏi này. Kết quả thường dẫn đến hành động như rollback, điều chỉnh tài nguyên, sửa truy vấn, khắc phục cấu hình hoặc xử lý dịch vụ phụ thuộc.

### 1.2. Câu hỏi của bảo mật

Nhóm bảo mật có thể quan tâm đến những câu hỏi khác:

- Hoạt động truy cập có phù hợp với danh tính và quyền đã cấp không?
- Có dấu hiệu thử thông tin xác thực, thực thi bất thường hoặc thay đổi đáng ngờ không?
- Một cấu hình hạ tầng có làm tài nguyên bị lộ quá mức không?
- Một thành phần phần mềm có điểm yếu cần xử lý không?
- Một sự kiện có thể liên quan đến hành vi tấn công hay tài khoản bị chiếm quyền không?

Các câu hỏi này có thể cần dữ liệu định danh, audit logs, trạng thái cấu hình, thông tin về thành phần phần mềm và quy tắc phát hiện chuyên biệt. Chỉ nhìn CPU, độ trễ và tỷ lệ lỗi thường chưa đủ.

### 1.3. Tại sao phải phân biệt?

Một cuộc tấn công có thể làm tăng lỗi, nhưng cũng có thể diễn ra với lưu lượng nhỏ và không làm dịch vụ chậm rõ rệt. Ngược lại, một đợt tăng lỗi có thể do cấu hình sai hoặc thay đổi nghiệp vụ hợp lệ.

Do đó:

- Dữ liệu vận hành có thể cung cấp đầu mối bảo mật.
- Đầu mối chưa phải kết luận về nguyên nhân hay ý đồ.
- Năng lực phát hiện bảo mật cần dữ liệu, quy tắc và quy trình phù hợp riêng với mục tiêu đó.

## 2. Cùng dữ liệu, khác ngữ cảnh phân tích

Xét một đợt tăng phản hồi đăng nhập thất bại.

| Góc nhìn | Câu hỏi trọng tâm | Dữ liệu bổ sung hữu ích |
|---|---|---|
| Vận hành | Tính năng đăng nhập có bị lỗi sau triển khai không? | Phiên bản ứng dụng, traces, lỗi từ dịch vụ danh tính |
| Hiệu năng | Kiểm tra mật khẩu hoặc gọi dịch vụ xác thực có bị chậm không? | Độ trễ từng bước, tài nguyên, thời gian chờ kết nối |
| Nghiệp vụ | Có nhiều người dùng quên mật khẩu hoặc thay đổi luồng đăng nhập không? | Phân loại kết quả và ngữ cảnh thay đổi sản phẩm |
| Bảo mật | Có nhiều lần thử bất thường theo tài khoản, nguồn truy cập hoặc mẫu hành vi không? | Sự kiện xác thực, danh tính, đặc điểm truy cập và quy tắc phát hiện |

Số lần thất bại là dữ liệu chung. Ý nghĩa của nó phụ thuộc ngữ cảnh.

Ví dụ, ứng dụng vừa thay đổi cách chuẩn hóa tên đăng nhập có thể gây hàng loạt lỗi hợp lệ. Trong một tình huống khác, các lần thử dồn vào một nhóm tài khoản có thể là dấu hiệu cần điều tra bảo mật. Không nên kết luận chỉ từ một biểu đồ tổng.

Đồng thời, thông tin được dùng để phân tích bảo mật có thể nhạy cảm hơn dữ liệu hiệu năng tổng hợp. Quyền xem dữ liệu phải đi cùng mục đích sử dụng.

## 3. Những nhóm năng lực thường thuộc quan sát

Trong phạm vi học Datadog để vận hành hạ tầng và ứng dụng, các năng lực nền tảng gồm:

| Năng lực | Đầu ra điển hình | Ví dụ sử dụng |
|---|---|---|
| Quan sát hạ tầng | Metrics và ngữ cảnh tài nguyên | Phát hiện node chịu áp lực bộ nhớ |
| APM và distributed tracing | Trace và span của hoạt động ứng dụng | Xác định cuộc gọi cơ sở dữ liệu chiếm nhiều thời gian |
| Quản lý và phân tích logs | Tìm kiếm, tổng hợp, liên kết sự kiện | Tìm thông báo lỗi gắn với một yêu cầu |
| Dashboard | Góc nhìn tổng hợp theo câu hỏi vận hành | Theo dõi lỗi, độ trễ và lưu lượng theo dịch vụ |
| Monitor và cảnh báo | Thông báo khi điều kiện được đánh giá thỏa mãn | Báo tỷ lệ lỗi vượt ngưỡng trong một cửa sổ thời gian |
| Phân tích trải nghiệm hoặc kiểm tra từ bên ngoài khi được sử dụng | Góc nhìn về hành trình và khả năng truy cập | Phát hiện một luồng người dùng không hoàn tất |

Những khả năng này có thể hỗ trợ bảo mật. Chẳng hạn, logs ghi nhận một thay đổi quyền truy cập có thể được tìm kiếm trong hệ thống quản lý logs. Tuy nhiên, việc lưu và tìm được sự kiện chưa tự bao gồm phân tích rủi ro hay quy trình ứng phó bảo mật.

Một monitor về số lượng phản hồi lỗi vẫn là một quy tắc vận hành, trừ khi tổ chức thiết kế rõ ngữ cảnh bảo mật và cách xử lý tương ứng. Tên của monitor không tự thay đổi độ tin cậy của kết luận.

## 4. Những nhóm chức năng bảo mật mở rộng

Các chức năng bảo mật có thể được xây dựng trên dữ liệu quan sát, dữ liệu chuyên biệt hoặc kết hợp cả hai. Cần phân biệt theo mục tiêu thay vì coi mọi chức năng có từ “security” là cùng một lớp.

| Nhóm chức năng | Câu hỏi chính | Loại dữ liệu hoặc ngữ cảnh có thể cần |
|---|---|---|
| Phân tích sự kiện và phát hiện bảo mật | Có chuỗi hoạt động hoặc mẫu sự kiện đáng ngờ không? | Logs bảo mật, audit events, danh tính, quy tắc tương quan |
| Đánh giá cấu hình và mức độ phơi lộ | Tài nguyên có đang được cấu hình theo yêu cầu an toàn của tổ chức không? | Cấu hình tài nguyên, quyền truy cập, quan hệ tài nguyên |
| Phát hiện hành vi khi chạy | Tiến trình, tệp hoặc hoạt động hệ thống có dấu hiệu đáng ngờ không? | Tín hiệu runtime và ngữ cảnh workload |
| Phân tích bảo mật ứng dụng | Yêu cầu hoặc hành vi đi qua ứng dụng có mẫu cần điều tra hay không? | Ngữ cảnh request, thành phần ứng dụng, cơ chế phân tích phù hợp |
| Quản lý điểm yếu của thành phần | Thành phần phần mềm hoặc hình ảnh triển khai có điểm yếu đã được nhận diện không? | Danh sách thành phần, phiên bản và thông tin điểm yếu |
| Hỗ trợ điều tra và ứng phó | Phát hiện liên quan đến tài nguyên, chủ sở hữu và hành động nào? | Bằng chứng, mức ưu tiên, người phụ trách, quy trình xử lý |

Không nên suy ra rằng bật một chức năng sẽ tự bật toàn bộ nhóm còn lại. Đánh giá cấu hình khác với quan sát tiến trình đang chạy. Phát hiện một thư viện có điểm yếu khác với xác nhận điểm yếu đó đã bị khai thác. Phát hiện một mẫu request đáng ngờ cũng khác với việc request đã bị chặn.

Một bản thiết kế cần ghi rõ chức năng được sử dụng, nguồn dữ liệu, cấu hình kích hoạt, điều kiện phát hiện và hành động sau phát hiện.

## 5. Nhìn thấy, phát hiện và ngăn chặn là ba việc khác nhau

### 5.1. Nhìn thấy

Hệ thống có dữ liệu đủ để người dùng xem một hoạt động.

Ví dụ: một log ghi nhận việc đăng nhập thất bại, có thời gian, tên dịch vụ, loại kết quả và định danh tham chiếu phù hợp.

Việc có log giúp điều tra, nhưng chưa bảo đảm có ai được thông báo khi sự kiện quan trọng xuất hiện.

### 5.2. Phát hiện

Một cơ chế đánh giá dữ liệu theo quy tắc hoặc mô hình, rồi tạo tín hiệu cần xem xét.

Ví dụ: nhiều lần xác thực thất bại theo một phạm vi nhất định tạo một phát hiện cần điều tra.

Chất lượng phát hiện phụ thuộc độ bao phủ dữ liệu, cách chuẩn hóa, ngưỡng, ngữ cảnh và việc kiểm chứng quy tắc. Một phát hiện có thể là dương tính giả hoặc có thể thiếu sự kiện liên quan. “Không có phát hiện” chưa đủ để chứng minh không có rủi ro.

### 5.3. Ngăn chặn hoặc ứng phó

Một hành động thay đổi trạng thái hoặc luồng xử lý, chẳng hạn hạn chế truy cập, thu hồi một thông tin xác thực hoặc áp dụng một chính sách đã được thiết kế.

Không được mặc định rằng dữ liệu đã xuất hiện trong Datadog thì yêu cầu đã bị chặn. Nếu có cơ chế bảo vệ chủ động, cần xác định thành phần nào thực thi, điều kiện nào cho phép thực thi và cách kiểm chứng kết quả.

Ứng phó thủ công cũng là hành động thay đổi hệ thống. Cần có người chịu trách nhiệm và quyền phù hợp, đặc biệt khi hành động có thể làm gián đoạn người dùng hợp lệ.

## 6. Sơ đồ phối hợp giữa quan sát và bảo mật

```mermaid
flowchart TB
    APP[Ứng dụng và workload] --> TEL[Metrics, logs, traces]
    CLOUD[Cấu hình và sự kiện nền tảng] --> SEC[Audit events và dữ liệu bảo mật phù hợp]
    TEL --> OBS[Phân tích vận hành]
    TEL --> DET[Phân tích bảo mật khi được cấu hình]
    SEC --> DET
    OBS --> OP[Phát hiện ảnh hưởng và điều tra hiệu năng]
    DET --> TRIAGE[Đánh giá phát hiện và bằng chứng]
    OP --> JOINT[Phối hợp theo quy trình sự cố]
    TRIAGE --> JOINT
    JOINT --> ACT[Hành động bởi thành phần và người được giao trách nhiệm]
```

Sơ đồ thể hiện khả năng dùng chung tín hiệu, đồng thời giữ rõ hai tuyến phân tích. Một phần dữ liệu có thể phục vụ cả hai tuyến; một phần chỉ xuất hiện khi đã thiết lập thu thập chuyên biệt.

Datadog có thể là nơi tập hợp và phân tích những tín hiệu được cấu hình gửi đến. Cơ chế thực thi một biện pháp kiểm soát có thể nằm trong ứng dụng, hạ tầng, hệ thống danh tính hoặc công cụ bảo vệ tương ứng. Phải xác định rõ vị trí thực thi thay vì suy ra từ việc có một dashboard.

## 7. Tình huống 1: số lần đăng nhập thất bại tăng

### Bằng chứng ban đầu

Một monitor vận hành báo số lần đăng nhập thất bại tăng từ sau một đợt triển khai. Traces cho thấy thời gian gọi dịch vụ danh tính tăng, đồng thời logs ghi nhiều lỗi timeout.

Giả thuyết ban đầu hợp lý là một vấn đề trong đường xác thực. Từ dữ liệu hiện có, chưa thể kết luận đó là một cuộc tấn công.

### Tuyến vận hành

Nhóm vận hành có thể:

1. Xác định phạm vi ảnh hưởng theo môi trường và phiên bản.
2. Kiểm tra dịch vụ danh tính và kết nối phụ thuộc.
3. So sánh hành vi trước và sau thay đổi.
4. Thực hiện biện pháp khắc phục theo runbook của dịch vụ.

### Tuyến bảo mật

Nếu có thêm dấu hiệu đáng ngờ, nhóm bảo mật có thể đánh giá mẫu truy cập và sự kiện xác thực trong phạm vi được phép.

Dữ liệu cần thiết có thể khác với traces hiệu năng. Chẳng hạn, cần phân biệt lỗi thông tin xác thực với lỗi phụ thuộc, thay vì gộp mọi thất bại thành một con số.

### Bài học về ranh giới

Quan sát xác định hệ thống đang gây ảnh hưởng và cung cấp bằng chứng kỹ thuật. Phân tích bảo mật đánh giá liệu có hành vi cần xử lý theo góc nhìn bảo vệ tài khoản và hệ thống. Hai việc có thể diễn ra đồng thời mà không cần vội kết luận chung một nguyên nhân.

## 8. Tình huống 2: ứng dụng khỏe nhưng cấu hình có rủi ro

Một dịch vụ trả lời nhanh, tỷ lệ lỗi thấp và tài nguyên ổn định. Tuy nhiên, một tài nguyên lưu trữ được cấu hình cho phép truy cập rộng hơn dự kiến.

Metrics và traces có thể không cho thấy vấn đề hiệu năng nào. Nếu chỉ nhìn dashboard vận hành, hệ thống trông khỏe mạnh.

Đánh giá cấu hình và quyền truy cập mới là góc nhìn trực tiếp vào vấn đề này. Một phát hiện cấu hình cần được kiểm tra về phạm vi, mục đích sử dụng và yêu cầu thực tế trước khi xử lý.

Bài học là: **khỏe về vận hành không đồng nghĩa đã đáp ứng mọi yêu cầu bảo mật**. Tương tự, một phát hiện cấu hình không tự chứng minh đã có truy cập trái phép. Muốn đánh giá hoạt động đã xảy ra, cần bằng chứng sự kiện phù hợp.

## 9. Tình huống 3: một thư viện có điểm yếu

Một công cụ phân tích cho biết ứng dụng chứa một thư viện có điểm yếu đã được nhận diện.

Thông tin này có ích cho việc ưu tiên và khắc phục, nhưng cần phân biệt:

- Thành phần có tồn tại trong ứng dụng hay hình ảnh triển khai không?
- Phiên bản nào đang thực sự chạy?
- Điều kiện liên quan có áp dụng với cách ứng dụng sử dụng thành phần không?
- Có bằng chứng về hành vi khai thác hoặc ảnh hưởng không?
- Nhóm nào chịu trách nhiệm cập nhật và kiểm chứng?

APM có thể cung cấp ngữ cảnh về dịch vụ và phiên bản đang chạy, giúp gắn một phát hiện với chủ sở hữu. Nó không tự thay thế việc xác minh thành phần hoặc sửa điểm yếu.

Sau khi cập nhật, nhóm vận hành có thể dùng metrics, logs và traces để kiểm tra ứng dụng vẫn hoạt động đúng. Việc xác nhận khắc phục bảo mật cần dựa trên tiêu chí kiểm tra phù hợp với phát hiện ban đầu.

## 10. Thu thập dữ liệu có mục đích

### 10.1. Đừng giả định dữ liệu vận hành luôn đủ

Một log lỗi chung chung như “request failed” ít giúp cả vận hành lẫn bảo mật. Một log có cấu trúc giúp phân biệt loại sự kiện và loại kết quả.

Ví dụ minh họa bằng dữ liệu giả:

```json
{
  "event_type": "authentication_result",
  "service": "learning-api",
  "env": "staging",
  "outcome": "failure",
  "reason_category": "invalid_credentials",
  "actor_reference": "test-account-17",
  "request_reference": "request-demo-42"
}
```

Đây là mẫu sự kiện để thảo luận thiết kế, không phải cấu hình quy tắc phát hiện hoặc schema bắt buộc của Datadog.

Các điểm cần chú ý:

- Loại kết quả phải phân biệt lỗi nghiệp vụ với lỗi phụ thuộc khi có thể.
- Định danh tham chiếu phải được thiết kế theo mục đích và quyền sử dụng dữ liệu.
- Không ghi mật khẩu, token truy cập hoặc nội dung bí mật vào sự kiện.
- Cần tuần tự hóa dữ liệu đúng cấu trúc, thay vì nối trực tiếp dữ liệu đầu vào thành một dòng log tùy ý.

### 10.2. Thu đủ không có nghĩa thu mọi thứ

Ghi toàn bộ request body, headers hoặc dữ liệu người dùng có thể làm tăng rủi ro và khối lượng dữ liệu mà vẫn không trả lời đúng câu hỏi điều tra.

Một thiết kế tốt chọn trường dựa trên nhu cầu:

| Câu hỏi | Thông tin cần cân nhắc |
|---|---|
| Đây là lỗi kỹ thuật hay lỗi xác thực hợp lệ? | Loại kết quả và nhóm nguyên nhân |
| Sự kiện thuộc dịch vụ và môi trường nào? | Danh tính dịch vụ và môi trường |
| Có liên quan đến một request được trace không? | Ngữ cảnh tương quan được cấu hình phù hợp |
| Ai chịu trách nhiệm xử lý? | Chủ sở hữu dịch vụ hoặc tài nguyên |
| Có cần thông tin danh tính chi tiết không? | Mục đích điều tra, quyền xem và chính sách dữ liệu |

Một định danh đã thay đổi hoặc rút gọn không nên được mặc định là dữ liệu vô danh. Vẫn cần xem xét khả năng liên kết với cá nhân hoặc tài khoản.

### 10.3. Cơ chế lấy mẫu có hệ quả khác nhau

Traces thường được quản lý với cơ chế lấy mẫu hoặc giữ lại theo chính sách. Một số logs vận hành cũng có thể bị lọc để giảm nhiễu.

Nếu một tuyến điều tra bảo mật cần độ bao phủ cụ thể, phải đánh giá tác động của những cơ chế đó. Không nên tự giả định dữ liệu đã lấy mẫu cho mục tiêu hiệu năng vẫn phù hợp với mọi mục tiêu phát hiện bảo mật.

Cần xác định rõ nguồn nào phải có, nguồn nào có thể giảm, trường nào bắt buộc và cách phát hiện mất dữ liệu.

## 11. Quyền truy cập và thông tin xác thực

Quan sát và bảo mật có thể dùng chung nền tảng nhưng không cần dùng chung mọi quyền.

Ví dụ:

- Một kỹ sư ứng dụng cần xem traces của dịch vụ mình phụ trách.
- Nhóm trực vận hành cần xem dashboard và logs để xử lý ảnh hưởng.
- Một người điều tra bảo mật có thể cần phạm vi sự kiện rộng hơn.
- Người quản trị integration có thể cần thay đổi kết nối và quyền thu thập.

Cần phân biệt quyền xem dữ liệu, thay đổi cấu hình thu thập, chỉnh quy tắc phát hiện và thực hiện hành động ứng phó.

Cấp thêm quyền để thu một loại tín hiệu phải có lý do gắn với chức năng đó. Không nên nâng quyền của Agent hoặc tài khoản integration lên phạm vi rộng chỉ vì muốn “bật hết bảo mật”.

Nếu một chức năng cần quyền bổ sung, bản thiết kế phải mô tả:

1. Quyền được yêu cầu và nguồn tài nguyên liên quan.
2. Dữ liệu được lấy từ quyền đó.
3. Thành phần sử dụng quyền.
4. Chủ sở hữu cấu hình.
5. Cách quản lý thông tin xác thực và thay đổi quyền.

Không đưa thông tin xác thực vào dashboard, log chẩn đoán hoặc tài liệu chia sẻ.

## 12. Monitor vận hành và phát hiện bảo mật cần quy trình riêng

Một cảnh báo tốt cần có ngữ cảnh hành động. Nhưng tiêu chí xử lý có thể khác nhau.

| Khía cạnh | Cảnh báo vận hành | Phát hiện bảo mật |
|---|---|---|
| Mục tiêu | Giảm ảnh hưởng đến tính sẵn sàng và hiệu năng | Đánh giá, hạn chế và xử lý rủi ro bảo mật |
| Điểm bắt đầu thường gặp | Lỗi, độ trễ, tài nguyên, mất tín hiệu | Sự kiện, cấu hình, hành vi hoặc điểm yếu |
| Bằng chứng bổ sung | Traces, logs, thay đổi triển khai, metrics phụ thuộc | Danh tính, audit events, quan hệ tài nguyên, ngữ cảnh phát hiện |
| Người nhận | Nhóm trực và chủ dịch vụ | Nhóm phụ trách bảo mật và chủ tài nguyên |
| Hành động | Khắc phục dịch vụ, rollback, điều chỉnh cấu hình | Điều tra, xác minh và thực hiện biện pháp theo quyền được giao |

Một sự cố có thể cần cả hai tuyến. Chẳng hạn, lưu lượng đáng ngờ gây cạn tài nguyên vừa có ảnh hưởng vận hành vừa cần đánh giá bảo mật.

Để phối hợp tốt, nên chia sẻ cùng mốc thời gian, tài nguyên và bằng chứng, đồng thời xác định rõ người điều phối. Không nên để hai nhóm thực hiện thay đổi mâu thuẫn mà không biết nhau.

Tự động hóa hành động có ảnh hưởng cần được thiết kế và kiểm chứng theo phạm vi được giao. Việc một quy tắc tạo được thông báo chưa đủ cơ sở để cho nó thay đổi quyền truy cập hoặc chặn người dùng.

## 13. Chi phí và phạm vi triển khai

Các khả năng bảo mật mở rộng có thể yêu cầu thêm dữ liệu, thêm thành phần chạy trong môi trường hoặc thêm xử lý ở nền tảng. Không nên suy ra mọi chức năng đã được bao gồm chỉ vì tổ chức đang dùng Datadog cho metrics hoặc APM.

Khi xác định phạm vi, cần xem xét:

- Chức năng nào thực sự phục vụ mục tiêu hiện tại?
- Cần thêm nguồn logs, audit events hoặc tín hiệu runtime nào?
- Thành phần thu thập có thêm chi phí tài nguyên không?
- Phạm vi tài khoản, workload và dịch vụ nào cần được bao phủ?
- Chính sách lưu giữ và quyền tìm kiếm có phù hợp không?
- Ai chịu trách nhiệm điều chỉnh quy tắc và xử lý phát hiện?

Các yếu tố tính phí cụ thể phụ thuộc sản phẩm và thỏa thuận sử dụng. Trong thiết kế kiến trúc, cần ghi nhận những yếu tố làm tăng khối lượng và phạm vi dữ liệu, thay vì dựa vào một giả định rằng mọi telemetry đều có cùng chi phí.

Đồng thời, tránh chỉ tối ưu chi phí bằng cách loại dữ liệu mà chưa đánh giá tác động đến khả năng điều tra. Một nguồn ít được mở xem vẫn có thể quan trọng trong một tình huống đặc biệt.

## 14. Cách xác định phạm vi cho một dự án Datadog

Giả sử mục tiêu dự án là “quan sát hệ thống học trực tuyến”.

### Bước 1: Chuyển mục tiêu thành câu hỏi

Ví dụ:

- Người học có đăng ký khóa học thành công không?
- API nào có độ trễ cao?
- Worker nào xử lý chậm?
- Dịch vụ dữ liệu nào gây lỗi?
- Có cần phát hiện hoạt động đăng nhập đáng ngờ không?

Bốn câu hỏi đầu chủ yếu dẫn đến phạm vi vận hành. Câu hỏi cuối cần xác định yêu cầu dữ liệu và phân tích bảo mật riêng.

### Bước 2: Ghi rõ năng lực được triển khai

Một phạm vi minh họa:

```text
Phạm vi vận hành:
- Metrics hạ tầng và dịch vụ.
- APM cho các API chính.
- Thu và phân tích logs cần thiết.
- Dashboard và cảnh báo theo ảnh hưởng.

Phạm vi bảo mật cần xác định riêng:
- Nguồn sự kiện xác thực.
- Quy tắc và tiêu chí đánh giá hoạt động đáng ngờ.
- Người nhận, quyền điều tra và quy trình xử lý.
- Cơ chế thực thi nếu có yêu cầu bảo vệ chủ động.
```

Đây là cách mô tả trách nhiệm. Không cần triển khai mọi nhóm chức năng ngay từ đầu nếu chúng chưa thuộc mục tiêu được giao.

### Bước 3: Xác định bằng chứng hoàn thành

Không dùng tiêu chí “đã bật chức năng” làm tiêu chí duy nhất.

Với quan sát, có thể kiểm chứng một yêu cầu thử tạo được tín hiệu đúng dịch vụ và môi trường, rồi điều tra được một lỗi có kiểm soát.

Với một quy tắc phát hiện bảo mật, cần kiểm chứng bằng dữ liệu thử được phép, trong môi trường và phạm vi được giao, rằng sự kiện được nhận, quy tắc phản ứng đúng và người phụ trách có đủ ngữ cảnh để đánh giá.

Kiểm chứng cơ chế ngăn chặn, nếu có, phải có tiêu chí riêng về hành vi thực thi và ảnh hưởng đến hoạt động hợp lệ.

## 15. Bài tập phân loại yêu cầu

Với từng yêu cầu dưới đây, hãy xác định: câu hỏi chính, loại dữ liệu cần có, nhóm năng lực phù hợp và người chịu trách nhiệm.

| Yêu cầu | Hướng phân tích ban đầu |
|---|---|
| API đăng ký có p95 tăng sau triển khai | Quan sát hiệu năng và đối chiếu phiên bản |
| Nhiều phản hồi đăng nhập thất bại | Cần phân loại nguyên nhân; có thể liên quan cả vận hành và bảo mật |
| Một tài nguyên có quyền truy cập rộng hơn dự kiến | Đánh giá cấu hình và quyền |
| Một container sử dụng bộ nhớ tăng dần | Quan sát tài nguyên và hành vi ứng dụng |
| Một thành phần phần mềm có điểm yếu được báo cáo | Xác minh thành phần, phạm vi ảnh hưởng và phương án khắc phục |
| Muốn biết một request đáng ngờ đã bị chặn chưa | Kiểm tra bằng chứng thực thi của cơ chế bảo vệ được cấu hình |

Chọn hai yêu cầu và vẽ đường dữ liệu từ nguồn đến nơi phân tích. Sau đó, trả lời:

1. Có thể dùng dữ liệu vận hành hiện tại đến đâu?
2. Cần thêm dữ liệu hoặc ngữ cảnh nào?
3. Dữ liệu nào cần giới hạn truy cập?
4. Kết quả là một quan sát, một phát hiện hay bằng chứng về hành động đã thực thi?
5. Tiêu chí nào đủ để xác nhận công việc đã hoàn thành?

## 16. Tự kiểm tra kiến thức

1. Vì sao hệ thống có độ trễ thấp và tỷ lệ lỗi nhỏ vẫn có thể có rủi ro bảo mật?
2. Vì sao số lần đăng nhập thất bại tăng chưa đủ chứng minh một cuộc tấn công?
3. Thu logs và có quy tắc phát hiện bảo mật khác nhau như thế nào?
4. Phát hiện điểm yếu của một thư viện khác với xác nhận hành vi khai thác ở đâu?
5. Khi nào một cơ chế lấy mẫu phục vụ hiệu năng có thể làm thiếu dữ liệu cho mục tiêu khác?
6. Cần xác minh điều gì trước khi kết luận một request đã bị chặn?
7. Vì sao quyền xem dữ liệu và quyền thay đổi cơ chế thu thập nên được phân biệt?
8. Một dự án chỉ triển khai metrics, logs và APM nên mô tả phạm vi bảo mật của mình như thế nào?

Datadog có thể hỗ trợ nhiều nhóm cùng làm việc trên ngữ cảnh hệ thống. Giá trị đó rõ nhất khi từng mục tiêu được gắn với đúng nguồn dữ liệu, cơ chế phân tích, người chịu trách nhiệm và bằng chứng hoàn thành.