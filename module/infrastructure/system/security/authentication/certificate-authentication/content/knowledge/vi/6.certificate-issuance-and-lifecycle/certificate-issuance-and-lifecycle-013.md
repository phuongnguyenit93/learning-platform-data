# Duy trì ánh xạ danh tính qua nhiều lần gia hạn và thay cặp khóa

Chứng chỉ số thường có thời hạn ngắn hơn vòng đời của người dùng, thiết bị hoặc dịch vụ mà nó đại diện. Vì vậy, một danh tính có thể được cấp nhiều chứng chỉ nối tiếp nhau: chứng chỉ cũ hết hạn, chứng chỉ mới được phát hành, khóa có thể được giữ nguyên hoặc thay mới, và các hệ thống sử dụng phải tiếp tục nhận diện đúng chủ thể. Nếu việc ánh xạ danh tính phụ thuộc vào dấu vân tay chứng chỉ hoặc khóa hiện tại, mỗi lần gia hạn có thể bị hiểu nhầm là một danh tính mới. Ngược lại, nếu hệ thống giữ ánh xạ quá rộng, một chứng chỉ mới của chủ thể khác có thể vô tình kế thừa quyền cũ.

Để duy trì tính liên tục, cần tách **danh tính ổn định** khỏi **thông tin xác thực có thể thay đổi**. Danh tính biểu thị chủ thể trong miền quản trị; chứng chỉ và cặp khóa là phương tiện chứng minh chủ thể đó trong một khoảng thời gian. Quy trình gia hạn và thay khóa phải xác minh mối liên hệ giữa chứng chỉ mới với danh tính đã đăng ký, cập nhật quyền có kiểm soát và loại bỏ thông tin xác thực cũ đúng thời điểm.

Bài học này trình bày nguyên tắc PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Các ví dụ áp dụng cho người dùng, thiết bị, máy chủ, dịch vụ và workload.

## 1. Phân biệt danh tính ổn định với thông tin xác thực

Một danh tính là đối tượng mà hệ thống muốn nhận diện và quản lý, chẳng hạn một người dùng, một thiết bị đã đăng ký hoặc một dịch vụ. Danh tính thường có một định danh nội bộ ổn định trong một miền quản trị. Định danh đó được dùng để liên kết hồ sơ, trạng thái, chủ sở hữu và quyền truy cập.

Chứng chỉ số là một thông tin xác thực có thời hạn, do CA ký, liên kết khóa công khai với một hoặc nhiều thuộc tính định danh. Khóa riêng tương ứng cho phép chủ thể chứng minh quyền kiểm soát khóa trong giao thức xác thực. Cặp khóa có thể được thay khi gia hạn hoặc khi có sự cố; chứng chỉ cũng thay đổi khi cấp mới, ngay cả khi danh tính vẫn là một.

| Thành phần | Tính chất | Có thể thay đổi khi gia hạn? | Vai trò trong ánh xạ |
|---|---|---:|---|
| Định danh nội bộ ổn định | Đại diện cho chủ thể trong miền quản trị | Thường không; thay đổi phải có quy trình riêng | Khóa chính để liên kết hồ sơ và quyền |
| Thuộc tính tên trong chứng chỉ | Thể hiện danh tính theo profile, ví dụ SAN hoặc URI | Có thể thay đổi khi tên, namespace hoặc profile thay đổi | Bằng chứng định danh cần được xác minh |
| Số sê-ri chứng chỉ | Định danh một chứng chỉ trong phạm vi CA | Có, mỗi chứng chỉ mới có thể có số sê-ri mới | Dùng tra cứu, kiểm toán và thu hồi một chứng chỉ cụ thể |
| Dấu vân tay chứng chỉ | Dấu vân tay của toàn bộ chứng chỉ | Có khi chứng chỉ thay đổi | Nhận diện chính xác một phiên bản chứng chỉ |
| Khóa công khai | Phần công khai của cặp khóa | Có nếu thay cặp khóa | Xác định khóa mà chủ thể cần chứng minh quyền kiểm soát |
| Dấu vân tay khóa công khai | Dấu vân tay của khóa công khai | Có khi thay khóa | Nhận diện một khóa cụ thể, không phải danh tính lâu dài |
| Khóa riêng | Bí mật mật mã của chủ thể | Có thể được luân chuyển hoặc thay khi sự cố | Tạo bằng chứng kiểm soát khóa |

Số sê-ri và dấu vân tay chứng chỉ phù hợp để nhận diện một chứng chỉ cụ thể, nhưng không phải định danh lâu dài của chủ thể. Khóa công khai cũng có thể thay đổi. Vì vậy, không nên dùng các giá trị này làm khóa chính duy nhất cho tài khoản, thiết bị hoặc dịch vụ nếu hệ thống cần duy trì danh tính qua nhiều lần gia hạn.

### Một mô hình ánh xạ có thể quản lý

Hệ thống có thể duy trì quan hệ giữa danh tính nội bộ và nhiều thông tin xác thực theo thời gian:

```text
Danh tính ổn định: service-A
          |
          +-----------------------------+
          |                             |
          v                             v
Thông tin xác thực hiện tại       Lịch sử thông tin xác thực
          |                             |
          v                             v
Chứng chỉ C2 / Khóa K2             C1/K1, số sê-ri, thời hạn,
Trạng thái: ACTIVE                 trạng thái và lý do kết thúc
          |
          v
Chính sách và quyền của service-A
```

