# Đồng bộ thông tin người bệnh giữa các chi nhánh có cùng chủ quản

> **Trọng tâm bài học:** Phân tích cách các chi nhánh nhận diện đúng cùng một người và phân phối thay đổi đã xác minh mà không nhầm với việc hợp nhất lượt khám hay chứng từ. **Nguyên tắc cốt lõi:** Mỗi thay đổi phải có nguồn chịu trách nhiệm, phạm vi được phép, phiên bản và bằng chứng xử lý; cùng chủ quản không tự cấp quyền xem hoặc sửa toàn bộ hồ sơ.

## Mục tiêu học tập

- Phân biệt hồ sơ định danh dùng chung, mã địa phương, lịch hẹn, lượt khám, chỉ định và kết quả khi xác định phạm vi đồng bộ.
- Thiết kế ma trận quyền đọc, sửa, xác minh và phê duyệt theo vai trò, chi nhánh và mục đích sử dụng.
- Đặc tả vòng đời yêu cầu thay đổi, phiên bản và cách xử lý sự kiện lặp, đến muộn hoặc sửa đồng thời.
- Kiểm chứng gộp hồ sơ trùng bằng ánh xạ mã và đối chiếu giao dịch, không tự hợp nhất lượt khám, kết quả hay viện phí.
- Xây dựng tiêu chí nghiệm thu cho xung đột lịch, hủy dịch vụ đã thu tiền và kết quả điều chỉnh có lưu vết bằng dữ liệu giả lập.

## 1. Bài toán nghiệp vụ và phạm vi

Một người có thể đăng ký khám tại chi nhánh A, đổi số điện thoại tại chi nhánh B và quay lại A vào tháng sau. Nếu mỗi nơi giữ một bản thông tin độc lập, nhân viên dễ tạo thêm hồ sơ, liên hệ nhầm người hoặc không nhận ra hai mã nội bộ thuộc cùng một người. Ngược lại, nếu “đồng bộ” được hiểu là sao chép toàn bộ dữ liệu và cho mọi nhân viên xem mọi thứ, hệ thống có thể làm lộ thông tin ngoài phạm vi công việc và lan truyền một sửa đổi sai sang nhiều nơi.

Mục tiêu của đồng bộ là giúp các chi nhánh **nhận diện đúng cùng một người, sử dụng thông tin đã được xác minh và xử lý khác biệt có kiểm soát**. Mục tiêu không phải biến tất cả hồ sơ thành một bản có thể sửa tự do.

Trong phân tích nghiệp vụ y tế, phải trả lời riêng bốn câu hỏi:

1. Hai hồ sơ có thực sự thuộc cùng một người không?
2. Thuộc tính nào cần dùng chung, thuộc tính nào thuộc chi nhánh hoặc từng giao dịch?
3. Ai được đọc, sửa, xác minh và phê duyệt việc chia sẻ đó?
4. Nếu đồng bộ chậm, sai hoặc bị từ chối, chi nhánh tiếp tục công việc ra sao mà không mất dấu?

Bài này tập trung vào hồ sơ người bệnh trong chuỗi đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định, kết quả, cấp phát thuốc và viện phí. Chỉ mô tả liên kết, quyền truy cập và kiểm soát giao dịch; không hướng dẫn chẩn đoán hoặc điều trị.

> Cùng chủ quản là một điều kiện tổ chức, không phải mặc định cho phép chia sẻ toàn bộ hồ sơ. Phạm vi dùng chung phải được chủ quản phê duyệt theo chính sách dữ liệu, quyền hạn và yêu cầu áp dụng cho từng đơn vị. Các quy tắc trong ví dụ dưới đây là quy ước giả lập để kiểm chứng hệ thống, không phải kết luận pháp lý.

## 2. Phân biệt đúng các đối tượng trước khi đồng bộ

| Đối tượng | Ý nghĩa | Quan hệ với đồng bộ người bệnh |
|---|---|---|
| Hồ sơ định danh người bệnh dùng chung | Định danh một người trong mạng lưới được phép chia sẻ | Có mã toàn mạng và các thuộc tính dùng chung đã thống nhất |
| Hồ sơ/mã người bệnh tại chi nhánh | Mã đăng ký và thông tin quản lý người đó tại một cơ sở | Giữ nguyên mã địa phương, liên kết về mã toàn mạng |
| Lịch hẹn | Cam kết dự kiến về thời điểm, địa điểm và nguồn lực | Tham chiếu người bệnh; không tự trở thành lượt khám khi hồ sơ được đồng bộ |
| Lượt khám | Lần tiếp nhận thực tế tại một chi nhánh | Có trạng thái, chi nhánh phát sinh và người phụ trách riêng |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong ngữ cảnh được xác định | Thuộc lượt khám hoặc quy trình được phê duyệt; không được tạo lại chỉ vì nhận bản tin người bệnh |
| Kết quả | Nội dung, trạng thái và phiên bản kết quả của dịch vụ | Cần quyền và lịch sử riêng; không phải một trường thông tin nhân khẩu học |
| Cấp phát thuốc | Giao dịch xuất/cấp phát gắn với quy trình có thẩm quyền | Không phát sinh hoặc đảo giao dịch tự động do gộp mã người bệnh |
| Viện phí, thanh toán, quyền lợi bảo hiểm | Khoản phải thu, phần từng bên chịu và nghiệp vụ thu/hoàn/đối chiếu | Liên kết đúng người nhưng vẫn giữ chứng từ, chi nhánh và bên thanh toán của từng giao dịch |

Ví dụ, người bệnh toàn mạng `NB-0042` có mã `A-0281` tại A và `B-0664` tại B. Việc xác nhận hai mã địa phương cùng liên kết đến `NB-0042` không có nghĩa hai lượt khám trở thành một lượt, hai hóa đơn trở thành một hóa đơn hoặc mọi kết quả ở A được sửa từ B.

### Ba lớp dữ liệu cần tách

- **Lớp dùng chung:** mã toàn mạng, họ tên đang sử dụng đã xác minh, ngày sinh và mức độ chính xác, thông tin liên hệ có trạng thái xác minh, ánh xạ mã chi nhánh. Danh sách cụ thể cần được phê duyệt, không mặc định phải chia sẻ mọi giấy tờ.
- **Lớp địa phương:** mã quản lý tại cơ sở, quầy tiếp nhận, ghi chú hành chính chỉ phục vụ chi nhánh, lựa chọn liên hệ cho một đợt phục vụ nếu có. Ghi chú địa phương không được âm thầm ghi đè dữ liệu chung.
- **Lớp giao dịch và chuyên môn:** lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát, hóa đơn và yêu cầu bảo hiểm. Có thể liên kết hoặc cấp quyền tra cứu theo nhu cầu, nhưng không thuộc cơ chế cập nhật hồ sơ chung một cách mặc định.

Một thuộc tính như địa chỉ có thể cần nhiều ngữ nghĩa: địa chỉ cư trú hiện tại, địa chỉ gửi chứng từ và địa chỉ đã ghi trên chứng từ cũ. Gom chúng vào một trường “địa chỉ” rồi đồng bộ sẽ tạo lỗi nghiệp vụ dù đường truyền hoạt động hoàn hảo.

## 3. Chọn mô hình nhận diện và nguồn dữ liệu có thẩm quyền

### 3.1. Mã toàn mạng và mã tại chi nhánh

Mỗi người được nhận diện bằng một mã toàn mạng ổn định, không chứa ý nghĩa về bệnh hoặc kết quả. Mỗi chi nhánh vẫn giữ mã đã cấp để đối chiếu giấy tờ và giao dịch cũ.

| Mã toàn mạng | Chi nhánh | Mã địa phương | Trạng thái liên kết |
|---|---|---|---|
| NB-0042 | A | A-0281 | Đã xác nhận |
| NB-0042 | B | B-0664 | Đã xác nhận |
| NB-T019 | B | B-0900 | Tạm thời, chờ xác minh |

Mã tạm là một trạng thái nghiệp vụ, không phải kết luận rằng đây là người mới hoàn toàn. Các giao dịch phát sinh trong thời gian chờ vẫn phải có chủ thể tạm rõ ràng và được đối chiếu lại sau khi xác minh.

Trong mô hình của bài, một mã địa phương đang hoạt động chỉ liên kết với một mã toàn mạng. Một người có thể từng được cấp nhiều mã tại cùng chi nhánh do đăng ký trùng; các mã cũ phải được bảo tồn dưới dạng mã thay thế/ngừng sử dụng sau khi xử lý. Không xóa mã cũ khiến chứng từ không còn tra cứu được.

### 3.2. Không có một nguồn “luôn đúng” cho tất cả trường

Nguồn có thẩm quyền nên được xác định theo nhóm dữ liệu:

