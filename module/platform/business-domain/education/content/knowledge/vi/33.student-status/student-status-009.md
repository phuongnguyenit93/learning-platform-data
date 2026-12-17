# Thôi học theo nguyện vọng và hoàn tất nghĩa vụ

> **Trọng tâm bài học:** Phân tích thôi học theo nguyện vọng từ tiếp nhận đề nghị đến áp dụng quyết định và đối soát đủ nghĩa vụ của đúng quan hệ học tập. **Nguyên tắc cốt lõi:** Tách ngày quyết định có hiệu lực khỏi ngày hoàn tất nghĩa vụ, đồng thời giữ lịch sử từng lần đăng ký, lần thi và khoản thu/hoàn theo chính sách của cơ sở và phiên bản áp dụng.

## Mục tiêu học tập

- Phân biệt ý định thôi học, hồ sơ đề nghị, quyết định và trạng thái học tập đã có hiệu lực.
- Xác định đúng chương trình, khóa tuyển sinh và quan hệ học tập bị chấm dứt.
- Tách kết quả xử lý thôi học khỏi tình trạng hoàn tất nghĩa vụ.
- Truy vết được tác động đến từng lần đăng ký, lần thi, khoản phải thu và kết quả học tập.
- Mô tả được ngoại lệ, xử lý đồng thời và bằng chứng để đóng hồ sơ.

## 1. Phạm vi nghiệp vụ

Thôi học theo nguyện vọng là việc người học chủ động đề nghị chấm dứt việc học tại một chương trình đào tạo và cơ sở đào tạo xem xét, ban hành kết quả theo thẩm quyền. Đây không đơn thuần là thao tác chuyển một ô trạng thái từ “đang học” sang “thôi học”. Quyết định có thể làm thay đổi quyền đăng ký học phần, dự thi, sử dụng dịch vụ và nghĩa vụ thanh toán, nhưng không làm biến mất lịch sử học tập.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài này tập trung vào phân tích nghiệp vụ xử lý đề nghị thôi học, xác định thời điểm có hiệu lực và đối soát nghĩa vụ giữa đào tạo, tài chính, thư viện cùng các đơn vị liên quan. Các kỹ thuật BA nền tảng không được trình bày lại.

> Các mã cơ sở, thời hạn, số tiền và quy tắc trong ví dụ dưới đây đều là dữ liệu học tập giả định. Chúng không phải quy định chung của các trường. Khi phân tích một cơ sở thực tế, phải dùng đúng văn bản còn hiệu lực, phạm vi áp dụng và phiên bản chính sách của cơ sở đó.

## 2. Xác định đúng đối tượng thôi học

### 2.1. Chấm dứt quan hệ học tập nào?

Một cá nhân có thể đồng thời học hai chương trình, tham gia khóa ngắn hạn hoặc còn sử dụng tài khoản cựu người học. Vì vậy, “sinh viên đã thôi học” là một phát biểu thiếu phạm vi nếu chưa chỉ rõ:

- Cơ sở đào tạo và đơn vị quản lý.
- Chương trình, trình độ, hình thức đào tạo.
- Khóa tuyển sinh và phiên bản chương trình áp dụng.
- Mã quan hệ học tập hoặc hồ sơ sinh viên trong chương trình.
- Ngày quyết định, ngày có hiệu lực và căn cứ xử lý.

Người học thôi chương trình A không nhất thiết thôi chương trình B. Khóa tài khoản dùng chung chỉ vì một quan hệ học tập kết thúc có thể làm người đó mất quyền hợp lệ ở chương trình còn lại.

Cần phân biệt ba mốc:

| Mốc | Ý nghĩa nghiệp vụ | Chưa thể tự suy ra |
|---|---|---|
| Gửi đề nghị | Người học thể hiện nguyện vọng | Đã được chấp thuận hoặc được miễn học phí |
| Ban hành quyết định | Người có thẩm quyền đã ra kết quả | Quyết định đã đến ngày có hiệu lực |
| Quyết định có hiệu lực | Quan hệ học tập thay đổi tại mốc được xác định | Mọi khoản nợ và quyền khiếu nại đã kết thúc |

### 2.2. Không gộp các kết quả học vụ khác nhau

| Trường hợp | Khác với thôi học theo nguyện vọng ở điểm nào? |
|---|---|
| Tạm nghỉ hoặc bảo lưu | Có cơ chế tiếp tục học theo điều kiện và thời hạn của cơ sở |
| Buộc thôi học | Căn cứ và trình tự xử lý khác, không xuất phát từ đề nghị tự nguyện |
| Chuyển trường, chuyển chương trình | Có quy trình tiếp nhận, bàn giao hoặc thay đổi quan hệ học tập riêng |
| Hoàn thành chương trình, tốt nghiệp | Dựa trên việc đáp ứng điều kiện đào tạo và quyết định công nhận |
| Bỏ học, không đăng ký học phần | Là hành vi hoặc tín hiệu cần xử lý; không mặc nhiên là hồ sơ tự nguyện hợp lệ |

Nếu đang có quy trình kỷ luật hoặc xử lý học vụ khác, việc nộp đơn tự nguyện không tự động thay thế quy trình đó. BA cần làm rõ quy tắc ưu tiên, thẩm quyền phối hợp và kết quả nào được ghi nhận, thay vì tự chọn kết quả “thuận tiện” nhất.

## 3. Lập bản đồ chính sách trước khi đặc tả

Không thể đặc tả chính xác bằng các câu như “nghỉ thì hoàn học phí” hoặc “phải hết nợ mới được thôi học”. Cả hai phụ thuộc chính sách cụ thể và có thể chỉ đúng với một nhóm chương trình.

Một bộ căn cứ cho hồ sơ nên xác định tối thiểu:

| Nhóm chính sách | Câu hỏi cần trả lời |
|---|---|
| Quy chế đào tạo | Ai được đề nghị, ai phê duyệt, mốc hiệu lực và điều kiện xử lý là gì? |
| Quy trình hành chính | Hồ sơ, cách xác thực, trường hợp cần bổ sung hoặc đại diện hợp lệ? |
| Học phí và hoàn trả | Mốc nào quyết định nghĩa vụ, hoàn khoản nào, điều kiện và người nhận? |
| Đăng ký học phần | Đơn đang xét có khóa giao dịch mới không, đăng ký hiện hữu được xử lý thế nào? |
| Thi và đánh giá | Lần thi đã diễn ra, chưa diễn ra, phúc khảo đang chờ được xử lý ra sao? |
| Tài sản và dịch vụ | Sách, thiết bị, ký túc xá hoặc dịch vụ khác được xác nhận theo quy trình nào? |
| Hồ sơ và dữ liệu | Cấp bảng điểm, lưu lịch sử, thu hồi quyền truy cập và lưu bằng chứng thế nào? |
| Hỗ trợ tài chính | Học bổng, tài trợ hoặc hợp đồng đào tạo có nghĩa vụ đối soát riêng không? |

Mỗi quy tắc cần gắn với mã văn bản, phiên bản, đơn vị ban hành, khoảng hiệu lực và đối tượng áp dụng. Phải làm rõ **mốc chọn phiên bản**: ngày nhập học, ngày đăng ký, ngày nhận đơn, ngày quyết định hay mốc khác. Không tự dùng phiên bản mới nhất cho mọi hồ sơ.

Chương trình áp dụng cho khóa giúp xác định bối cảnh học vụ và lịch sử tín chỉ; nó không thay thế chính sách học phí hoặc quy trình thôi học. Một hồ sơ có thể đồng thời viện dẫn nhiều chính sách với tiêu chí lựa chọn khác nhau.

Nếu có điều khoản chuyển tiếp hoặc trường hợp ngoại lệ, lưu cả căn cứ ngoại lệ, người phê duyệt và phạm vi được phép thay đổi. Không biến một lần cho phép đặc biệt thành quy tắc mặc định.

## 4. Hai vòng đời phải được quản lý riêng

### 4.1. Vòng đời hồ sơ đề nghị