Mỗi thông tin xác thực cần có trạng thái và khoảng thời gian áp dụng. Danh tính giữ vai trò trung tâm; chứng chỉ và khóa là các phương tiện chứng minh được liên kết với danh tính theo bằng chứng và chính sách.

## 2. Thiết kế định danh ổn định

Định danh ổn định cần duy nhất trong miền quản trị, không phụ thuộc vào một chứng chỉ cụ thể và không bị tái sử dụng tùy tiện. Một tên hiển thị có thể thay đổi; địa chỉ email có thể được cấp lại; tên máy chủ có thể chuyển quyền quản lý; một thiết bị có thể được thay thế. Nếu các thuộc tính này được dùng làm định danh, hệ thống phải có quy tắc xử lý thay đổi và ngăn việc gán nhầm lịch sử hoặc quyền của chủ thể cũ cho chủ thể mới.

### Đặc tính của định danh ổn định

- **Duy nhất trong phạm vi:** không có hai chủ thể đang hoạt động cùng sở hữu một định danh trong cùng miền quản trị.
- **Bền vững:** không thay đổi chỉ vì chứng chỉ hết hạn, được cấp lại hoặc khóa được luân chuyển.
- **Không tái sử dụng tùy tiện:** khi chủ thể kết thúc vòng đời, định danh nên được giữ ở trạng thái đã ngừng hoặc lưu trữ theo chính sách, thay vì gán ngay cho một chủ thể khác.
- **Có nguồn cấp phát đáng tin:** chỉ hệ thống hoặc vai trò được ủy quyền mới tạo và liên kết định danh.
- **Có phạm vi rõ ràng:** phân biệt tổ chức, tenant, môi trường hoặc namespace khi các miền có thể chứa tên giống nhau.
- **Có thể kiểm toán:** mọi thay đổi chủ sở hữu, thuộc tính và trạng thái đều có thời điểm, lý do và người hoặc hệ thống thực hiện.

Định danh ổn định có thể là mã nội bộ, URI định danh hoặc một giá trị khác do tổ chức quản lý. Không có một kiểu định danh duy nhất phù hợp với mọi hệ thống. Điều quan trọng là giá trị được quản lý như danh tính của chủ thể, chứ không phải một thuộc tính có thể thay đổi theo chứng chỉ.

### Thuộc tính chứng chỉ dùng để tìm danh tính

Bên xác thực thường nhận một chứng chỉ và cần tìm ra danh tính nội bộ tương ứng. Việc tra cứu có thể dựa trên SAN, URI, tên DNS, mã thiết bị hoặc thuộc tính định danh khác theo profile. Thuộc tính phải được xác minh và nằm trong namespace được phép.

Nếu một thuộc tính có thể thay đổi, hệ thống cần một quy trình cập nhật liên kết. Ví dụ, dịch vụ đổi tên DNS nhưng vẫn là cùng một dịch vụ. Hệ thống có thể duy trì nhiều bí danh hợp lệ gắn với một định danh ổn định, với thời hạn và trạng thái rõ ràng. Khi một tên được chuyển sang dịch vụ khác, liên kết cũ phải được kết thúc trước khi tên được gán cho chủ thể mới.

Không nên tìm danh tính chỉ bằng cách lấy chuỗi tên từ chứng chỉ rồi tự động cấp quyền. Bên xác thực cần kiểm tra chuỗi CA, mục đích, thời hạn, trạng thái thu hồi, bằng chứng kiểm soát khóa và chính sách namespace trước khi chấp nhận ánh xạ.

## 3. Ánh xạ danh tính và thông tin xác thực

Ánh xạ là quan hệ được quản lý giữa một chứng chỉ hoặc khóa cụ thể với một danh tính nội bộ. Một ánh xạ tốt cho phép thay chứng chỉ mà vẫn giữ danh tính và quyền đúng, đồng thời ngăn chứng chỉ không liên quan được gắn vào hồ sơ.

Một bản ghi ánh xạ có thể bao gồm:

| Thuộc tính | Ý nghĩa |
|---|---|
| Định danh chủ thể | Mã ổn định của người dùng, thiết bị hoặc dịch vụ |
| Loại chủ thể và miền quản trị | Xác định namespace, tenant, tổ chức hoặc môi trường |
| Thuộc tính định danh trong chứng chỉ | SAN, URI hoặc định danh được xác minh theo profile |
| CA và đường dẫn được chấp nhận | Cơ sở phát hành mà chính sách cho phép |
| Số sê-ri và dấu vân tay chứng chỉ | Nhận diện chính xác phiên bản chứng chỉ |
| Dấu vân tay khóa công khai | Nhận diện cặp khóa được chứng chỉ đại diện |
| Thời điểm bắt đầu và kết thúc | Khoảng thời gian ánh xạ có hiệu lực |
| Trạng thái | PENDING, ACTIVE, SUPERSEDED, REVOKED hoặc EXPIRED theo quy ước của hệ thống |
| Hồ sơ và mục đích | Loại chứng chỉ và hoạt động được phép |
| Nguồn bằng chứng | Yêu cầu cấp phát, xác minh danh tính và phê duyệt liên quan |
| Lịch sử thay đổi | Ai hoặc hệ thống nào tạo, thay đổi, kết thúc liên kết và vì sao |

