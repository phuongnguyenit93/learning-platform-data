# Nhà cung cấp thuộc phạm vi

Nhà cung cấp có thể tham gia trực tiếp vào việc xử lý dữ liệu, vận hành hệ thống, duy trì dịch vụ hoặc hỗ trợ các quy trình quan trọng của tổ chức. Vì vậy, phạm vi quản trị và quản lý rủi ro an toàn thông tin cần xác định rõ nhà cung cấp nào có liên quan, dịch vụ nào họ cung cấp, dữ liệu và hệ thống nào bị ảnh hưởng, cũng như trách nhiệm của mỗi bên.

Trong module **SECURITY_GOVERNANCE_RISK**, việc xác định nhà cung cấp thuộc phạm vi giúp tổ chức hiểu các phụ thuộc bên ngoài có thể tác động đến mục tiêu bảo mật và hoạt động. Kết quả của công việc này là một danh mục nhà cung cấp có căn cứ, ranh giới đánh giá rõ ràng và mức giám sát tương xứng với rủi ro.

## 1. Vì sao nhà cung cấp cần được đưa vào phạm vi governance?

Nhiều hoạt động quan trọng được thực hiện bởi bên ngoài tổ chức: lưu trữ đám mây, vận hành trung tâm dữ liệu, cung cấp phần mềm, xử lý thanh toán, hỗ trợ kỹ thuật, truyền dẫn mạng, sao lưu, giám sát an ninh hoặc xử lý dữ liệu nhân sự. Một sự cố tại nhà cung cấp có thể lan sang tổ chức dù hệ thống nội bộ không bị tấn công trực tiếp.

Ví dụ, một nền tảng quản lý nhân sự bên ngoài có thể lưu thông tin định danh, hợp đồng và dữ liệu lương. Nếu tài khoản quản trị của nhà cung cấp bị chiếm quyền, dữ liệu của tổ chức có thể bị lộ. Nếu dịch vụ ngừng hoạt động trong kỳ trả lương, quy trình nội bộ cũng bị gián đoạn. Rủi ro vì vậy liên quan đồng thời đến bảo mật dữ liệu, tính sẵn sàng của dịch vụ, nghĩa vụ hợp đồng và uy tín.

Nhà cung cấp cần được xem xét trong phạm vi khi có một hoặc nhiều mối liên hệ sau:

- Được truy cập, tiếp nhận, lưu trữ, truyền tải hoặc xử lý dữ liệu của tổ chức hay khách hàng.
- Có quyền truy cập vào hệ thống, mạng, tài khoản, thiết bị hoặc môi trường vận hành của tổ chức.
- Cung cấp dịch vụ hoặc thành phần công nghệ mà một quy trình quan trọng phụ thuộc vào.
- Có thể ảnh hưởng đến tính bí mật, toàn vẹn hoặc sẵn sàng của tài sản và dịch vụ.
- Thực hiện một hoạt động thuộc trách nhiệm, nghĩa vụ pháp lý hoặc cam kết hợp đồng của tổ chức.
- Sử dụng nhà thầu phụ hoặc dịch vụ phụ trợ có thể tạo thêm điểm phụ thuộc hoặc đường truy cập.

Việc đưa nhà cung cấp vào phạm vi không có nghĩa mọi nhà cung cấp đều phải trải qua cùng một mức đánh giá. Tổ chức cần sàng lọc toàn bộ quan hệ có liên quan, sau đó xác định mức độ quan trọng và chiều sâu kiểm soát phù hợp.

## 2. Hiểu đúng ranh giới của nhà cung cấp

Một nhà cung cấp có thể cung cấp nhiều dịch vụ với mức độ rủi ro khác nhau. Ngược lại, một dịch vụ có thể được nhiều đơn vị cùng cung cấp hoặc phụ thuộc vào một chuỗi nhà thầu phụ. Vì vậy, nên xác định phạm vi theo **quan hệ cung cấp dịch vụ và luồng phụ thuộc**, không chỉ theo tên pháp nhân.

Cần phân biệt các đối tượng sau:

- **Nhà cung cấp:** tổ chức hoặc cá nhân bên ngoài cung cấp sản phẩm, dịch vụ, nhân lực hoặc năng lực cho tổ chức.
- **Dịch vụ được cung cấp:** hoạt động hoặc kết quả mà tổ chức nhận từ nhà cung cấp, chẳng hạn lưu trữ dữ liệu, hỗ trợ vận hành hoặc xử lý thanh toán.
- **Tài sản và dữ liệu liên quan:** thông tin, hệ thống, thiết bị, tài khoản, cấu hình hoặc hồ sơ mà dịch vụ sử dụng hay có thể tác động.
- **Nhà thầu phụ:** bên do nhà cung cấp thuê hoặc sử dụng để thực hiện một phần dịch vụ.
- **Phụ thuộc bên thứ ba:** dịch vụ, nền tảng hoặc hạ tầng khác mà nhà cung cấp dựa vào để cung cấp dịch vụ cho tổ chức.

