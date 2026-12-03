# Data classification

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích mục đích và nguyên tắc của phân loại dữ liệu trong quản trị dữ liệu và rủi ro an toàn thông tin.
- Phân biệt phân loại dữ liệu với gắn nhãn, phân loại tài sản, phân loại dữ liệu cá nhân và kiểm soát truy cập.
- Xác định tiêu chí phân loại dựa trên độ nhạy cảm, tác động, nghĩa vụ pháp lý/hợp đồng và nhu cầu nghiệp vụ.
- Thiết kế một sơ đồ phân loại có mức độ, định nghĩa và quy tắc xử lý rõ ràng.
- Phân loại dữ liệu có cấu trúc, phi cấu trúc, dữ liệu dẫn xuất, bản sao và dữ liệu trong môi trường thử nghiệm.
- Chuyển mức phân loại thành yêu cầu lưu trữ, truy cập, truyền, chia sẻ, sao lưu, lưu giữ và tiêu hủy.
- Phân công trách nhiệm, quản lý ngoại lệ và duy trì bằng chứng về quyết định phân loại.

## 1. Data classification là gì?

**Data classification** (phân loại dữ liệu) là quá trình xác định giá trị, độ nhạy cảm và mức độ tác động nếu dữ liệu bị tiết lộ, sửa đổi, mất, không thể truy cập hoặc sử dụng sai mục đích; từ đó gán dữ liệu vào một nhóm có quy tắc bảo vệ phù hợp. Phân loại giúp tổ chức quyết định dữ liệu cần được bảo vệ ở mức nào, ai được phép truy cập, có thể chia sẻ qua kênh nào, phải lưu giữ bao lâu và cần xử lý ra sao khi hết mục đích sử dụng.

Trong quản trị rủi ro an toàn thông tin, dữ liệu là một tài sản quan trọng. Một tổ chức có thể lưu dữ liệu khách hàng, hồ sơ nhân sự, thông tin thanh toán, bí mật kinh doanh, cấu hình hệ thống, mã nguồn, nhật ký bảo mật và tài liệu công khai. Các loại dữ liệu này không có cùng giá trị và không chịu cùng hậu quả khi bị lộ hoặc thay đổi. Phân loại giúp áp dụng kiểm soát tương xứng thay vì bảo vệ mọi dữ liệu theo một cách duy nhất.

Ví dụ, lịch công khai về ngày nghỉ của công ty có thể được chia sẻ rộng rãi. Danh sách email nhân viên cần được kiểm soát hơn vì có thể bị sử dụng cho lừa đảo. Hồ sơ lương, dữ liệu định danh và thông tin tài khoản ngân hàng cần bảo vệ chặt chẽ hơn vì việc tiết lộ có thể gây tổn hại đáng kể cho cá nhân và tổ chức. Cấu hình hệ thống quản trị hoặc khóa bí mật có thể cần mức bảo vệ rất cao vì việc lộ lọt có thể tạo điều kiện chiếm quyền hệ thống.

Phân loại không phải thao tác đặt một nhãn rồi kết thúc. Nhãn chỉ hữu ích khi được gắn với quy tắc xử lý, kiểm soát kỹ thuật, trách nhiệm và cách rà soát. Nếu dữ liệu được đánh dấu “Mật” nhưng người dùng vẫn có thể gửi qua kênh không an toàn, tải xuống thiết bị không được quản lý hoặc chia sẻ cho người không có thẩm quyền, việc phân loại chưa tạo ra hiệu quả bảo vệ.

## 2. Mục đích và lợi ích của phân loại dữ liệu

Phân loại dữ liệu tạo nền tảng để tổ chức quản lý rủi ro theo mức độ nhạy cảm và tác động. Hoạt động này hỗ trợ:

- **Áp dụng kiểm soát tương xứng:** dữ liệu nhạy cảm cần kiểm soát truy cập, mã hóa, giám sát và lưu giữ chặt chẽ hơn.
- **Ưu tiên nguồn lực:** tập trung đầu tư vào dữ liệu có giá trị hoặc hậu quả cao nếu bị xâm phạm.
- **Hỗ trợ quyết định chia sẻ:** xác định dữ liệu nào được công khai, chia sẻ nội bộ, gửi đối tác hoặc cần phê duyệt đặc biệt.
- **Quản lý vòng đời:** quy định cách tạo, sử dụng, lưu trữ, sao lưu, lưu giữ và tiêu hủy dữ liệu.
- **Hỗ trợ tuân thủ:** nhận diện dữ liệu thuộc phạm vi pháp luật, quy định ngành hoặc nghĩa vụ hợp đồng.
- **Thiết kế kiến trúc:** hỗ trợ lựa chọn vùng lưu trữ, hệ thống, dịch vụ đám mây và phương án truyền dữ liệu.
- **Quản lý nhà cung cấp:** xác định dữ liệu nào được phép giao cho bên xử lý và yêu cầu bảo vệ tương ứng.
- **Ứng phó sự cố:** giúp đánh giá mức độ nghiêm trọng khi dữ liệu bị truy cập, thay đổi hoặc mất.
- **Nâng cao nhận thức:** giúp nhân viên hiểu dữ liệu nào cần thận trọng và phải sử dụng kênh nào.

Không phân loại hoặc phân loại không nhất quán có thể dẫn đến hai tình huống. Dữ liệu nhạy cảm bị bảo vệ thiếu mức cần thiết, làm tăng nguy cơ rò rỉ hoặc vi phạm nghĩa vụ. Ngược lại, dữ liệu ít nhạy cảm bị gắn mức quá cao, làm tăng chi phí, cản trở chia sẻ hợp lệ và khiến người dùng tìm cách né kiểm soát.

## 3. Phân biệt phân loại dữ liệu với các khái niệm liên quan

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Data classification | Xác định mức độ nhạy cảm/tác động và nhóm bảo vệ của dữ liệu | Hồ sơ lương được xếp mức Hạn chế |
| Data labeling | Gắn nhãn thể hiện mức phân loại hoặc hướng dẫn xử lý | Đầu trang tài liệu có nhãn “Mật” |
| Data inventory | Danh mục dữ liệu, tập dữ liệu, hệ thống và chủ sở hữu | Danh mục hồ sơ khách hàng và vị trí lưu |
| Data catalog | Siêu dữ liệu giúp tìm, hiểu và sử dụng dữ liệu | Mô tả bảng, trường, nguồn và chất lượng |
| Asset classification | Phân loại tài sản nói chung, gồm dữ liệu, phần mềm, thiết bị, dịch vụ | Máy chủ sản xuất được xếp trọng yếu |
| Access control | Quy định ai được thực hiện hành động nào trên dữ liệu | Chỉ bộ phận nhân sự được xem hồ sơ lương |
| Privacy categorization | Nhận diện dữ liệu cá nhân, loại dữ liệu và mức độ ảnh hưởng quyền riêng tư | Dữ liệu định danh, sức khỏe hoặc tài chính |
| Data minimization | Chỉ thu thập và sử dụng dữ liệu cần thiết cho mục đích | Chỉ gửi mã đơn hàng thay vì toàn bộ hồ sơ khách hàng |
| Data retention | Xác định thời gian và điều kiện lưu giữ | Hồ sơ được lưu theo thời hạn đã phê duyệt |

