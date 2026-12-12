# Quy trình phê duyệt, phân công trách nhiệm và bằng chứng kiểm toán

Một chứng chỉ số chỉ đáng tin khi quá trình cấp phát có thể chứng minh được ba điều: **đúng chủ thể đã được xác minh**, **đúng người có thẩm quyền đã phê duyệt**, và **chứng chỉ được phát hành theo chính sách đã công bố**. Chữ ký của CA bảo vệ nội dung chứng chỉ, nhưng không tự chứng minh rằng quy trình phía trước đã được thực hiện đúng. Vì vậy, PKI cần có quy trình phê duyệt, phân công trách nhiệm và bằng chứng kiểm toán xuyên suốt vòng đời chứng chỉ.

Bài học này trình bày cách tổ chức quản trị cấp chứng chỉ cho người dùng, thiết bị, máy chủ và dịch vụ. Nội dung tập trung vào nguyên tắc an toàn thông tin và quản trị, độc lập với ngôn ngữ lập trình, hệ điều hành hay nền tảng triển khai.

Sau bài học, bạn có thể:

- Mô tả các bước từ yêu cầu cấp chứng chỉ đến phê duyệt, phát hành và lưu bằng chứng.
- Phân biệt trách nhiệm của chủ thể yêu cầu, người xác minh, người phê duyệt, RA, CA và kiểm toán viên.
- Áp dụng phân tách nhiệm vụ, quyền tối thiểu và phê duyệt nhiều cấp theo mức rủi ro.
- Xác định những bằng chứng cần lưu để tái dựng một quyết định cấp chứng chỉ.
- Thiết kế kiểm soát cho gia hạn, thay thế, thu hồi, ngoại lệ và sự cố.

## 1. Vì sao cần quy trình phê duyệt?

Chứng chỉ liên kết một danh tính hoặc thuộc tính với khóa công khai. Nếu chứng chỉ được cấp cho sai người, sai thiết bị hoặc sai dịch vụ, các bên relying party có thể tin nhầm danh tính đó. Một quy trình cấp phát yếu có thể làm mất ý nghĩa của các kiểm tra mật mã phía sau.

Ví dụ, một yêu cầu chứng chỉ máy chủ có thể chứa tên miền mà người yêu cầu không sở hữu. CSR có chữ ký hợp lệ chỉ cho thấy người gửi có thể sử dụng khóa riêng tương ứng với khóa công khai trong CSR; nó không chứng minh người đó có quyền yêu cầu chứng chỉ cho tên miền. Tổ chức phải xác minh riêng quyền kiểm soát hoặc quyền đại diện cho danh tính trước khi phê duyệt.

Quy trình phê duyệt giúp trả lời:

1. Ai yêu cầu chứng chỉ và thay mặt cho chủ thể nào?
2. Danh tính hoặc quyền đại diện được xác minh bằng bằng chứng gì?
3. Ai xác nhận mục đích sử dụng và thuộc tính được yêu cầu?
4. Ai có quyền phê duyệt, ai có quyền phát hành và các vai trò có được phân tách không?
5. Sau này, kiểm toán viên có thể xác định ai đã làm gì, vào thời điểm nào và dựa trên bằng chứng nào không?

## 2. Các vai trò và trách nhiệm

Tên chức danh có thể khác nhau giữa các tổ chức. Điều quan trọng là trách nhiệm và quyền hạn được xác định rõ, tránh để một cá nhân tự yêu cầu, tự xác minh, tự phê duyệt và tự phát hành một chứng chỉ nhạy cảm.