| Nhóm dữ liệu | Nguồn chịu trách nhiệm theo quy ước ví dụ | Cách cập nhật từ nơi khác |
|---|---|---|
| Mã toàn mạng và ánh xạ mã chi nhánh | Bộ phận quản trị định danh toàn mạng | Gửi yêu cầu tạo/liên kết, không tự đổi mã |
| Họ tên, ngày sinh và thuộc tính nhận diện trọng yếu | Hồ sơ chung sau xác minh theo quy trình | Chi nhánh tiếp nhận bằng chứng và gửi đề nghị sửa |
| Số điện thoại liên hệ | Hồ sơ chung, kèm người xác minh và thời điểm hiệu lực | Chi nhánh được phân quyền có thể cập nhật sau xác minh |
| Giới hạn chia sẻ, lựa chọn liên hệ | Nguồn quản lý chính sách/quyền riêng tư được chỉ định | Ghi nhận thay đổi có hiệu lực và chuyển tới nơi cần thực thi |
| Trạng thái lượt khám, chỉ định, kết quả | Chi nhánh phát sinh hoặc đơn vị được giao trách nhiệm | Tra cứu hoặc yêu cầu điều chỉnh đúng luồng, không ghi đè từ bản sao hồ sơ |
| Khoản phải thu, thanh toán, hoàn tiền | Sổ giao dịch của chi nhánh phát sinh | Điều chỉnh theo nghiệp vụ tài chính, không sửa trực tiếp số dư dùng chung |
| Quyền lợi bảo hiểm | Quy trình xác minh của từng lượt/hồ sơ thanh toán | Kiểm tra lại theo phạm vi áp dụng, không suy từ trạng thái lần khám trước |

“Nguồn có thẩm quyền” trả lời ai chịu trách nhiệm xác nhận giá trị, không nhất thiết buộc mọi nhân viên đến một địa điểm vật lý để sửa.

### 3.3. Hồ sơ thuộc tính cần có cả ngữ cảnh

Với trường quan trọng, BA cần đặc tả không chỉ giá trị mà còn:

- Nguồn phát sinh, chi nhánh và người thực hiện.
- Thời điểm phát sinh, thời điểm hiệu lực và thời điểm hệ thống nhận.
- Đã xác minh hay chưa; phương thức xác minh thuộc danh mục đã duyệt.
- Phiên bản trước/sau; lý do thay đổi; yêu cầu phê duyệt nếu có.
- Phạm vi áp dụng: dùng chung, chi nhánh hoặc riêng một giao dịch.

Ngày sinh “chỉ biết năm” không được tự chuyển thành một ngày đầy đủ mà không giữ dấu hiệu về độ chính xác. Số điện thoại của người đại diện không được lưu như số cá nhân của người bệnh nếu hai vai trò khác nhau.

## 4. Xác định quyền theo chi nhánh, vai trò và mục đích

Đồng bộ dữ liệu và cấp quyền đọc là hai quyết định khác nhau. Dữ liệu có thể tồn tại tại nguồn dùng chung nhưng người dùng chỉ được thấy phần tối thiểu phục vụ nhiệm vụ của họ. Ngược lại, việc nhìn thấy dữ liệu không tự cấp quyền sửa.

### 4.1. Ma trận quyền mẫu

Giả định chính sách của mạng lưới giả lập cho phép tra cứu định danh tối thiểu giữa A và B. Quyền xem nội dung lượt khám ở nơi khác phải có căn cứ công việc và được kiểm soát riêng.

| Vai trò/phạm vi | Quyền mẫu được cấp | Không được suy diễn thành |
|---|---|---|
| Tiếp nhận A | Tìm người trong mạng lưới bằng dữ kiện cần thiết; tạo liên kết A; cập nhật liên hệ sau xác minh | Xem toàn bộ kết quả tại B hoặc tự gộp hai người |
| Tiếp nhận B | Xác minh người đến B, xem trường dùng chung theo quyền; gửi yêu cầu sửa nhận diện | Sửa lượt khám/chứng từ của A |
| Nhân sự được giao phụ trách lượt khám tại B | Xem dữ liệu phục vụ lượt đó, và dữ liệu liên chi nhánh nếu đủ điều kiện đã phê duyệt | Quyền xem mọi người bệnh trong toàn mạng |
| Nhân sự kết quả tại A | Thực hiện điều chỉnh kết quả thuộc phạm vi A theo quy trình | Ghi đè phiên bản kết quả của B qua màn hình thông tin chung |
| Thu ngân A | Xem khoản thu và phần từng bên chịu của giao dịch A; xem liên hệ cần thiết | Xem nội dung chuyên môn không phục vụ thu phí hoặc trừ khoản nợ ở B tùy ý |
| Bộ phận bảo hiểm | Xem bộ dữ liệu được giao cho hồ sơ đối chiếu cụ thể | Mặc định xem toàn bộ lịch sử ngoài hồ sơ đó |
| Quản trị định danh | Xử lý liên kết, gộp/tách theo thẩm quyền, có lưu vết | Quyền sửa kết quả hoặc sửa sổ thu tiền |
| Quản trị kỹ thuật | Vận hành đồng bộ theo phân quyền vận hành | Mặc định đọc rõ mọi thông tin người bệnh |

Ma trận thực tế cần thêm các điều kiện: chi nhánh người dùng thuộc về, chi nhánh phát sinh dữ liệu, quan hệ với lượt đang xử lý, phạm vi nhiệm vụ, thời gian hiệu lực và giới hạn chia sẻ đang áp dụng.

### 4.2. Tra cứu tối thiểu trước, mở hồ sơ sau

Khi B tìm một người đã đăng ký ở A, kết quả tìm kiếm có thể chỉ hiển thị mã, họ tên, ngày sinh theo quyền và thông tin liên hệ đã che một phần. Không hiển thị danh sách dịch vụ nhạy cảm chỉ để giúp nhân viên quyết định có tạo hồ sơ mới hay không.

Cần xác định cả trường hợp tìm kiếm trả nhiều ứng viên, không có quyền xem ứng viên và có người trùng thông tin. Không được dùng thông báo lỗi để tiết lộ rằng một người cụ thể có kết quả hoặc đã dùng dịch vụ ở chi nhánh khác.

Nếu mạng lưới có quy trình truy cập ngoại lệ, BA phải mô tả riêng điều kiện, người phê duyệt, thời hạn và kiểm tra sau truy cập. Không tạo một nút “bỏ qua quyền” dùng chung cho mọi tình huống.

### 4.3. Thay đổi giới hạn chia sẻ

Một yêu cầu hạn chế chia sẻ cần được ghi nhận tại nguồn có thẩm quyền, xác định thời điểm hiệu lực và phân phối tới nơi thực thi. Không được chỉ đổi một cờ tại A trong khi B vẫn sử dụng bản sao cũ để cấp quyền.

Yêu cầu nghiệp vụ phải nói rõ cách xử lý khi chưa xác nhận được quyền hiện hành. Trong ví dụ của bài, truy cập liên chi nhánh mới bị từ chối cho đến khi kiểm tra được chính sách mới nhất; vận hành cục bộ chỉ tiếp tục trong phạm vi chính sách đã cho phép. Không tự xóa dữ liệu giao dịch đã phát sinh và không hứa việc hạn chế chia sẻ đồng nghĩa xóa mọi chứng từ lưu trữ.

## 5. Quy trình tiếp nhận một người tại chi nhánh mới

```mermaid
flowchart TD
    A["Người đến chi nhánh B"] --> B["Xác định mục đích và dữ kiện được phép thu thập"]
    B --> C["Tìm ứng viên trong chỉ mục theo quyền"]
    C --> D{"Kết quả xác minh định danh"}
    D -->|Không có ứng viên| E["Tạo hồ sơ mới hoặc hồ sơ tạm theo quy tắc"]
    D -->|Chưa chắc chắn| F["Chờ xác minh, không tự gộp"]
    D -->|Xác nhận cùng người| G["Liên kết mã B với mã toàn mạng"]
    F --> H["Người có thẩm quyền xác minh bổ sung"]
    H --> D
    E --> I["Kiểm tra phạm vi dữ liệu được dùng"]
    G --> I
    I --> J["Tiếp nhận hoặc tạo lượt khám B theo quy trình riêng"]
    J --> K["Lưu vết liên kết và trạng thái đồng bộ"]
```

Nhánh chờ xác minh chỉ được tiếp nhận tạm nếu chính sách sự cố cho phép; không được bỏ qua bước xác minh để gộp. Liên kết mã hoàn tất không tự tạo lượt khám: bước tiếp nhận vẫn cần yêu cầu và thẩm quyền riêng.

### 5.1. Tìm và xác minh không phải là gộp

Kết quả so khớp chỉ đưa ra ứng viên. Họ tên giống nhau, số điện thoại chung hoặc địa chỉ cùng hộ không đủ để tự khẳng định cùng người. Dữ liệu giấy tờ cũng có thể nhập sai, đổi theo thời gian hoặc không được phép sử dụng trong một số luồng.

BA cần thống nhất:

- Những trường được phép dùng để tìm ứng viên và trường cần che trên kết quả tìm kiếm.
- Tổ hợp dữ kiện nào cho phép người có thẩm quyền xác nhận liên kết.
- Trường hợp nào phải kiểm tra thêm hoặc chuyển bộ phận quản trị định danh.
- Bằng chứng nào được lưu, lưu ở đâu, ai được xem; không sao chép giấy tờ dư thừa vào nhật ký.
- Khi không chắc chắn, tiếp nhận tạm được phép đến mức nào, ai chịu trách nhiệm theo dõi việc xác minh.

### 5.2. Tạo mã đồng thời

Hai chi nhánh có thể tiếp nhận cùng người gần như đồng thời và đều chưa thấy hồ sơ của nhau. Chỉ có nút “tìm trước khi tạo” chưa giải quyết hết tình huống này.