Phân loại và gắn nhãn có quan hệ gần nhau nhưng không giống nhau. Phân loại là quyết định quản trị về mức độ bảo vệ; gắn nhãn là cách thể hiện quyết định đó để người dùng và hệ thống nhận biết. Một tập dữ liệu có thể đã được phân loại trong danh mục nhưng tài liệu xuất ra chưa có nhãn. Ngược lại, nhãn trên tài liệu có thể đã lỗi thời nếu nội dung hoặc mục đích sử dụng thay đổi.

Phân loại dữ liệu cũng không thay thế kiểm soát truy cập. Nhãn “Nội bộ” không tự động cấp quyền cho toàn bộ nhân viên. Quyền truy cập vẫn phải dựa trên vai trò, mục đích, nhu cầu công việc, phê duyệt và nguyên tắc đặc quyền tối thiểu.

## 4. Nguyên tắc phân loại dữ liệu

### 4.1. Phân loại theo tác động và nhu cầu bảo vệ

Mức phân loại nên phản ánh hậu quả nếu dữ liệu bị tiết lộ, sửa đổi, mất hoặc không sẵn sàng. Không nên chỉ dựa vào tên dữ liệu hoặc cảm nhận chủ quan của người tạo.

### 4.2. Áp dụng nhất quán

Các đơn vị cần sử dụng cùng định nghĩa và tiêu chí. Nếu cùng một loại dữ liệu được bộ phận này xếp “Nội bộ” nhưng bộ phận khác xếp “Hạn chế” mà không có lý do, tổ chức sẽ khó áp dụng kiểm soát và tổng hợp rủi ro.

### 4.3. Chủ sở hữu chịu trách nhiệm

Chủ sở hữu dữ liệu hoặc người được ủy quyền cần quyết định mức phân loại dựa trên mục đích, giá trị và nghĩa vụ. Nhân viên tạo dữ liệu có thể đề xuất mức ban đầu, nhưng dữ liệu quan trọng cần được chủ sở hữu xác nhận.

### 4.4. Mức cao nhất phù hợp với nội dung và ngữ cảnh

Một tài liệu có thể chứa nhiều loại dữ liệu với mức nhạy cảm khác nhau. Nếu không thể tách phần nhạy cảm, tài liệu thường cần áp dụng mức bảo vệ cao nhất trong các phần được chứa. Nếu có thể tách, tổ chức có thể tạo bản trích xuất đã giảm thiểu dữ liệu để chia sẻ ở mức thấp hơn.

### 4.5. Xem xét cả dữ liệu kết hợp và khả năng suy luận

Các trường dữ liệu riêng lẻ có vẻ ít nhạy cảm nhưng khi kết hợp có thể nhận diện một cá nhân, tiết lộ bí mật hoặc cho phép suy luận thông tin quan trọng. Cần xem xét cả tập dữ liệu, khả năng liên kết và ngữ cảnh sử dụng.

### 4.6. Bảo vệ xuyên suốt vòng đời

Mức phân loại cần được áp dụng cho dữ liệu gốc, bản sao, bản xuất, bản sao lưu, nhật ký, dữ liệu dẫn xuất và bản lưu tại nhà cung cấp. Không nên chỉ bảo vệ dữ liệu trong hệ thống chính rồi bỏ quên tệp tải xuống hoặc bản sao được gửi qua email.

### 4.7. Rà soát khi bối cảnh thay đổi

Dữ liệu có thể thay đổi mức nhạy cảm khi mục đích, nội dung, quy định, quan hệ hợp đồng hoặc khả năng liên kết thay đổi. Phân loại cần có ngày rà soát và sự kiện kích hoạt cập nhật.

## 5. Các chiều đánh giá khi phân loại

Một sơ đồ phân loại hiệu quả thường xem xét nhiều thuộc tính thay vì chỉ dùng một tiêu chí.

### 5.1. Tính bảo mật (confidentiality)

Đánh giá hậu quả nếu người không được phép xem hoặc nhận dữ liệu. Cần xem xét:

- Dữ liệu có chứa bí mật kinh doanh, thông tin cá nhân hoặc thông tin xác thực không?
- Việc tiết lộ có gây thiệt hại cho cá nhân, khách hàng hoặc tổ chức không?
- Dữ liệu có thể bị dùng để lừa đảo, chiếm quyền hoặc cạnh tranh không lành mạnh không?
- Có giới hạn chia sẻ theo hợp đồng hoặc nghĩa vụ bảo mật không?

### 5.2. Tính toàn vẹn (integrity)

Đánh giá hậu quả nếu dữ liệu bị sửa, xóa hoặc tạo sai lệch. Ví dụ, sửa dữ liệu thanh toán, kết quả kiểm soát hoặc hồ sơ hợp đồng có thể dẫn đến quyết định sai, thất thoát tài chính hoặc tranh chấp.

### 5.3. Tính sẵn sàng (availability)

Đánh giá hậu quả nếu dữ liệu không thể truy cập trong khoảng thời gian cần thiết. Dữ liệu vận hành dịch vụ trọng yếu có thể cần sao lưu và phục hồi ưu tiên dù không phải mọi trường đều nhạy cảm về bảo mật.

### 5.4. Quyền riêng tư và tác động đến cá nhân

Xem xét dữ liệu có liên quan đến cá nhân được xác định hoặc có thể xác định hay không; loại dữ liệu, số lượng người, khả năng gây tổn hại, mục đích xử lý, bên nhận và quyền của chủ thể dữ liệu. Các nhóm dữ liệu có thể chịu yêu cầu đặc biệt theo pháp luật áp dụng.

### 5.5. Nghĩa vụ pháp lý, hợp đồng và quy định ngành

Một số dữ liệu phải được bảo vệ hoặc lưu giữ theo luật, quy định ngành, hợp đồng, cam kết bảo mật hoặc lệnh hợp lệ. Chủ sở hữu cần nhận diện nguồn nghĩa vụ và tham vấn pháp chế/tuân thủ khi cách áp dụng chưa rõ.

### 5.6. Giá trị nghiệp vụ và bí mật kinh doanh

Dữ liệu có thể có giá trị cao vì hỗ trợ chiến lược, mô hình kinh doanh, giá thành, thiết kế sản phẩm, kế hoạch mua bán hoặc hoạt động nghiên cứu. Việc tiết lộ có thể gây mất lợi thế cạnh tranh dù dữ liệu không phải dữ liệu cá nhân.

### 5.7. Mức độ trọng yếu đối với hoạt động

Đánh giá dữ liệu có cần thiết để vận hành dịch vụ, ra quyết định hoặc phục hồi hay không. Mức phân loại có thể cần phản ánh cả yêu cầu về bảo mật, toàn vẹn và sẵn sàng.

## 6. Thiết kế sơ đồ phân loại

Tổ chức cần một sơ đồ có số mức vừa đủ để người dùng hiểu và áp dụng. Quá ít mức có thể không phân biệt được nhu cầu bảo vệ; quá nhiều mức làm tăng nhầm lẫn và chi phí vận hành.

### 6.1. Ví dụ sơ đồ bốn mức

Sơ đồ dưới đây chỉ là ví dụ minh họa. Tổ chức cần điều chỉnh tên, định nghĩa, tiêu chí và quy tắc theo quy mô, nghĩa vụ và khẩu vị rủi ro.