| Vai trò | Trách nhiệm chính | Bằng chứng hoặc kết quả tạo ra |
|---|---|---|
| Chủ thể hoặc người yêu cầu | Đề nghị cấp chứng chỉ, nêu mục đích, phạm vi và thông tin nhận dạng | Yêu cầu có định danh người gửi, loại chứng chỉ, mục đích và thời điểm |
| Chủ sở hữu dịch vụ/tài sản | Xác nhận nhu cầu và quyền đại diện cho máy chủ, thiết bị hoặc dịch vụ | Xác nhận quyền sở hữu hoặc trách nhiệm quản lý |
| Người xác minh danh tính/RA | Kiểm tra danh tính, quyền đại diện và thông tin trong yêu cầu | Kết quả xác minh, nguồn bằng chứng và kết luận |
| Người phê duyệt | Chấp thuận hoặc từ chối yêu cầu theo chính sách và mức rủi ro | Quyết định, lý do, danh tính người duyệt và thời điểm |
| CA operator | Thực hiện phát hành theo yêu cầu đã được phê duyệt và chính sách CA | Hồ sơ phát hành, số sê-ri, dấu vân tay và CA phát hành |
| Quản trị chính sách PKI | Định nghĩa loại chứng chỉ, thuộc tính, thời hạn và yêu cầu phê duyệt | Chính sách chứng chỉ và quy trình vận hành được kiểm soát phiên bản |
| Người quản lý khóa | Bảo vệ khóa CA hoặc giám sát cơ chế bảo vệ khóa theo trách nhiệm | Hồ sơ kiểm soát truy cập, sử dụng và quản lý khóa |
| Kiểm toán viên | Đánh giá độc lập việc tuân thủ chính sách và tính đầy đủ của bằng chứng | Phát hiện, kết luận, khuyến nghị và hồ sơ kiểm toán |

RA thường hỗ trợ xác minh danh tính hoặc thẩm quyền trước khi CA phát hành. Trong một tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò vận hành, nhưng các xung đột quyền hạn phải được nhận diện và có kiểm soát bù đắp. Đối với thao tác có tác động lớn, nên yêu cầu người phê duyệt độc lập với người gửi yêu cầu và người trực tiếp phát hành.

## 3. Phân tách nhiệm vụ và quyền tối thiểu

Phân tách nhiệm vụ (separation of duties) giảm nguy cơ một cá nhân có thể lạm dụng quyền hoặc che giấu sai sót. Quyền tối thiểu (least privilege) giới hạn mỗi vai trò ở những hành động cần thiết cho công việc.

Các nguyên tắc nên áp dụng:

- Người yêu cầu không tự phê duyệt yêu cầu của mình.
- Người xác minh danh tính không được tự ý thay đổi chính sách CA.
- CA operator chỉ phát hành khi có yêu cầu hợp lệ đã được phê duyệt; không tự quyết định danh tính hoặc mục đích ngoài thẩm quyền.
- Người quản trị khóa CA không nên đồng thời có quyền tùy ý tạo và phê duyệt yêu cầu chứng chỉ cho mọi chủ thể.
- Kiểm toán viên cần quyền đọc hồ sơ cần thiết nhưng không có quyền sửa yêu cầu, quyết định hoặc nhật ký đang được kiểm toán.
- Quyền truy cập đặc biệt phải có lý do, thời hạn và được rà soát định kỳ.

Với chứng chỉ có ảnh hưởng rộng, chẳng hạn chứng chỉ CA, chứng chỉ cho hệ thống trọng yếu hoặc chứng chỉ có quyền xác thực đặc biệt, có thể áp dụng nguyên tắc hai người kiểm soát (two-person control) hoặc phê duyệt nhiều cấp. Một người khởi tạo thao tác; người khác xác nhận độc lập trước khi thao tác có hiệu lực.

### Ma trận phân công tham khảo

| Công việc | Người yêu cầu | RA/người xác minh | Người phê duyệt | CA operator | Kiểm toán viên |
|---|---|---|---|---|---|
| Tạo yêu cầu | Thực hiện | Không | Không | Không | Đọc khi cần |
| Xác minh danh tính/quyền đại diện | Cung cấp bằng chứng | Thực hiện | Xem kết quả | Không tự thay thế | Kiểm tra mẫu |
| Phê duyệt cấp phát | Không tự duyệt | Đề xuất kết quả | Quyết định | Không | Kiểm tra độc lập |
| Phát hành chứng chỉ | Không | Chuyển yêu cầu hợp lệ | Không phát hành | Thực hiện | Đối chiếu hồ sơ |
| Thu hồi khẩn cấp | Báo cáo hoặc yêu cầu | Xác minh sự kiện theo quy trình | Phê duyệt theo mức khẩn cấp | Thực hiện theo thẩm quyền | Rà soát sau sự kiện |

Ma trận này là ví dụ để thiết kế, không phải một cấu trúc chức danh bắt buộc. Tổ chức cần điều chỉnh theo quy mô, mức nhạy cảm và khả năng tách vai trò; nếu không thể tách hoàn toàn, cần có phê duyệt độc lập hoặc rà soát hậu kiểm.