Một mô hình tham khảo:

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã gửi"]
    B --> C["Đang kiểm tra"]
    C -->|Thiếu hồ sơ| D["Chờ bổ sung"]
    D -->|Đã bổ sung| C
    C -->|Không đạt điều kiện| E["Không chấp thuận"]
    C -->|Đủ điều kiện trình| F["Chờ phê duyệt"]
    F -->|Được phê duyệt| G["Đã ban hành"]
    G -->|Đến mốc hiệu lực| H["Đã có hiệu lực"]
```

Rút đề nghị chỉ được thực hiện ở các trạng thái mà chính sách cho phép. Khi đã có quyết định, việc người học đổi ý không nên được xử lý bằng cách xóa đơn hoặc đổi ngược trạng thái tùy ý. Có thể cần một hồ sơ điều chỉnh, hủy quyết định hoặc tiếp nhận học lại với thẩm quyền riêng.

Đối với quyết định có ngày hiệu lực trong tương lai, hệ thống phải biết:

- Trước ngày đó người học còn được làm gì.
- Giao dịch nào bị chặn ngay từ khi đơn được tiếp nhận.
- Ai hoặc sự kiện nào kích hoạt thay đổi trạng thái vào ngày hiệu lực.
- Cách xử lý nếu quyết định được sửa trước ngày hiệu lực.

### 4.2. Vòng đời nghĩa vụ

```mermaid
flowchart TD
    A["Chưa đối soát"] --> B["Đang đối soát"]
    B -->|Có khoản hoặc tài sản chưa xử lý| C["Còn nghĩa vụ"]
    C -->|Có kết quả xử lý mới| B
    B -->|Thiếu bằng chứng từ đơn vị| D["Chờ xác nhận"]
    D -->|Nhận xác nhận| B
    B -->|Đủ mọi xác nhận bắt buộc| E["Đã hoàn tất"]
    E -->|Phát hiện chênh lệch hợp lệ| F["Đối soát bổ sung có liên kết"]
    F --> B