Ví dụ, tổ chức ký hợp đồng với một công ty cung cấp phần mềm quản lý khách hàng. Phần mềm có thể được vận hành trên nền tảng đám mây của một nhà cung cấp khác, gửi email qua một dịch vụ truyền tin khác và sử dụng đơn vị hỗ trợ kỹ thuật ở một quốc gia khác. Phạm vi đánh giá cần nhận diện ít nhất nhà cung cấp phần mềm, dịch vụ đám mây, các luồng dữ liệu và các phụ thuộc quan trọng đã biết. Tổ chức cũng cần xác định mức độ minh bạch mà nhà cung cấp chính có thể cung cấp về các bên phụ trợ.

Ranh giới nên trả lời được bốn câu hỏi:

1. Tổ chức đang nhận dịch vụ hoặc sản phẩm nào?
2. Nhà cung cấp có thể truy cập hoặc ảnh hưởng đến tài sản nào?
3. Dịch vụ phụ thuộc vào những bên và thành phần nào?
4. Phần trách nhiệm nào do tổ chức giữ lại, phần nào được giao cho nhà cung cấp thực hiện?

## 3. Tiêu chí xác định nhà cung cấp thuộc phạm vi

Tổ chức nên thiết lập tiêu chí sàng lọc trước khi lập danh sách. Các tiêu chí cần phản ánh mục tiêu, mức độ nhạy cảm của dữ liệu, mức quan trọng của dịch vụ và nghĩa vụ của tổ chức.

| Tiêu chí | Câu hỏi sàng lọc | Dấu hiệu cần xem xét |
|---|---|---|
| Truy cập dữ liệu | Nhà cung cấp có nhận hoặc xử lý dữ liệu của tổ chức không? | Dữ liệu cá nhân, dữ liệu tài chính, thông tin xác thực, mã nguồn hoặc dữ liệu mật |
| Truy cập hệ thống | Nhà cung cấp có tài khoản hoặc kết nối vào môi trường của tổ chức không? | Tài khoản đặc quyền, VPN, API, truy cập từ xa, quyền hỗ trợ |
| Tầm quan trọng dịch vụ | Nếu dịch vụ ngừng, hoạt động nào bị ảnh hưởng? | Quy trình cốt lõi, dịch vụ khách hàng, thanh toán, định danh hoặc liên lạc |
| Tác động bảo mật | Sự cố ở nhà cung cấp có thể gây hậu quả nào? | Lộ dữ liệu, sửa đổi dữ liệu, mất dịch vụ hoặc gián đoạn vận hành |
| Nghĩa vụ và cam kết | Dịch vụ có liên quan đến yêu cầu pháp lý, hợp đồng hoặc cam kết với khách hàng không? | Xử lý dữ liệu thay mặt tổ chức, lưu trữ hồ sơ bắt buộc, dịch vụ được thuê ngoài |
| Khả năng thay thế | Có thể thay thế nhà cung cấp trong thời gian chấp nhận được không? | Công nghệ độc quyền, thời gian chuyển đổi dài, thiếu phương án dự phòng |
| Phụ thuộc chuỗi cung ứng | Nhà cung cấp có dùng nhà thầu phụ hoặc nền tảng khác không? | Hạ tầng đám mây, trung tâm dữ liệu, đơn vị xử lý dữ liệu, dịch vụ định danh |

Một tiêu chí riêng lẻ không phải lúc nào cũng đủ để kết luận. Chẳng hạn, nhà cung cấp không trực tiếp lưu dữ liệu nhưng có quyền quản trị máy chủ vẫn có thể tạo rủi ro cao. Một nhà cung cấp chỉ lưu dữ liệu công khai nhưng duy trì dịch vụ thiết yếu cũng có thể cần được quản lý chặt về tính sẵn sàng.

Có thể sử dụng quy tắc sàng lọc ban đầu:

- Nếu nhà cung cấp có quyền truy cập hệ thống hoặc dữ liệu nhạy cảm, đưa quan hệ đó vào danh mục đánh giá.
- Nếu dịch vụ hỗ trợ quy trình quan trọng hoặc khó thay thế, đánh giá mức phụ thuộc và khả năng gián đoạn.
- Nếu nhà cung cấp không truy cập dữ liệu và không ảnh hưởng đáng kể đến hệ thống hay hoạt động, ghi nhận kết quả sàng lọc và lý do áp dụng mức giám sát thấp hơn.
- Nếu thông tin chưa đủ để kết luận, ghi trạng thái cần xác minh và giao người chịu trách nhiệm thu thập dữ liệu.

Quy tắc này giúp sàng lọc nhất quán. Tổ chức vẫn cần xem xét các ngoại lệ theo bối cảnh cụ thể, đặc biệt khi có nghĩa vụ bắt buộc hoặc rủi ro có tác động lớn.

## 4. Phân loại mức độ quan trọng của nhà cung cấp