Cần có quy tắc phát hiện ứng viên trùng khi tạo mới và khi kết nối phục hồi. Hồ sơ nghi trùng chuyển hàng đợi xác minh; không tự động gộp chỉ dựa vào một thuộc tính giống nhau. Nếu hệ thống có thể ngăn tạo trùng ngay tại nguồn dùng chung thì vẫn phải mô tả trường hợp thao tác ngoại tuyến hoặc yêu cầu bị gửi lại.

## 6. Đặc tả cập nhật và đồng bộ như một quy trình có trạng thái

### 6.1. Trạng thái nghiệp vụ của một yêu cầu thay đổi

| Trạng thái | Ý nghĩa | Người cần thấy |
|---|---|---|
| Đã ghi nhận tại chi nhánh | Yêu cầu đã được lưu, chưa có nghĩa toàn mạng đã chấp nhận | Người nhập và bộ phận xử lý địa phương |
| Chờ xác minh/phê duyệt | Cần quyết định nghiệp vụ trước khi thay giá trị chung | Người có thẩm quyền xác minh |
| Đã chấp nhận tại nguồn chung | Thay đổi hợp lệ và có phiên bản chung mới | Chi nhánh đề nghị và nơi vận hành |
| Đã phân phối tới các đích trong phạm vi | Những chi nhánh đích đã xác nhận tiếp nhận | Bộ phận vận hành, nơi cần kiểm tra |
| Xung đột hoặc bị từ chối | Không áp dụng; cần xử lý nguyên nhân | Chủ thể đề nghị và người xử lý được giao |
| Tạm lỗi truyền/nhận | Đã lưu nhưng chưa đến một hoặc nhiều đích | Bộ phận vận hành và người bị ảnh hưởng |

Không hiển thị “đã đồng bộ toàn mạng” chỉ vì B đã lưu vào cơ sở dữ liệu của B. Danh sách đích cần đồng bộ phải dựa vào phạm vi chia sẻ và chi nhánh có liên quan, không mặc định phát tán tới mọi cơ sở.

### 6.2. Sự kiện nghiệp vụ cần đủ để đối chiếu

Ví dụ cấu trúc một thông báo thay đổi đã được chấp nhận:

```text
Mã sự kiện: EVT-0142
Loại: ThôngTinLiênHệĐãĐổi
Mã người bệnh toàn mạng: NB-0042
Nguồn tiếp nhận yêu cầu: B
Phiên bản chung trước: 7
Phiên bản chung sau: 8
Trường thay đổi: số điện thoại liên hệ
Mã yêu cầu xác minh: XM-017
Thời điểm hiệu lực: 08/08/2026 09:15, múi giờ Asia/Ho_Chi_Minh
Phạm vi đích: các chi nhánh được phép dùng trường này và đang liên kết hồ sơ
```

Đây là dữ liệu mô tả để thống nhất yêu cầu, không ấn định công nghệ triển khai. Giá trị liên hệ đầy đủ chỉ được gửi tới bên cần nhận; nhật ký vận hành thông thường có thể giữ mã sự kiện, trường thay đổi và kết quả xử lý thay vì bản rõ.

Các yêu cầu tối thiểu cần làm rõ:

- **Gửi lặp không tạo tác động lặp:** cùng mã sự kiện nhận hai lần chỉ làm thay đổi có hiệu lực một lần, không cấp thêm mã hay tạo thêm lượt khám.
- **Nhận sai thứ tự không làm lùi thông tin:** bản tin phiên bản 7 đến sau phiên bản 8 không được ghi đè giá trị mới. Nếu thiếu phiên bản trung gian, hệ thống có cách đối chiếu nguồn chung được kiểm soát.
- **Thử lại có điểm dừng và trách nhiệm:** lỗi tạm được thử lại theo chính sách; lỗi dữ liệu hoặc hết số lần thử chuyển người phụ trách, không nằm vô hạn trong hàng đợi vô danh.
- **Không nhân bản nghiệp vụ phụ:** cập nhật liên hệ không tự thu tiền, gửi lại kết quả, xuất thuốc hoặc tạo lịch hẹn.
- **Đối chiếu được:** có thể xác định chi nhánh nào đã nhận phiên bản nào mà không mở toàn bộ nội dung nhạy cảm.

### 6.3. Xử lý sửa đồng thời

Giả sử A và B cùng đọc phiên bản 8. A gửi yêu cầu đổi số điện thoại; B gửi yêu cầu sửa ngày sinh. Không nên dùng quy tắc “bản nào đến sau thắng” cho mọi trường.

- Các thay đổi ở hai trường độc lập có thể cùng được nhận nếu mỗi trường đủ điều kiện và nguồn chung kiểm tra được phiên bản hiện hành.
- Hai thay đổi khác nhau trên cùng trường phải được nhận diện là xung đột hoặc xác minh lại theo quy tắc đã duyệt.
- Trường nhận diện trọng yếu cần kiểm tra ảnh hưởng tới liên kết/gộp; không được xử lý giống một ghi chú địa phương.
- Thời điểm trên máy của chi nhánh không phải bằng chứng đủ để quyết định giá trị nào đúng.

Màn hình xử lý nên cho người có quyền thấy giá trị hiện hành, giá trị đề nghị, nguồn, thời điểm hiệu lực, bằng chứng tham chiếu và tác động dự kiến. Người dùng thông thường chỉ cần biết yêu cầu của họ đang chờ hoặc bị từ chối cùng lý do phù hợp.

### 6.4. Khi mất kết nối

Quy trình ngoại tuyến phải định nghĩa rõ:

1. Chi nhánh được dùng trường nào từ bản sao cục bộ và tuổi dữ liệu tối đa là bao lâu.
2. Có được tạo mã tạm, ghi nhận yêu cầu đổi liên hệ hoặc tạo lượt tiếp nhận hay không.
3. Thao tác nào phải chờ kiểm tra trực tuyến, đặc biệt là liên kết/gộp hồ sơ và cấp quyền xem liên chi nhánh.
4. Sau khi kết nối lại, ai xác minh hồ sơ tạm, xung đột, yêu cầu trùng và các giao dịch liên quan.
5. Nhãn “chưa đối chiếu toàn mạng” hiển thị ở đâu để nhân viên không hiểu nhầm tính đầy đủ của dữ liệu.

Không đánh đổi việc tiếp tục tiếp nhận bằng cách cho phép truy cập mọi dữ liệu trong bản sao không còn biết hiệu lực quyền. Phương án tiếp tục phục vụ khi có sự cố phải được cơ sở phê duyệt riêng.

## 7. Gộp hồ sơ trùng và tách nhầm có kiểm soát

Đồng bộ có thể làm lộ hai mã toàn mạng thực ra cùng một người. Đây là quyết định quản trị định danh, không phải một thao tác xóa bản ghi trùng đơn giản.

### 7.1. Luồng xử lý gộp

1. **Phát hiện:** ghi nhận cặp nghi trùng và nguồn đề nghị; không công bố kết luận trước xác minh.
2. **Đánh giá:** người có quyền xem dữ kiện cần thiết, xác nhận cùng người và kiểm tra giao dịch đang mở tại các chi nhánh.
3. **Đánh giá tác động:** liệt kê mã chi nhánh, lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát và tài chính bị ảnh hưởng theo quyền; không sao chép toàn bộ vào một màn hình cho mọi vai trò.
4. **Phê duyệt:** chọn mã tồn tại chính, lý do và phạm vi; cách giải quyết thuộc tính mâu thuẫn phải rõ ràng.
5. **Thực hiện có kiểm soát:** chuyển liên kết hoặc lập ánh xạ mã thay thế; các thao tác đang chạy phải tránh tạo thêm giao dịch với liên kết cũ ngoài kiểm soát.
6. **Đối chiếu:** kiểm tra từng chi nhánh đã nhận ánh xạ; xác nhận giao dịch vẫn truy được về mã và chứng từ gốc.
7. **Lưu vết:** giữ mã nguồn, mã đích, người đề nghị/phê duyệt, thời điểm, quyết định và ảnh hưởng đã thực hiện.

Trong suốt luồng, không gộp hai lượt khám thành một, không hợp nhất kết quả thành một nội dung mới và không cộng tự động mọi khoản phải thu thành một hóa đơn. Việc đổi liên kết định danh phải độc lập với quyết định sửa chứng từ.

### 7.2. Nếu phát hiện gộp nhầm

Cần có quy trình tách/khôi phục do người có thẩm quyền thực hiện. Quy trình phải xem xét cả giao dịch phát sinh **sau** lúc gộp: chúng không nhất thiết đều thuộc một trong hai người ban đầu theo cùng cách.

- Khoanh vùng chia sẻ sai và ngừng tiếp tục phát tán theo quy trình sự cố.
- Xác định lại giao dịch thuộc từng người bằng chứng cứ và người chịu trách nhiệm, không chia tự động theo chi nhánh.
- Khôi phục liên kết, phiên bản thuộc tính và mã thay thế cần thiết.
- Kiểm tra các bản sao, tài liệu đã xuất, nơi đã nhận dữ liệu và quyền truy cập bị ảnh hưởng.
- Ghi lịch sử sửa sai; xử lý thông báo sự cố theo chính sách được duyệt.