Các tên trạng thái trong bảng là ví dụ về cách mô hình hóa; tổ chức có thể chọn bộ trạng thái khác. Cần định nghĩa rõ ý nghĩa và chuyển trạng thái hợp lệ. Chẳng hạn, một chứng chỉ `SUPERSEDED` đã được thay bằng chứng chỉ mới nhưng vẫn cần giữ lịch sử; một chứng chỉ `REVOKED` không còn được chấp nhận dù thời hạn ghi trong chứng chỉ chưa kết thúc.

### Một danh tính có thể có nhiều chứng chỉ

Trong giai đoạn chuyển đổi, một danh tính có thể tạm thời liên kết với chứng chỉ cũ và mới. Một thiết bị có thể có nhiều chứng chỉ cho các mục đích khác nhau; một dịch vụ có thể có chứng chỉ riêng cho từng môi trường hoặc giao thức. Vì vậy, mô hình ánh xạ không nên giả định một danh tính chỉ có đúng một chứng chỉ trong mọi thời điểm.

Thay vào đó, mỗi liên kết phải chỉ rõ mục đích, môi trường, thời hạn và trạng thái. Chính sách bên xác thực quyết định chứng chỉ nào được dùng cho một yêu cầu cụ thể. Điều này tránh việc chứng chỉ ký tài liệu hoặc chứng chỉ thử nghiệm bị dùng để xác thực dịch vụ chỉ vì chúng cùng liên kết với một chủ thể.

## 4. Gia hạn với cùng cặp khóa

Gia hạn với cùng cặp khóa tạo chứng chỉ mới nhưng giữ nguyên khóa công khai. Cách này có thể giảm thay đổi đối với các thành phần đang sử dụng khóa, nhưng không có nghĩa chứng chỉ mới giống chứng chỉ cũ.

Các thuộc tính có thể thay đổi gồm:

- Số sê-ri chứng chỉ.
- Thời hạn hiệu lực.
- Dấu vân tay toàn bộ chứng chỉ.
- CA phát hành hoặc đường dẫn CA, nếu chính sách và quy trình cho phép.
- SAN, thuộc tính định danh, phần mở rộng hoặc hồ sơ, nếu được xác minh và phê duyệt lại.
- Trạng thái thu hồi và thông tin công bố trạng thái.

Dấu vân tay khóa công khai có thể giữ nguyên vì khóa không thay đổi, nhưng dấu vân tay chứng chỉ sẽ khác khi nội dung hoặc chữ ký chứng chỉ khác. Hệ thống chỉ lưu dấu vân tay chứng chỉ cũ như danh tính sẽ không nhận ra chứng chỉ mới dù nó được phát hành hợp lệ cho cùng khóa và cùng chủ thể.

### Quy trình gia hạn cùng khóa

1. Xác định danh tính nội bộ và chứng chỉ đang hoạt động.
2. Kiểm tra chủ thể vẫn đủ điều kiện, thuộc tính định danh còn đúng và quyền yêu cầu gia hạn còn hiệu lực.
3. Xác minh khóa hiện tại vẫn được phép sử dụng và chưa có dấu hiệu bị lộ.
4. Tạo yêu cầu cấp chứng chỉ mới theo hồ sơ hiện hành.
5. CA xác minh yêu cầu, danh tính và quyền cấp phát theo chính sách; không chỉ dựa vào việc chứng chỉ cũ đã từng được cấp.
6. Kiểm tra chứng chỉ mới, bao gồm khóa công khai, tên, mục đích, thời hạn và đường dẫn.
7. Tạo liên kết chứng chỉ mới với cùng định danh ổn định bằng quy trình đã phê duyệt.
8. Cập nhật trạng thái chứng chỉ cũ theo kế hoạch chuyển đổi và thu hồi.
9. Kiểm thử việc xác thực bằng chứng chỉ mới và ghi nhận kết quả.

Không nên tự động gia hạn chỉ dựa trên chứng chỉ cũ. Danh tính hoặc quyền của chủ thể có thể đã thay đổi; chứng chỉ cũ có thể đã bị thu hồi; tên hoặc mục đích có thể không còn hợp lệ. Gia hạn là một quyết định cấp phát mới, dù khóa được giữ nguyên.

## 5. Gia hạn cùng lúc thay cặp khóa

Thay cặp khóa tạo ra khóa công khai và khóa riêng mới. Chứng chỉ mới phải chứa khóa công khai mới, còn khóa riêng mới phải được giữ trong miền kiểm soát của chủ thể. Danh tính ổn định có thể vẫn giữ nguyên nếu chủ thể đã được xác minh là cùng một đối tượng và chính sách cho phép duy trì liên kết.

Khi thay khóa, hệ thống phải cập nhật hai quan hệ riêng:

1. Quan hệ giữa danh tính ổn định và chứng chỉ mới.
2. Quan hệ giữa chứng chỉ mới và khóa riêng đang được sử dụng.

Việc một chứng chỉ mới chứa cùng tên chủ thể không tự chứng minh rằng nó thuộc về cùng danh tính nội bộ. Cần xác minh quy trình yêu cầu, quyền đại diện, khóa mới và lý do thay khóa. Nếu không có bằng chứng đáng tin cậy, không nên kế thừa quyền cũ chỉ vì thuộc tính tên giống nhau.

### Quy trình thay cặp khóa