| Mức | Định nghĩa | Ví dụ | Nguyên tắc xử lý |
|---|---|---|---|
| Công khai (Public) | Được phép công bố rộng rãi; việc tiết lộ không gây tác động bất lợi đáng kể | Thông cáo đã duyệt, tài liệu giới thiệu công khai, nội dung website | Có thể chia sẻ công khai sau quy trình phê duyệt nội dung |
| Nội bộ (Internal) | Dùng trong tổ chức; không dự kiến công bố rộng rãi nhưng việc lộ lọt thường gây tác động hạn chế | Hướng dẫn nội bộ thông thường, lịch làm việc không nhạy cảm, tài liệu vận hành phổ thông | Chỉ chia sẻ cho người có nhu cầu công việc; dùng kênh được tổ chức phê duyệt |
| Mật (Confidential) | Việc tiết lộ hoặc sửa đổi trái phép có thể gây tác động đáng kể đến cá nhân, khách hàng hoặc tổ chức | Hồ sơ khách hàng, báo cáo tài chính chưa công bố, hợp đồng, dữ liệu nhân sự | Giới hạn người nhận, xác thực phù hợp, mã hóa khi truyền/lưu theo chính sách và ghi nhận chia sẻ |
| Hạn chế (Restricted) | Dữ liệu có tác động rất nghiêm trọng nếu bị tiết lộ, sửa đổi hoặc mất; chỉ nhóm rất hạn chế được truy cập | Bí mật xác thực, khóa mật mã, dữ liệu định danh có mức nhạy cảm cao, kế hoạch ứng phó chưa công bố | Truy cập đặc quyền được phê duyệt, bảo vệ tăng cường, giám sát và lưu trữ trong môi trường được kiểm soát |

### 6.2. Định nghĩa phải đủ rõ

Mỗi mức cần mô tả:

- Tác động nếu tiết lộ, sửa đổi hoặc mất.
- Nhóm người có thể truy cập.
- Quy tắc chia sẻ nội bộ và bên ngoài.
- Yêu cầu lưu trữ, truyền và sao lưu.
- Yêu cầu gắn nhãn hoặc đánh dấu.
- Cách xử lý khi in, tải xuống hoặc xuất dữ liệu.
- Cách tiêu hủy hoặc hạ mức phân loại.
- Vai trò có thẩm quyền phê duyệt ngoại lệ.

Tên mức không quan trọng bằng định nghĩa và quy tắc thực hiện. Một tổ chức có thể dùng ba, bốn hoặc năm mức, miễn là người dùng hiểu sự khác biệt và kiểm soát được triển khai nhất quán.

### 6.3. Không nhầm sơ đồ nội bộ với nhãn pháp lý

Các nhãn “Công khai”, “Nội bộ”, “Mật” và “Hạn chế” là ví dụ quản trị nội bộ. Chúng không tự động tương đương với nhãn phân loại của cơ quan nhà nước, tiêu chuẩn ngành hoặc một khuôn khổ pháp lý cụ thể. Nếu tổ chức xử lý dữ liệu thuộc chế độ phân loại đặc thù, cần áp dụng đúng thuật ngữ và quy tắc của chế độ đó.

## 7. Quy trình phân loại dữ liệu

### Bước 1: Nhận diện tập dữ liệu

Xác định dữ liệu được tạo, thu thập, nhận, lưu, truyền hoặc sử dụng trong hoạt động. Ghi nhận tên tập dữ liệu, nguồn, hệ thống, định dạng, chủ sở hữu và mục đích.

### Bước 2: Xác định chủ sở hữu và người quản lý

Chỉ định người chịu trách nhiệm quyết định mức phân loại và người quản lý dữ liệu hằng ngày. Với dữ liệu liên đơn vị hoặc dữ liệu dùng chung, cần xác định chủ sở hữu có thẩm quyền và cơ chế phối hợp.

### Bước 3: Hiểu nội dung và ngữ cảnh

Xem loại trường dữ liệu, nhóm chủ thể, khả năng liên kết, mục đích sử dụng, bên nhận và thời hạn. Không phân loại chỉ dựa trên tên tệp hoặc tên bảng.

### Bước 4: Xác định nghĩa vụ áp dụng

Kiểm tra yêu cầu pháp luật, hợp đồng, chính sách, quy định ngành và cam kết bảo mật. Nếu có mâu thuẫn hoặc điểm chưa rõ, tham vấn pháp chế/tuân thủ trước khi chốt.

### Bước 5: Đánh giá tác động

Đánh giá hậu quả nếu dữ liệu bị tiết lộ, sửa đổi, mất hoặc không sẵn sàng. Xem xét số lượng bản ghi, số cá nhân, mức nhạy cảm, phạm vi ảnh hưởng và khả năng phục hồi.

### Bước 6: Gán mức phân loại

Đối chiếu kết quả với định nghĩa trong sơ đồ phân loại. Nếu dữ liệu có nhiều thuộc tính, chọn mức đáp ứng nhu cầu bảo vệ cao nhất phù hợp với chính sách. Ghi lý do khi có trường hợp đặc biệt.

### Bước 7: Gắn nhãn và siêu dữ liệu

Gắn nhãn trên tài liệu, tập dữ liệu, kho lưu trữ hoặc danh mục khi phù hợp. Lưu mức phân loại, chủ sở hữu, mục đích, ngày đánh giá và trạng thái rà soát.

### Bước 8: Áp dụng quy tắc xử lý

Thiết lập quyền truy cập, mã hóa, kênh chia sẻ, ghi nhật ký, lưu giữ và tiêu hủy theo mức. Bảo đảm quy tắc được triển khai trên hệ thống và quy trình thực tế.

### Bước 9: Xác minh và phê duyệt

Chủ sở hữu xác nhận mức phân loại; đơn vị chuyên môn kiểm tra các yêu cầu đặc thù khi cần. Với dữ liệu có rủi ro cao, lưu căn cứ và quyết định phê duyệt.

### Bước 10: Rà soát và cập nhật

Rà soát theo lịch hoặc khi mục đích, nội dung, luật, hợp đồng, luồng dữ liệu hoặc mức tác động thay đổi. Cập nhật nhãn và kiểm soát trên mọi bản sao có liên quan.

~~~mermaid
flowchart TD
    A[Nhận diện tập dữ liệu] --> B[Xác định chủ sở hữu và mục đích]
    B --> C[Kiểm tra nội dung và nghĩa vụ]
    C --> D[Đánh giá tác động]
    D --> E[Gán mức phân loại]
    E --> F[Gắn nhãn và siêu dữ liệu]
    F --> G[Áp dụng quy tắc xử lý]
    G --> H[Xác minh và phê duyệt]
    H --> I[Rà soát khi có thay đổi]
    I --> E
~~~

## 8. Phân loại theo tập dữ liệu và theo trường dữ liệu

Tổ chức có thể phân loại ở nhiều cấp:

- **Tập dữ liệu:** toàn bộ tập hồ sơ hoặc bảng dữ liệu được xếp một mức chung.
- **Tài liệu:** tệp hoặc bản ghi có nhãn phân loại.
- **Trường dữ liệu:** từng cột hoặc thuộc tính có mức nhạy cảm riêng.
- **Bản ghi:** một đối tượng dữ liệu cụ thể có thể có thuộc tính khác nhau.
- **Kho dữ liệu/hệ thống:** môi trường chứa nhiều tập dữ liệu và áp dụng kiểm soát nền.

### 8.1. Phân loại ở cấp tập dữ liệu

Phù hợp khi dữ liệu trong tập có mức nhạy cảm tương đối đồng nhất và cùng mục đích. Ví dụ, danh mục sản phẩm công khai có thể được quản lý theo một mức chung.

### 8.2. Phân loại ở cấp trường

Phù hợp khi một bảng chứa nhiều loại dữ liệu. Ví dụ, bảng khách hàng có mã khách hàng, tên, email, địa chỉ, lịch sử giao dịch và ghi chú hỗ trợ. Mỗi trường có thể tạo mức tác động khác nhau; khi kết hợp, tập dữ liệu có thể cần mức bảo vệ cao hơn.

### 8.3. Phân loại ở cấp tài liệu

Một tài liệu có thể chứa phần công khai, phần nội bộ và phụ lục mật. Nếu không thể tách nội dung, áp dụng mức cao nhất phù hợp. Nếu có thể tạo bản công khai đã loại bỏ nội dung nhạy cảm, bản mới cần được rà soát và phê duyệt trước khi chia sẻ.

### 8.4. Phân loại hệ thống không thay thế phân loại dữ liệu

Một hệ thống có thể chứa nhiều tập dữ liệu với mức khác nhau. Việc xếp hệ thống ở mức bảo vệ cao giúp xác định kiểm soát nền, nhưng không loại bỏ nhu cầu phân loại từng tập dữ liệu để quản lý quyền, xuất dữ liệu và chia sẻ.

## 9. Dữ liệu có cấu trúc, phi cấu trúc và dữ liệu dẫn xuất

Dữ liệu tồn tại dưới nhiều dạng. Quy trình phân loại cần bao phủ cả dạng dễ nhận diện và dạng khó quản lý.

| Dạng dữ liệu | Ví dụ | Vấn đề cần lưu ý |
|---|---|---|
| Có cấu trúc | Bảng cơ sở dữ liệu, hồ sơ giao dịch, bảng tính theo cột | Trường dữ liệu có thể được phân loại riêng |
| Phi cấu trúc | Email, tài liệu, PDF, bản trình bày, ảnh, ghi âm | Nội dung có thể chứa nhiều loại dữ liệu và nhãn không đồng nhất |
| Bán cấu trúc | JSON, XML, log, sự kiện, bản ghi API | Trường động hoặc dữ liệu nhúng có thể bị bỏ sót |
| Dữ liệu dẫn xuất | Báo cáo, điểm số, hồ sơ tổng hợp, mô hình phân tích | Có thể tiết lộ thông tin nhạy cảm từ dữ liệu nguồn |
| Siêu dữ liệu | Tên tệp, thời gian, người tạo, vị trí, định danh | Bản thân siêu dữ liệu cũng có thể tiết lộ hoạt động hoặc cá nhân |
| Dữ liệu sao lưu | Snapshot, bản sao lưu, bản lưu ngoại tuyến | Thường chứa bản sao đầy đủ của dữ liệu nguồn |
| Dữ liệu nhật ký | Nhật ký truy cập, ứng dụng, bảo mật và kiểm toán | Có thể chứa định danh, token, địa chỉ và nội dung nhạy cảm |
| Dữ liệu thử nghiệm | Bản sao dữ liệu sản xuất hoặc dữ liệu tổng hợp | Có nguy cơ chứa dữ liệu thật nếu chưa ẩn danh phù hợp |

### 9.1. Dữ liệu dẫn xuất

Báo cáo hoặc dữ liệu tổng hợp không mặc nhiên có mức thấp hơn dữ liệu nguồn. Ví dụ, một báo cáo chỉ chứa số lượng khách hàng theo nhóm có thể ít nhạy cảm hơn hồ sơ từng cá nhân. Nhưng nếu nhóm quá nhỏ hoặc có thể kết hợp với nguồn khác để nhận diện cá nhân, báo cáo vẫn có thể chứa rủi ro riêng tư.

### 9.2. Dữ liệu nhật ký và telemetry

Nhật ký kỹ thuật có thể chứa tên người dùng, địa chỉ IP, mã phiên, token, đường dẫn, nội dung yêu cầu hoặc dữ liệu nghiệp vụ. Cần tránh ghi bí mật xác thực hoặc dữ liệu cá nhân không cần thiết. Khi phân loại log, xem xét mục đích giám sát, thời hạn lưu giữ, quyền truy cập và khả năng dùng log để tái dựng hoạt động.

### 9.3. Dữ liệu thử nghiệm

Sử dụng bản sao dữ liệu sản xuất trong môi trường thử nghiệm có thể làm mở rộng phạm vi người truy cập và giảm mức kiểm soát. Cần ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh phù hợp. Nếu vẫn cần dữ liệu thật, phải áp dụng mức phân loại và kiểm soát tương ứng, đồng thời giới hạn thời gian, người truy cập và khả năng xuất dữ liệu.

## 10. Gắn nhãn và truyền đạt mức phân loại

Gắn nhãn giúp người dùng nhận biết mức phân loại và cách xử lý. Nhãn có thể được thể hiện trong tài liệu, hệ thống quản lý nội dung, siêu dữ liệu, tên đối tượng hoặc chính sách xử lý tự động.

### 10.1. Các hình thức gắn nhãn

- Dòng phân loại ở đầu hoặc chân trang tài liệu.
- Nhãn thuộc tính trong hệ thống quản lý tài liệu.
- Metadata trong danh mục dữ liệu hoặc kho dữ liệu.
- Nhãn trong email hoặc hệ thống cộng tác.
- Tag trong kho đối tượng, cơ sở dữ liệu hoặc nền tảng đám mây.
- Cảnh báo khi tải xuống, chia sẻ hoặc in tài liệu.
- Nhãn tự động dựa trên mẫu nhận diện, từ khóa hoặc quy tắc.

### 10.2. Nhãn cần dễ hiểu

Nhãn nên thể hiện mức phân loại, hướng dẫn xử lý hoặc cả hai. Ví dụ:

~~~text
PHÂN LOẠI: MẬT
CHỦ SỞ HỮU: Bộ phận Nhân sự
CHIA SẺ: Chỉ người được phê duyệt theo nhu cầu công việc
~~~

Đây là ví dụ minh họa. Không nên đưa thông tin nhạy cảm hoặc đầu mối cá nhân không cần thiết lên nhãn công khai.

### 10.3. Xử lý dữ liệu chưa có nhãn

Không nên mặc định dữ liệu chưa có nhãn là công khai. Tổ chức cần có quy tắc tạm thời, chẳng hạn hạn chế chia sẻ ra bên ngoài cho đến khi chủ sở hữu xác định mức phân loại. Quy tắc này cần được truyền đạt rõ và không tạo ra tình trạng mọi dữ liệu đều bị khóa vô thời hạn.

### 10.4. Kiểm tra nhãn lỗi thời