“Có thể hoàn tác” phải được kiểm chứng bằng tình huống có giao dịch mới sau gộp, không chỉ bằng một nút đổi lại hai mã.

## 8. Ảnh hưởng tới lịch hẹn, kết quả và viện phí

### 8.1. Đặt lịch ở nhiều chi nhánh

Một người có thể có lịch ở A và B. Mã toàn mạng giúp phát hiện khoảng thời gian trùng, nhưng bản sao hồ sơ nhân khẩu học không đủ để ngăn đặt trùng.

Cần quy định riêng:

- Loại lịch nào không được chồng thời gian; có tính thời gian di chuyển theo chính sách hay không.
- Đối tượng nào được xem chi tiết; với người chỉ cần kiểm tra xung đột, có thể chỉ trả “có lịch trùng trong khoảng này”.
- Khi hai nơi đặt cùng lúc, bước giữ chỗ/xác nhận nào quyết định được phép chốt lịch. Một cảnh báo dựa trên bản sao cập nhật chậm không bảo đảm ngăn trùng.
- Khi không kiểm tra được lịch toàn mạng, lịch được ghi là chờ kiểm tra hay được xác nhận ngoại lệ theo thẩm quyền nào.

Không tự hủy một lịch đã xác nhận chỉ vì vừa gộp hồ sơ. Hệ thống đưa xung đột vào hàng đợi để người có trách nhiệm xử lý theo quy trình đặt lịch.

### 8.2. Điều chỉnh kết quả có lưu vết

Kết quả của dịch vụ ở A vẫn thuộc quy trình quản lý kết quả của A hoặc đơn vị được chỉ định. B có quyền đọc không đồng nghĩa có quyền sửa.

Khi A điều chỉnh một kết quả đã phát hành:

- Giữ phiên bản đã phát hành và trạng thái được thay thế/điều chỉnh theo quy tắc của cơ sở.
- Có lý do, người sửa, người duyệt nếu yêu cầu, thời điểm hiệu lực và liên kết giữa các phiên bản.
- Các nơi đã được phép nhận phải nhận biết phiên bản hiện hành, không tiếp tục trình bày bản cũ như bản mới nhất.
- Mỗi lần truy cập phải tuân theo quyền hiện hành; lưu vết điều chỉnh không mở rộng người được xem.
- Một bản in hoặc tệp đã xuất không tự biến thành bản mới. Cần quy định cách đánh dấu và thông báo tới bên đã nhận khi phải làm như vậy.

Luồng này là đồng bộ **tham chiếu, trạng thái và phiên bản kết quả được phép chia sẻ**, không phải cập nhật trường “kết quả” trong hồ sơ chung.

### 8.3. Viện phí và quyền lợi bảo hiểm

Cùng người bệnh không đồng nghĩa cùng một tài khoản thanh toán hợp nhất. BA phải làm rõ ai chịu từng phần và chi nhánh nào chịu trách nhiệm thu, hoàn, đối chiếu.

Ví dụ một dịch vụ tại A có giá theo giả định đã được xác minh là `600.000 đồng`:

| Bên chịu chi phí | Số tiền giả lập | Ý nghĩa |
|---|---:|---|
| Người bệnh | 180.000 đồng | Phần đã thu từ người bệnh |
| Bên bảo hiểm | 420.000 đồng | Phần dự kiến đối chiếu, chưa được thanh toán trong tình huống |
| Tổng | 600.000 đồng | Bằng tổng phần từng bên chịu |

Nếu dịch vụ bị hủy trước thực hiện và chính sách tình huống cho phép hoàn toàn bộ:

- A tiếp nhận quyết định hủy, kiểm tra trạng thái thực hiện và trạng thái thu tiền.
- A tạo nghiệp vụ điều chỉnh/hủy theo quy định và khoản hoàn `180.000 đồng`; chỉ ghi “đã hoàn” sau khi hoàn thành hoàn tiền.
- Phần `420.000 đồng` chưa được bảo hiểm thanh toán được loại khỏi yêu cầu hoặc điều chỉnh đúng trạng thái hồ sơ đối chiếu. Không hoàn `420.000 đồng` cho người bệnh.
- B chỉ thấy trạng thái tài chính tối thiểu nếu có quyền và nhu cầu; không được hoàn tiền thay A chỉ vì hồ sơ người bệnh đã đồng bộ.

Nếu bảo hiểm đã thanh toán hoặc dịch vụ đã thực hiện, cần nhánh quy tắc khác; không áp dụng máy móc ví dụ trên. Quyền lợi có thể khác theo lần sử dụng dịch vụ, phạm vi cơ sở, thời điểm và kết quả xác minh. Hồ sơ chung không được biến một lần đủ điều kiện trước đó thành cam kết bảo hiểm cho mọi lượt sau.

## 9. Bộ quy tắc và tiêu chí nghiệm thu trọng tâm

### 9.1. Quy tắc cần ghi rõ trong đặc tả

| Mã | Quy tắc |
|---|---|
| DS-01 | Mỗi mã địa phương đang hoạt động có một liên kết toàn mạng có hiệu lực; mã cũ và lịch sử liên kết được bảo tồn. |
| DS-02 | Phạm vi đồng bộ được xác định theo nhóm dữ liệu, chi nhánh, vai trò và mục đích; cùng chủ quản không thay thế kiểm tra quyền. |
| DS-03 | Chỉ thay đổi đã được xác minh/chấp nhận theo quy tắc của trường mới trở thành giá trị chung có hiệu lực. |
| DS-04 | Nhận lại sự kiện không làm phát sinh nghiệp vụ trùng; nhận bản cũ không làm lùi phiên bản. |
| DS-05 | Xung đột cùng trường hoặc nghi trùng người phải có luồng xử lý được giao chủ sở hữu; không tự ghi đè/gộp theo tên hoặc điện thoại. |
| DS-06 | Gộp hồ sơ không tự hợp nhất lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát hoặc chứng từ tài chính. |
| DS-07 | Thông tin hiện hành và ảnh chụp thông tin trên chứng từ lịch sử được phân biệt; sửa hồ sơ chung không âm thầm viết lại chứng từ đã phát hành. |
| DS-08 | Cấp quyền, thu hồi/hạn chế quyền và truy cập bản sao có kiểm soát riêng; không dùng độ trễ đồng bộ nhân khẩu học làm thời gian gia hạn quyền. |
| DS-09 | Lỗi đồng bộ có trạng thái, người xử lý, cách thử lại/đối chiếu và bằng chứng hoàn tất. |
| DS-10 | Khoản phải thu, phần từng bên chịu, thu tiền và hoàn tiền được đối chiếu theo giao dịch/chi nhánh, không suy từ việc đã liên kết mã. |

### 9.2. Tiêu chí có thể kiểm thử

- **Liên kết đúng người:** với hồ sơ A đã tồn tại và người đến B được xác minh là cùng người, khi tạo mã địa phương B thì hệ thống liên kết đến mã toàn mạng đã có, không tạo thêm người mới ngoài quy tắc.
- **Không gộp sai:** với hai người dùng chung điện thoại, khi tìm ứng viên thì có thể xuất hiện cảnh báo nghi trùng nhưng không tự gộp hoặc chuyển giao dịch giữa họ.
- **Từ chối ngoài quyền:** với tiếp nhận B chưa có quyền xem kết quả A, khi truy cập qua tìm kiếm, liên kết trực tiếp hoặc bản sao thì nội dung kết quả đều không được trả về; có lưu vết phù hợp mà không lộ nội dung trong lỗi.
- **Sự kiện lặp:** với một thay đổi phiên bản 7 sang 8 đã nhận, khi cùng mã sự kiện đến lại thì phiên bản giữ nguyên 8 và không có lượt khám, thông báo nghiệp vụ hoặc giao dịch tài chính bị nhân đôi ngoài quy tắc.
- **Sự kiện đến muộn:** với đích đã có phiên bản 8, khi nhận bản phiên bản 7 thì không quay về giá trị cũ; kết quả xử lý được đối chiếu.
- **Sửa đồng thời:** với hai đề nghị khác nhau cho cùng trường dựa trên một phiên bản, khi đề nghị thứ hai được xử lý thì phải phát hiện khác biệt hiện hành và đi theo luồng xung đột.
- **Gộp có lịch sử:** với gộp đã duyệt, khi truy mã cũ thì người có quyền vẫn tìm được ánh xạ, nguồn giao dịch và lịch sử; lượt khám và chứng từ không bị mất hoặc tự hợp nhất.
- **Tách sau gộp nhầm:** với giao dịch mới phát sinh sau gộp, khi thực hiện quy trình khôi phục thì từng giao dịch được phân định lại có căn cứ và lưu vết, không chỉ đổi mã hồ sơ.
- **Không xác nhận lịch trùng:** với hai yêu cầu chồng thời gian cho cùng mã toàn mạng, khi xác nhận đồng thời thì không được chốt cả hai theo chính sách tình huống; người không đủ quyền không thấy chi tiết dịch vụ nơi kia.
- **Hủy và hoàn tách biệt:** với dịch vụ đã hủy nhưng hoàn tiền còn chờ, màn hình và báo cáo không ghi đã hoàn; tổng phần người bệnh và bảo hiểm được đối chiếu không vượt giá dịch vụ.
- **Kết quả điều chỉnh:** với phiên bản 2 đã phát hành hợp lệ, người đủ quyền thấy đúng phiên bản hiện hành; bản 1 vẫn truy vết được nhưng không bị gắn là mới nhất.
- **Khôi phục kết nối:** với cập nhật đang chờ tại A, khi kết nối lại thì không mất yêu cầu, không nhân đôi tác động và có danh sách sai khác cần người phụ trách xử lý.