## 4. Quy trình cấp chứng chỉ từ đầu đến cuối

Một quy trình có thể chia thành các bước sau. Các bước có thể được tự động hóa hoặc thực hiện thủ công, nhưng bằng chứng về quyết định và trách nhiệm cần được lưu nhất quán.

### Bước 1: Xác định loại chứng chỉ và chính sách áp dụng

Trước khi tiếp nhận yêu cầu, xác định chứng chỉ dành cho người dùng, thiết bị, máy chủ hay dịch vụ. Mỗi loại có quy tắc xác minh khác nhau. Chính sách cần quy định:

- Định danh nào được phép xuất hiện trong Subject hoặc SAN.
- Mục đích sử dụng và Key Usage/EKU được chấp nhận.
- Thời hạn tối đa và yêu cầu bảo vệ khóa riêng.
- Bằng chứng cần có để xác minh danh tính hoặc quyền đại diện.
- Cấp phê duyệt, người có thẩm quyền và yêu cầu kiểm soát bổ sung.

### Bước 2: Gửi yêu cầu

Yêu cầu cần ghi nhận người gửi, chủ thể được đại diện, loại chứng chỉ, mục đích, định danh đề nghị, thời hạn mong muốn và thông tin liên hệ chịu trách nhiệm. Nếu có CSR, yêu cầu cần tham chiếu đến CSR hoặc dấu vân tay của khóa công khai, không đưa khóa riêng vào hồ sơ.

### Bước 3: Xác minh danh tính và quyền đại diện

Người xác minh kiểm tra chủ thể có thật và người yêu cầu có quyền hành động thay mặt chủ thể hay không. Bằng chứng phụ thuộc loại chứng chỉ:

- **Người dùng:** định danh tài khoản, quan hệ với tổ chức và trạng thái tài khoản.
- **Thiết bị:** mã tài sản, hồ sơ đăng ký, quyền sở hữu và trạng thái quản lý thiết bị.
- **Máy chủ:** quyền kiểm soát tên miền hoặc quyền quản lý tên dịch vụ được yêu cầu.
- **Dịch vụ:** chủ sở hữu workload, phạm vi triển khai và định danh dịch vụ đã được tổ chức chấp nhận.

Không nên chỉ dựa vào tên hiển thị hoặc lời khai của người yêu cầu. Nguồn bằng chứng, phương pháp kiểm tra, kết quả và người thực hiện cần được ghi lại.

### Bước 4: Kiểm tra khóa và nội dung yêu cầu

Kiểm tra khóa công khai, thuật toán, tham số và chữ ký CSR nếu có. Chữ ký CSR có thể chứng minh quyền sử dụng khóa riêng tương ứng tại thời điểm tạo yêu cầu, nhưng không thay thế xác minh danh tính hoặc quyền đối với tên miền, tài khoản, thiết bị hay dịch vụ.

Đối chiếu các thuộc tính được yêu cầu với chính sách: Subject/SAN, Key Usage, EKU, thời hạn, giới hạn và CA dự kiến. Yêu cầu có thuộc tính vượt quá phạm vi được phép phải bị từ chối hoặc trả lại để sửa.

### Bước 5: Phê duyệt

Người có thẩm quyền xem xét bằng chứng xác minh, mục đích, phạm vi tác động và mức rủi ro. Quyết định cần thể hiện rõ chấp thuận, từ chối hoặc yêu cầu bổ sung. Với trường hợp nhạy cảm, cần phê duyệt độc lập thứ hai.

### Bước 6: Phát hành và phân phối

CA operator phát hành chứng chỉ đúng theo yêu cầu đã được phê duyệt. Sau phát hành, hồ sơ cần liên kết yêu cầu, quyết định, chứng chỉ, CA phát hành, số sê-ri, dấu vân tay và thời hạn. Chứng chỉ được phân phối đến chủ thể qua kênh phù hợp; khóa riêng không được gửi kèm hoặc ghi vào hồ sơ kiểm toán.

### Bước 7: Xác nhận và lưu hồ sơ