1. Xác định lý do thay khóa: luân chuyển định kỳ, thay đổi mức bảo vệ, thay thiết bị, nghi ngờ lộ khóa hoặc yêu cầu chính sách.
2. Xác nhận danh tính và quyền của bên yêu cầu thay khóa.
3. Tạo cặp khóa mới trong môi trường được bảo vệ; không ghi đè hoặc làm mất khóa đang hoạt động trước khi có kế hoạch chuyển đổi.
4. Tạo CSR hoặc bằng chứng yêu cầu tương ứng với khóa công khai mới.
5. CA xác minh danh tính, quyền cấp phát, hồ sơ và bằng chứng kiểm soát khóa.
6. Phát hành chứng chỉ mới và đối chiếu khóa công khai trong chứng chỉ với khóa riêng mới.
7. Tạo liên kết mới với cùng định danh ổn định nếu điều kiện duy trì danh tính đã được đáp ứng.
8. Cài đặt và kiểm thử chứng chỉ mới trong phạm vi có kiểm soát.
9. Chuyển thành phần sử dụng sang khóa và chứng chỉ mới.
10. Kết thúc liên kết cũ, thu hồi chứng chỉ cũ khi cần và xử lý khóa cũ theo chính sách.

Khi thay khóa do nghi ngờ bị xâm phạm, quy trình phải ưu tiên ngăn việc tiếp tục sử dụng khóa cũ. Không duy trì giai đoạn chấp nhận song song lâu hơn mức cần thiết. Nếu khóa bị xác nhận đã lộ, chứng chỉ cũ cần được thu hồi và các bên xác thực phải cập nhật trạng thái theo chính sách khẩn cấp.

## 6. Chuyển đổi có thời gian chồng lấn

Đối với luân chuyển định kỳ, việc chuyển từ chứng chỉ cũ sang chứng chỉ mới có thể cần một khoảng thời gian chồng lấn. Ví dụ, một dịch vụ có nhiều nút hoặc nhiều bên kết nối có thể không cập nhật đồng thời. Trong giai đoạn này, cả chứng chỉ cũ và mới có thể được chấp nhận nếu chính sách cho phép và cả hai vẫn đáp ứng yêu cầu.

Khoảng chồng lấn cần có giới hạn rõ ràng:

- Thời điểm bắt đầu và kết thúc.
- Danh tính và mục đích được áp dụng.
- Chứng chỉ cũ và mới nào được chấp nhận.
- Bên nào chịu trách nhiệm cập nhật từng thành phần.
- Cách theo dõi tỷ lệ sử dụng chứng chỉ cũ.
- Điều kiện rút ngắn hoặc kết thúc chuyển đổi.
- Hành động khi chứng chỉ cũ bị thu hồi hoặc khóa bị nghi ngờ lộ.

```text
Trước chuyển đổi       Giai đoạn chồng lấn        Sau chuyển đổi
----------------       -------------------        ---------------
Chứng chỉ C1 ACTIVE    C1: chấp nhận có hạn       C1: REVOKED hoặc
Khóa K1 được dùng      C2: ACTIVE/đang triển khai    SUPERSEDED
                       K1 và K2 theo kế hoạch      C2: ACTIVE
                                                    K2 được dùng
```

Chồng lấn là công cụ cho tính liên tục dịch vụ, không phải lý do để chấp nhận mọi chứng chỉ cũ vô thời hạn. Cần kết thúc giai đoạn này khi các bên đã cập nhật hoặc khi chính sách yêu cầu thu hồi sớm hơn. Nếu chứng chỉ cũ bị xâm phạm, an toàn có thể đòi hỏi chấm dứt ngay cả khi một số bên chưa hoàn tất chuyển đổi.

## 7. Bảo toàn quyền mà không giữ quyền quá mức

Danh tính và quyền truy cập thường được liên kết trong hệ thống quản lý danh tính hoặc chính sách cấp quyền. Khi chứng chỉ được gia hạn, mục tiêu là duy trì quyền hợp lệ của cùng chủ thể. Tuy nhiên, không nên sao chép toàn bộ quyền từ chứng chỉ cũ sang chứng chỉ mới mà không đánh giá trạng thái hiện tại.

Quyền cần được gắn với danh tính ổn định và chính sách hiện hành, không gắn trực tiếp với một dấu vân tay chứng chỉ. Khi xác thực thành công, bên xác thực xác định danh tính nội bộ rồi đánh giá quyền theo tài nguyên, hành động, tenant, môi trường và trạng thái chủ thể.

### Những điều cần kiểm tra trước khi giữ quyền

- Danh tính nội bộ vẫn đang hoạt động và chưa bị khóa hoặc chấm dứt.
- Chủ thể vẫn thuộc tổ chức, nhóm hoặc miền quản trị được phép.
- Chứng chỉ mới được cấp theo đúng hồ sơ và mục đích.
- Khóa mới hoặc khóa hiện tại được kiểm soát bởi chủ thể được phép.
- Các thuộc tính định danh vẫn khớp với hồ sơ hiện hành.
- Quyền truy cập đã được rà soát và chưa hết hiệu lực.
- Không có sự kiện bảo mật yêu cầu hạn chế hoặc thu hồi quyền.

Một chứng chỉ mới không nên tự động khôi phục quyền đã bị thu hồi ở cấp danh tính. Ví dụ, nếu tài khoản người dùng bị khóa do rời tổ chức, việc cấp một chứng chỉ mới không làm tài khoản trở lại trạng thái hoạt động. Tương tự, nếu workload bị xóa, một CSR mới có tên giống workload cũ không đủ để tái tạo quyền cũ.