```

Hai vòng đời không nhất thiết kết thúc cùng lúc. Tùy cơ sở:

- Việc hoàn tất một số nghĩa vụ có thể là điều kiện để trình phê duyệt.
- Hoặc quyết định thôi học có thể có hiệu lực trước, còn khoản phải thu tiếp tục được theo dõi.
- Một số tài liệu hoặc dịch vụ có thể có điều kiện cấp riêng. Không suy từ “còn nợ” thành quyền giữ mọi tài liệu của người học.

Ví dụ, “đã thôi học, còn phải thu 2 triệu đồng” là trạng thái hợp lệ nếu chính sách cho phép. Ngược lại, “đã hoàn tất nghĩa vụ” không chứng minh người học đã được chấp thuận thôi học.

### 4.3. Đóng hồ sơ không có nghĩa xóa lịch sử

Đóng hồ sơ là xác nhận đã xử lý đủ các hạng mục thuộc phạm vi, có bằng chứng và người chịu trách nhiệm. Đó không phải lệnh xóa điểm, xóa hóa đơn, xóa lần đăng ký hay xóa danh tính.

Nếu sau khi đóng có phát sinh điều chỉnh hợp lệ, hệ thống cần mở việc đối soát bổ sung hoặc hồ sơ điều chỉnh có liên kết. Không sửa âm thầm bản xác nhận cũ khiến người kiểm tra không biết nó đúng ở thời điểm nào.

## 5. Luồng nghiệp vụ từ tiếp nhận đến hoàn tất

### Bước 1. Tiếp nhận và xác thực đề nghị

Xác nhận đúng người học hoặc người đại diện được phép, đúng quan hệ học tập và hình thức nộp hợp lệ. Ghi nhận lý do theo mức cần thiết; không thu thập tài liệu riêng tư vượt quá mục đích xử lý.

Hồ sơ ban đầu cần thể hiện:

- Người đề nghị và thời điểm gửi.
- Chương trình, khóa, quan hệ học tập muốn kết thúc.
- Ngày đề nghị có hiệu lực, nếu chính sách cho phép người học đề xuất.
- Tài liệu kèm theo, phiên bản biểu mẫu và kênh liên lạc.
- Các thông tin người học đã được thông báo về hậu quả học vụ, tài chính.

Một lần bấm gửi lặp lại không nên tạo hai hồ sơ hoạt động cho cùng một nguyện vọng. Nếu cho phép hồ sơ bổ sung hoặc nộp lại, phải liên kết với hồ sơ trước để tránh hai quyết định mâu thuẫn.

### Bước 2. Kiểm tra điều kiện và chốt phạm vi tác động

Phòng đào tạo xác định quy trình này có phù hợp không, có hồ sơ thay đổi trạng thái khác đang xử lý không và cần đơn vị nào xác nhận.

Danh sách tác động phải được lập theo từng bản ghi nghiệp vụ, không chỉ tổng số:

- Lần đăng ký đang hiệu lực trong từng lớp học phần.
- Vị trí trong danh sách chờ và các đề nghị nhận suất chưa hết hạn.
- Lịch học, lịch thi và từng lần thi liên quan.
- Điểm chưa công bố, phúc khảo hoặc thủ tục điều chỉnh còn mở.
- Các khoản phải thu, đã thu, có thể hoàn và giao dịch chờ đối soát.
- Sách, thiết bị, hợp đồng hoặc dịch vụ cần thanh lý.

Danh sách ban đầu là ảnh chụp tại thời điểm kiểm tra. Trước khi phê duyệt hoặc áp dụng hiệu lực vẫn cần kiểm tra thay đổi phát sinh, theo quy tắc của cơ sở.

### Bước 3. Đối soát theo đơn vị chịu trách nhiệm

Đào tạo không nên tự xác nhận thay cho thư viện hoặc tài chính chỉ vì “không thấy dữ liệu”. Cần phân biệt:

- **Không có nghĩa vụ:** đã kiểm tra và có kết quả.
- **Chưa có phản hồi:** chưa đủ bằng chứng để kết luận.
- **Không thuộc phạm vi:** đơn vị hoặc dịch vụ đó không áp dụng cho hồ sơ.
- **Có chênh lệch:** cần xác minh trước khi xác nhận.

Mỗi đơn vị trả về kết quả, phạm vi kiểm tra, thời điểm, người xác nhận và chứng từ liên quan. Một trạng thái chung “đã ký” không giải thích được người đó đã xác nhận điều gì.

Nếu hệ thống bên ngoài tạm ngừng, đưa hạng mục vào chờ xác nhận hoặc xử lý thủ công có bằng chứng. Không tự chuyển thành “không nợ” chỉ để hoàn thành luồng.

### Bước 4. Phê duyệt và ban hành quyết định

Người có thẩm quyền quyết định theo phiên bản chính sách đã xác định. Hồ sơ phải tách được người kiểm tra, người đề xuất và người phê duyệt khi quy trình yêu cầu.

Quyết định cần thể hiện đúng đối tượng, phạm vi, căn cứ, ngày hiệu lực và các việc tiếp tục phải xử lý. Nếu không chấp thuận, ghi rõ lý do và hướng xử lý tiếp theo theo quy định, không biến lỗi kỹ thuật hoặc thiếu phản hồi thành quyết định từ chối nghiệp vụ.

### Bước 5. Áp dụng hiệu lực và xử lý các phụ thuộc

Tại mốc có hiệu lực, hệ thống thực hiện thay đổi trạng thái học tập và các tác động đã được duyệt. Mỗi tác động có kết quả riêng để có thể đối soát:

1. Chấm dứt quyền đăng ký thuộc quan hệ học tập tương ứng.
2. Kết thúc hoặc điều chỉnh từng lần đăng ký theo chính sách.
3. Loại khỏi danh sách chờ, hủy đề nghị nhận suất không còn hợp lệ.
4. Xử lý quyền dự thi, kết quả đang chờ và lịch liên quan.
5. Ghi nhận điều chỉnh tài chính hoặc tạo công việc cần người phụ trách.
6. Thu hồi quyền dịch vụ theo phạm vi, không vô hiệu hóa quyền hợp lệ của chương trình khác.

Không thông báo “đã hoàn tất toàn bộ” khi mới ghi nhận xong trạng thái ở hệ thống đào tạo, còn tài chính hoặc thư viện chưa xử lý.

### Bước 6. Hoàn tất nghĩa vụ và trả kết quả

Đối soát số liệu cuối, xác nhận đã xử lý các hạng mục cần thiết, cấp kết quả đúng phạm vi và lưu bằng chứng thông báo.

Nếu còn khoản phải thu sau khi quyết định có hiệu lực, hồ sơ phải hiển thị rõ đơn vị xử lý và bước tiếp theo. Không để việc thu hồi nghĩa vụ trở thành một trạng thái học tập giả như “đang học” để tiếp tục phát sinh học phí không có căn cứ.

## 6. Xử lý đăng ký học phần, lịch và thi

### 6.1. Không dùng “học phần” thay cho mọi đối tượng

| Đối tượng | Cách hiểu | Tác động khi thôi học |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình | Không xóa khỏi danh mục chương trình |
| Lớp học phần | Lần tổ chức giảng dạy một học phần, có lịch và sức chứa | Có thể được giải phóng suất, nhưng lớp vẫn tồn tại |
| Kỳ học | Khoảng tổ chức học tập | Không kết thúc kỳ của toàn trường vì một người thôi học |
| Lần đăng ký | Quan hệ cụ thể giữa người học và lớp học phần | Xử lý riêng trạng thái, mốc dừng và nghĩa vụ liên quan |
| Lần thi | Một lần tham gia hoặc được xếp đánh giá | Phân biệt đã thi, chưa thi, hủy quyền thi và kết quả chờ |

Người học có thể học lại cùng một học phần ở hai kỳ. Thôi học ở kỳ hiện tại không được làm mất lần đăng ký đã hoàn thành ở kỳ trước. Mỗi lần thi cũng cần gắn đúng lần đăng ký và loại đánh giá, không cập nhật theo mã học phần một cách hàng loạt.

### 6.2. Giải phóng suất và tranh suất cuối

Giả sử lớp CSDL-02 có sức chứa 40, đang đủ 40 người. Một sinh viên trong lớp có quyết định thôi học sắp có hiệu lực.

BA cần xác định suất được giải phóng khi nào: lúc gửi đơn, lúc phê duyệt hay khi lần đăng ký kết thúc có hiệu lực. Không tự cộng thêm một suất ngay khi tiếp nhận đơn vì quyết định có thể chưa được chấp thuận.

Khi suất thực sự được giải phóng:

- Ghi nhận đúng một lần giảm số đăng ký đang chiếm chỗ.
- Cấp suất theo cơ chế danh sách chờ của kỳ, không mặc nhiên mở cho người bấm nhanh nhất.
- Nếu có thời hạn giữ suất cho người chờ, phân biệt suất đang giữ và suất đã xác nhận.
- Kiểm tra lại điều kiện tiên quyết, trùng lịch, giới hạn tín chỉ và trạng thái học tập của người nhận suất.
- Nếu hai người cùng nhận suất cuối, chỉ một giao dịch được xác nhận hợp lệ; người còn lại nhận kết quả rõ ràng.

Việc một người rời lớp không cho phép người ở danh sách chờ bỏ qua điều kiện của chương trình áp dụng cho khóa mình. Người đang chờ nhưng cũng đã thôi học không được nhận suất chỉ vì đứng đầu danh sách.

### 6.3. Lịch học và thi không tự biến mất khỏi lịch sử

Dừng đăng ký tương lai có thể làm người học không còn xuất hiện trong danh sách tham dự. Tuy nhiên, dữ liệu chuyên cần hoặc lần thi đã xảy ra cần được giữ theo chính sách lưu trữ.

Cần đặc tả riêng:

- Lần thi trước ngày hiệu lực, đang chờ chấm điểm.
- Lần thi sau ngày hiệu lực, chưa tổ chức.
- Thi lại, thi bổ sung hoặc đánh giá đang có quyết định riêng.
- Phúc khảo đã nộp trước khi thôi học.

Không tự ghi “vắng thi” cho người đã không còn quyền hoặc nghĩa vụ dự thi nếu quy tắc yêu cầu một mã kết quả khác. Tương tự, thôi học không tự động làm mất quyền xử lý phúc khảo đã được cơ sở tiếp nhận. Quyền và thời hạn cụ thể phải được xác nhận bằng chính sách áp dụng.

### 6.4. Bảo toàn kết quả và công nhận tín chỉ

Bảng điểm nên phản ánh đúng các kết quả được công nhận, kể cả kết quả điều chỉnh hợp lệ sau ngày thôi học. Phải truy vết được điểm cũ, điểm mới, căn cứ và người phê duyệt.

Thôi học không đồng nghĩa với:

- Xóa mọi tín chỉ đã tích lũy.
- Chuyển mọi đăng ký hiện tại thành điểm không đạt.
- Tự động bảo lưu tất cả tín chỉ vô thời hạn.
- Cam kết cơ sở khác sẽ công nhận các tín chỉ đó.

Nếu người học quay lại hoặc học chương trình khác, việc công nhận tín chỉ là một quyết định riêng, dựa trên chương trình áp dụng cho khóa tiếp nhận, chuẩn đầu ra, nội dung học phần và chính sách công nhận tại thời điểm phù hợp. Không chỉ khôi phục trạng thái “đang học” để bỏ qua quy trình này.

## 7. Hoàn tất nghĩa vụ tài chính và tài sản

### 7.1. Đối soát theo sổ chi tiết, không chỉ số dư tổng

Một số dư bằng không có thể được tạo bởi hai khoản bù trừ chưa được phép. Ví dụ, còn nợ học phí và có khoản đặt cọc được hoàn không có nghĩa hệ thống được tự khấu trừ giữa hai quỹ hoặc hai người thụ hưởng.

Mỗi khoản cần có:

- Loại nghĩa vụ, kỳ và lần đăng ký liên quan nếu có.
- Số phải thu, số đã thu, điều chỉnh đã duyệt.
- Khoản đủ điều kiện hoàn và khoản đã thực hoàn.
- Đồng tiền, người nộp, người được hoàn, đơn vị chịu trách nhiệm.
- Mã chứng từ và tình trạng giao dịch chờ.

Công thức đối soát chỉ có ý nghĩa khi quy ước dấu rõ ràng. Có thể mô tả:

```text
Phải thu còn lại = Phải thu đã xác lập + Điều chỉnh tăng
                 - Điều chỉnh giảm đã duyệt - Khoản thu đã phân bổ