Sau khi xác định quan hệ có liên quan, tổ chức phân loại mức độ quan trọng để phân bổ nguồn lực đánh giá và giám sát. Một mô hình đơn giản có thể có bốn mức:

| Mức | Đặc điểm tham khảo | Cách quản lý phù hợp |
|---|---|---|
| Trọng yếu | Dịch vụ thiết yếu; ảnh hưởng lớn đến dữ liệu nhạy cảm, hệ thống trọng yếu hoặc khả năng duy trì hoạt động; khó thay thế | Thẩm định sâu, phê duyệt theo cấp có thẩm quyền, điều khoản chặt chẽ, giám sát thường xuyên và kế hoạch thoát |
| Cao | Có quyền truy cập đáng kể hoặc xử lý dữ liệu quan trọng; sự cố gây tác động lớn nhưng có phương án thay thế | Đánh giá bảo mật chi tiết, xác minh kiểm soát, theo dõi chỉ số và rà soát định kỳ |
| Trung bình | Phạm vi truy cập hạn chế hoặc tác động gián tiếp; có thể thay thế với chi phí và thời gian có thể quản lý | Sàng lọc có cấu trúc, yêu cầu kiểm soát cơ bản và rà soát theo chu kỳ |
| Thấp | Không xử lý dữ liệu nhạy cảm, không có quyền truy cập hệ thống và ít ảnh hưởng đến hoạt động | Ghi nhận thông tin, kiểm tra điều kiện cơ bản và đánh giá lại khi phạm vi thay đổi |

Tên mức và ngưỡng phân loại cần được tổ chức định nghĩa. Không nên mặc định rằng mọi dịch vụ đám mây đều trọng yếu hoặc mọi nhà cung cấp nhỏ đều có rủi ro thấp. Quy mô doanh nghiệp không thay thế cho đánh giá về quyền truy cập, dữ liệu, mức phụ thuộc và hậu quả.

Khi phân loại, hãy xem xét đồng thời:

- Mức nhạy cảm và khối lượng dữ liệu được xử lý.
- Phạm vi quyền truy cập và khả năng thực hiện thay đổi.
- Tầm quan trọng của dịch vụ đối với hoạt động.
- Thời gian gián đoạn tối đa có thể chấp nhận.
- Khả năng thay thế, chuyển dữ liệu và khôi phục dịch vụ.
- Vị trí xử lý dữ liệu và các yêu cầu liên quan.
- Mức độ phụ thuộc vào nhà thầu phụ hoặc hạ tầng dùng chung.

Nếu một nhà cung cấp hỗ trợ nhiều dịch vụ, có thể phân loại từng dịch vụ trước rồi xác định mức giám sát tổng thể dựa trên quan hệ có rủi ro cao nhất hoặc mức tác động tổng hợp. Cách làm này tránh bỏ sót dịch vụ quan trọng chỉ vì nhà cung cấp còn cung cấp những dịch vụ thông thường khác.

## 5. Xây dựng danh mục nhà cung cấp trong phạm vi

Danh mục nhà cung cấp là cơ sở để biết tổ chức đang phụ thuộc vào ai và ai chịu trách nhiệm quản lý từng quan hệ. Danh mục cần được cập nhật từ nhiều nguồn, vì bộ phận mua sắm thường không nắm hết các dịch vụ công nghệ được triển khai trực tiếp bởi từng đơn vị.

Nguồn thông tin có thể gồm:

- Hồ sơ mua sắm, hợp đồng, đơn đặt hàng và danh sách đối tác.
- Danh mục ứng dụng, hệ thống, hạ tầng và dịch vụ đám mây.
- Danh sách tài khoản bên ngoài, tài khoản hỗ trợ và kết nối từ xa.
- Hồ sơ xử lý dữ liệu, sơ đồ luồng dữ liệu và tích hợp API.
- Danh sách đơn vị thuê ngoài, tư vấn, bảo trì và hỗ trợ vận hành.
- Hồ sơ quản lý liên tục kinh doanh, kế hoạch khôi phục và phụ thuộc dịch vụ.
- Trao đổi với chủ sở hữu quy trình, chủ sở hữu hệ thống và bộ phận pháp chế.

Thông tin tối thiểu nên có trong danh mục:

| Trường thông tin | Mục đích |
|---|---|
| Mã và tên nhà cung cấp | Nhận diện duy nhất và tránh trùng lặp |
| Dịch vụ hoặc sản phẩm | Làm rõ nội dung tổ chức nhận được |
| Đơn vị sử dụng và chủ sở hữu quan hệ | Xác định người chịu trách nhiệm nội bộ |
| Chủ sở hữu dịch vụ hoặc rủi ro | Xác định người đánh giá và theo dõi rủi ro |
| Dữ liệu được xử lý | Nhận diện loại dữ liệu, mức phân loại và mục đích |
| Quyền truy cập | Ghi nhận hệ thống, loại tài khoản, phạm vi và phương thức truy cập |
| Vị trí cung cấp hoặc xử lý | Hiểu địa điểm vận hành, lưu trữ và xử lý dữ liệu |
| Nhà thầu phụ quan trọng | Ghi nhận các phụ thuộc đã biết |
| Mức độ quan trọng | Xác định chiều sâu thẩm định và giám sát |
| Hợp đồng và thời hạn | Theo dõi điều khoản, gia hạn, chấm dứt và rà soát |
| Trạng thái đánh giá | Biết quan hệ đã sàng lọc, thẩm định, phê duyệt hay còn thiếu thông tin |
| Ngày rà soát gần nhất | Theo dõi tính cập nhật của hồ sơ |