### Phân biệt thay đổi thông tin xác thực với thay đổi danh tính

| Sự kiện | Cách xử lý ánh xạ |
|---|---|
| Gia hạn cùng khóa, cùng danh tính | Tạo chứng chỉ mới và liên kết với cùng định danh sau khi xác minh lại điều kiện |
| Thay khóa do luân chuyển định kỳ | Giữ định danh nếu chủ thể và quyền đại diện vẫn được xác minh; ghi nhận khóa mới |
| Thay thiết bị nhưng giữ tài khoản người dùng | Giữ danh tính người dùng; đăng ký thiết bị mới và liên kết thông tin xác thực theo chính sách thiết bị |
| Đổi tên dịch vụ nhưng cùng chủ sở hữu và cùng thực thể | Cập nhật bí danh hoặc thuộc tính định danh sau khi xác minh quyền đối với tên mới |
| Chuyển quyền sở hữu dịch vụ sang chủ thể khác | Kết thúc liên kết cũ và tạo liên kết mới sau quy trình chuyển giao được phê duyệt |
| Khóa bị lộ | Thu hồi chứng chỉ và khóa cũ; cấp khóa mới sau xác minh và xử lý sự cố |
| Danh tính bị chấm dứt | Ngừng cấp mới, thu hồi thông tin xác thực và loại bỏ quyền theo chính sách |

## 8. Ngăn nhầm lẫn và chiếm đoạt ánh xạ

Nếu hệ thống tự động gắn chứng chỉ mới vào danh tính cũ chỉ vì tên trong chứng chỉ trùng khớp, đối thủ có thể tìm cách chiếm quyền bằng cách yêu cầu cấp chứng chỉ cho tên đã biết hoặc tái sử dụng thuộc tính của chủ thể khác. Rủi ro này tăng khi tên có thể được chuyển nhượng, tái sử dụng hoặc không duy nhất giữa các tenant.

Các biện pháp kiểm soát gồm:

1. Chỉ chấp nhận yêu cầu thay thế từ chủ thể hoặc vai trò quản trị đã được xác thực và có quyền đại diện cho danh tính.
2. Xác minh quyền đối với tên, URI, thiết bị hoặc workload theo nguồn dữ liệu có thẩm quyền.
3. Liên kết chứng chỉ mới bằng một quy trình phê duyệt có kiểm toán, không chỉ dựa vào trường tên tự khai.
4. Giới hạn ánh xạ theo CA, hồ sơ, mục đích, namespace, tenant và môi trường.
5. Không tái sử dụng định danh nội bộ đã kết thúc cho một chủ thể khác nếu không có quy trình chuyển giao rõ ràng.
6. Yêu cầu xác minh tăng cường khi thay khóa sau sự cố, thay đổi chủ sở hữu hoặc thay đổi thuộc tính định danh nhạy cảm.
7. Bảo vệ kênh cập nhật ánh xạ và quyền quản trị dữ liệu danh tính.
8. Ghi lại ai hoặc hệ thống nào đã thay đổi liên kết, thời điểm, lý do và bằng chứng phê duyệt.

Không nên dùng một thuộc tính do chứng chỉ tự khai để quyết định quyền sở hữu một danh tính nội bộ. Chứng chỉ là bằng chứng được CA phát hành theo quy trình; hệ thống vẫn phải xác minh CA, profile và mối liên hệ giữa thuộc tính đó với hồ sơ danh tính của mình.

## 9. Lịch sử, trạng thái và kiểm toán

Khi một danh tính có nhiều chứng chỉ theo thời gian, hệ thống cần lưu lịch sử đủ để trả lời: chứng chỉ nào đã được sử dụng tại thời điểm cụ thể, nó được liên kết với danh tính nào, ai phê duyệt, khóa nào tương ứng và vì sao liên kết kết thúc.

Không nên xóa bản ghi chứng chỉ cũ ngay khi gia hạn thành công. Lịch sử có thể cần cho điều tra, kiểm toán, xác minh giao dịch trước đây hoặc xác định phạm vi sự cố. Việc lưu lịch sử phải tuân thủ yêu cầu bảo vệ dữ liệu, thời hạn lưu giữ và quyền truy cập.

### Trường thông tin kiểm toán hữu ích

- Định danh ổn định và miền quản trị.
- Số sê-ri, dấu vân tay chứng chỉ, dấu vân tay khóa công khai.
- CA phát hành, đường dẫn hoặc điểm neo được chấp nhận.
- Hồ sơ chứng chỉ và mục đích sử dụng.
- Thời điểm yêu cầu, phê duyệt, phát hành, kích hoạt và kết thúc.
- Loại sự kiện: cấp mới, gia hạn, thay khóa, thay tên, thu hồi hoặc chấm dứt danh tính.
- Người hoặc hệ thống yêu cầu và người hoặc hệ thống phê duyệt.
- Bằng chứng xác minh danh tính và quyền yêu cầu, được lưu theo chính sách.
- Trạng thái trước và sau thay đổi cùng lý do.
- Kết quả kiểm thử và thành phần đã cập nhật.

Nhật ký không được chứa khóa riêng hoặc bí mật xác thực. Cần kiểm soát tính toàn vẹn và quyền truy cập để người có quyền thay đổi ánh xạ không thể âm thầm xóa dấu vết của thay đổi đó.

## 10. Xử lý các trường hợp đặc biệt

### Chuyển CA hoặc thay đường dẫn chứng chỉ