Phải hoàn còn lại = Khoản hoàn đã duyệt - Khoản hoàn đã thực hiện
```

Khoản hoàn đã duyệt nhưng chưa chuyển tiền không phải “đã hoàn”. Khoản thu đang chờ ngân hàng xác nhận cũng không nên được coi là đã phân bổ chắc chắn.

### 7.2. Thời điểm quyết định mức phí

Cần phân biệt ngày gửi đơn, ngày tiếp nhận hợp lệ, ngày rút đăng ký và ngày quyết định có hiệu lực. Cơ sở có thể quy định một mốc để tính phí và một mốc khác để kết thúc quyền học.

Đặc tả phải trả lời được:

- Rút đăng ký trước hoặc sau hạn được giảm bao nhiêu, nếu có?
- Thôi học có làm phát sinh cách tính khác với rút riêng một lớp không?
- Lớp đã học hoặc đã thi có được hoàn không?
- Hồ sơ bổ sung chậm có giữ mốc tiếp nhận ban đầu không?
- Quyết định có hiệu lực lùi ngày được xử lý và phê duyệt như thế nào?

Không dùng thời điểm nhân viên nhập dữ liệu thay cho mốc nghiệp vụ một cách ngầm định.

### 7.3. Nghĩa vụ không phải tiền

Thư viện có thể cần nhận lại sách; phòng thiết bị cần kiểm tra tài sản; ký túc xá có thủ tục bàn giao riêng. “Đã trả” cần gắn với mã tài sản, tình trạng bàn giao và xác nhận, không chỉ lời khai của người học.

Một tài sản đang tranh chấp hoặc chưa đánh giá hư hỏng không thể được ghi là đã hoàn tất bằng cách nhập số tiền 0. Ngược lại, nếu hạng mục không áp dụng thì phải có kết quả “không áp dụng”, không bắt người học xin xác nhận từ một dịch vụ chưa từng sử dụng nếu quy trình không yêu cầu.

## 8. Sản phẩm mẫu: một quyết định, nhiều kết quả cần đối soát

### 8.1. Dữ kiện giả định

Cơ sở **EDU-A** quản lý chương trình CNTT, khóa **K24**, chương trình áp dụng **CT-CNTT-K24-v1**. Sinh viên **SV24018** chỉ đề nghị thôi học chương trình này.

Bộ quy tắc dùng trong tình huống:

| Chính sách | Quy tắc giả định áp dụng |
|---|---|
| EDU-A/HV/2026-v2 | Ngày 12/11/2026 tiếp nhận đơn hợp lệ; quyết định ban hành ngày 16/11, hiệu lực từ đầu ngày 20/11/2026 theo giờ của cơ sở |
| EDU-A/HV/2026-v2 | Từ lúc tiếp nhận hợp lệ: chặn đăng ký mới; các lần đăng ký hiện hữu chỉ kết thúc tại ngày hiệu lực |
| EDU-A/HV/2026-v2 | Có thể ban hành quyết định khi còn nghĩa vụ; chỉ đóng hồ sơ hoàn tất khi đối soát đủ |
| EDU-A/HP/2026-v3 | Học phí lớp CSDL-02 là 3.000.000 đồng, đã nộp đủ; trong trường hợp này được hoàn 50% vì mốc nhận đơn 12/11 không muộn hơn hạn 15/11 |
| EDU-A/HP/2026-v3 | Một khoản học phí cũ còn phải thu 2.000.000 đồng; không được tự bù trừ với khoản hoàn của lớp CSDL-02 |
| EDU-A/THI/2026-v1 | Lần thi đã dự và phúc khảo hợp lệ tiếp tục được xử lý sau ngày thôi học; lần thi chưa tổ chức sau ngày hiệu lực không còn quyền tham gia |
| EDU-A/DK/2026-v2 | Suất chỉ giải phóng khi lần đăng ký kết thúc; người đứng đầu danh sách chờ được kiểm tra lại trước khi giữ suất |

Các dữ kiện khác:

- CSDL-02 thuộc kỳ **2026-HK1**, sức chứa 40 và đang có 40 đăng ký chiếm chỗ, gồm SV24018.
- Sinh viên đang giữ vị trí số 3 trong danh sách chờ lớp MMT-01.
- Một lần đăng ký học lại học phần Toán rời rạc đã có lần thi ngày 10/11 và đang chờ kết quả phúc khảo hợp lệ.
- CSDL-02 có lần thi dự kiến ngày 25/11, chưa tổ chức.
- Thư viện có một sách chưa trả; trả ngày 21/11 và được xác nhận cùng ngày, không có khoản bồi hoàn.
- SV24018 nộp đủ khoản nợ cũ ngày 22/11; tài chính xác nhận đã phân bổ trong ngày.
- Khoản hoàn được duyệt 1.500.000 đồng và chuyển thành công ngày 24/11.
- Kết quả phúc khảo hoàn tất ngày 26/11. Trong ví dụ này, chính sách yêu cầu hoàn tất cả hạng mục học vụ đang mở trước khi đóng hồ sơ.

Không có dữ kiện về số điểm trước và sau phúc khảo, nên không được tự điền một kết quả điểm cụ thể.

### 8.2. Kết quả cần rút ra

**Ngày 12/11:** hồ sơ được tiếp nhận, chặn đăng ký mới theo chính sách đã nêu. Chưa giải phóng suất CSDL-02 và chưa kết luận quan hệ học tập đã chấm dứt.

**Ngày 16/11:** quyết định được ban hành nhưng ngày hiệu lực chưa đến. Việc còn nợ 2.000.000 đồng không ngăn ban hành trong tình huống này; đó là quy tắc riêng của EDU-A, không phải mặc định cho các cơ sở khác.

**Đầu ngày 20/11:**

- Quan hệ học tập CNTT K24 chuyển sang thôi học có hiệu lực.
- Lần đăng ký CSDL-02 kết thúc theo quyết định, làm giảm số đăng ký chiếm chỗ từ 40 xuống 39 trước giao dịch nhận suất tiếp theo.
- Vị trí chờ MMT-01 của SV24018 bị kết thúc.
- Lần thi CSDL-02 ngày 25/11 được xử lý theo mã trạng thái không còn quyền dự thi của cơ sở; không tự quy thành điểm 0 hoặc vắng thi.
- Hồ sơ phúc khảo lần thi ngày 10/11 tiếp tục được xử lý.
- Nghĩa vụ chưa hoàn tất: còn khoản phải thu, sách chưa trả, khoản hoàn chưa thực hiện và hạng mục phúc khảo còn mở.

Người đứng đầu danh sách chờ CSDL-02 không được xác nhận chỉ vì hiện có một suất. Hệ thống phải kiểm tra theo chương trình của khóa người đó: đã đạt tiên quyết chưa, có trùng lịch lớp hoặc thi không, còn quyền đăng ký không. Nếu người đó không đủ điều kiện, xử lý thứ tự tiếp theo theo chính sách danh sách chờ.

**Tài chính:** khoản hoàn = 3.000.000 × 50% = **1.500.000 đồng**. Vì không cho bù trừ, không được hiển thị nghĩa vụ duy nhất là “nợ ròng 500.000 đồng”. Trước ngày 22/11, phải thể hiện riêng phải thu 2.000.000 đồng và phải hoàn 1.500.000 đồng.

**Ngày 24/11:** tài chính đã hoàn thành cả thu và hoàn; thư viện đã xác nhận trả sách. Tuy nhiên, hồ sơ tổng thể vẫn chờ phúc khảo theo điều kiện đóng đã cho.

**Sau khi có xác nhận ngày 26/11:** cập nhật kết quả phúc khảo đúng lần thi và lịch sử điểm, kiểm tra không có hạng mục mở khác rồi mới đóng hồ sơ hoàn tất nghĩa vụ. Không đổi ngày thôi học từ 20/11 thành 26/11.

### 8.3. Điều gì sẽ thay đổi nếu chính sách khác?

Nếu EDU-A yêu cầu tất toán trước khi trình duyệt, luồng trên phải thay đổi ở bước phê duyệt. Nếu mốc tính hoàn là ngày có hiệu lực thay vì ngày nhận đơn, không thể dùng phép tính hoàn trên mà chưa kiểm tra lại điều kiện.

Đây là lý do ví dụ luôn kèm mã chính sách, phiên bản và dữ kiện. Không lấy kết quả từ một trường hợp làm quy tắc cho toàn bộ module giáo dục.

### 8.4. Phiếu kết quả đầu-cuối và tiêu chí chấp nhận

**Phiếu chốt sau xác nhận ngày 26/11/2026**, phạm vi EDU-A / SV24018 / CNTT / K24 / CT-CNTT-K24-v1:

| Hạng mục | Kết quả phải ghi nhận | Bằng chứng cần liên kết |
|---|---|---|
| Đề nghị và quyết định | Tiếp nhận hợp lệ 12/11; ban hành 16/11; hiệu lực đầu ngày 20/11, không đổi thành ngày đóng hồ sơ | Đơn hợp lệ, quyết định có thẩm quyền, EDU-A/HV/2026-v2 |
| Quan hệ học tập | Đã thôi học chương trình CNTT K24 từ 20/11 | Mã quan hệ học tập và lịch sử hiệu lực |
| CSDL-02 / 2026-HK1 | Lần đăng ký của SV24018 đã kết thúc, giải phóng đúng một suất; lớp và học phần vẫn tồn tại | Mã lần đăng ký, mốc kết thúc, kết quả xử lý theo quyết định |
| Danh sách chờ | Vị trí số 3 của SV24018 tại MMT-01 đã kết thúc; việc cấp suất CSDL-02 cho người khác theo dõi riêng | Bản ghi vị trí chờ và kết quả kiểm tra người nhận suất |
| Thi và phúc khảo | Không còn quyền dự lần thi CSDL-02 ngày 25/11; phúc khảo lần thi Toán rời rạc ngày 10/11 đã hoàn tất ngày 26/11 | Mã từng lần thi, hồ sơ phúc khảo, kết quả được duyệt; không tự điền điểm |
| Thu và hoàn | Thu đủ nợ cũ 2.000.000 đồng, phân bổ 22/11; hoàn riêng 1.500.000 đồng thành công 24/11; hai nghĩa vụ còn lại đều bằng 0 | Chứng từ thu, phân bổ, phê duyệt hoàn và giao dịch hoàn thành công |
| Tài sản | Sách đã trả và được thư viện xác nhận 21/11, không có bồi hoàn | Mã sách, biên nhận trả, người xác nhận |
| Đóng hồ sơ | Đủ xác nhận bắt buộc sau phúc khảo 26/11; lưu thời điểm chốt thực tế và người chốt | Danh mục đối soát cuối cùng, phiên bản kết quả và bằng chứng trả kết quả |

Phiếu này là đầu ra nghiệp vụ cần đạt, không thay thế chứng từ thực tế. Các mã bản ghi, người ký và giờ chốt chưa có trong dữ kiện phải lấy từ hồ sơ có thật, không tự tạo để làm đẹp phiếu. Ngày 26/11 là ngày đủ điều kiện đóng theo dữ kiện; dấu thời gian đóng chỉ được ghi khi thao tác chốt thực sự hoàn thành.

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả chấp nhận |
|---|---|---|---|
| AC01 | Hồ sơ SV24018 hợp lệ và chính sách HV/2026-v2 được chọn | Tiếp nhận ngày 12/11 | Chặn đăng ký mới đúng phạm vi; chưa kết thúc lần đăng ký CSDL-02 |
| AC02 | Quyết định đã ban hành ngày 16/11; lớp còn 40 đăng ký chiếm chỗ | Đầu ngày 20/11 áp dụng hiệu lực | Quan hệ CNTT K24 thôi học; đúng một lần đăng ký kết thúc, còn 39 chỗ bị chiếm trước cấp suất tiếp theo |
| AC03 | Còn nợ 2.000.000 đồng và có hoàn được duyệt 1.500.000 đồng; HP/2026-v3 cấm tự bù trừ | Đối soát trước ngày 22/11 | Giữ hai nghĩa vụ riêng, không thay bằng một khoản nợ 500.000 đồng |
| AC04 | Cùng tác động kết thúc đăng ký đã thành công | Nhận lại cùng tác động của quyết định | Không giảm số chiếm chỗ lần hai và không tạo khoản hoàn lặp |
| AC05 | Thu, hoàn và sách đã xong nhưng phúc khảo còn mở | Yêu cầu đóng ngày 24/11 | Chưa đóng, chỉ rõ hạng mục khảo thí đang chờ; ngày thôi học vẫn là 20/11 |
| AC06 | Đã nhận kết quả phúc khảo hợp lệ ngày 26/11, không còn hạng mục bắt buộc mở | Đối soát cuối và chốt | Cập nhật đúng lần thi, giữ lịch sử điểm; chốt nghĩa vụ với bằng chứng, không sửa ngày hiệu lực |

### 8.5. Vì sao thiết kế như vậy?

1. **Tách trạng thái học tập và đối soát:** Cho phép mô tả đúng khoảng 20–26/11: đã thôi học nhưng còn việc phải hoàn tất. Nếu gộp, hệ thống sẽ hoặc chấm dứt quyền học muộn, hoặc báo hoàn tất sớm.
2. **Giữ mốc hiệu lực độc lập mốc ghi nhận:** Bảo đảm suất chỉ giải phóng đầu ngày 20/11, còn hạn hoàn phí xét theo ngày 12/11 của chính sách riêng. Ngày đóng 26/11 không làm thay đổi hai kết quả đó.
3. **Định danh tác động theo từng bản ghi:** Liên kết quyết định với đúng lần đăng ký và lần thi giúp chống xử lý lặp mà không xóa lần học lại cũ. Tài chính vẫn đối chiếu từng khoản thu/hoàn riêng.
4. **Không giả định đủ điều kiện cho người chờ:** Suất trống là điều kiện về sức chứa, không phải kết luận về tiên quyết và lịch. Nếu người đầu hàng chờ không đạt, ghi lý do và xử lý theo EDU-A/DK/2026-v2 trước khi xét tiếp, tránh tranh cùng suất cuối.

## 9. Dữ liệu, trách nhiệm và dấu vết cần lưu

Không cần ép mọi dữ liệu vào một bản ghi “thôi học”. Có thể phân chia trách nhiệm như sau:

| Nhóm bản ghi | Dữ kiện cần lưu | Đơn vị chịu trách nhiệm nghiệp vụ |
|---|---|---|
| Hồ sơ đề nghị | Người gửi, quan hệ học tập, nội dung, thời điểm, tài liệu, lịch sử bổ sung | Đơn vị tiếp nhận |
| Quyết định | Số, căn cứ, người ký, ngày ban hành, mốc hiệu lực, bản điều chỉnh | Người có thẩm quyền và đào tạo |
| Quan hệ học tập | Chương trình, khóa, chương trình áp dụng, trạng thái và khoảng hiệu lực | Đào tạo |
| Tác động đăng ký | Mã lần đăng ký, trạng thái trước/sau, mốc tác động, liên kết quyết định | Bộ phận đăng ký |
| Tác động đánh giá | Mã lần thi, quyền thi, phúc khảo, kết quả và căn cứ điều chỉnh | Khảo thí/đào tạo |
| Hạng mục nghĩa vụ | Loại, đơn vị xác nhận, kết quả, số tiền/tài sản, bằng chứng, thời điểm | Đơn vị quản lý nghĩa vụ |
| Đóng hồ sơ | Danh sách hạng mục được chốt, người xác nhận, thời điểm, phiên bản kết quả | Đơn vị đầu mối |

Nên lưu riêng **thời điểm hiệu lực nghiệp vụ** và **thời điểm hệ thống ghi nhận**. Nếu quyết định được nhập chậm, hai mốc có thể khác nhau và cần giải trình.

Mỗi thay đổi quan trọng cần trả lời: ai làm, dựa trên căn cứ gì, đối tượng nào bị tác động, trước đó là gì và kết quả sau đó là gì. Lưu cả mã hồ sơ, mã quyết định, mã lần đăng ký và mã lần thi để không phải suy liên kết từ tên học phần.

Thông tin lý do thôi học hoặc tài liệu cá nhân chỉ được cung cấp cho vai trò cần dùng. Người xử lý sách không nhất thiết cần đọc lý do sức khỏe hoặc hoàn cảnh gia đình. Thông báo kết quả cũng phải gửi đúng người nhận và kênh được phép.

## 10. Ngoại lệ và xử lý đồng thời

### 10.1. Rút đề nghị và thay đổi quyết định

Nếu người học rút đơn trước phê duyệt, kiểm tra quy tắc mở lại quyền đăng ký và các giao dịch phát sinh. Không mặc nhiên cấp lại đúng suất cũ nếu suất đã bị xử lý sai hoặc đã có quyết định khác.

Nếu quyết định đã có hiệu lực, cần quy trình điều chỉnh có thẩm quyền. Không “undo” hàng loạt để phục hồi đăng ký khi lớp đã đủ chỗ hoặc kỳ đã kết thúc. Mọi việc tiếp nhận học lại phải xem xét điều kiện, chương trình và giới hạn hiện hành.

### 10.2. Đăng ký mới đúng lúc thay đổi trạng thái

Một giao dịch đăng ký có thể bắt đầu trước mốc bị chặn nhưng hoàn tất sau đó. Quy tắc cần nêu rõ điểm kiểm tra quyết định cho phép hoặc từ chối. Không chỉ kiểm tra ở lúc người học mở màn hình.

Tương tự, hệ thống phải kiểm soát đăng ký do nhân viên nhập hộ hoặc do tiến trình lấy người từ danh sách chờ. Chỉ chặn giao diện sinh viên vẫn có thể tạo đăng ký sai từ kênh khác.

### 10.3. Xử lý lặp và thực hiện dở dang

Thông điệp áp dụng quyết định hoặc thao tác xác nhận có thể được gửi lại. Hệ thống cần nhận biết cùng một tác động để không:

- Giải phóng cùng một suất hai lần.
- Hoàn tiền hai lần.
- Tạo hai lần hủy cho cùng một đăng ký.
- Gửi các kết quả mâu thuẫn cho người học.

Nếu cập nhật đào tạo thành công nhưng tài chính chưa nhận được, giữ kết quả đã hoàn tất và công việc còn chờ có thể theo dõi. Không đổi ngược trạng thái học tập chỉ vì tích hợp tài chính lỗi, trừ khi có quy trình nghiệp vụ cho phép và quyết định hợp lệ.

### 10.4. Phát sinh điều chỉnh sau xác nhận

Ví dụ thư viện xác nhận xong nhưng sau đó phát hiện ghi nhận nhầm người trả sách. Cần kiểm tra và mở hạng mục điều chỉnh liên kết với xác nhận cũ; không sửa lịch sử để tạo cảm giác hạng mục chưa từng được xác nhận.

Hồ sơ có thể cần đối soát bổ sung mà quyết định thôi học vẫn giữ nguyên. Việc điều chỉnh nghĩa vụ không tự động làm sống lại quan hệ học tập.

## 11. Bộ kiểm chứng nghiệp vụ đề xuất

Các kiểm chứng dưới đây nhằm rà soát đặc tả, không thay cho việc phê duyệt chính sách của cơ sở.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Một cá nhân học hai chương trình, chỉ xin thôi một | Chỉ quan hệ được chỉ định bị chấm dứt; quyền chương trình còn lại không bị khóa nhầm |
| Gửi đơn nhưng chưa được chấp thuận | Không tự chuyển trạng thái có hiệu lực; quyền tạm chặn phải đúng chính sách |
| Quyết định có ngày hiệu lực tương lai | Áp dụng đúng mốc, không giải phóng suất sớm |
| Còn nợ nhưng chính sách cho phép ban hành | Quyết định và trạng thái nghĩa vụ được theo dõi riêng |
| Khoản hoàn chờ chuyển tiền | Chưa đánh dấu đã hoàn, có chứng từ và trạng thái chờ rõ ràng |
| Có nợ và khoản hoàn nhưng cấm bù trừ | Hiển thị hai nghĩa vụ riêng, không chỉ số dư ròng |
| Hai giao dịch cùng tranh suất cuối vừa giải phóng | Không vượt sức chứa; có một kết quả xác nhận hợp lệ |
| Người đầu danh sách chờ chưa đạt tiên quyết hoặc bị trùng lịch | Không cấp suất bỏ qua kiểm tra theo chương trình áp dụng cho khóa |
| Có lần học lại và lần thi cũ | Chỉ tác động đúng lần đăng ký/lần thi, không xóa lịch sử cùng mã học phần |
| Có phúc khảo đã tiếp nhận | Xử lý theo chính sách và cập nhật đúng kết quả, dù người học đã thôi học |
| Cùng quyết định được xử lý lại | Không lặp hoàn tiền, giải phóng suất hoặc kết thúc đăng ký |
| Một đơn vị chưa phản hồi | Không coi là không có nghĩa vụ; không đóng sai hồ sơ |
| Điều chỉnh quyết định đã hiệu lực | Có hồ sơ và thẩm quyền, không sửa trực tiếp để xóa dấu vết |
| Người học trở lại sau một thời gian | Không tự phục hồi quyền và tín chỉ; có quy trình tiếp nhận, công nhận riêng |
| Hồ sơ đi qua thời điểm thay đổi chính sách | Chọn đúng phiên bản và điều khoản chuyển tiếp, giải thích được kết quả |

Một số điều kiện bất biến hữu ích:

1. Mọi trạng thái thôi học có hiệu lực đều truy về được căn cứ hợp lệ và đúng quan hệ học tập.
2. Một lần đăng ký chỉ giải phóng suất chiếm chỗ một lần.
3. Không đánh dấu hoàn tất nghĩa vụ khi còn hạng mục bắt buộc chưa được xác nhận.
4. Từng khoản thu, điều chỉnh và hoàn đều có bằng chứng, không bị xóa vì thay đổi trạng thái học tập.
5. Việc kết thúc quan hệ học tập không làm mất lịch sử điểm, đăng ký hoặc quyền xử lý còn được chính sách cho phép.
6. Chương trình và chính sách được sử dụng có thể truy vết theo phiên bản.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhận đơn 12/11 là chuyển ngay sang thôi học và trả suất | Gộp đề nghị với quyết định; có thể cấp suất khi đăng ký cũ vẫn hợp lệ | Theo EDU-A/HV/2026-v2: chặn đăng ký mới từ tiếp nhận, chỉ kết thúc đăng ký tại hiệu lực 20/11 |
| Khóa tài khoản toàn trường vì thôi một chương trình | Lấy cá nhân thay cho quan hệ học tập; ảnh hưởng chương trình thứ hai | Xác định cơ sở, chương trình, khóa và mã quan hệ; chỉ thu hồi quyền trong phạm vi quyết định |
| Báo chỉ còn nợ 500.000 đồng hoặc đánh dấu đã hoàn khi mới duyệt | Chỉ nhìn số dư ròng, gộp phê duyệt với thanh toán; mất dấu công nợ và hoàn chưa thực hiện | Hiển thị phải thu 2.000.000 và phải hoàn 1.500.000 riêng; chỉ xác nhận thu/hoàn sau bằng chứng hoàn thành |
| Cho người đầu hàng chờ vào CSDL-02 ngay khi có chỗ | Coi vị trí chờ là quyền nhận suất vô điều kiện; có thể sai tiên quyết, trùng lịch hoặc vượt sức chứa khi tranh suất cuối | Kiểm tra chương trình theo khóa, quyền học và lịch tại lúc cấp; kiểm soát một suất chỉ cấp một lần theo chính sách danh sách chờ |
| Xóa mọi điểm của học phần hoặc ghi điểm 0 cho lần thi sau thôi học | Không định danh lần đăng ký/lần thi; xóa cả học lại cũ và làm sai kết quả | Giữ lịch sử từng lần; xử lý mã không còn quyền dự thi cho CSDL-02 và tiếp tục phúc khảo lần thi đã dự nếu chính sách cho phép |
| Đóng hồ sơ vì thư viện chưa trả lời hoặc đổi ngày thôi học thành ngày hết nợ | Đồng nhất không có dữ liệu với không có nghĩa vụ, gộp hai vòng đời | Giữ hạng mục chờ xác nhận; chỉ chốt khi đủ bằng chứng bắt buộc, giữ ngày hiệu lực 20/11 dù đủ điều kiện đóng ngày 26/11 |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định và không cộng dồn thay đổi giữa các bài. Mỗi bài đã nêu đủ căn cứ cần dùng; không tự bổ sung quyền ngoại lệ hoặc thời hạn còn thiếu.

1. **Đọc đúng trục thời gian.** EDU-A/HV/2026-v2 cho phép ban hành khi còn nghĩa vụ. Hồ sơ SV24018 được ban hành 16/11/2026, hiệu lực đầu ngày 20/11. Các đăng ký hiện hữu kết thúc tại hiệu lực; sách trả 21/11, nợ được thu và phân bổ 22/11, hoàn chuyển thành công 24/11, phúc khảo xong 26/11. Chính sách yêu cầu đủ cả hạng mục học vụ trước khi đóng. **Đầu ra:** bảng bốn hàng ở cuối ngày 16/11, 20/11, 24/11, 26/11; mỗi hàng nêu trạng thái quyết định, quan hệ học tập, hạng mục còn mở và khả năng đóng hồ sơ.
2. **Phân loại tác động.** SV24018 thuộc CNTT K24, CT-CNTT-K24-v1, thôi học có hiệu lực 20/11/2026. Tại kỳ 2026-HK1 có đăng ký chiếm chỗ CSDL-02, vị trí chờ số 3 tại MMT-01, lần thi CSDL-02 ngày 25/11 chưa tổ chức và lần thi Toán rời rạc học lại ngày 10/11 đang phúc khảo. EDU-A/HV/2026-v2 và EDU-A/DK/2026-v2 quy định kết thúc lần đăng ký, vị trí chờ tại mốc hiệu lực. Theo EDU-A/THI/2026-v1, phúc khảo đã tiếp nhận được tiếp tục, thi tương lai không còn quyền dự. **Đầu ra:** bảng chỉ rõ đối tượng, kết quả xử lý ngày 20/11 và lịch sử phải giữ; phân biệt học phần, lớp học phần, kỳ, lần đăng ký, vị trí chờ, lần thi.
3. **Đối soát hai chiều tiền.** Theo EDU-A/HP/2026-v3, một lớp đã thu đủ 3.000.000 đồng được hoàn 50% vì hồ sơ hợp lệ nhận 12/11/2026 trước hạn 15/11. Sinh viên còn nợ cũ 2.000.000 đồng; chính sách không cho tự bù trừ. Ngày rà soát, hoàn mới được duyệt, chưa chuyển; nợ chưa nộp. **Đầu ra:** tính khoản hoàn, phải thu còn lại và phải hoàn còn lại; giải thích vì sao thông báo “nộp 500.000 là hoàn tất” sai, chỉ ra bằng chứng cần có trước khi chốt tài chính.
4. **Biên danh sách chờ và suất cuối.** CSDL-02 có sức chứa 40, đang đủ 40 đăng ký. Một lần đăng ký kết thúc đúng hiệu lực quyết định. Trong nhánh độc lập này, EDU-A/DK/2026-v2 cho phép bỏ qua người không đạt kiểm tra, ghi lý do rồi xét tiếp; không có quyền vượt điều kiện. Người chờ thứ nhất đạt tiên quyết theo chương trình của khóa nhưng trùng lịch và không có ngoại lệ; người thứ hai đạt cả tiên quyết lẫn kiểm tra lịch. Một yêu cầu đăng ký khác đến cùng lúc. **Đầu ra:** trình tự xét, số chỗ bị chiếm tối đa sau xử lý, và kết quả phải trả cho giao dịch không nhận được suất. Không tự đặt thêm thời hạn giữ suất.
5. **Áp dụng lặp và xử lý dở dang.** EDU-A đã kết thúc đúng một đăng ký theo quyết định hiệu lực 20/11/2026, lớp từ 40 còn 39 đăng ký chiếm chỗ. Tác động của cùng quyết định được gửi lại; tài chính chưa xác nhận xử lý hoàn và thư viện chưa phản hồi. Theo EDU-A/HV/2026-v2, học tập có thể chấm dứt trước khi đối soát xong. **Đầu ra:** ba tiêu chí nghiệm thu chống lặp cho suất, đăng ký và hoàn tiền; trạng thái hạng mục đang chờ; giải thích có cần phục hồi “đang học” hay không.
6. **Thiết kế tiếp nhận trở lại.** Nhánh độc lập EDU-A: người học thôi CNTT K24 theo CT-CNTT-K24-v1, sau đó được đề nghị xem xét tiếp nhận vào K27 theo CT-CNTT-K27-v1. Có một học phần từng học hai lần, lần thi sau đã được phúc khảo, và bảng điểm cũ có 12 tín chỉ. Chính sách tiếp nhận và công nhận tín chỉ K27 chưa được cung cấp. **Đầu ra:** bộ dữ liệu/căn cứ cần bổ sung, quy tắc phân biệt học lại với công nhận tín chỉ và ba kết luận chưa được phép đưa ra khi thiếu chính sách.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bảng thời gian:**

   | Cuối ngày | Quyết định / quan hệ học tập | Hạng mục còn mở | Đóng hồ sơ? |
   |---|---|---|---|
   | 16/11 | Đã ban hành, chưa hiệu lực; chưa thôi học theo quyết định | Thu nợ, hoàn, sách, phúc khảo và tác động đến hiệu lực còn chờ | Chưa, vì chưa xử lý xong các bước và nghĩa vụ |
   | 20/11 | Đã hiệu lực; quan hệ thuộc phạm vi đã thôi học | Nợ, hoàn, sách, phúc khảo | Chưa, dù đăng ký/quyền đã kết thúc theo chính sách |
   | 24/11 | Vẫn thôi học từ 20/11 | Chỉ còn phúc khảo theo dữ kiện | Chưa, vì hạng mục học vụ là điều kiện đóng |
   | 26/11 | Vẫn thôi học từ 20/11 | Không còn sau xác nhận phúc khảo và đối soát cuối | Đủ điều kiện chốt, lưu thời điểm chốt thực tế |

   Hai trạng thái phải riêng vì đủ điều kiện đóng không làm thay đổi ngày hiệu lực đã ban hành.

2. **Bảng tác động:**

   | Đối tượng | Kết quả 20/11 | Lịch sử giữ lại / lý do |
   |---|---|---|
   | Học phần và kỳ 2026-HK1 | Không xóa danh mục hay kết thúc kỳ toàn trường | Đây là cấu trúc đào tạo dùng chung, không phải quyền học cá nhân |
   | Lớp CSDL-02 | Vẫn tổ chức, giảm đúng một đăng ký chiếm chỗ | Sức chứa và lịch lớp không bị xóa theo người rời lớp |
   | Lần đăng ký CSDL-02 | Kết thúc theo quyết định | Giữ mốc, trạng thái trước/sau và căn cứ để đối soát suất, học phí |
   | Vị trí chờ MMT-01 | Kết thúc vị trí của SV24018 | Không thể nhận suất mới khi quyền đăng ký thuộc phạm vi đã chấm dứt |
   | Lần thi CSDL-02 ngày 25/11 | Không còn quyền dự theo mã cơ sở | Không tự ghi 0/vắng vì chưa có căn cứ kết quả thi như vậy |
   | Lần thi Toán rời rạc ngày 10/11 | Tiếp tục phúc khảo | Giữ cả lần đăng ký học lại, điểm gốc và kết quả điều chỉnh đúng lần thi |

3. **Khoản hoàn = 3.000.000 × 50% = 1.500.000 đồng.** Phải thu còn lại 2.000.000 đồng, phải hoàn còn lại 1.500.000 đồng vì chưa có giao dịch hoàn thành công. Hiệu số 500.000 đồng chỉ là phép tính, không tạo quyền bù trừ. Cần chứng từ thu và phân bổ 2.000.000 đồng, phê duyệt hoàn và bằng chứng chuyển thành công 1.500.000 đồng trước khi chốt hai nghĩa vụ riêng.
4. **Sau kết thúc đăng ký có 39 chỗ bị chiếm.** Kiểm tra người đầu theo chương trình của khóa và ghi lý do trùng lịch; bỏ qua theo quy tắc đã cho, rồi xét người thứ hai. Cấp suất theo danh sách chờ, không để yêu cầu khác vượt thứ tự; tại thời điểm xác nhận kiểm tra quyền, điều kiện và sức chứa cho mọi kênh. Chỉ một giao dịch nhận suất cuối, tổng chiếm chỗ không vượt 40; giao dịch còn lại nhận kết quả không được xác nhận và hướng xử lý chờ theo chính sách. Không bịa thời hạn hay tự cấp ngoại lệ.
5. **Ba tiêu chí:** cùng tác động đã xử lý không giảm lớp từ 39 xuống 38; không tạo lần kết thúc đăng ký thứ hai; không tạo hay thực hiện hoàn trùng khi nhận lại cùng căn cứ. Ghi nhận tác động bằng quyết định, loại tác động và đối tượng cụ thể để truy vết kết quả trước. Tài chính và thư viện ở trạng thái chờ xác nhận, chưa phải “không có nghĩa vụ”. Giữ quan hệ đã thôi học, không phục hồi đang học vì phản hồi chậm; đóng hồ sơ vẫn chờ đủ bằng chứng theo chính sách.
6. **Cần bổ sung:** căn cứ tuyển sinh/tiếp nhận vào K27, thẩm quyền và điều kiện tiếp nhận; chính sách công nhận tín chỉ đúng phạm vi/phiên bản; chương trình K24 và K27; đề cương, khối lượng, chuẩn đầu ra của học phần; từng lần đăng ký, lần thi, kết quả phúc khảo được duyệt và tính xác thực bảng điểm. Học lại là một lần đăng ký/đánh giá mới; công nhận là quyết định chấp nhận kết quả cũ cho yêu cầu chương trình mới. Chưa được kết luận tự khôi phục quan hệ K24, tự công nhận đủ 12 tín chỉ hay tự dùng điểm cao nhất của hai lần học làm điểm được công nhận, vì cả ba đều cần chính sách và quyết định phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái “đã hoàn tất nghĩa vụ” chưa chứng minh người học đã thôi học?
2. Ngày ban hành và ngày hiệu lực khác nhau ảnh hưởng việc giải phóng suất thế nào?
3. Chương trình áp dụng cho khóa có thay thế chính sách hoàn học phí không? Vì sao?
4. “Không có nghĩa vụ”, “chưa phản hồi” và “không thuộc phạm vi” khác nhau ở bằng chứng nào?
5. Vì sao đã thôi học vẫn cần giữ quyền xử lý phúc khảo được chính sách cho phép và lịch sử lần học lại?
6. Nếu sau khi đóng hồ sơ phát hiện thư viện xác nhận nhầm người trả sách, điều gì cần thay đổi và điều gì không tự thay đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đó là hai kết quả độc lập.** Người học có thể đã trả đủ tiền, sách nhưng đơn chưa được phê duyệt hoặc quyết định chưa hiệu lực. Chỉ căn cứ có thẩm quyền và mốc hiệu lực mới xác lập thay đổi quan hệ học tập.
2. **Phải chọn đúng mốc theo chính sách đăng ký.** Trong EDU-A, ban hành 16/11 chưa trả suất; lần đăng ký kết thúc đầu ngày 20/11 mới giải phóng. Trả sớm có thể cho hai người quyền trên cùng suất khi đăng ký cũ chưa kết thúc.
3. **Không.** Chương trình theo khóa dùng xác định cấu trúc học vụ, kết quả và điều kiện như tiên quyết; chính sách học phí xác định mốc, mức và điều kiện hoàn. Cần truy vết từng căn cứ riêng, không dùng chương trình để suy ra tỷ lệ hoàn.
4. **Không có nghĩa vụ** cần kết quả đã kiểm tra; **chưa phản hồi** là chưa đủ bằng chứng; **không thuộc phạm vi** cần căn cứ đơn vị/dịch vụ không áp dụng. Phân biệt này ngăn đóng hồ sơ sai vì một đơn vị im lặng.
5. **Kết thúc quyền học tương lai không xóa sự kiện đã phát sinh.** Phúc khảo có thể làm thay đổi kết quả một lần thi đã dự; lịch sử học lại giúp liên kết đúng lần và phục vụ bảng điểm, đối soát hoặc xét công nhận tín chỉ sau này, nhưng không bảo đảm tự động được công nhận.
6. **Mở đối soát bổ sung hoặc hạng mục điều chỉnh liên kết xác nhận cũ,** xác minh tài sản/người trả và lưu kết quả sửa có thẩm quyền. Không xóa dấu vết cũ, không tự hồi sinh quan hệ học tập hay đổi ngày hiệu lực thôi học chỉ vì điều chỉnh nghĩa vụ.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ cơ sở, chương trình, khóa, chương trình áp dụng và mã quan hệ học tập cần thôi học; chương trình khác không bị khóa nhầm.
- [ ] Gắn từng quy tắc học vụ, học phí, thi và danh sách chờ với phiên bản, phạm vi, mốc lựa chọn và điều khoản chuyển tiếp nếu có.
- [ ] Tách mốc gửi đơn, tiếp nhận hợp lệ, ban hành, có hiệu lực, ghi nhận hệ thống và chốt nghĩa vụ; kiểm thử ngày hiệu lực tương lai.
- [ ] Kiểm chứng riêng trạng thái quyết định và đối soát; không báo hoàn tất khi còn hạng mục bắt buộc chưa có bằng chứng.
- [ ] Liệt kê đúng từng lần đăng ký/lần thi, vị trí chờ và khoản thu/hoàn; không tác động hàng loạt theo mã học phần.
- [ ] Suất chỉ giải phóng tại mốc hợp lệ và đúng một lần; hai giao dịch tranh suất cuối không làm vượt sức chứa.
- [ ] Người nhận suất từ danh sách chờ được kiểm tra tiên quyết theo chương trình của khóa, lịch học/thi và quyền đăng ký tại thời điểm cấp.
- [ ] Tách khoản phải thu, phải hoàn, đã duyệt và đã thực hiện; chỉ bù trừ nếu có căn cứ, giữ chứng từ từng giao dịch.
- [ ] Bảo toàn lịch sử học lại, kết quả thi và phúc khảo; tiếp nhận trở lại/công nhận tín chỉ cần căn cứ riêng cho khóa đích.
- [ ] Phân biệt không có nghĩa vụ, chưa phản hồi và không thuộc phạm vi; thử trường hợp thư viện/tài chính phản hồi chậm hoặc điều chỉnh sau đóng.
- [ ] Giới hạn dữ liệu cá nhân theo vai trò; lưu người xác nhận, căn cứ, thời điểm và bằng chứng thông báo kết quả đúng người nhận.
- [ ] Kiểm thử áp dụng quyết định lặp và thực hiện dở dang; không lặp trả suất, hoàn tiền hoặc đảo trạng thái học tập để che lỗi phối hợp.

## Tổng kết

Phân tích thôi học theo nguyện vọng cần giữ được bốn ranh giới: **đề nghị khác quyết định; ban hành khác có hiệu lực; thôi học khác hoàn tất nghĩa vụ; kết thúc quyền học khác xóa lịch sử**.

Một đặc tả có thể triển khai và đối soát phải chỉ rõ đối tượng học tập, phiên bản chính sách, từng mốc tác động, đơn vị xác nhận và cách xử lý phụ thuộc còn mở. Khi đó, cơ sở có thể giải quyết đúng nguyện vọng của người học mà không mất dấu tài chính, kết quả học tập hoặc quyền lợi còn được bảo đảm.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu căn cứ và phạm vi chuyên môn, không thay thế quy chế, quyết định và biểu phí đúng phiên bản của cơ sở đang phân tích. Trước khi áp dụng thực tế cần kiểm tra hiệu lực, văn bản sửa đổi/đính chính và đối tượng áp dụng; không gán các chính sách giả định EDU-A cho văn bản pháp luật.

1. **Bộ GDĐT, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, tra cùng tài liệu đính chính tại [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra nội dung nghỉ học tạm thời, xin thôi học và công nhận kết quả học tập để xác định các điều kiện cần cụ thể hóa trong quy chế cơ sở.
2. **Bộ GDĐT, Thông tư 10/2016/TT-BGDĐT ban hành Quy chế công tác sinh viên đối với chương trình đào tạo đại học hệ chính quy**, [bản công bố trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=184784&pageid=27160).
   Tra quyền, nhiệm vụ sinh viên và trách nhiệm công tác sinh viên để rà soát đầu mối xử lý nguyện vọng, nghĩa vụ và hồ sơ đúng phạm vi đào tạo.
3. **Bộ GDĐT, Thông tư 08/2025/TT-BGDĐT quy định thời hạn lưu trữ hồ sơ, tài liệu thuộc lĩnh vực giáo dục và đào tạo**, [bản công bố trên Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/thong-tu-so-08-2025-tt-bgddt-44917/56383.htm).
   Tra nhóm hồ sơ và thời hạn lưu trữ tương ứng khi thiết kế lưu quyết định, hồ sơ sinh viên và bằng chứng; đóng hồ sơ thôi học không đồng nghĩa được xóa lịch sử.