Xác nhận chứng chỉ đã được nhận và sử dụng đúng chủ thể, nếu quy trình yêu cầu. Lưu hồ sơ theo chính sách lưu giữ, giới hạn quyền đọc và bảo vệ tính toàn vẹn. Hồ sơ phải đủ để tái dựng quyết định sau này mà không chứa bí mật mật mã.

## 5. Bằng chứng cần có trong hồ sơ cấp phát

Bằng chứng kiểm toán (audit evidence) là dữ liệu cho phép người khác xác minh một hành động đã diễn ra, ai thực hiện và cơ sở của quyết định. Hồ sơ không chỉ cần kết quả “đã cấp”; cần có mối liên hệ giữa yêu cầu, xác minh, phê duyệt và chứng chỉ thực tế.

| Nhóm bằng chứng | Thông tin nên ghi nhận | Mục đích |
|---|---|---|
| Yêu cầu | Mã yêu cầu, người gửi, thời điểm, loại chứng chỉ, mục đích | Xác định nguồn và phạm vi yêu cầu |
| Danh tính | Chủ thể, định danh được xác minh, nguồn bằng chứng, kết quả | Chứng minh chủ thể được kiểm tra |
| Thẩm quyền | Chủ sở hữu tài sản/dịch vụ, người đại diện, cơ sở phê duyệt | Chứng minh người yêu cầu có quyền |
| Khóa công khai | Thuật toán, tham số cần thiết, dấu vân tay khóa công khai hoặc tham chiếu CSR | Liên kết yêu cầu với khóa được cấp chứng chỉ |
| Kiểm tra chính sách | Loại chứng chỉ, SAN, Key Usage/EKU, thời hạn và kết quả đối chiếu | Chứng minh yêu cầu phù hợp chính sách |
| Quyết định | Chấp thuận/từ chối, người duyệt, thời điểm, lý do và cấp phê duyệt | Truy vết trách nhiệm quyết định |
| Phát hành | CA/issuer, số sê-ri, dấu vân tay chứng chỉ, thời hạn, thời điểm phát hành | Xác định chính xác chứng chỉ đã phát hành |
| Vận hành | Gia hạn, thay thế, thu hồi, sự cố và lý do | Theo dõi vòng đời và thay đổi trạng thái |

Hồ sơ nên dùng mã định danh duy nhất để liên kết các bước. Ví dụ, mã yêu cầu được tham chiếu trong bản ghi xác minh, quyết định phê duyệt và bản ghi phát hành. Khi kiểm toán, có thể đi từ chứng chỉ cụ thể ngược về yêu cầu và bằng chứng đã dẫn đến quyết định cấp.

### Những dữ liệu không được đưa vào hồ sơ kiểm toán

- Khóa riêng hoặc bản sao khóa riêng.
- Mật khẩu, mã bí mật, mã khôi phục hoặc thông tin xác thực có thể dùng để truy cập hệ thống.
- Nội dung nhạy cảm không cần thiết để chứng minh quyết định.
- Dữ liệu thử thách hoặc bí mật phiên nếu việc lưu trữ không được giao thức và chính sách cho phép.

Có thể ghi dấu vân tay chứng chỉ, khóa công khai hoặc tham chiếu đến CSR để nhận diện đối tượng. Không cần ghi nội dung khóa riêng để chứng minh việc cấp phát đã diễn ra.

## 6. Bảo vệ tính toàn vẹn và khả năng truy vết của nhật ký

Một hồ sơ chỉ hữu ích nếu có thể tin rằng nó không bị sửa trái phép và được lưu đủ lâu để phục vụ điều tra hoặc kiểm toán. Tổ chức nên xem xét:

- Ghi nhận thời gian theo nguồn đồng bộ đáng tin cậy và lưu thông tin múi giờ hoặc chuẩn thời gian thống nhất.
- Gắn mỗi sự kiện với danh tính cá nhân hoặc vai trò thực hiện; tránh tài khoản dùng chung không truy trách nhiệm được.
- Giới hạn quyền tạo, đọc, sửa và xóa nhật ký theo vai trò.
- Bảo vệ nhật ký khỏi sửa/xóa trái phép bằng cơ chế kiểm soát truy cập, lưu trữ chỉ ghi bổ sung, chữ ký, dấu kiểm tra toàn vẹn hoặc cơ chế tương đương.
- Sao lưu và kiểm tra khả năng khôi phục hồ sơ.
- Đặt thời hạn lưu giữ dựa trên yêu cầu pháp lý, hợp đồng, chính sách nội bộ và nhu cầu điều tra.
- Theo dõi sự kiện bất thường như phát hành ngoài giờ, yêu cầu hàng loạt, thay đổi thuộc tính nhạy cảm hoặc nhiều lần phê duyệt thất bại.