## 10. Vận hành, đối chiếu và trách nhiệm

Một quy trình đồng bộ hoàn chỉnh cần người chịu trách nhiệm, không chỉ có thông báo kỹ thuật.

| Tình huống | Đầu mối nghiệp vụ mẫu | Kết quả cần ghi nhận |
|---|---|---|
| Chưa nhận được thay đổi liên hệ | Vận hành dữ liệu phối hợp chi nhánh | Mã sự kiện, đích chậm, phiên bản hiện hành, thời điểm xử lý |
| Hai hồ sơ nghi cùng người | Quản trị định danh | Kết luận có căn cứ, người duyệt, liên kết hoặc lý do không gộp |
| Gộp nhầm | Quản trị định danh phối hợp phụ trách dữ liệu từng nghiệp vụ | Kế hoạch khôi phục, giao dịch bị ảnh hưởng, đối chiếu và xử lý sự cố |
| Quyền truy cập không đúng | Đầu mối quản lý quyền/quyền riêng tư | Khoanh vùng, điều chỉnh quyền và kiểm tra truy cập liên quan |
| Kết quả không hiện phiên bản mới | Đơn vị quản lý kết quả và vận hành | Phiên bản nguồn, bản sao, đích đã nhận và cách xử lý bản xuất |
| Sai số tiền sau hủy | Tài chính chi nhánh phát sinh | Chứng từ điều chỉnh, phần từng bên chịu, khoản hoàn và trạng thái thực tế |

Theo dõi tối thiểu: số yêu cầu chờ xác minh, số xung đột chưa xử lý, số sự kiện vượt mốc phân phối, số mã địa phương chưa liên kết, số ca gộp/tách và số truy cập bị từ chối theo phạm vi phù hợp. Chỉ số cần có mẫu số và định nghĩa; “100% gửi thành công” không chứng minh đúng người, đúng quyền hoặc đúng phiên bản.

Đối chiếu định kỳ nên so sánh mã liên kết, phiên bản, trạng thái và tổng số giao dịch liên quan bằng dữ liệu tối thiểu. Không xuất cả hồ sơ chuyên môn ra bảng dùng chung chỉ để tìm chênh lệch đồng bộ. Tệp đối chiếu và nhật ký cũng cần quyền truy cập, thời hạn lưu giữ và người chịu trách nhiệm theo chính sách cơ sở.

## Sản phẩm mẫu: đặc tả tiếp nhận liên chi nhánh đầu-cuối

### Dữ kiện và phạm vi kịch bản

Đây là kịch bản giả lập riêng, không dùng làm trạng thái khởi tạo cho các bài tập. Ngày 12/08/2026, múi giờ `Asia/Ho_Chi_Minh`, mạng lưới Minh An đã có hồ sơ `NB-0105`, người giả lập Lê Minh Thư, ngày sinh `09/09/1988`, mã A là `A-0401`; chưa có mã B. Hồ sơ chung phiên bản 3 có liên hệ nhãn `[LIÊN-HỆ-MẪU]`, đã xác minh. A có lịch `LH-A30` từ 08:00 đến 08:30; chưa có lượt khám B. Trong quy ước thử nghiệm, người bệnh không được có hai lịch chồng giờ; đầu mút liên tiếp được phép, chưa tính thời gian di chuyển.

Tiếp nhận B `TN-B03` được tìm định danh tối thiểu và đề nghị liên kết sau xác minh, không xem nội dung kết quả A. Nguồn quản trị định danh quyết định ánh xạ; nguồn xác nhận lịch quyết định xung đột giờ. Đích A, B được phép nhận ánh xạ và trường dùng chung, không phải toàn bộ bệnh án. Mức phân phối khi kết nối bình thường là tối đa năm phút sau chấp nhận.

### Sản phẩm đầu ra: bảng xử lý và trạng thái chốt

| Bước và đầu vào | Quyết định nghiệp vụ | Bằng chứng/đầu ra được chốt |
|---|---|---|
| 1. B tiếp nhận yêu cầu `TN-B30` lúc 07:50, tìm ứng viên theo quyền | Chỉ trả dữ kiện định danh tối thiểu; không dùng liên hệ đơn lẻ để xác nhận | Ứng viên `NB-0105`, `A-0401`, tên/ngày sinh và liên hệ che theo quyền; không có danh sách kết quả A |
| 2. Người được giao xác minh hoàn tất tham chiếu `XM-B30` lúc 07:52 | Xác nhận cùng người bằng tổ hợp dữ kiện theo chính sách đã duyệt; gửi đề nghị liên kết, không tạo người toàn mạng mới | Đề nghị gắn mã B mới `B-0802` với `NB-0105`, giữ nguồn B và tham chiếu xác minh |
| 3. Nguồn chung chấp nhận lúc 07:53 | Bổ sung ánh xạ `B-0802→NB-0105`, giữ `A-0401→NB-0105`; thuộc tính tên/ngày sinh/liên hệ không đổi | Hồ sơ chung phiên bản 3→4 do bổ sung ánh xạ; sự kiện `EVT-LK0301` có phạm vi A, B; B thấy đã chấp nhận, chưa tuyên bố A nhận |
| 4. A xác nhận nhận và áp dụng lúc 07:54; nhận lại cùng sự kiện lúc 07:55 | Áp dụng một lần; lần lặp chỉ ghi kết quả xử lý lặp, không cấp mã B thứ hai hoặc tạo lượt khám | A và B cùng đối chiếu được ánh xạ phiên bản 4; phân phối một phút đạt mức năm phút; số người toàn mạng vẫn một |
| 5. B xin lịch `LH-B30` từ 08:15 đến 08:45 | Nguồn lịch phát hiện trùng với lịch đã xác nhận của cùng mã toàn mạng; không chốt lịch B | `LH-B30` ở trạng thái chờ đổi giờ/chưa xác nhận. B chỉ thấy cảnh báo trùng giờ, không thấy loại dịch vụ A |
| 6. Người bệnh chọn giờ khác; B tạo yêu cầu lịch mới `LH-B31` từ 08:30 đến 09:00 | Nguồn lịch kiểm tra lại và xác nhận do không còn khoảng chồng theo quy ước; đóng yêu cầu cũ với lý do đã đổi giờ | Hai lịch được xác nhận là `LH-A30` và `LH-B31`; `LH-B30` không phải lịch được xác nhận |
| 7. B ghi nhận người bệnh đến lúc 08:30 theo quy trình tiếp nhận riêng | Kiểm tra điều kiện tiếp nhận rồi tạo `LK-B31` tham chiếu `NB-0105/B-0802` và `LH-B31` | Một lượt khám B mới; không phát sinh chỉ định, kết quả, cấp phát hoặc thu tiền từ sự kiện liên kết |

Hồ sơ đối chiếu hoàn tất của kịch bản gồm: mã yêu cầu `TN-B30`, tham chiếu xác minh `XM-B30`, mã sự kiện `EVT-LK0301`, mã toàn mạng và hai mã chi nhánh, nguồn/người thực hiện, phiên bản 3→4, thời điểm chấp nhận/nhận/xử lý, phạm vi đích và xác nhận từng đích. Nhật ký phổ thông chỉ lưu tham chiếu bằng chứng, không chép giấy tờ hoặc toàn bộ liên hệ. Liên kết và lịch hẹn có lưu vết riêng; không dùng thời điểm tạo lượt khám làm thời điểm hoàn tất đồng bộ.

### Tiêu chí nghiệm thu Given–When–Then

| Mã | Given | When | Then |
|---|---|---|---|
| SP-01 | `XM-B30` xác nhận cùng người, `NB-0105` tồn tại, chưa có mã B | Nguồn chung chấp nhận đề nghị liên kết | Có đúng một ánh xạ hoạt động `B-0802→NB-0105`; `A-0401` còn tra được; không tạo người toàn mạng mới |
| SP-02 | A đã xử lý `EVT-LK0301`, hồ sơ ở phiên bản 4 | A nhận lại sự kiện | Giữ phiên bản 4 và một ánh xạ B; không thêm lượt khám hoặc tác động tài chính vì sự kiện không đại diện cho các nghiệp vụ đó |
| SP-03 | Lịch `LH-A30` đã xác nhận 08:00–08:30 | B xin xác nhận `LH-B30` 08:15–08:45 | Không xác nhận B; chỉ trả thông báo xung đột đúng phạm vi. Với yêu cầu mới 08:30–09:00, phải kiểm tra lại trước khi xác nhận |
| SP-04 | `TN-B03` chỉ có quyền định danh | Mở liên kết kết quả A trực tiếp hoặc từ màn hình tìm kiếm | Không trả nội dung kết quả; lưu kết quả từ chối phù hợp, không lộ nội dung trong lỗi |
| SP-05 | Liên kết mã đã hoàn tất, chưa có ghi nhận người bệnh đến B | Sự kiện liên kết được xử lý thành công | Số lượt khám B vẫn bằng không; chỉ khi tiếp nhận riêng hợp lệ mới tạo `LK-B31` |

### Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Mã dùng chung để nhận diện, không để nhập giao dịch làm một.** Bổ sung ánh xạ giúp tra cứu đúng người nhưng giữ nguồn A/B và lịch sử. Cách này phù hợp với việc tách định danh nghiệp vụ và liên kết giữa các hồ sơ trong [HL7 FHIR R4 Patient, mục Linking Patients và Merging records](https://hl7.org/fhir/R4/patient.html); chuẩn không thay cơ sở quyết định quy trình gộp hay buộc tự chuyển toàn bộ giao dịch.
2. **Chấp nhận và phân phối là hai mốc.** Mốc 07:53 xác nhận quyết định nguồn; mốc 07:54 chứng minh A đã nhận. Nhờ đó vận hành chỉ đóng công việc khi có bằng chứng ở đích và có thể phát hiện đích bị chậm, thay vì báo thành công sau lần gửi.
3. **Quyền định danh và quyền nội dung phải tách.** Liên kết đúng người không mở kết quả A. BA cần kiểm thử cả tìm kiếm, liên kết trực tiếp và bản sao theo chính sách quyền hiện hành, không chỉ ẩn một nút giao diện.
4. **Lịch cần nguồn quyết định nhất quán riêng.** Ánh xạ giúp quy hai mã về cùng người, còn giữ chỗ/xác nhận tập trung mới ngăn đặt trùng đồng thời. Ca 08:30 tiếp nối được phép là quy ước thử nghiệm, không phải chuẩn áp dụng cho mọi cơ sở.

**Ngoại lệ:** Nếu bước 1 có nhiều ứng viên hoặc bằng chứng bước 2 chưa đủ, dừng ở chờ xác minh, không chọn người chỉ vì cùng liên hệ; chỉ tiếp nhận hồ sơ tạm nếu chính sách cho phép. Nếu nguồn chung đã chấp nhận nhưng A chưa nhận sau năm phút, giữ kết quả chấp nhận ở nguồn và trạng thái phân phối A đang lỗi/chậm, giao vận hành đối chiếu bằng mã sự kiện rồi thử lại có kiểm soát. Không tạo mã mới để “chữa” chậm đồng bộ. Nếu không kiểm tra được lịch trực tuyến thì yêu cầu B chờ kiểm tra, không tự xác nhận theo bản sao; nếu không kiểm tra được quyền hiện hành thì không mở nội dung liên chi nhánh.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Cùng chủ quản thì mọi người đều được xem” | Lấy cơ cấu tổ chức thay điều kiện quyền, làm lộ kết quả A cho tiếp nhận B không có nhiệm vụ | Sai: mở toàn bộ sau tìm mã → Đúng: kiểm tra vai trò, chi nhánh, mục đích và thời hiệu; trả định danh tối thiểu, từ chối nội dung ngoài quyền cả khi mở liên kết trực tiếp |
| “Đồng bộ người bệnh là sao chép toàn bộ bệnh án” | Trộn định danh với giao dịch/chuyên môn; sự kiện đổi liên hệ có thể tạo hoặc sửa nhầm chỉ định, kết quả | Định nghĩa danh sách trường dùng chung và nguồn từng nhóm; `EVT-0142` chỉ đổi liên hệ đúng phiên bản, không tạo lịch, lượt khám, chỉ định hay kết quả |
| “Trùng điện thoại thì gộp” | Điện thoại hộ gia đình bị coi là khóa định danh, kéo giao dịch của hai người về một người | Chỉ tạo ứng viên nghi trùng; xác minh tổ hợp dữ kiện và phê duyệt độc lập. Với `NB-T019` và `NB-0042`, giữ riêng đến khi có kết luận có căn cứ |
| “Sửa sau cùng là đúng nhất” | Dùng thời điểm nhận thay căn cứ xác minh; đề nghị ngoại tuyến dựa trên bản cũ ghi đè thông tin mới | Kèm phiên bản cơ sở, so với bản hiện hành và phát hiện cùng trường đã đổi; đề nghị dựa trên 7 không tự thắng bản 8 chỉ vì gửi muộn |
| “Sửa tên là mọi hóa đơn cũ phải đổi tên” | Không phân biệt thuộc tính hiện hành với thông tin trên chứng từ đã phát hành, làm mất lịch sử pháp lý/tài chính | Hiển thị tên hồ sơ hiện hành riêng; giữ bản đã phát hành. Nếu chứng từ cần sửa, tạo yêu cầu điều chỉnh đúng thẩm quyền và lưu lý do, không ghi đè hàng loạt |
| “Gộp mã thì gộp cả tiền” | Nhầm cùng người với cùng nghĩa vụ thanh toán; mất chi nhánh thu và phần bảo hiểm/người bệnh | Bảo tồn mã chứng từ, nguồn, trạng thái và số tiền; chỉ đổi ánh xạ định danh đã duyệt. Đối chiếu từng giao dịch trước/sau, không tự cộng thành một hóa đơn |
| “Hủy dịch vụ là đã hoàn tiền” | Gộp hai vòng đời khiến báo cáo báo đã trả tiền khi giao dịch hoàn còn chờ; có thể hoàn cả phần bảo hiểm chưa thu | Tách quyết định hủy, điều chỉnh khoản phải thu và giao dịch hoàn. `DV-A09` chỉ hoàn 180.000 đồng đã thu cho người bệnh tại A, loại 420.000 đồng dự kiến bảo hiểm; chờ xác nhận hoàn thành mới ghi đã hoàn |
| “Đã gửi là đã đồng bộ” | Không theo dõi đích/phiên bản và gửi lại không có định danh ổn định, vừa bỏ sót vừa có nguy cơ nhân đôi | Theo dõi xác nhận từng đích bằng mã sự kiện và phiên bản; thử lại giữ nguyên mã sự kiện. Nhận lặp không đổi số giao dịch, nhận bản cũ không làm lùi thông tin |

## Bài thực hành

Tất cả tên, mã và sự kiện dưới đây là giả lập, không sử dụng dữ liệu người thật. Mỗi ca độc lập, khởi tạo lại dữ kiện từ đầu; không cộng dồn các thay đổi giữa các ca.

### Chính sách chung của tình huống

Mạng lưới Minh An có hai chi nhánh A và B cùng chủ quản:

- Mã toàn mạng `NB-0042` thuộc người giả lập Nguyễn An Khuê, ngày sinh `12/04/1990`; mã địa phương là `A-0281` và `B-0664`.
- Hồ sơ chung đang ở phiên bản 7. Số liên hệ giả lập là `[SĐT-CŨ]`; đây là nhãn dữ liệu thử, không phải số dùng để liên hệ.
- A và B được dùng mã, họ tên, ngày sinh và liên hệ chung sau xác minh. Tiếp nhận hai nơi chỉ thấy dữ liệu định danh tối thiểu; không được mở kết quả tại nơi kia.
- Nhân sự phụ trách lượt khám B chỉ được xem kết quả liên chi nhánh khi điều kiện truy cập cụ thể đã được kiểm tra. Trong các ca không nói đã cấp quyền, coi như chưa được cấp quyền xem nội dung.
- Quản trị định danh cần người duyệt độc lập để gộp hồ sơ. Bộ phận này không được sửa kết quả hoặc thu/hoàn tiền.
- Thay đổi định danh/liên hệ đã được nguồn chung chấp nhận phải đến chi nhánh liên kết được phép nhận trong tối đa 5 phút khi kết nối bình thường. Đây là mức dịch vụ giả lập, không áp dụng cho việc cấp quyền: truy cập liên chi nhánh phải kiểm tra chính sách hiện hành ngay trước khi mở dữ liệu.
- Hai lịch hẹn của cùng một người không được chồng thời gian. Trong bài, chưa tính thời gian di chuyển; khoảng thời gian có đầu mút liên tiếp không được coi là chồng nhau. Nguồn xác nhận lịch dùng kiểm tra tập trung để xử lý yêu cầu đồng thời.

### Các bài cần phân tích

**Bài 1 (Ca A): đổi liên hệ và bản tin gửi lặp**

Lúc 09:15 ngày 08/08/2026, múi giờ `Asia/Ho_Chi_Minh`, tiếp nhận B xác minh yêu cầu đổi liên hệ sang `[SĐT-MỚI]`. Nguồn chung chấp nhận phiên bản 8 và phát sự kiện `EVT-0142`. A nhận cùng sự kiện lúc 09:16 và nhận lại lúc 09:17.

Đầu ra: lập bảng ba mốc gồm lúc nguồn chung chấp nhận, lần nhận đầu tại A và lần nhận lặp tại A; ghi phiên bản, trạng thái, tác động nghiệp vụ từng mốc. Liệt kê dữ liệu lưu vết cần có và kết luận có được tạo thêm lượt khám hay không, kèm lý do.

**Bài 2 (Ca B): không được gộp theo số liên hệ**

B nhận một hồ sơ tạm `NB-T019/B-0900`, người giả lập Nguyễn An Khôi, ngày sinh `21/11/1993`, có cùng nhãn liên hệ `[SĐT-CŨ]` vì dùng chung liên hệ hộ gia đình. Chưa có bằng chứng hai hồ sơ thuộc cùng một người.