Một chứng chỉ mới có thể được phát hành bởi CA khác do thay đổi nhà cung cấp, chuyển đổi PKI hoặc luân chuyển CA. Danh tính ổn định có thể giữ nguyên, nhưng bên xác thực phải kiểm tra điểm neo mới có được phê duyệt hay không, profile có tương đương không và ánh xạ có được phép tin cậy từ CA mới không. Không tự động chấp nhận CA mới chỉ vì tên trong chứng chỉ giống tên cũ.

### Thay đổi SAN hoặc thuộc tính định danh

Nếu SAN thay đổi, cần xác minh lý do và quyền đối với tên mới. Nếu đây là bí danh bổ sung cho cùng chủ thể, hãy ghi nhận quan hệ bí danh và thời hạn. Nếu tên cũ được chuyển sang chủ thể khác, phải kết thúc ánh xạ cũ và kiểm soát việc tái sử dụng để tránh nhầm lẫn.

### Một chủ thể có nhiều cặp khóa

Một người dùng hoặc dịch vụ có thể có nhiều cặp khóa cho các thiết bị, mục đích hoặc môi trường khác nhau. Mỗi cặp khóa cần một chứng chỉ và liên kết được giới hạn rõ. Không nên giả định mọi khóa của một chủ thể đều có quyền giống nhau. Quyền sử dụng cần phụ thuộc vào mục đích chứng chỉ, loại thiết bị, trạng thái và chính sách.

### Khôi phục sau mất thiết bị hoặc khóa

Khi mất thiết bị, cần thu hồi hoặc vô hiệu hóa thông tin xác thực gắn với thiết bị bị mất, xác minh lại người dùng hoặc chủ sở hữu và đăng ký thiết bị thay thế. Không sao chép ánh xạ thiết bị cũ sang thiết bị mới mà không có bằng chứng đăng ký. Nếu khóa được khôi phục từ bản sao lưu, cần xác minh nguồn gốc, tính toàn vẹn và quyền truy cập của bản sao trước khi sử dụng.

### Danh tính dùng chung hoặc danh tính dịch vụ

Một danh tính đại diện cho một dịch vụ có thể được sử dụng bởi nhiều nút hoặc bản sao. Cần xác định liệu chúng chia sẻ một khóa, có khóa riêng từng nút hay dùng cơ chế định danh workload riêng. Việc chia sẻ khóa làm tăng phạm vi ảnh hưởng khi một nút bị xâm nhập; dùng khóa riêng từng nút giúp thu hồi và kiểm toán hẹp hơn nhưng cần quản lý nhiều liên kết. Chính sách phải quy định rõ danh tính logic và các thực thể kỹ thuật được phép đại diện cho nó.

## 11. Quy trình chuyển đổi được kiểm soát

Một quy trình chuyển đổi chuẩn có thể được chia thành các giai đoạn sau:

### Giai đoạn A — Chuẩn bị

1. Xác định định danh nội bộ ổn định và thông tin xác thực đang hoạt động.
2. Xác minh chủ thể, chủ sở hữu và quyền yêu cầu gia hạn hoặc thay khóa.
3. Xác định lý do chuyển đổi, phạm vi ảnh hưởng và thời gian cần chồng lấn.
4. Kiểm tra profile, CA, namespace và chính sách xác thực áp dụng.
5. Lập kế hoạch cập nhật các bên sử dụng và phương án xử lý khi chuyển đổi thất bại.

### Giai đoạn B — Cấp phát và xác minh

1. Tạo hoặc chọn cặp khóa theo quyết định đã phê duyệt.
2. Tạo yêu cầu cấp chứng chỉ và chứng minh quyền kiểm soát khóa.
3. CA xác minh danh tính, quyền yêu cầu và các thuộc tính được đề nghị.
4. Phát hành chứng chỉ mới theo profile.
5. Đối chiếu chứng chỉ với khóa, kiểm tra chuỗi CA, thời hạn, mục đích và trạng thái.
6. Tạo bản ghi ánh xạ mới ở trạng thái chờ hoặc trạng thái tương đương.

### Giai đoạn C — Kích hoạt và chuyển đổi

1. Cài đặt chứng chỉ và khóa mới trong phạm vi kiểm soát.
2. Kiểm thử bằng bên xác thực thực tế hoặc môi trường kiểm thử tương đương.
3. Chuyển thành phần sử dụng sang thông tin xác thực mới.
4. Xác nhận danh tính nội bộ và quyền vẫn đúng.
5. Theo dõi việc sử dụng chứng chỉ cũ trong khoảng chồng lấn đã định.

### Giai đoạn D — Kết thúc và kiểm toán

1. Kết thúc chấp nhận chứng chỉ cũ khi các bên đã chuyển đổi hoặc khi chính sách yêu cầu.
2. Thu hồi chứng chỉ cũ nếu cần và cập nhật trạng thái cho các bên xác thực.
3. Vô hiệu hóa hoặc xử lý khóa cũ theo chính sách bảo vệ khóa.
4. Cập nhật bản ghi lịch sử, chủ sở hữu và trạng thái ánh xạ.
5. Lưu kết quả kiểm thử, phê duyệt và thời điểm hoàn tất.

Nếu chuyển đổi do nghi ngờ bị xâm phạm, các giai đoạn cần được rút ngắn theo kế hoạch ứng phó. Không kéo dài thời gian chấp nhận khóa cũ chỉ vì thuận tiện triển khai.