Khi nội dung được cập nhật, trích xuất hoặc kết hợp, nhãn cũ có thể không còn phù hợp. Hệ thống cần có cách nhắc rà soát, kế thừa nhãn hoặc yêu cầu xác nhận khi dữ liệu thay đổi đáng kể.

## 11. Quy tắc xử lý theo mức phân loại

Phân loại chỉ có giá trị khi chuyển thành hành động. Tổ chức cần xây dựng ma trận xử lý cho từng mức.

### 11.1. Ma trận kiểm soát minh họa

| Kiểm soát | Công khai | Nội bộ | Mật | Hạn chế |
|---|---|---|---|---|
| Truy cập | Theo quy trình công bố | Nhân viên có nhu cầu công việc | Người được phê duyệt theo vai trò | Nhóm rất hạn chế, phê duyệt rõ ràng |
| Xác thực | Theo yêu cầu dịch vụ | Xác thực tổ chức | MFA khi phù hợp với rủi ro | MFA và kiểm soát truy cập đặc quyền khi áp dụng |
| Chia sẻ bên ngoài | Được phép sau phê duyệt công bố | Cần chủ sở hữu cho phép | Phê duyệt và kiểm tra người nhận/kênh | Chỉ theo cơ chế đặc biệt được phê duyệt |
| Truyền dữ liệu | Kênh được tổ chức chấp thuận | Kênh nội bộ phù hợp | Kênh được bảo vệ, mã hóa theo chính sách | Kênh và phương thức bảo vệ tăng cường |
| Lưu trữ | Kho công bố hoặc kho phù hợp | Kho tổ chức được quản lý | Kho có kiểm soát quyền và mã hóa theo yêu cầu | Kho chuyên biệt, hạn chế quyền và giám sát tăng cường |
| Tải xuống/in | Theo quy trình công bố | Theo nhu cầu công việc | Hạn chế và ghi nhận khi cần | Chỉ khi có phê duyệt và biện pháp bảo vệ |
| Nhật ký | Theo nhu cầu vận hành | Ghi nhận truy cập phù hợp | Ghi nhận truy cập và chia sẻ | Giám sát chặt, bảo vệ log và rà soát |
| Lưu giữ | Theo lịch công bố | Theo chính sách | Theo nghĩa vụ và lịch lưu giữ | Theo thời hạn nghiêm ngặt, rà soát định kỳ |
| Tiêu hủy | Gỡ khỏi kênh công bố khi hết hiệu lực | Xóa theo quy trình | Xóa an toàn theo phương tiện lưu trữ | Xóa có xác minh, xử lý bản sao và bằng chứng |

Ma trận cần được điều chỉnh theo kiến trúc, loại dữ liệu, khả năng hệ thống và nghĩa vụ áp dụng. Không phải mọi mức đều cần một công nghệ riêng; điều quan trọng là kiểm soát đạt mục tiêu và có bằng chứng.

### 11.2. Kiểm soát truy cập

Áp dụng nguyên tắc need-to-know và least privilege. Quyền truy cập phải gắn với vai trò, mục đích và thời hạn; dữ liệu có mức cao cần phê duyệt phù hợp, rà soát định kỳ và thu hồi khi không còn nhu cầu. Không nên dùng nhãn phân loại làm cơ chế cấp quyền tự động nếu chưa có kiểm tra danh tính và ngữ cảnh.

### 11.3. Mã hóa và quản lý khóa

Mức phân loại có thể quyết định yêu cầu mã hóa khi truyền, khi lưu và cách quản lý khóa. Cần xác định ai có thể truy cập khóa, cách luân chuyển, thu hồi và khôi phục. Mã hóa không thay thế quản lý quyền và kiểm soát đầu cuối.

### 11.4. Chia sẻ và truyền dữ liệu

Trước khi chia sẻ, xác định người nhận, mục đích, phạm vi dữ liệu, căn cứ, kênh, thời hạn và điều kiện bảo mật. Với dữ liệu Mật hoặc Hạn chế, cần kiểm tra quyền nhận và phê duyệt. Có thể giảm thiểu, che giấu hoặc tạo bản trích xuất để chỉ chia sẻ phần cần thiết.

### 11.5. Sao lưu và phục hồi

Bản sao lưu thường kế thừa mức phân loại của dữ liệu nguồn. Cần kiểm soát quyền truy cập, mã hóa, miền quản trị, thời hạn và khả năng xóa theo chính sách. Nếu dữ liệu nguồn được hạ mức hoặc xóa, phải xem xét cách xử lý các bản sao lưu và thời điểm chúng hết vòng đời.

### 11.6. In, chụp màn hình và thiết bị đầu cuối

Việc in hoặc chụp màn hình có thể tạo bản sao ngoài hệ thống quản lý. Với dữ liệu nhạy cảm, cần giới hạn máy in, thiết bị, lưu cục bộ, đồng bộ đám mây cá nhân và chia sẻ qua ứng dụng không được phê duyệt.

## 12. Dữ liệu cá nhân và dữ liệu có yêu cầu đặc thù

Dữ liệu cá nhân cần được nhận diện riêng để áp dụng nghĩa vụ về mục đích, căn cứ xử lý, minh bạch, quyền của chủ thể và bảo vệ dữ liệu theo pháp luật áp dụng. Không phải mọi dữ liệu cá nhân có cùng mức tác động; cũng không phải mọi dữ liệu nhạy cảm đều là dữ liệu cá nhân.

### 12.1. Dữ liệu cá nhân

Thông tin liên quan đến một cá nhân đã được xác định hoặc có thể xác định có thể thuộc phạm vi dữ liệu cá nhân theo pháp luật áp dụng. Ví dụ gồm tên, thông tin liên hệ, mã định danh, thông tin tài khoản, dữ liệu vị trí hoặc dữ liệu giao dịch khi có thể liên kết với cá nhân.

### 12.2. Dữ liệu cá nhân nhạy cảm

Một số khuôn khổ pháp luật xác định nhóm dữ liệu cá nhân nhạy cảm hoặc yêu cầu bảo vệ đặc biệt. Phạm vi và điều kiện cụ thể cần được pháp chế/quyền riêng tư xác định theo quy định hiện hành. Không nên tự suy ra rằng một danh sách nội bộ bao quát toàn bộ các loại dữ liệu nhạy cảm theo pháp luật.

### 12.3. Dữ liệu tài chính, sức khỏe và định danh

Các loại dữ liệu này thường có khả năng gây tác động đáng kể nếu bị tiết lộ hoặc sử dụng sai. Tổ chức nên xem xét loại dữ liệu, quy mô, khả năng liên kết, đối tượng bị ảnh hưởng và nghĩa vụ chuyên ngành để xác định mức bảo vệ.

### 12.4. Bí mật kinh doanh và thông tin xác thực

Mã nguồn, chiến lược, giá thành, khóa bí mật, token và thông tin xác thực có thể không phải dữ liệu cá nhân nhưng vẫn cần bảo vệ nghiêm ngặt. Một khóa quản trị bị lộ có thể tạo tác động lớn hơn việc tiết lộ một tài liệu nghiệp vụ thông thường.

### 12.5. Dữ liệu đã ẩn danh và giả danh