Đầu ra: ghi quyết định gộp/không gộp với `NB-0042` và căn cứ; chỉ định đầu mối xác minh tiếp, danh sách thông tin tiếp nhận được thấy và thông tin phải từ chối. Nêu trạng thái hồ sơ tạm trong khi chưa có kết luận.

**Bài 3 (Ca C): hai hồ sơ thực sự trùng**

Một hồ sơ khác `NB-0088/B-0777` đã được bộ phận được giao xác minh là cùng người với `NB-0042`. Người duyệt độc lập đã chấp thuận chọn `NB-0042` làm mã chính. `NB-0088` có một lượt khám tại B và một chứng từ thanh toán đã hoàn tất; chưa có xung đột lịch.

Đầu ra: lập bảng ánh xạ trước/sau gộp, liệt kê dữ liệu phải giữ nguyên và điều không được tự hợp nhất. Viết hai tiêu chí đối chiếu sau khi B nhận ánh xạ, bao gồm số lượt khám/chứng từ của hồ sơ bị gộp và khả năng tra cứu bằng mã cũ.

**Bài 4 (Ca D): đặt trùng lịch khác chi nhánh**

A đã xác nhận lịch `LH-A01` cho `NB-0042` ngày 10/08/2026 từ 10:00 đến 10:30. B đang yêu cầu xác nhận `LH-B02` từ 10:15 đến 10:45 cùng ngày, cùng múi giờ. Tiếp nhận B chỉ có quyền nhận thông báo xung đột, không có quyền xem loại dịch vụ ở A.

Đầu ra: tính khoảng chồng, viết thông báo hiển thị đúng quyền và xác định trạng thái lịch B. Viết một tiêu chí Given–When–Then cho hai yêu cầu đến đồng thời khi chưa có lịch nào được chốt, nêu kết quả bắt buộc để không xác nhận cả hai.

**Bài 5 (Ca E): hủy dịch vụ đã thu một phần**

Dịch vụ `DV-A09` tại A có giá 600.000 đồng, người bệnh đã trả 180.000 đồng, bảo hiểm dự kiến chịu 420.000 đồng nhưng hồ sơ chưa gửi đối chiếu. Dịch vụ chưa thực hiện; quyết định hủy hợp lệ và được hoàn toàn bộ theo chính sách tình huống. B đang mở thông tin người bệnh, không có quyền hoàn tiền của A.

Đầu ra: lập bảng đối chiếu ba khoản gồm tiền người bệnh đã trả, bảo hiểm dự kiến và tổng giá dịch vụ; ghi số tiền hoàn, bên nhận, đơn vị xử lý và phần phải loại khỏi hồ sơ dự kiến. Tách trạng thái “đã hủy”, “chờ hoàn” và “đã hoàn” bằng điều kiện chuyển trạng thái cụ thể.

**Bài 6 (Ca F): điều chỉnh kết quả và giới hạn quyền**

A đã phát hành `KQ-A12` phiên bản 1, sau đó điều chỉnh theo đúng thẩm quyền thành phiên bản 2, có lý do và người duyệt. Tiếp nhận B tìm `NB-0042`. Trong một tình huống riêng trong ca này, nhân sự phụ trách lượt khám B đã được kiểm tra đủ điều kiện xem `KQ-A12`.

Đầu ra: lập ma trận hai vai trò tại B × nội dung được thấy; xác định phiên bản hiện hành và cách bảo tồn phiên bản 1. Liệt kê tối thiểu bốn dữ kiện lưu vết điều chỉnh và một tiêu chí kiểm thử mở liên kết trực tiếp ngoài quyền.

**Bài 7 (Ca G): mất mạng và sửa đồng thời**

A mất kết nối sau khi lưu phiên bản 7. B đổi liên hệ tại nguồn chung thành phiên bản 8. Khi A chưa kết nối, A ghi nhận một yêu cầu đổi sang `[SĐT-KHÁC]` dựa trên phiên bản 7; chưa được nguồn chung chấp nhận. Khi kết nối lại, A nhận phiên bản 8 và gửi đề nghị của mình.

Đầu ra: lập bảng trạng thái đề nghị tại A trước và sau khi kết nối lại; xác định chủ thể quyết định xung đột cùng trường. Viết hai tiêu chí nghiệm thu: không ghi đè âm thầm phiên bản 8 và không mất/nhân đôi yêu cầu của A khi gửi lại.

<details>
<summary>Đáp án gợi ý Bài 1–7</summary>

| Bài | Hướng xử lý mong đợi và lý do |
|---|---|
| 1 (A) | Lúc 09:15, B thấy “đã chấp nhận tại nguồn chung”, phiên bản 8; trạng thái phân phối A còn chờ xác nhận. Lúc 09:16, A áp dụng phiên bản 8 một lần và xác nhận nhận; lúc 09:17, nhận diện `EVT-0142` đã xử lý, giữ phiên bản 8 và không tạo thay đổi nghiệp vụ mới. Độ trễ một phút đáp ứng mốc năm phút. Nhật ký cần mã sự kiện, mã người bệnh, người nhập/xác minh, tham chiếu xác minh, nguồn/đích, trường đổi, phiên bản 7→8, thời điểm hiệu lực/nhận/xử lý và kết quả từng lần nhận; chỉ giữ giá trị bản rõ ở nơi có quyền. Không tạo lượt khám vì thay liên hệ không phải tiếp nhận. |
| 2 (B) | Không gộp `NB-T019` với `NB-0042`: liên hệ dùng chung hộ gia đình không chứng minh cùng người, còn tên/ngày sinh đang khác. Giữ `NB-T019/B-0900` ở trạng thái tạm/chờ xác minh, không chuyển giao dịch sang `NB-0042`. Chuyển quản trị định danh hoặc người được giao xác minh; nếu sau đó đủ căn cứ gộp vẫn cần người duyệt độc lập. Tiếp nhận chỉ thấy mã, tên, ngày sinh và liên hệ tối thiểu đã che theo quyền; từ chối lịch sử chuyên môn/kết quả ứng viên. |
| 3 (C) | Trước: `B-0777→NB-0088`, `A-0281/B-0664→NB-0042`; sau: `B-0777` cũng tra cứu về `NB-0042`, `NB-0088` được bảo tồn làm mã thay thế có lịch sử, không xóa. Cập nhật ánh xạ/tham chiếu theo quyết định đã duyệt nhưng giữ mã nguồn, chi nhánh, nội dung, phiên bản, chứng từ và lịch sử giao dịch. Không hợp nhất lượt khám/chứng từ, sửa số tiền hay thu thêm. Kiểm thử 1: một lượt khám và một chứng từ đã hoàn tất của `NB-0088` vẫn tồn tại đúng một bản, đúng số tiền/trạng thái sau gộp. Kiểm thử 2: tra bằng `NB-0088` hoặc `B-0777` vẫn tìm đúng chủ thể và truy được nguồn gốc theo quyền. Điều này kiểm tra bảo toàn giao dịch, không chỉ đổi tên hiển thị. |
| 4 (D) | Chồng 10:15–10:30, dài 15 phút. Thông báo mẫu: “Khoảng giờ yêu cầu bị trùng; vui lòng chọn giờ khác”, không nêu loại dịch vụ A. `LH-B02` ở chờ đổi giờ/chưa xác nhận, `LH-A01` giữ nguyên. Given hai yêu cầu chồng giờ cho cùng `NB-0042` và chưa lịch nào được chốt, When xác nhận đồng thời, Then nguồn quyết định lịch chỉ chấp nhận tối đa một yêu cầu; yêu cầu còn lại nhận kết quả xung đột và chưa xác nhận. Cần kiểm tra và giữ chỗ/xác nhận nhất quán tại nguồn, vì đồng bộ danh sách sau xác nhận không ngăn được hai yêu cầu cùng thắng. |
| 5 (E) | Trước hủy: 180.000 đồng người bệnh đã trả + 420.000 đồng bảo hiểm dự kiến = 600.000 đồng. Sau quyết định hủy hợp lệ, A điều chỉnh khoản phải thu theo luồng và tạo yêu cầu hoàn 180.000 đồng cho người bệnh; 420.000 đồng chưa gửi được loại khỏi phần dự kiến, không hoàn cho người bệnh hoặc bảo hiểm vì chưa thu từ bảo hiểm. “Đã hủy” dựa vào quyết định hủy; “chờ hoàn” khi nghĩa vụ/yêu cầu hoàn đã ghi nhận nhưng giao dịch chưa thành công; “đã hoàn” chỉ sau xác nhận giao dịch hoàn thành. B không xử lý hoàn A. Phân biệt này tránh ghi hoàn đủ 600.000 đồng hoặc báo hoàn khi tiền chưa chuyển. |
| 6 (F) | Tiếp nhận B: chỉ định danh tối thiểu, không nội dung kết quả; truy liên kết trực tiếp cũng bị từ chối và không lộ nội dung trong thông báo. Nhân sự phụ trách lượt khám B đã đủ điều kiện: xem phiên bản 2 hiện hành và nhận biết bản trước đã được thay thế theo quyền. Phiên bản 1 giữ nguyên để truy vết, không xóa hoặc gắn mới nhất; quyền đọc lịch sử nếu có phải kiểm tra riêng. Lưu mã kết quả/nguồn A, liên kết phiên bản 1→2, lý do, người sửa, người duyệt và thời điểm phát hành/hiệu lực. Việc được đọc không cấp quyền sửa, nên B không điều chỉnh từ màn hình hồ sơ chung. |
| 7 (G) | Khi mất mạng, A giữ đề nghị dựa trên phiên bản 7 ở trạng thái ghi nhận cục bộ/chưa đối chiếu. Khi nhận phiên bản 8, đề nghị cùng trường chuyển chờ xử lý xung đột, không trở thành giá trị chung. Nguồn chung kiểm tra phiên bản cơ sở, giao người được phân quyền xác minh lại; sau quyết định hợp lệ mới có phiên bản tiếp theo. Tiêu chí 1: đề nghị dựa trên 7 không ghi đè 8 chỉ vì gửi muộn; không có phê duyệt mới thì 8 còn hiệu lực. Tiêu chí 2: đề nghị có mã yêu cầu ổn định, gửi lại vẫn chỉ có một yêu cầu và một kết quả quyết định, có bằng chứng tiếp nhận để A đối chiếu; không xóa hàng chờ trước khi ghi nhận kết quả. Đây là kiểm soát xung đột và chống lặp, không dùng đồng hồ chi nhánh để chọn người thắng. |