## 12. Kiểm thử tính liên tục và an toàn của ánh xạ

Kiểm thử không chỉ xác nhận chứng chỉ mới hoạt động. Cần chứng minh danh tính đúng được giữ nguyên, chủ thể khác không thể chiếm ánh xạ và chứng chỉ cũ bị xử lý đúng trạng thái.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Gia hạn cùng khóa, cùng danh tính | Chứng chỉ mới liên kết với cùng định danh ổn định sau khi xác minh |
| Thay khóa định kỳ, cùng chủ thể | Khóa mới được ghi nhận; danh tính và quyền hợp lệ được giữ theo chính sách |
| Chứng chỉ mới có tên giống nhưng CA không được phép | Từ chối ánh xạ |
| CSR có chữ ký hợp lệ nhưng người yêu cầu không có quyền đại diện | Từ chối cấp phát hoặc không tạo liên kết |
| Chứng chỉ mới sai namespace hoặc tenant | Từ chối ánh xạ và xác thực |
| Chứng chỉ cũ đã hết hạn | Không chấp nhận theo chính sách thời hạn |
| Chứng chỉ cũ đã bị thu hồi | Không chấp nhận dù vẫn còn trong thời hạn ghi trên chứng chỉ |
| Chứng chỉ cũ và mới cùng hoạt động trong thời gian chuyển đổi | Chỉ chấp nhận trong khoảng chồng lấn được phê duyệt |
| Hết thời gian chồng lấn | Chứng chỉ cũ không còn được chấp nhận |
| Khóa cũ bị nghi ngờ lộ | Kích hoạt quy trình sự cố, thu hồi và thay khóa |
| Danh tính đã bị chấm dứt nhưng có CSR mới | Không khôi phục danh tính hoặc quyền chỉ nhờ chứng chỉ mới |
| Tên hoặc bí danh được chuyển sang chủ thể khác | Liên kết cũ kết thúc; chủ thể mới phải qua quy trình xác minh riêng |
| Một chủ thể có nhiều chứng chỉ cho nhiều mục đích | Mỗi chứng chỉ chỉ được chấp nhận trong phạm vi profile tương ứng |
| Nhật ký bị truy cập hoặc sửa trái phép | Hệ thống phát hiện hoặc ngăn thay đổi theo cơ chế kiểm soát |

### Kiểm thử các đường đi lỗi

Hãy kiểm tra trường hợp cấp phát thất bại sau khi tạo khóa, phân phối thất bại sau khi phát hành, cài đặt mới thất bại, một bên xác thực chưa cập nhật CA, hoặc trạng thái thu hồi chưa được truyền đến nơi sử dụng. Mỗi trường hợp cần có trạng thái rõ ràng để tránh hệ thống vừa coi chứng chỉ mới là hoạt động vừa tiếp tục chấp nhận chứng chỉ cũ ngoài thời hạn.

Kiểm thử cũng cần xác nhận thao tác quay lui không khôi phục một khóa đã bị lộ hoặc một chứng chỉ đã bị thu hồi. Với thay đổi danh tính hoặc quyền sở hữu, cần kiểm tra rằng bản ghi lịch sử không bị ghi đè và quyền của chủ thể cũ không được cấp cho chủ thể mới.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Dùng dấu vân tay chứng chỉ làm định danh lâu dài | Mỗi lần gia hạn bị xem như một chủ thể mới | Dùng định danh nội bộ ổn định và liên kết nhiều chứng chỉ theo thời gian |
| Dùng tên hiển thị làm khóa ánh xạ duy nhất | Tên trùng hoặc được tái sử dụng gây gán nhầm quyền | Dùng định danh duy nhất theo miền và xác minh namespace |
| Tự động kế thừa quyền khi tên trùng | Chứng chỉ giả hoặc cấp sai có thể nhận quyền cũ | Xác minh quyền đại diện và phê duyệt liên kết mới |
| Không kiểm tra trạng thái danh tính khi gia hạn | Danh tính đã bị chấm dứt vẫn nhận chứng chỉ mới | Kiểm tra trạng thái và điều kiện cấp phát hiện tại |
| Giữ chấp nhận chứng chỉ cũ vô thời hạn | Tăng cửa sổ sử dụng khóa cũ | Đặt thời hạn chồng lấn và kết thúc rõ ràng |
| Thu hồi chứng chỉ nhưng giữ khóa bị lộ | Khóa cũ tiếp tục có thể tạo bằng chứng | Thay khóa, vô hiệu hóa quyền sử dụng và điều tra |
| Chuyển CA mà không cập nhật chính sách | Chứng chỉ mới có thể bị từ chối hoặc được tin cậy sai | Phê duyệt trust anchor, profile và đường dẫn mới |
| Ghi đè lịch sử ánh xạ | Mất khả năng điều tra sự kiện trước đây | Lưu lịch sử bất biến hoặc có kiểm soát thay đổi |
| Chỉ kiểm thử chứng chỉ mới | Không phát hiện quyền cũ hoặc liên kết sai còn tồn tại | Kiểm thử cả chứng chỉ cũ, mới và chủ thể khác |
| Coi mọi khóa của một chủ thể có quyền giống nhau | Một khóa ít được bảo vệ có thể mở rộng quyền | Giới hạn theo mục đích, thiết bị, môi trường và profile |

## 14. Ví dụ thực tế: gia hạn danh tính một dịch vụ