Danh mục nên liên kết đến hồ sơ đánh giá, hợp đồng, quyết định chấp nhận rủi ro và bằng chứng kiểm soát. Cần kiểm soát quyền xem và sửa danh mục vì nó có thể chứa thông tin về hệ thống, quyền truy cập và quan hệ cung cấp dịch vụ nhạy cảm.

## 6. Đánh giá nhà thầu phụ và chuỗi cung ứng

Rủi ro có thể phát sinh từ một bên mà tổ chức không ký hợp đồng trực tiếp. Nhà cung cấp chính có thể dùng hạ tầng đám mây, đơn vị hỗ trợ, dịch vụ phân tích, trung tâm dữ liệu hoặc nhà xử lý dữ liệu phụ. Đây là các mắt xích trong chuỗi cung ứng cần được xem xét theo mức độ ảnh hưởng.

Tổ chức nên yêu cầu nhà cung cấp chính công bố các nhà thầu phụ quan trọng có liên quan đến dịch vụ. Thông tin cần quan tâm gồm:

- Tên hoặc loại hình nhà thầu phụ và vai trò trong dịch vụ.
- Dữ liệu, hệ thống hoặc thành phần mà bên đó có thể truy cập.
- Địa điểm cung cấp dịch vụ và xử lý dữ liệu khi có liên quan.
- Cách nhà cung cấp chính thẩm định, phê duyệt và giám sát nhà thầu phụ.
- Cơ chế thông báo trước khi thay đổi nhà thầu phụ quan trọng.
- Trách nhiệm xử lý sự cố và hỗ trợ điều tra xuyên suốt chuỗi cung ứng.

Không phải lúc nào tổ chức cũng cần thẩm định trực tiếp mọi nhà thầu phụ. Mức độ cần thiết phụ thuộc vào rủi ro, khả năng tiếp cận thông tin và mức ảnh hưởng. Với nhà thầu phụ trọng yếu, tổ chức có thể yêu cầu bằng chứng độc lập, quyền kiểm tra phù hợp hoặc thông tin chi tiết hơn về kiểm soát. Với phụ thuộc ít quan trọng, có thể dựa vào cam kết và kết quả giám sát của nhà cung cấp chính.

Cần nhận diện cả rủi ro tập trung. Nhiều dịch vụ khác nhau có thể cùng phụ thuộc vào một nền tảng đám mây, nhà cung cấp định danh hoặc đường truyền. Khi phụ thuộc chung gặp sự cố, nhiều quy trình có thể gián đoạn đồng thời. Vì vậy, đánh giá từng hợp đồng riêng lẻ có thể chưa phản ánh đầy đủ mức rủi ro ở cấp tổ chức.

## 7. Gắn phạm vi với vòng đời nhà cung cấp

Nhà cung cấp cần được quản lý từ khi phát sinh nhu cầu đến khi kết thúc quan hệ. Nếu chỉ đánh giá lúc ký hợp đồng, tổ chức có thể bỏ qua thay đổi quyền truy cập, mở rộng phạm vi xử lý dữ liệu hoặc suy giảm chất lượng kiểm soát trong quá trình vận hành.

Một vòng đời tham khảo gồm:

1. **Đề xuất nhu cầu:** đơn vị sử dụng mô tả dịch vụ, mục tiêu, dữ liệu, hệ thống và yêu cầu hoạt động.
2. **Sàng lọc phạm vi:** xác định quan hệ có liên quan đến an toàn thông tin, dữ liệu, hoạt động trọng yếu hoặc nghĩa vụ của tổ chức hay không.
3. **Phân loại rủi ro:** đánh giá mức quan trọng và xác định chiều sâu thẩm định.
4. **Thẩm định trước khi lựa chọn:** xem xét năng lực, kiểm soát bảo mật, quyền truy cập, xử lý dữ liệu, khả năng liên tục và chuỗi nhà thầu phụ.
5. **Phê duyệt và ký kết:** ghi nhận rủi ro, điều kiện, trách nhiệm, quyền kiểm tra và cấp phê duyệt.
6. **Triển khai dịch vụ:** kiểm tra cấu hình, tích hợp, tài khoản, luồng dữ liệu và bằng chứng trước khi đưa vào sử dụng.
7. **Theo dõi vận hành:** giám sát sự cố, thay đổi, chỉ số dịch vụ, kết quả kiểm soát và hành động khắc phục.
8. **Gia hạn hoặc thay đổi:** đánh giá lại khi có thay đổi quan trọng về dịch vụ, dữ liệu, công nghệ, địa điểm hoặc nhà thầu phụ.
9. **Kết thúc quan hệ:** thu hồi quyền, hoàn trả hoặc xóa dữ liệu, chuyển giao dịch vụ và lưu bằng chứng đóng quan hệ.