Ẩn danh (anonymization) nhằm làm cho cá nhân không thể được xác định bằng phương tiện hợp lý trong bối cảnh áp dụng. Giả danh (pseudonymization) thay định danh trực tiếp bằng mã hoặc thông tin thay thế, nhưng vẫn có thể tái liên kết nếu còn thông tin bổ sung. Hai khái niệm không giống nhau.

Không nên tự động hạ mức dữ liệu chỉ vì tên hoặc số định danh trực tiếp đã bị loại bỏ. Cần đánh giá khả năng tái nhận diện, dữ liệu phụ trợ, kích thước nhóm và kỹ thuật liên kết.

## 13. Phân loại dữ liệu trong môi trường đám mây và dịch vụ bên thứ ba

Khi dữ liệu được lưu hoặc xử lý ở bên ngoài, tổ chức cần bảo đảm mức phân loại được truyền đến nhà cung cấp và chuyển thành yêu cầu hợp đồng, cấu hình và bằng chứng.

Các câu hỏi cần xem xét:

- Nhà cung cấp có biết mức phân loại và cách xử lý cần áp dụng không?
- Dữ liệu được lưu ở khu vực, tài khoản hoặc môi trường nào?
- Nhân sự nhà cung cấp và subprocessor có thể tiếp cận dữ liệu nào?
- Có cơ chế phân tách khách hàng và quản lý khóa phù hợp không?
- Dữ liệu có được dùng cho mục đích khác như phân tích hoặc huấn luyện không?
- Bản sao lưu, log và dữ liệu hỗ trợ có kế thừa mức phân loại không?
- Có thể xuất, hoàn trả và xóa dữ liệu khi kết thúc không?
- Báo cáo assurance có bao phủ đúng dịch vụ và mức kiểm soát cần thiết không?

Một hợp đồng ghi “nhà cung cấp bảo vệ dữ liệu theo tiêu chuẩn ngành” chưa đủ để chứng minh mức bảo vệ phù hợp. Cần xác định yêu cầu cụ thể, trách nhiệm của từng bên, phạm vi báo cáo và bằng chứng vận hành.

## 14. Phân loại và chia sẻ dữ liệu với bên khác

Chia sẻ dữ liệu cần dựa trên mục đích hợp lệ, người nhận phù hợp và mức dữ liệu tối thiểu cần thiết. Mức phân loại giúp xác định điều kiện chia sẻ nhưng không tự động tạo căn cứ pháp lý hoặc quyền chia sẻ.

### 14.1. Trước khi chia sẻ

- Xác định chủ sở hữu và người phê duyệt.
- Xác định người nhận và vai trò của họ.
- Làm rõ mục đích, phạm vi, thời hạn và căn cứ chia sẻ.
- Kiểm tra mức phân loại và nghĩa vụ pháp lý/hợp đồng.
- Giảm thiểu trường dữ liệu không cần thiết.
- Chọn kênh truyền và biện pháp bảo vệ.
- Xác định yêu cầu lưu bằng chứng và thu hồi quyền.

### 14.2. Chia sẻ nội bộ

Không phải mọi nhân viên đều cần truy cập mọi dữ liệu nội bộ. Cần dựa trên vai trò, nhiệm vụ và nhu cầu công việc. Khi nhân viên chuyển vị trí hoặc rời tổ chức, quyền cần được rà soát và thu hồi.

### 14.3. Chia sẻ bên ngoài

Với dữ liệu Mật hoặc Hạn chế, cần xác minh người nhận, thẩm quyền, điều khoản bảo mật, phương thức truyền và giới hạn sử dụng. Nếu dữ liệu chứa thông tin cá nhân, cần xem xét vai trò controller/processor, mục đích, căn cứ và nghĩa vụ liên quan.

### 14.4. Tạo bản dữ liệu phù hợp để chia sẻ

Có thể tạo bản trích xuất, tổng hợp hoặc che giấu trường nhạy cảm thay vì chia sẻ toàn bộ tập dữ liệu. Bản mới cần được đánh giá lại vì dữ liệu kết hợp hoặc siêu dữ liệu vẫn có thể tiết lộ thông tin. Cần lưu mối liên hệ giữa bản nguồn và bản chia sẻ khi cần truy vết.

## 15. Lưu giữ, hạ mức và tiêu hủy dữ liệu

Mức phân loại có liên quan đến cách lưu giữ và tiêu hủy, nhưng không tự quyết định thời hạn lưu giữ. Thời hạn phải dựa trên mục đích, nghĩa vụ pháp lý, hợp đồng, yêu cầu nghiệp vụ và chính sách được phê duyệt.

### 15.1. Lưu giữ

Ghi nhận thời hạn, căn cứ và chủ sở hữu. Dữ liệu hết mục đích cần được xem xét xóa, ẩn danh hoặc lưu trữ theo nghĩa vụ còn hiệu lực. Không nên giữ dữ liệu vô thời hạn chỉ vì dung lượng lưu trữ rẻ.

### 15.2. Hạ mức phân loại

Dữ liệu có thể được hạ mức khi nội dung, mục đích hoặc tác động thay đổi, nhưng cần chủ sở hữu đánh giá và phê duyệt. Ví dụ, một báo cáo tài chính chưa công bố có thể được hạ mức sau khi đã công bố chính thức, nếu không còn nội dung nhạy cảm khác.

Không nên hạ mức chỉ vì dữ liệu đã cũ. Dữ liệu lịch sử vẫn có thể nhạy cảm hoặc có giá trị điều tra, pháp lý và kinh doanh.

### 15.3. Tiêu hủy

Tiêu hủy cần phù hợp với phương tiện lưu trữ và mức độ nhạy cảm. Có thể gồm xóa an toàn, hủy vật mang tin, hủy khóa mã hóa hoặc xử lý bản sao theo quy trình. Cần xem xét bản sao lưu, bản lưu tại nhà cung cấp, thiết bị ngoại vi và dữ liệu đã xuất.

### 15.4. Bằng chứng tiêu hủy

Với dữ liệu quan trọng, cần lưu bằng chứng về phạm vi, phương pháp, thời điểm, người thực hiện và xác nhận. Không lưu nội dung dữ liệu đã tiêu hủy trong chính biên bản; chỉ lưu thông tin đủ để chứng minh quy trình.

## 16. Tự động hóa phân loại và giới hạn

Tổ chức có thể sử dụng công cụ để phát hiện mẫu dữ liệu, gợi ý nhãn và thực thi quy tắc. Tự động hóa giúp tăng độ bao phủ nhưng không thay thế trách nhiệm của chủ sở hữu.

### 16.1. Kỹ thuật tự động hóa

- Nhận diện mẫu như số định danh, email, tài khoản hoặc dữ liệu thanh toán.
- Phát hiện từ khóa, cụm từ hoặc mẫu tài liệu nhạy cảm.
- Phân tích metadata, vị trí và nguồn tạo dữ liệu.
- Áp dụng nhãn theo loại kho hoặc quy trình.
- Cảnh báo khi người dùng chia sẻ ra ngoài hoặc tải xuống.
- Ngăn chặn hoặc yêu cầu phê duyệt khi dữ liệu vượt chính sách.
- Phát hiện dữ liệu chưa có nhãn hoặc nhãn không nhất quán.

### 16.2. Sai số và ngữ cảnh