Nhật ký kiểm toán không nên trở thành kho bí mật. Bảo vệ tính toàn vẹn của nhật ký và bảo vệ tính bí mật của khóa riêng là hai yêu cầu khác nhau; cần có kiểm soát riêng cho từng loại dữ liệu.

## 7. Phê duyệt theo loại chủ thể và mức rủi ro

Không phải mọi chứng chỉ đều cần cùng một cấp phê duyệt. Có thể phân loại theo tác động nếu danh tính bị giả mạo, phạm vi quyền mà chứng chỉ hỗ trợ và khả năng khôi phục khi có sự cố.

| Loại yêu cầu | Bằng chứng xác minh trọng tâm | Kiểm soát phê duyệt tham khảo |
|---|---|---|
| Chứng chỉ người dùng thông thường | Danh tính tài khoản, trạng thái nhân sự, quyền yêu cầu | Xác minh độc lập và phê duyệt theo vai trò quản lý hoặc chính sách |
| Chứng chỉ người dùng có quyền cao | Danh tính, nhu cầu công việc, phạm vi sử dụng và bảo vệ khóa | Phê duyệt nhiều cấp, thời hạn ngắn hơn khi phù hợp, rà soát định kỳ |
| Chứng chỉ thiết bị | Hồ sơ tài sản, đăng ký thiết bị, trạng thái quản lý | Xác nhận của chủ sở hữu tài sản hoặc đơn vị quản lý thiết bị |
| Chứng chỉ máy chủ | Quyền kiểm soát tên miền hoặc quyền quản lý dịch vụ | Xác minh độc lập tên định danh và phê duyệt của chủ sở hữu dịch vụ |
| Chứng chỉ dịch vụ | Danh tính workload, chủ sở hữu, phạm vi giao tiếp | Phê duyệt của chủ sở hữu dịch vụ và kiểm tra phạm vi quyền |
| Chứng chỉ CA hoặc CA trung gian | Thẩm quyền phát hành, phạm vi, kế hoạch bảo vệ khóa | Kiểm soát nhiều người, phê duyệt cấp cao và kiểm toán chuyên biệt |

Các mức trên là gợi ý thiết kế. Chính sách cụ thể cần căn cứ vào mức bảo đảm danh tính, phạm vi tin cậy và hậu quả nếu chứng chỉ bị cấp sai. Không nên phê duyệt tự động chỉ vì yêu cầu đến từ một hệ thống hoặc tài khoản nội bộ.

## 8. Gia hạn, thay thế và thu hồi cũng cần được kiểm soát

Phê duyệt không kết thúc ở lần phát hành đầu tiên. Mỗi thay đổi quan trọng trong vòng đời chứng chỉ cần có căn cứ và bằng chứng tương ứng.

### Gia hạn

Gia hạn có thể được đơn giản hóa khi danh tính, quyền đại diện và mục đích không thay đổi. Tuy nhiên, cần xác minh lại trạng thái chủ thể, quyền sở hữu và nhu cầu sử dụng theo chu kỳ phù hợp. Không nên gia hạn vô thời hạn chỉ vì chứng chỉ trước đó từng hợp lệ.

### Thay thế hoặc cấp lại

Khi thay khóa, thay tên định danh, chuyển quyền sở hữu hoặc thay đổi mục đích, cần xác định đây là yêu cầu mới hay một thay đổi có kiểm soát. Hồ sơ phải liên kết chứng chỉ cũ và mới, lý do thay thế, quyết định phê duyệt và trạng thái của chứng chỉ cũ.

### Thu hồi

Thu hồi có thể được yêu cầu khi khóa riêng bị lộ, thiết bị mất, tài khoản bị khóa, chủ thể rời tổ chức, dịch vụ ngừng hoạt động hoặc chứng chỉ được cấp sai. Quy trình cần xác định:

- Ai được quyền yêu cầu thu hồi và bằng chứng nào cần có.
- Ai có thể phê duyệt hoặc thực hiện thu hồi khẩn cấp.
- Cách cập nhật trạng thái chứng chỉ và thông báo cho các bên liên quan.
- Cách ghi nhận lý do, thời điểm, người thực hiện và kết quả.
- Cách xử lý nếu cơ chế công bố trạng thái hoặc hệ thống cấp phát tạm thời không khả dụng.

Với nguy cơ lộ khóa hoặc giả mạo đang diễn ra, quy trình khẩn cấp có thể cho phép hành động nhanh trước khi hoàn tất rà soát thông thường. Tuy nhiên, phải lưu lý do, người ra quyết định, phạm vi ảnh hưởng và thực hiện hậu kiểm độc lập trong thời hạn đã quy định.

## 9. Ngoại lệ và tình huống khẩn cấp

Ngoại lệ có thể cần thiết khi một dịch vụ quan trọng phải khôi phục nhanh hoặc một bằng chứng thông thường tạm thời không thể thu thập. Ngoại lệ không được trở thành đường đi mặc định để bỏ qua kiểm soát.

Một yêu cầu ngoại lệ nên ghi rõ:

1. Kiểm soát nào không thể đáp ứng và lý do.
2. Tài nguyên, chủ thể và thời gian bị ảnh hưởng.
3. Rủi ro phát sinh và biện pháp bù đắp.
4. Người yêu cầu, người phê duyệt độc lập và thời hạn hết hiệu lực.
5. Điều kiện kết thúc ngoại lệ và bằng chứng hậu kiểm cần bổ sung.

Không nên chấp nhận ngoại lệ vô thời hạn hoặc cho phép người yêu cầu tự phê duyệt. Nếu không thể xác minh danh tính hoặc quyền đại diện ở mức tối thiểu cần thiết, cần từ chối phát hành và chuyển sang quy trình khôi phục danh tính phù hợp.

## 10. Kiểm toán và giám sát liên tục

Kiểm toán PKI đánh giá cả thiết kế chính sách lẫn việc thực hiện trên hồ sơ thực tế. Một cuộc kiểm toán có thể kiểm tra mẫu chứng chỉ đã phát hành, đối chiếu yêu cầu với quyết định và xác minh rằng chứng chỉ được phát hành đúng nội dung đã duyệt.

Các câu hỏi kiểm toán thường gặp:

- Có chứng chỉ nào được phát hành mà không có yêu cầu hoặc quyết định phê duyệt tương ứng không?
- Người phê duyệt có đủ thẩm quyền và độc lập với người yêu cầu không?
- Định danh và mục đích trong chứng chỉ có khớp với nội dung đã duyệt không?
- Có bằng chứng cho thấy RA hoặc người xác minh đã thực hiện đúng bước kiểm tra không?
- Chứng chỉ hết hạn, bị thu hồi hoặc thuộc chủ thể không còn hoạt động có được xử lý đúng không?
- Quyền CA operator, quản trị khóa và phê duyệt có được rà soát định kỳ không?
- Nhật ký có đầy đủ, có thể truy xuất và được bảo vệ khỏi sửa đổi trái phép không?
- Ngoại lệ có thời hạn, có người chịu trách nhiệm và đã được đóng đúng hạn không?

Giám sát liên tục giúp phát hiện sai lệch giữa các kỳ kiểm toán. Có thể cảnh báo khi phát hành vượt hạn mức, thay đổi chính sách không được duyệt, sử dụng tài khoản đặc quyền bất thường hoặc xuất hiện chứng chỉ có thuộc tính ngoài chuẩn.

## 11. Ví dụ: phê duyệt chứng chỉ cho một dịch vụ nội bộ

Giả sử nhóm vận hành muốn cấp chứng chỉ cho dịch vụ `billing-api` để dịch vụ này xác thực với một dịch vụ khác. Quy trình quản trị có thể diễn ra như sau:

1. Người phụ trách dịch vụ gửi yêu cầu, nêu định danh dịch vụ, môi trường sử dụng, mục đích kết nối và thời hạn cần thiết.
2. Hệ thống quản lý tài sản hoặc chủ sở hữu dịch vụ xác nhận workload tồn tại và người gửi có quyền quản lý nó.
3. RA kiểm tra định danh yêu cầu, quyền đại diện và khóa công khai/CSR; ghi lại nguồn bằng chứng và kết quả.
4. Người phê duyệt kiểm tra phạm vi dịch vụ, mục đích, thời hạn và chính sách sử dụng; yêu cầu quyền cao hoặc phạm vi rộng được chuyển cấp phê duyệt bổ sung.
5. CA operator phát hành chứng chỉ theo đúng thuộc tính được duyệt.
6. Hồ sơ lưu mã yêu cầu, người xác minh, người duyệt, CA, số sê-ri, dấu vân tay, thời hạn và thời điểm phát hành.
7. Khi dịch vụ bị ngừng hoặc khóa riêng có dấu hiệu bị lộ, chủ sở hữu gửi yêu cầu thu hồi; hành động và kết quả được ghi vào cùng hồ sơ vòng đời.

Trong ví dụ này, chữ ký CA xác nhận chứng chỉ được phát hành theo khóa CA. Hồ sơ phê duyệt chứng minh quy trình quản trị đã cho phép cấp chứng chỉ cho `billing-api`. Khi sử dụng, bên relying party vẫn phải kiểm tra chứng chỉ, định danh, trạng thái và bằng chứng kiểm soát khóa riêng. Không một bước đơn lẻ nào thay thế toàn bộ các bước còn lại.

## 12. Checklist trước khi hoàn tất quy trình cấp phát

### Chính sách và vai trò

- [ ] Đã xác định loại chứng chỉ, mục đích và mức rủi ro.
- [ ] Trách nhiệm của người yêu cầu, RA/người xác minh, người phê duyệt và CA operator được mô tả.
- [ ] Có phân tách nhiệm vụ và quyền tối thiểu; xung đột quyền hạn có kiểm soát bù đắp.
- [ ] Yêu cầu phê duyệt nhiều cấp được áp dụng cho trường hợp nhạy cảm.

### Xác minh và quyết định

- [ ] Danh tính và quyền đại diện được xác minh từ nguồn phù hợp.
- [ ] CSR/khóa công khai được kiểm tra mà không làm lộ khóa riêng.
- [ ] Subject/SAN, mục đích, thời hạn và giới hạn khớp chính sách.
- [ ] Quyết định chấp thuận/từ chối có người chịu trách nhiệm, thời điểm và lý do.

### Phát hành và bằng chứng

- [ ] Chỉ yêu cầu đã được phê duyệt mới được phát hành.
- [ ] Hồ sơ liên kết được yêu cầu, xác minh, phê duyệt và chứng chỉ thực tế.
- [ ] Nhật ký có tính toàn vẹn, quyền truy cập và thời hạn lưu giữ phù hợp.
- [ ] Không lưu khóa riêng, mật khẩu hoặc bí mật không cần thiết trong hồ sơ.

### Vòng đời và kiểm toán

- [ ] Gia hạn, thay thế, thu hồi và xử lý khẩn cấp có quy trình rõ.
- [ ] Ngoại lệ có lý do, người phê duyệt, thời hạn và hậu kiểm.
- [ ] Có thể truy vết một chứng chỉ bất kỳ về yêu cầu và quyết định cấp phát.
- [ ] Có rà soát định kỳ quyền đặc quyền, nhật ký và mẫu chứng chỉ đã phát hành.

## 13. Kết luận

Quy trình cấp chứng chỉ đáng tin cậy cần xác minh đúng danh tính và quyền đại diện, phân tách trách nhiệm, phê duyệt theo mức rủi ro và lưu bằng chứng đủ để kiểm toán. CA chỉ nên phát hành theo yêu cầu hợp lệ đã được kiểm tra và phê duyệt; người vận hành CA không thay thế vai trò xác minh danh tính hoặc quyết định quyền truy cập.

Bằng chứng kiểm toán cần liên kết yêu cầu, nguồn xác minh, người phê duyệt, thuộc tính chứng chỉ và sự kiện phát hành hoặc thu hồi. Khi phân công trách nhiệm rõ ràng, bảo vệ nhật ký và kiểm soát toàn bộ vòng đời, tổ chức có thể giải thích và chứng minh vì sao một chứng chỉ đã được cấp, ai chịu trách nhiệm và chứng chỉ còn được phép sử dụng hay không.