Luồng xử lý có thể được thể hiện như sau:

~~~mermaid
flowchart TD
    A[Nhu cầu sử dụng dịch vụ] --> B[Sàng lọc quan hệ nhà cung cấp]
    B --> C{Có ảnh hưởng đến dữ liệu, hệ thống hoặc hoạt động?}
    C -->|Không đáng kể| D[Ghi nhận căn cứ và mức giám sát cơ bản]
    C -->|Có| E[Phân loại mức độ quan trọng]
    E --> F[Thẩm định theo mức rủi ro]
    F --> G{Đáp ứng yêu cầu và được phê duyệt?}
    G -->|Chưa| H[Bổ sung kiểm soát hoặc chọn phương án khác]
    H --> F
    G -->|Có| I[Ký kết và triển khai]
    I --> J[Theo dõi, rà soát và quản lý thay đổi]
    J --> K{Gia hạn, thay đổi hay kết thúc?}
    K -->|Tiếp tục| J
    K -->|Thay đổi| F
    K -->|Kết thúc| L[Thu hồi quyền, xử lý dữ liệu và đóng hồ sơ]
~~~

Quy trình cần có điểm dừng rõ ràng. Ví dụ, dịch vụ có quyền truy cập dữ liệu nhạy cảm không nên được đưa vào vận hành trước khi các yêu cầu bảo mật và quyền truy cập cần thiết được phê duyệt.

## 8. Nội dung thẩm định tương ứng với phạm vi

Thẩm định cần tập trung vào cách nhà cung cấp bảo vệ dịch vụ mà tổ chức thực sự sử dụng. Một bộ câu hỏi chung có thể làm cơ sở, sau đó bổ sung câu hỏi theo loại dịch vụ.

| Chủ đề | Nội dung cần xác minh |
|---|---|
| Quản trị an toàn thông tin | Chính sách, trách nhiệm, quản lý rủi ro và cơ chế giám sát |
| Quản lý truy cập | Xác thực, phân quyền, tài khoản đặc quyền, truy cập hỗ trợ và thu hồi quyền |
| Bảo vệ dữ liệu | Phân loại, mã hóa, lưu trữ, truyền tải, sao lưu, lưu giữ và xóa dữ liệu |
| Vận hành an toàn | Quản lý cấu hình, lỗ hổng, bản vá, nhật ký và giám sát |
| Ứng phó sự cố | Thông báo, phối hợp điều tra, bảo toàn bằng chứng và khắc phục |
| Liên tục kinh doanh | Sao lưu, dự phòng, khôi phục, kiểm thử và mục tiêu thời gian phục hồi |
| Nhân sự | Kiểm tra phù hợp theo yêu cầu, cam kết bảo mật và đào tạo |
| Nhà thầu phụ | Phê duyệt, kiểm soát, thông báo thay đổi và giám sát chuỗi cung ứng |
| Tuân thủ và bảo đảm | Bằng chứng kiểm soát, báo cáo đánh giá độc lập và xử lý phát hiện |
| Kết thúc dịch vụ | Trả dữ liệu, xóa dữ liệu, thu hồi tài khoản và hỗ trợ chuyển đổi |

Bằng chứng có thể gồm mô tả kiểm soát, kết quả đánh giá độc lập, chứng nhận phù hợp với phạm vi dịch vụ, báo cáo kiểm thử, chính sách, quy trình, kết quả diễn tập và điều khoản hợp đồng. Cần kiểm tra phạm vi, thời kỳ, ngoại lệ và dịch vụ được bao phủ trong từng bằng chứng. Một chứng nhận của công ty không tự động chứng minh mọi dịch vụ mà công ty cung cấp đều nằm trong phạm vi chứng nhận.

Nếu bằng chứng chưa đầy đủ, hãy ghi rõ khoảng trống, mức độ ảnh hưởng, biện pháp bù đắp và thời hạn bổ sung. Không nên coi bảng câu hỏi tự khai của nhà cung cấp là bằng chứng độc lập duy nhất đối với một dịch vụ trọng yếu.

## 9. Đưa yêu cầu governance vào hợp đồng

Hợp đồng và phụ lục an toàn thông tin chuyển yêu cầu quản trị thành nghĩa vụ mà hai bên có thể thực hiện và kiểm tra. Nội dung cụ thể phụ thuộc vào loại dịch vụ, dữ liệu và yêu cầu pháp lý, nhưng thường cần xem xét:

- Mô tả dịch vụ, phạm vi, địa điểm và các giả định quan trọng.
- Vai trò, trách nhiệm và đầu mối liên hệ của hai bên.
- Mục đích xử lý dữ liệu, loại dữ liệu, quyền truy cập và yêu cầu bảo vệ.
- Yêu cầu xác thực, phân quyền, mã hóa, sao lưu và lưu nhật ký khi phù hợp.
- Thời hạn và cách thức thông báo sự cố; trách nhiệm phối hợp điều tra và khắc phục.
- Cam kết về tính sẵn sàng, hỗ trợ khôi phục và mức dịch vụ.
- Quyền nhận báo cáo, kiểm tra hoặc yêu cầu bằng chứng phù hợp.
- Điều kiện sử dụng, thay đổi và giám sát nhà thầu phụ.
- Nghĩa vụ thông báo khi thay đổi quan trọng về dịch vụ, địa điểm hoặc kiểm soát.
- Quy định lưu giữ, hoàn trả, xóa dữ liệu và thu hồi quyền khi kết thúc.
- Cách xử lý vi phạm, phát hiện chưa khắc phục và tranh chấp trách nhiệm.

Điều khoản phải phù hợp với thực tế dịch vụ và có người chịu trách nhiệm theo dõi. Một điều khoản yêu cầu thông báo sự cố trong thời hạn cụ thể chỉ có ý nghĩa khi hai bên biết đầu mối tiếp nhận, kênh thông báo và cách phối hợp ngoài giờ.

Pháp chế, mua sắm, an toàn thông tin, chủ sở hữu dịch vụ và đơn vị xử lý dữ liệu nên phối hợp rà soát. Chủ sở hữu nghiệp vụ cần xác nhận dịch vụ đáp ứng nhu cầu; bộ phận an toàn thông tin xác định yêu cầu kiểm soát; pháp chế xem xét nghĩa vụ và cách diễn đạt; mua sắm quản lý quy trình lựa chọn và hợp đồng.

## 10. Phân định trách nhiệm giữa tổ chức và nhà cung cấp

Thuê ngoài hoạt động không làm mất trách nhiệm của tổ chức đối với mục tiêu, dữ liệu và nghĩa vụ mà tổ chức phải bảo đảm. Hợp đồng có thể phân công nhà cung cấp vận hành một biện pháp, nhưng tổ chức vẫn cần xác định ai giám sát và ai quyết định khi rủi ro vượt giới hạn.

| Vai trò nội bộ | Trách nhiệm với nhà cung cấp |
|---|---|
| Chủ sở hữu dịch vụ | Xác định yêu cầu hoạt động, mức độ quan trọng và chấp nhận tác động đến dịch vụ |
| Chủ sở hữu rủi ro | Theo dõi rủi ro của quan hệ, đề xuất xử lý và trình quyết định chấp nhận theo thẩm quyền |
| An toàn thông tin | Xây tiêu chí, hướng dẫn thẩm định, đánh giá bằng chứng và theo dõi phát hiện |
| Mua sắm hoặc quản lý nhà cung cấp | Duy trì hồ sơ, điều phối lựa chọn, hợp đồng, gia hạn và đánh giá hiệu suất |
| Pháp chế hoặc quyền riêng tư | Tư vấn nghĩa vụ, điều khoản, xử lý dữ liệu và yêu cầu thông báo |
| Công nghệ thông tin | Quản lý tích hợp, tài khoản, kết nối, cấu hình và thu hồi truy cập |
| Kiểm toán nội bộ | Đánh giá độc lập về thiết kế và hiệu quả của quy trình quản lý nhà cung cấp |

Nhà cung cấp chịu trách nhiệm thực hiện các nghĩa vụ đã cam kết, thông báo sự cố, cung cấp bằng chứng và phối hợp khắc phục theo hợp đồng. Tổ chức cần có đầu mối nội bộ chịu trách nhiệm tổng hợp thông tin và bảo đảm các vấn đề được đưa đến đúng cấp quyết định.

Có thể dùng ma trận RACI để làm rõ ai thực hiện (R), ai chịu trách nhiệm cuối cùng (A), ai được tham vấn (C) và ai cần được thông báo (I). Với mỗi hoạt động chỉ nên có một vai trò A rõ ràng để tránh tình trạng nhiều đơn vị cùng nghĩ rằng đơn vị khác đang chịu trách nhiệm.

## 11. Theo dõi nhà cung cấp và sự kiện làm thay đổi phạm vi

Sau khi dịch vụ đi vào vận hành, tổ chức cần theo dõi cả hiệu quả kiểm soát lẫn thay đổi của quan hệ. Tần suất theo dõi nên tương ứng với mức độ quan trọng, nghĩa vụ và mức biến động của dịch vụ.

Một số chỉ số có thể sử dụng:

- Tỷ lệ nhà cung cấp thuộc phạm vi đã được phân loại và có chủ sở hữu.
- Tỷ lệ nhà cung cấp trọng yếu có đánh giá còn hiệu lực.
- Số phát hiện an toàn thông tin quá hạn theo mức độ nghiêm trọng.
- Số sự cố hoặc gián đoạn liên quan đến nhà cung cấp.
- Tỷ lệ quyền truy cập bên ngoài được rà soát đúng lịch.
- Tỷ lệ nhà cung cấp trọng yếu có bằng chứng khôi phục hoặc diễn tập phù hợp.
- Số thay đổi nhà thầu phụ quan trọng chưa được đánh giá.
- Tỷ lệ quan hệ đã kết thúc nhưng còn quyền truy cập hoặc dữ liệu chưa được xử lý xác nhận.

Mỗi chỉ số cần có nguồn dữ liệu, cách tính, chủ sở hữu, tần suất, ngưỡng cảnh báo và hành động tiếp theo. Số lượng nhà cung cấp đã đánh giá không đủ để chứng minh chương trình hiệu quả nếu các phát hiện nghiêm trọng vẫn tồn tại hoặc dữ liệu danh mục đã lỗi thời.

Các sự kiện sau nên kích hoạt rà soát phạm vi hoặc đánh giá lại:

- Nhà cung cấp thay đổi quyền truy cập, nền tảng, địa điểm xử lý hoặc loại dữ liệu.
- Dịch vụ được mở rộng sang quy trình hoặc nhóm người dùng mới.
- Nhà cung cấp bổ sung hoặc thay đổi nhà thầu phụ quan trọng.
- Xảy ra sự cố bảo mật, gián đoạn kéo dài hoặc vi phạm nghĩa vụ.
- Có thay đổi về pháp luật, hợp đồng, mục tiêu hoạt động hoặc mức độ nhạy cảm của dữ liệu.
- Kết quả giám sát cho thấy kiểm soát suy giảm hoặc phát hiện không được khắc phục đúng hạn.
- Tổ chức thay đổi chiến lược, hợp nhất hệ thống hoặc tăng mức phụ thuộc vào nhà cung cấp.

Khi có sự kiện, cần xác định liệu quan hệ có còn nằm trong phạm vi hiện tại, mức phân loại có cần thay đổi và ai có quyền phê duyệt phương án tiếp theo.

## 12. Kết thúc quan hệ và quản lý rủi ro chuyển đổi

Kết thúc hợp đồng không đồng nghĩa mọi rủi ro đã kết thúc. Dữ liệu có thể còn trong bản sao lưu, tài khoản hỗ trợ vẫn hoạt động hoặc một hệ thống mới chưa sẵn sàng tiếp nhận dịch vụ.

Kế hoạch kết thúc cần bao gồm:

1. Xác nhận ngày kết thúc và chủ sở hữu chịu trách nhiệm điều phối.
2. Thu hồi tài khoản, khóa, chứng thư, token, kết nối VPN, API và quyền truy cập vật lý.
3. Chuyển giao dữ liệu, cấu hình, tài liệu và kiến thức cần thiết theo thỏa thuận.
4. Yêu cầu hoàn trả hoặc xóa dữ liệu theo nghĩa vụ đã thống nhất; xác định cách xử lý bản sao lưu và thời hạn lưu giữ.
5. Xác nhận các nhà thầu phụ cũng đã chấm dứt quyền truy cập hoặc xử lý dữ liệu liên quan.
6. Kiểm tra dịch vụ thay thế, khả năng khôi phục và các phụ thuộc còn tồn tại.
7. Lưu bằng chứng thu hồi quyền, bàn giao, xóa dữ liệu và đóng hợp đồng.
8. Cập nhật danh mục nhà cung cấp, hồ sơ rủi ro và sơ đồ phụ thuộc.

Nếu không thể xóa ngay dữ liệu do yêu cầu lưu giữ hoặc giới hạn kỹ thuật đã được xác định, cần ghi rõ dữ liệu nào còn lại, nơi lưu, thời hạn, quyền truy cập và biện pháp bảo vệ trong giai đoạn chuyển tiếp. Quyết định này phải có căn cứ và người chịu trách nhiệm.

## 13. Ví dụ thực hành: Đưa dịch vụ tính lương SaaS vào phạm vi

Một tổ chức thuê nền tảng SaaS để tính lương và quản lý hồ sơ nhân sự. Nhà cung cấp lưu thông tin định danh, tài khoản ngân hàng, mức lương và dữ liệu hợp đồng. Bộ phận nhân sự sử dụng nền tảng hằng tháng; bộ phận hỗ trợ của nhà cung cấp có thể truy cập môi trường khi xử lý sự cố.

**Bước 1 — Sàng lọc:** Dịch vụ xử lý dữ liệu nhạy cảm và hỗ trợ một quy trình quan trọng. Nhà cung cấp có quyền truy cập kỹ thuật. Quan hệ này rõ ràng thuộc phạm vi đánh giá.

**Bước 2 — Xác định ranh giới:** Ghi nhận nền tảng SaaS, các luồng dữ liệu từ hệ thống nhân sự, quyền truy cập của người dùng nội bộ, quyền hỗ trợ của nhà cung cấp và các dịch vụ phụ trợ đã biết.