Một mẫu số có thể là mã đơn hàng chứ không phải số định danh. Một tài liệu có từ “mật” có thể đang mô tả quy trình công khai. Công cụ có thể bỏ sót dữ liệu trong ảnh, tệp nén, ngôn ngữ khác hoặc dữ liệu mã hóa.

Vì vậy, cần đánh giá độ chính xác, tỷ lệ dương tính giả và âm tính giả, tập dữ liệu huấn luyện, phạm vi hỗ trợ và cơ chế xử lý khi công cụ không chắc chắn. Với dữ liệu có tác động cao, cần xác nhận của người có thẩm quyền.

### 16.3. Kiểm soát mô hình và công cụ

Quy tắc tự động cần được kiểm thử, quản lý phiên bản và rà soát khi thay đổi sơ đồ phân loại. Nhật ký cần ghi nhận nhãn được gán tự động, người sửa nhãn và lý do. Không nên để một công cụ tự thay đổi mức phân loại của dữ liệu trọng yếu mà không có cơ chế giám sát.

## 17. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu dữ liệu | Quyết định và phê duyệt mức phân loại, mục đích, quyền truy cập và ngoại lệ |
| Data steward/người quản lý dữ liệu | Duy trì metadata, nhãn, chất lượng và rà soát theo lịch |
| Người tạo dữ liệu | Gán mức ban đầu theo hướng dẫn và báo cáo khi nội dung thay đổi |
| Người sử dụng dữ liệu | Tuân thủ quy tắc truy cập, chia sẻ, lưu trữ và tiêu hủy |
| An toàn thông tin | Xây dựng tiêu chí bảo vệ, kiểm soát kỹ thuật, giám sát và hỗ trợ đánh giá |
| Quyền riêng tư/pháp chế/tuân thủ | Xác định nghĩa vụ pháp lý, dữ liệu cá nhân và yêu cầu chuyên ngành |
| CNTT/nền tảng dữ liệu | Triển khai nhãn, quyền, mã hóa, lưu trữ, sao lưu và nhật ký |
| Quản lý nhà cung cấp | Chuyển yêu cầu phân loại thành điều khoản và giám sát bên xử lý |
| Quản lý rủi ro | Liên kết mức phân loại với risk register, khẩu vị và ưu tiên xử lý |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ và hiệu lực của quy trình phân loại |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng cần rõ ai có quyền quyết định và ai thực hiện. Người sử dụng dữ liệu không tự ý hạ mức phân loại để thuận tiện chia sẻ.

## 18. Hồ sơ và bằng chứng cần lưu

Để chứng minh việc phân loại có căn cứ và được duy trì, tổ chức nên lưu:

- Chính sách và sơ đồ phân loại đã phê duyệt.
- Danh mục dữ liệu và định danh tập dữ liệu.
- Chủ sở hữu, mục đích và hệ thống lưu trữ.
- Căn cứ đánh giá mức độ nhạy cảm và tác động.
- Nghĩa vụ pháp lý, hợp đồng hoặc tiêu chuẩn có liên quan.
- Nhãn và metadata được gán.
- Ma trận quy tắc xử lý theo mức phân loại.
- Phê duyệt chia sẻ, ngoại lệ và hạ mức.
- Kết quả rà soát và lịch sử thay đổi.
- Bằng chứng kiểm soát truy cập, mã hóa, chia sẻ và tiêu hủy.
- Kết quả kiểm tra chất lượng hoặc tự động hóa phân loại.
- Hồ sơ đào tạo và truyền thông cho người dùng.

Hồ sơ cần có nguồn, ngày cập nhật, người xác nhận và phiên bản. Không nên sao chép dữ liệu nhạy cảm vào hồ sơ quản trị nếu chỉ cần mã tham chiếu hoặc metadata.

## 19. Chỉ số theo dõi hiệu lực phân loại

Chỉ số giúp tổ chức đánh giá mức độ bao phủ, chất lượng và khả năng thực thi của sơ đồ phân loại.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ tập dữ liệu trọng yếu đã có chủ sở hữu | Mức độ rõ trách nhiệm | Chủ sở hữu cần còn hiệu lực và có thẩm quyền |
| Tỷ lệ tập dữ liệu đã được phân loại | Mức độ bao phủ | Phân biệt chưa phân loại với chưa xác minh |
| Tỷ lệ dữ liệu có nhãn phù hợp | Mức độ áp dụng trong hệ thống | Kiểm tra nhãn có phản ánh nội dung hiện tại |
| Số trường hợp chia sẻ sai mức | Hiệu lực quy tắc xử lý | Phân tích nguyên nhân và kênh chia sẻ |
| Số ngoại lệ đang còn hiệu lực | Quy mô rủi ro được chấp nhận | Theo dõi người phê duyệt và ngày hết hạn |
| Tỷ lệ rà soát đúng hạn | Mức độ duy trì phân loại | Kiểm tra nội dung rà soát, không chỉ ngày cập nhật |
| Tỷ lệ kho dữ liệu có kiểm soát theo mức | Mức độ triển khai kỹ thuật | Đối chiếu cấu hình và quyền thực tế |
| Số bản sao dữ liệu nhạy cảm ngoài kho được quản lý | Mức độ rò rỉ bản sao | Kết hợp phát hiện endpoint, email và cloud |
| Tỷ lệ dữ liệu hết hạn đã xử lý | Hiệu lực lưu giữ và tiêu hủy | Cần xem cả bản sao và subprocessor |
| Tỷ lệ cảnh báo phân loại tự động được xác nhận đúng | Chất lượng tự động hóa | Phân tích dương tính giả và âm tính giả |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, kỳ đo, chủ sở hữu và ngưỡng hành động. Tỷ lệ phân loại cao không tự động chứng minh dữ liệu được bảo vệ tốt; cần kiểm tra xem nhãn có được chuyển thành kiểm soát và hành vi thực tế hay không.

## 20. Ví dụ thực tế: phân loại dữ liệu khách hàng

Một doanh nghiệp bán lẻ lưu thông tin khách hàng trong hệ thống CRM. Tập dữ liệu gồm mã khách hàng, tên, email, số điện thoại, địa chỉ giao hàng, lịch sử đơn hàng, ghi chú hỗ trợ và thông tin thanh toán được mã tham chiếu từ cổng thanh toán.

### 20.1. Nhận diện và chủ sở hữu

Chủ sở hữu nghiệp vụ là bộ phận chăm sóc khách hàng; nhóm quản lý dữ liệu duy trì metadata; CNTT vận hành CRM; an toàn thông tin xác định yêu cầu bảo vệ; pháp chế/quyền riêng tư đánh giá nghĩa vụ liên quan đến dữ liệu cá nhân.

### 20.2. Đánh giá nội dung

Tên, email, số điện thoại và địa chỉ có thể nhận diện khách hàng. Lịch sử đơn hàng có thể tiết lộ thói quen mua sắm. Ghi chú hỗ trợ có thể chứa thông tin khách hàng tự cung cấp ngoài dự kiến. Mã tham chiếu thanh toán có thể không phải số thẻ đầy đủ nhưng vẫn cần kiểm tra khả năng liên kết và nghĩa vụ hợp đồng.

### 20.3. Phân loại minh họa