</details>

Một câu trả lời chưa đạt nếu chỉ nói “đồng bộ thành công” mà không nêu dữ liệu nào, ai được thấy, nguồn nào xác nhận và giao dịch nào không bị thay đổi.

## Câu hỏi tự kiểm tra

1. Vì sao hai chi nhánh có thể giữ hai hồ sơ địa phương của cùng một người mà không coi mọi bản ghi là trùng cần xóa?
2. “Đã chấp nhận tại nguồn chung” khác “đã phân phối tới các đích trong phạm vi” ở bằng chứng nào?
3. Nếu đồng bộ liên hệ đạt mức năm phút, có được cho quyền xem liên chi nhánh tiếp tục dùng chính sách cũ trong năm phút không? Vì sao?
4. Vì sao thay đổi ở hai trường độc lập có thể khác cách xử lý hai đề nghị sửa cùng một trường?
5. Khi gộp hồ sơ đúng người, điều gì vẫn cần kiểm tra nếu hai lịch đã xác nhận nay bị phát hiện chồng nhau?
6. Một bản kết quả đã xuất ra tệp có tự trở thành phiên bản mới khi nguồn điều chỉnh không? BA phải đặc tả thêm điều gì?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Hai mã địa phương phục vụ quản lý và giao dịch của hai cơ sở; chúng cùng liên kết mã toàn mạng nhưng giữ nguồn và lịch sử riêng. Chỉ bản đăng ký thừa được xác minh mới đi theo quy trình xử lý trùng; xóa mọi bản địa phương sẽ làm mất khả năng truy chứng từ gốc.
2. Mốc chấp nhận có quyết định hợp lệ và phiên bản chung mới. Mốc phân phối cần xác nhận tiếp nhận/xử lý phiên bản đó ở từng đích được phép nhận; thông báo gửi thành công chưa chứng minh đích đã áp dụng. Phạm vi đích cũng phải rõ để không đồng nghĩa phát tán cho mọi cơ sở.
3. Không. Mức năm phút trong bài chỉ áp dụng phân phối định danh/liên hệ, không gia hạn quyền. Truy cập mới phải kiểm tra chính sách quyền hiện hành; nếu chưa kiểm tra được thì từ chối liên chi nhánh theo quy ước, vì bản sao cũ có thể bỏ sót hạn chế vừa có hiệu lực.
4. Nếu các trường thực sự độc lập, mỗi đề nghị đủ điều kiện có thể được hợp nhất có kiểm soát sau kiểm tra bản hiện hành. Hai giá trị khác nhau cho cùng trường cùng đòi làm giá trị hiệu lực nên cần nhận diện xung đột/xác minh lại. Không dùng giờ nhận làm tiêu chí đúng sai; sửa trường định danh còn phải kiểm tra ảnh hưởng tới liên kết.
5. Kiểm tra lại quy tắc không chồng giờ, trạng thái, bên chịu trách nhiệm xử lý và quyền xem chi tiết. Không tự hủy một lịch chỉ do đổi ánh xạ; đưa xung đột vào luồng xử lý được giao để tránh làm mất cam kết phục vụ, và chỉ hiển thị phần cần thiết cho người giải quyết.
6. Không. Tệp là ảnh chụp ở thời điểm xuất; sửa nguồn không viết lại tệp đã nhận. BA phải quy định cách nhận biết phiên bản cũ, đánh dấu bị thay thế, thông báo/cấp lại cho các bên đã được phép nhận khi quy trình yêu cầu, kèm lưu vết và kiểm tra quyền; không xóa bản gốc để che lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Liệt kê riêng dữ liệu dùng chung, dữ liệu địa phương và giao dịch/chuyên môn; mỗi nhóm có nguồn chịu trách nhiệm được chỉ định.
- [ ] Tra mã toàn mạng và từng mã chi nhánh đều về đúng người; mã thay thế còn lịch sử và không tạo thêm chủ thể khi chỉ nhận sự kiện liên kết.
- [ ] Ma trận quyền nêu đọc/sửa/xác minh/phê duyệt cùng chi nhánh, mục đích, thời hiệu; kiểm thử từ chối nội dung ngoài quyền ở tìm kiếm, liên kết trực tiếp và bản sao.
- [ ] Kiểm thử thay đổi đã chấp nhận, đích chưa nhận và đích đã xác nhận hiển thị ba kết quả đúng; đo độ trễ từ mốc chấp nhận đến mốc nhận trong phạm vi đã duyệt.
- [ ] Sự kiện nhận lặp không nhân đôi nghiệp vụ; bản cũ đến muộn không làm lùi phiên bản; yêu cầu thử lại giữ định danh để đối chiếu được.
- [ ] Đề nghị ngoại tuyến và hai sửa cùng trường phát hiện khác biệt phiên bản, có người xử lý xung đột và không tự ghi đè dữ liệu hiện hành.
- [ ] Gộp có xác minh/phê duyệt, bảo tồn mã và từng giao dịch; kiểm thử tách nhầm có cả giao dịch phát sinh sau lúc gộp.
- [ ] Xác nhận hai yêu cầu lịch chồng giờ đồng thời không thể chốt cả hai; cảnh báo không tiết lộ loại dịch vụ ngoài quyền và đầu mút tiếp nối được xử lý đúng chính sách thử nghiệm.
- [ ] Hủy `DV-A09` đối chiếu đúng 180.000 đồng hoàn cho người bệnh và 420.000 đồng bảo hiểm chưa thu; trạng thái đã hoàn cần bằng chứng giao dịch hoàn thành tại A.
- [ ] Kết quả điều chỉnh giữ liên kết bản trước/bản hiện hành, lý do/người sửa/người duyệt/thời điểm; quyền đọc không biến thành quyền sửa và tệp xuất cũ có quy trình xử lý.
- [ ] Lỗi phân phối, nghi trùng và sai quyền có đầu mối, thời hạn xử lý theo chính sách, trạng thái chờ và bằng chứng đóng việc; nhật ký chỉ chứa dữ liệu cần thiết trong quyền lưu giữ.

## Tổng kết

Kết quả phân tích tốt là một cơ chế trong đó các chi nhánh nhận diện được cùng một người nhưng không đánh mất ranh giới nghiệp vụ: lịch hẹn vẫn là lịch hẹn, lượt khám vẫn thuộc lần tiếp nhận, chỉ định và kết quả có vòng đời riêng, thuốc và viện phí giữ giao dịch gốc, còn mọi thay đổi liên chi nhánh đều truy được ai làm, vì sao và ai được sử dụng.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chuẩn liên thông để đối chiếu mô hình dữ liệu, không thay thế việc xác định căn cứ pháp lý và chính sách chia sẻ của từng cơ sở. Bài cố định tham chiếu FHIR R4; các quy ước năm phút, không chồng lịch và phân bổ viện phí là dữ liệu thử của bài, không phải yêu cầu do chuẩn quy định.

1. [HL7 FHIR R4 — Patient, mục 8.1.3–8.1.5 và 8.1.9](https://hl7.org/fhir/R4/patient.html). Tra cứu phân biệt mã định danh với mã tài nguyên, hồ sơ phân tán, liên kết và giới hạn của cơ chế gộp; không suy rằng liên kết tự chuyển toàn bộ giao dịch.
2. [IHE IT Infrastructure — Patient Identifier Cross-referencing for mobile (PIXm)](https://profiles.ihe.net/ITI/PIXm/). Tra cứu vai trò quản lý ánh xạ mã người bệnh giữa các miền định danh và giao dịch truy vấn/cập nhật; phù hợp đối chiếu mã toàn mạng với mã chi nhánh.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu cách mô tả nguồn, hoạt động, người tham gia và phiên bản được tạo/sửa; hỗ trợ thiết kế lưu vết thay đổi, không đồng nhất với nhật ký mọi lần truy cập.
4. [HL7 FHIR R4 — Security, mục General Considerations](https://hl7.org/fhir/R4/security.html). Tra cứu sự tách biệt xác thực, quyết định quyền truy cập và nhật ký kiểm toán; FHIR trao đổi dữ liệu không tự thay thế chính sách phân quyền của mạng lưới.