**Bước 3 — Phân loại:** Đánh giá mức độ nhạy cảm của dữ liệu, tác động nếu lộ dữ liệu hoặc gián đoạn trả lương, khả năng thay thế và thời gian cần để chuyển sang nền tảng khác. Kết quả phân loại phải theo tiêu chí do tổ chức quy định.

**Bước 4 — Thẩm định:** Xác minh quản lý truy cập đặc quyền, mã hóa, nhật ký, sao lưu, khôi phục, xử lý sự cố, nhà thầu phụ, địa điểm xử lý dữ liệu và bằng chứng kiểm soát. Xem xét phạm vi của báo cáo bảo đảm mà nhà cung cấp cung cấp.

**Bước 5 — Hợp đồng và phê duyệt:** Thống nhất mục đích xử lý dữ liệu, nghĩa vụ bảo vệ, thời hạn thông báo sự cố, quyền kiểm tra, thông báo thay đổi nhà thầu phụ, hỗ trợ khôi phục và cách hoàn trả hoặc xóa dữ liệu. Chủ sở hữu rủi ro trình phê duyệt theo thẩm quyền.

**Bước 6 — Vận hành và theo dõi:** Rà soát quyền truy cập định kỳ, theo dõi sự cố, đánh giá thay đổi dịch vụ và kiểm tra khả năng xuất dữ liệu để chuyển đổi. Nếu nhà cung cấp thay đổi nền tảng lưu trữ hoặc đơn vị xử lý dữ liệu, kích hoạt đánh giá lại.

**Bước 7 — Kết thúc:** Khi chuyển sang nhà cung cấp khác, thu hồi tài khoản hỗ trợ, xuất và đối chiếu dữ liệu, xác nhận việc xóa dữ liệu theo thỏa thuận và lưu bằng chứng đóng quan hệ.

Từ ví dụ này, có thể thấy phạm vi nhà cung cấp bao gồm dịch vụ, dữ liệu, quyền truy cập, các phụ thuộc và trách nhiệm quản trị trong toàn bộ vòng đời.

## 14. Những sai lầm thường gặp

- Chỉ dùng danh sách hợp đồng của bộ phận mua sắm, bỏ sót dịch vụ đám mây hoặc công cụ do các nhóm tự đăng ký.
- Đánh giá theo tên công ty mà không xác định dịch vụ cụ thể và dữ liệu được xử lý.
- Coi mọi nhà cung cấp có cùng mức rủi ro và gửi một bảng câu hỏi giống nhau cho tất cả.
- Bỏ qua tài khoản hỗ trợ, quyền truy cập đặc quyền và kết nối kỹ thuật của nhà cung cấp.
- Không hỏi về nhà thầu phụ hoặc phụ thuộc hạ tầng dùng chung.
- Chấp nhận chứng nhận hoặc báo cáo kiểm soát mà không kiểm tra phạm vi và thời kỳ được bao phủ.
- Ký hợp đồng trước khi làm rõ trách nhiệm thông báo sự cố, quyền kiểm tra và xử lý dữ liệu khi kết thúc.
- Không cập nhật danh mục khi dịch vụ thay đổi hoặc hợp đồng đã chấm dứt.
- Cho rằng thuê ngoài đồng nghĩa tổ chức đã chuyển toàn bộ trách nhiệm rủi ro sang nhà cung cấp.

## 15. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vì sao nhà cung cấp và chuỗi nhà thầu phụ có thể ảnh hưởng đến mục tiêu an toàn thông tin của tổ chức.
2. Phân biệt nhà cung cấp, dịch vụ được cung cấp, tài sản liên quan và phụ thuộc bên thứ ba.
3. Xây dựng tiêu chí sàng lọc dựa trên dữ liệu, quyền truy cập, mức quan trọng, nghĩa vụ và khả năng thay thế.
4. Phân loại nhà cung cấp theo mức độ quan trọng và giải thích căn cứ của từng mức.
5. Lập danh mục nhà cung cấp có dịch vụ, chủ sở hữu, dữ liệu, quyền truy cập, phụ thuộc và trạng thái đánh giá.
6. Xác định nội dung thẩm định, điều khoản hợp đồng và bằng chứng phù hợp với phạm vi.
7. Phân định trách nhiệm giữa tổ chức và nhà cung cấp trong suốt vòng đời dịch vụ.
8. Nhận diện sự kiện làm thay đổi phạm vi và lập kế hoạch kết thúc quan hệ có kiểm soát.

Một hồ sơ nhà cung cấp tốt giúp tổ chức biết mình đang phụ thuộc vào dịch vụ nào, rủi ro có thể phát sinh ở đâu, ai chịu trách nhiệm và cần bằng chứng gì để giám sát. Khi các thông tin đó được cập nhật xuyên suốt vòng đời, lãnh đạo có cơ sở để quyết định mức rủi ro có thể chấp nhận, yêu cầu kiểm soát cần bổ sung và nguồn lực cần ưu tiên.