| Thành phần | Mức minh họa | Lý do |
|---|---|---|
| Mã khách hàng | Mật | Có thể liên kết với hồ sơ cá nhân trong CRM |
| Tên và thông tin liên hệ | Mật | Có thể nhận diện và liên hệ cá nhân |
| Địa chỉ giao hàng | Mật | Tiết lộ thông tin vị trí và liên hệ |
| Lịch sử đơn hàng | Mật | Có thể tiết lộ hành vi mua sắm |
| Ghi chú hỗ trợ | Mật hoặc Hạn chế tùy nội dung | Có thể chứa thông tin đặc biệt nhạy cảm ngoài dự kiến |
| Thống kê tổng hợp đủ lớn | Có thể là Nội bộ hoặc Công khai sau rà soát | Phụ thuộc khả năng tái nhận diện và mục đích công bố |

Mức cuối cùng phải theo sơ đồ được tổ chức phê duyệt và pháp luật áp dụng. Bảng chỉ minh họa cách suy luận, không phải kết luận pháp lý cho mọi doanh nghiệp.

### 20.4. Quy tắc xử lý

- Chỉ nhân viên có nhu cầu công việc mới được truy cập hồ sơ khách hàng.
- Quyền xuất dữ liệu hàng loạt cần được giới hạn và giám sát.
- Dữ liệu truyền đến nhà cung cấp phải có mục đích, hợp đồng và biện pháp bảo vệ phù hợp.
- Tệp xuất cần giữ nhãn và được lưu trong kho được quản lý.
- Dữ liệu thử nghiệm ưu tiên dùng dữ liệu tổng hợp hoặc đã ẩn danh phù hợp.
- Ghi chú hỗ trợ cần có hướng dẫn không thu thập thông tin xác thực hoặc dữ liệu không cần thiết.
- Dữ liệu hết mục đích được xử lý theo lịch lưu giữ và nghĩa vụ áp dụng.

### 20.5. Thay đổi và rà soát

Nếu doanh nghiệp muốn dùng lịch sử đơn hàng cho phân tích tiếp thị mới, cần đánh giá lại mục đích, phạm vi dữ liệu, quyền truy cập, căn cứ xử lý và bên nhận. Nếu dữ liệu được tổng hợp, cần đánh giá khả năng nhận diện lại cá nhân trước khi hạ mức phân loại hoặc công bố.

## 21. Những sai lầm thường gặp

- **Chỉ đặt nhãn mà không có quy tắc:** người dùng không biết phải lưu, chia sẻ hoặc tiêu hủy ra sao.
- **Phân loại theo tên tệp:** bỏ qua nội dung, ngữ cảnh và dữ liệu được nhúng.
- **Chỉ xem tính bảo mật:** bỏ qua toàn vẹn, sẵn sàng, quyền riêng tư và nghĩa vụ lưu giữ.
- **Quá nhiều mức phân loại:** người dùng khó phân biệt và gán nhãn không nhất quán.
- **Quá ít mức phân loại:** không phản ánh được khác biệt về tác động và kiểm soát.
- **Cho rằng nội bộ nghĩa là ai cũng được xem:** bỏ qua nhu cầu công việc và quyền tối thiểu.
- **Coi dữ liệu chưa gắn nhãn là công khai:** tạo khoảng trống bảo vệ.
- **Bỏ quên bản sao và dữ liệu dẫn xuất:** chỉ bảo vệ kho nguồn, không kiểm soát tệp xuất, log và backup.
- **Hạ mức vì dữ liệu đã cũ:** bỏ qua giá trị lịch sử, pháp lý hoặc điều tra.
- **Nhầm giả danh với ẩn danh:** đánh giá thấp khả năng tái nhận diện.
- **Để công cụ tự động quyết định hoàn toàn:** không quản lý sai số và ngữ cảnh.
- **Không liên kết với nhà cung cấp:** dữ liệu đã phân loại nhưng điều khoản và kiểm soát bên xử lý không phản ánh mức bảo vệ.
- **Không rà soát khi mục đích thay đổi:** tiếp tục dùng nhãn cũ cho hoạt động mới.
- **Không có chủ sở hữu:** không ai chịu trách nhiệm giải quyết bất đồng hoặc phê duyệt ngoại lệ.

## 22. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức lưu trữ dữ liệu trong kho phân tích dùng chung. Kho gồm dữ liệu giao dịch, thông tin liên hệ khách hàng, nhật ký truy cập, báo cáo doanh thu chưa công bố và dữ liệu tổng hợp theo nhóm. Nhiều nhóm nghiệp vụ có quyền truy cập đọc; một nhóm phân tích có thể xuất dữ liệu ra tệp để làm việc ngoại tuyến. Nhà cung cấp đám mây quản lý hạ tầng và một subprocessor hỗ trợ giám sát.

Hãy thực hiện các yêu cầu sau:

1. Xác định các tập dữ liệu và trường dữ liệu cần được phân loại riêng.
2. Đề xuất mức phân loại theo một sơ đồ có định nghĩa rõ và giải thích tác động nếu tiết lộ, sửa đổi hoặc mất.
3. Xác định những bản sao, log, tệp xuất và dữ liệu dẫn xuất cần kế thừa hoặc được đánh giá lại.
4. Thiết kế ma trận quyền truy cập và quy tắc chia sẻ cho nhóm nghiệp vụ, nhóm phân tích và nhà cung cấp.
5. Xác định bằng chứng cần lưu để chứng minh mức phân loại và kiểm soát được áp dụng.
6. Đề xuất sự kiện kích hoạt rà soát khi mục đích phân tích hoặc nhà cung cấp thay đổi.

Một phương án tốt cần nhận diện báo cáo doanh thu chưa công bố và thông tin khách hàng là dữ liệu cần bảo vệ; nhật ký có thể chứa định danh hoặc thông tin kỹ thuật nhạy cảm; dữ liệu tổng hợp chỉ có thể hạ mức sau khi đánh giá khả năng tái nhận diện. Quyền xuất dữ liệu ngoại tuyến cần được giới hạn, ghi nhận và bảo vệ theo mức phân loại. Nhà cung cấp và subprocessor cần được đánh giá theo dữ liệu họ có thể tiếp cận, vị trí xử lý, quyền quản trị và nghĩa vụ hợp đồng. Khi mục đích, trường dữ liệu hoặc chuỗi cung ứng thay đổi, chủ sở hữu cần rà soát lại phân loại và kiểm soát.

## Kết luận

Data classification giúp tổ chức xác định dữ liệu cần được bảo vệ ở mức nào dựa trên độ nhạy cảm, tác động, mục đích và nghĩa vụ áp dụng. Một chương trình hiệu quả cần có sơ đồ phân loại dễ hiểu, chủ sở hữu rõ ràng, quy trình đánh giá nhất quán và quy tắc xử lý gắn với từng mức. Việc phân loại phải bao phủ dữ liệu gốc, bản sao, dữ liệu dẫn xuất, nhật ký, bản sao lưu và dữ liệu do nhà cung cấp xử lý; đồng thời được rà soát khi nội dung hoặc bối cảnh thay đổi. Khi nhãn được chuyển thành kiểm soát truy cập, chia sẻ, lưu trữ, lưu giữ và tiêu hủy có thể kiểm chứng, tổ chức có cơ sở quản trị dữ liệu và rủi ro an toàn thông tin tốt hơn.