Một dịch vụ nội bộ có định danh ổn định `service-A` và chứng chỉ hiện tại `C1` chứa một URI định danh thuộc namespace của tổ chức. Chứng chỉ `C1` liên kết với khóa công khai `K1-public`; khóa riêng tương ứng được giữ trong miền bảo vệ của dịch vụ. Hệ thống quản lý danh tính lưu bản ghi `service-A`, quyền truy cập, chủ sở hữu và liên kết với `C1`.

Đến kỳ gia hạn, tổ chức quyết định luân chuyển khóa. Dịch vụ tạo cặp khóa mới `K2`, tạo CSR và chứng minh quyền kiểm soát khóa riêng mới. CA xác minh dịch vụ vẫn tồn tại, chủ sở hữu yêu cầu có quyền đại diện, URI vẫn thuộc namespace hợp lệ và profile vẫn được phép. CA phát hành `C2` chứa khóa công khai mới.

Hệ thống kiểm tra `C2` được ký bởi CA được chấp nhận, đúng mục đích, đúng URI, còn hiệu lực và không có trạng thái thu hồi. Hệ thống cũng xác nhận khóa riêng mới tương ứng với khóa công khai trong `C2`. Sau đó, một liên kết mới giữa `service-A` và `C2` được tạo ở trạng thái chờ. Khi dịch vụ cài đặt và kiểm thử thành công, `C2` được chuyển sang trạng thái hoạt động; `C1` chỉ được chấp nhận trong khoảng chuyển đổi đã phê duyệt.

Khi mọi bên phụ thuộc đã dùng `C2`, hệ thống kết thúc liên kết hoạt động của `C1`, thu hồi chứng chỉ cũ nếu cần và xử lý `K1` theo chính sách. Bản ghi lịch sử vẫn giữ thông tin `C1` đã từng đại diện cho `service-A` trong khoảng thời gian nào. Quyền truy cập vẫn gắn với `service-A` và được đánh giá theo chính sách hiện hành, không được sao chép từ dấu vân tay `C1` sang `C2`.

Nếu sau đó `service-A` bị ngừng hoạt động, danh tính được chuyển sang trạng thái kết thúc, các chứng chỉ còn hiệu lực được thu hồi hoặc ngừng chấp nhận, và quyền liên quan bị loại bỏ. Một dịch vụ khác không thể nhận lại quyền của `service-A` chỉ bằng cách yêu cầu chứng chỉ có cùng URI; cần có quy trình chuyển giao danh tính được phê duyệt.

## 15. Bảng kiểm duy trì ánh xạ qua gia hạn và thay khóa

Trước khi kích hoạt chứng chỉ mới, hãy xác nhận:

1. Định danh nội bộ ổn định của chủ thể đã được xác định.
2. Trạng thái danh tính, chủ sở hữu và quyền yêu cầu vẫn hợp lệ.
3. Lý do gia hạn hoặc thay khóa được ghi nhận và phê duyệt.
4. Cặp khóa mới được tạo an toàn; khóa riêng nằm trong miền kiểm soát của chủ thể.
5. CSR chứng minh quyền kiểm soát khóa nhưng không được dùng thay cho xác minh danh tính.
6. CA phát hành đúng profile, namespace, mục đích và thời hạn.
7. Chứng chỉ mới khớp với khóa riêng đang được sử dụng.
8. Chuỗi CA kết thúc ở điểm neo được phép và các kiểm tra chứng chỉ đều đạt.
9. Liên kết mới được tạo với đúng định danh, mục đích, môi trường và khoảng thời gian.
10. Quyền được đánh giá lại theo trạng thái danh tính và chính sách hiện hành.
11. Thời gian chồng lấn, nếu có, được giới hạn và giám sát.
12. Chứng chỉ cũ và khóa cũ được kết thúc, thu hồi hoặc lưu giữ theo chính sách.
13. Lịch sử và bằng chứng kiểm toán được lưu mà không ghi lộ khóa riêng.
14. Các trường hợp lỗi, quay lui và thay đổi chủ sở hữu đã được kiểm thử.

## 16. Những điều cần ghi nhớ

Danh tính ổn định đại diện cho chủ thể trong miền quản trị; chứng chỉ và cặp khóa là thông tin xác thực có thể thay đổi. Số sê-ri, dấu vân tay chứng chỉ và dấu vân tay khóa giúp nhận diện một thông tin xác thực cụ thể, nhưng không nên thay thế định danh lâu dài của chủ thể.

Khi gia hạn cùng khóa, chứng chỉ mới vẫn cần được xác minh và liên kết lại dù khóa công khai không đổi. Khi thay cặp khóa, hệ thống phải xác minh khóa mới, quyền đại diện và mối liên hệ với danh tính trước khi duy trì quyền. Một khoảng chồng lấn có thể hỗ trợ chuyển đổi, nhưng phải có giới hạn, giám sát và điều kiện kết thúc rõ ràng.

Ánh xạ danh tính cần có phạm vi, trạng thái, thời hạn và lịch sử kiểm toán. Chứng chỉ mới không tự động khôi phục danh tính đã chấm dứt hoặc quyền đã bị thu hồi. Duy trì đúng mối liên hệ giữa danh tính, chứng chỉ, khóa và chính sách giúp hệ thống tiếp tục nhận diện đúng chủ thể qua nhiều lần gia hạn, đồng thời ngăn thông tin xác thực mới kế thừa quyền ngoài ý muốn.
