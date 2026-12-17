# Xác định nhu cầu bảo mật, phân quyền và kiểm toán

“Hệ thống phải an toàn” chưa cho biết ai được xem phiếu nào, ai được chấp thuận trong điều kiện nào hoặc bằng chứng nào giúp giải thích một lần sửa phân công. Một người đã đăng nhập vẫn có thể không được xem hồ sơ của người khác. Một nhật ký đầy đủ cũng chưa ngăn được hành vi vượt quyền nếu hệ thống đã cho thực hiện trước đó.

BA cần chuyển mối quan tâm bảo mật thành nhu cầu cụ thể về thông tin, hành động, phạm vi, điều kiện và bằng chứng. Công việc này phải phối hợp với chủ nghiệp vụ, người phụ trách dữ liệu và chuyên môn bảo mật/hệ thống theo phân công. Bài dùng nguyên tắc phân tích cùng dữ liệu giả lập; không đặt một chính sách hoặc thời hạn lưu áp dụng chung cho mọi tổ chức.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt xác thực danh tính, phân quyền hành động và kiểm toán dấu vết.
- Xác định thông tin cần bảo vệ cùng các tác động khi bị lộ, sửa sai hoặc không sẵn dùng.
- Lập ma trận quyền có đối tượng, phạm vi và điều kiện thay vì chỉ tên vai trò.
- Diễn đạt yêu cầu ghi nhận, bảo vệ và sử dụng bằng chứng kiểm toán.
- Viết ca kiểm tra vượt quyền, sai trạng thái và sai thẩm quyền ở các kênh liên quan.

## 1. Bắt đầu từ điều cần bảo vệ và lý do

Bảo mật liên quan đến cách thông tin được xem, thay đổi và sử dụng để thực hiện công việc. Cần biết tài sản, người dùng, tác động và giới hạn thực tế trước khi chọn cơ chế.

| Khía cạnh | Câu hỏi phân tích | Ví dụ |
|---|---|---|
| Bí mật thông tin | Ai cần biết dữ liệu nào, trong mục đích và phạm vi nào? | Người đề nghị được biết trạng thái phiếu của mình, chưa chắc được xem phiếu đồng nghiệp. |
| Toàn vẹn | Những thay đổi nào phải đúng, được phép và có dấu vết? | Không đổi tiền hoặc cấp duyệt để vượt kiểm tra. |
| Sẵn sàng | Ai cần sử dụng khả năng nào vào lúc nào và gián đoạn ảnh hưởng thế nào? | Người được phân có thể truy cập hồ sơ cần xem trong phạm vi công việc. |
| Khả năng quy trách nhiệm | Làm sao biết hành động được thực hiện bởi chủ thể nào và theo căn cứ gì? | Ghi người thực hiện, hành động, đối tượng, kết quả và mã liên kết. |
| Sử dụng dữ liệu đúng mục đích | Dữ liệu có cần thu, hiển thị, xuất hoặc giữ ở mức chi tiết đó không? | Nhật ký không cần chứa toàn bộ chứng từ để biết phiếu được trả vì thiếu tài liệu. |

Một thông tin có thể không nhạy cảm khi đứng riêng nhưng trở nên nhận diện được khi ghép vai trò, thời điểm và số tiền. Cần xem cả báo cáo, tìm kiếm, tệp xuất và thông báo, không chỉ màn hình chi tiết.

Không phải dữ liệu nào cũng cần cùng mức bảo vệ hoặc cách xử lý. Phân loại theo tác động, mục đích và quy định thực sự áp dụng. Khi có câu hỏi chuyên môn hoặc nguồn chưa rõ, ghi nội dung cần xác nhận thay vì tự đặt mức “mật” hoặc một thời hạn lưu tùy ý.

## 2. Ba trách nhiệm khác nhau

| Nội dung | Câu hỏi | Điều không tự suy ra |
|---|---|---|
| Xác thực danh tính | Bên đang gọi là ai, danh tính được xác nhận đến mức nào? | Đã biết danh tính thì được làm mọi hành động. |
| Phân quyền | Chủ thể đó được thực hiện hành động nào trên đối tượng nào trong điều kiện nào? | Có quyền ở một phiếu thì có quyền ở mọi phiếu hoặc mọi trạng thái. |
| Kiểm toán | Hành động/quyết định nào đã diễn ra, có căn cứ và kết quả gì, làm sao đối chiếu? | Ghi lại sau đó đủ thay kiểm soát ngăn vượt quyền. |

Một tài khoản quản trị kỹ thuật có thể quản lý cấu hình nhưng không được giao quyền chấp thuận chi. Một người được xem chỉ số không mặc nhiên được tải chứng từ. Một API đã xác nhận nguồn đối tác vẫn phải kiểm tra phạm vi dữ liệu và hành vi được phép.

### Bảo mật có cả hành vi và thuộc tính chất lượng

“Không trả dữ liệu phiếu ngoài phạm vi được phép” là hành vi có thể kiểm tra. “Dấu vết được bảo vệ khỏi sửa/xóa trái phép” là yêu cầu về toàn vẹn cùng các chức năng kiểm soát liên quan. Không chỉ gắn nhãn phi chức năng rồi bỏ các trường hợp cụ thể cần xây và kiểm chứng.

Cần liên kết yêu cầu bảo mật với chức năng, dữ liệu, vai trò và tiêu chí. Một đoạn cuối tài liệu ghi “tuân thủ bảo mật” chưa đủ để người thực hiện biết kết quả đúng.

## 3. Khảo sát quyền theo hành động, đối tượng và điều kiện

Một phát biểu quyền nên có:

```text
Chủ thể/vai trò và nguồn xác nhận:
Hành động: xem, tạo, sửa, phân công, chấp thuận, xuất, cấu hình...:
Đối tượng, trường dữ liệu và phạm vi:
Điều kiện: sở hữu, đơn vị, phân công, số tiền, trạng thái, thời điểm...:
Kết quả cho phép/từ chối và thông tin được trả:
Thẩm quyền, ủy quyền, giới hạn và ngoại lệ đã xác nhận:
Dấu vết cần ghi:
Câu hỏi còn mở, người phụ trách và nguồn cần xác minh:
```

Cột “trưởng bộ phận: có” chưa đủ. Cần biết có quyền xem hay chấp thuận, phiếu nào, thuộc đơn vị nào, trong trạng thái nào và theo ngưỡng nào.

### Những câu hỏi cần đặt

- Người dùng có quyền trên hồ sơ của mình, của đơn vị hay toàn tổ chức?
- Quyền xem trạng thái khác quyền xem tiền, chứng từ, thông tin người khác ra sao?
- Ai được thay đổi đầu vào và thay đổi đó có làm đánh giá lại điều kiện không?
- Ai được phân công, người được phân có đủ quyền nghiệp vụ chưa?
- Ai có quyền thay chính sách hoặc cấu hình, khác ai được dùng chính sách để xử lý giao dịch?
- Khi người đổi vai trò hoặc nghỉ nhiệm vụ, quyền được cập nhật theo nguồn và thời điểm nào?
- Ủy quyền có thật không, áp dụng cho hành động, thời gian và đối tượng nào?
- Người kiểm tra dấu vết có quyền sửa/xóa chính dấu vết đó không?

Không tự tạo ngoại lệ khi chưa có căn cứ. Một người bận hoặc một mốc phát hành gần không cấp thêm quyền cho người còn trống lịch.

### Phân biệt quyền truy cập với điều kiện nghiệp vụ

Người có quyền chấp thuận một nhóm phiếu vẫn không được chấp thuận khi phiếu chưa đủ điều kiện. Ngược lại, phiếu đủ tiền/chứng từ không cho người ngoài quyền được xem hoặc xử lý nó.

Các cổng nhận diện và quyền truy cập có thể được kiểm tra trước khi cung cấp dữ liệu hoặc xử lý nghiệp vụ. Điều này không thay thứ tự **bên trong luồng nghiệp vụ** phải kiểm tra tiền trước, rồi chứng từ, rồi chọn cấp. Không dùng quy tắc tiền để cung cấp thông tin chi tiết cho một chủ thể chưa được phép truy cập.

## 4. Kiểm soát phải áp dụng qua các kênh liên quan

Ẩn nút trên giao diện giúp trình bày theo quyền, nhưng chưa bảo đảm lời gọi trực tiếp bị ngăn. Cần xác định nơi thực thi có thẩm quyền, kiểm tra truy cập đối tượng cùng hành động ở các kênh có thể nhận yêu cầu.

| Kênh hoặc đầu ra | Câu hỏi kiểm tra |
|---|---|
| Màn hình chi tiết | Đổi mã phiếu có trả hồ sơ ngoài phạm vi không? |
| API đọc/ghi | Bên gọi có thể tự đổi mã đơn vị, chủ sở hữu, vai trò hoặc cấp duyệt trong dữ liệu gửi không? |
| Tìm kiếm/danh sách | Dữ liệu ngoài phạm vi có lộ qua dòng tóm tắt, số lượng hoặc gợi ý không? |
| Tệp xuất/báo cáo | Quyền xuất có phù hợp mục đích và mức chi tiết không? |
| Thông báo | Nội dung có chứa chứng từ, tiền hoặc thông tin người khác vượt nhu cầu không? |
| Tích hợp/xử lý nền | Danh tính bên ngoài và phạm vi hành động có được xác minh từ nguồn đáng tin cậy không? |
| Công cụ vận hành | Người hỗ trợ có thể tự vượt ngưỡng hoặc đổi lịch sử mà không có quyền không? |

Không tin một trường “vai trò=giám đốc” do bên gọi tự gửi là bằng chứng người đó có quyền giám đốc. Không coi mã phiếu khó đoán là chính sách phân quyền. Cách xác thực và thực thi cụ thể cần chuyên môn hệ thống/bảo mật thiết kế phù hợp; BA nêu hành vi cùng giới hạn phải bảo vệ.

Khi yêu cầu bị từ chối, phản hồi cần đủ cho mục đích hợp lệ mà không lộ dữ liệu ngoài quyền. Nội dung chính xác, mức chi tiết cùng cách ghi dấu vết cần được xác nhận, không tự yêu cầu trả toàn bộ lý do chứa thông tin nhạy cảm cho bất kỳ bên gọi nào.

## 5. Thiết kế bằng chứng kiểm toán theo câu hỏi cần trả lời

Một dấu vết hữu ích giúp điều tra **ai đã làm gì, với đối tượng nào, lúc nào, kết quả ra sao và dựa trên căn cứ nào**. Không nhất thiết mọi chi tiết kỹ thuật đều cần nằm trong cùng một bản ghi.

| Nhóm dữ liệu | Ví dụ ý nghĩa cần giữ |
|---|---|
| Danh tính/chủ thể | Người hoặc dịch vụ thực hiện, vai trò/phạm vi có liên quan từ nguồn xác nhận. |
| Hành động và đối tượng | Xem, thay đổi, phân công, chấp thuận, từ chối; mã phiếu/yêu cầu/giao dịch. |
| Thời điểm | Thời gian cùng nguồn/múi giờ đủ để sắp và đối chiếu; phân biệt xảy ra với nhận nếu cần. |
| Kết quả | Cho phép/từ chối/thành công/thất bại/chưa rõ theo ý nghĩa đã định nghĩa. |
| Căn cứ | Quy tắc/phiên bản hoặc quyết định ủy quyền áp dụng trong phạm vi cần đối chiếu. |
| Thay đổi quan trọng | Giá trị trước/sau hoặc tham chiếu đủ để biết tiền, cấp, trạng thái đã đổi thế nào, trong quyền lưu phù hợp. |
| Liên kết | Mã yêu cầu, lần gọi, giao dịch và nguồn để nối nhiều hệ thống. |
| Lý do có cấu trúc | Vượt quyền, thiếu điều kiện, xung đột… ở mức không làm lộ thông tin không cần thiết. |

Cần ghi cả các hành động bị từ chối có ý nghĩa theo kế hoạch kiểm toán, không chỉ thành công. Tuy nhiên, không sao chép mật khẩu, mã truy cập, bí mật phiên hoặc toàn bộ chứng từ vào nhật ký để “đủ dữ liệu”. Dấu vết cũng là thông tin cần bảo vệ.

### Ba loại nguồn thường cần liên kết

- Dấu vết nghiệp vụ: phân công, quyết định, khoản tiền và điều kiện liên quan.
- Dấu vết truy cập/quyền: chủ thể yêu cầu hành động, cho phép hay từ chối.
- Nhật ký kỹ thuật: lỗi, liên kết xử lý và điều kiện hệ thống hỗ trợ điều tra.

Một nhật ký kỹ thuật không tự là nguồn quyết định tiền. Một biên bản nghiệp vụ không tự chứng minh mọi API đã ngăn truy cập. Giữ ý nghĩa từng nguồn cùng mã để đối chiếu, tránh một trường “thành công” được dùng cho mọi lớp.

### Kết quả ghi phải khớp việc thực sự đã xảy ra

Nếu giao dịch đã bị hủy hoặc hoàn tác trước khi hoàn tất, không để dấu vết bị diễn giải như đã chấp thuận thành công. Nếu phản hồi bị mất, không coi chưa có phản hồi là chưa xử lý. Cần thiết kế liên kết cùng mức xác nhận phù hợp với cách giao dịch vận hành.

BA nêu câu hỏi cần trả lời và kết quả cần giữ; nhóm hệ thống xác định cơ chế ghi phù hợp. Không bắt buộc một kiến trúc ghi trước/ghi sau duy nhất mà chưa hiểu tính nhất quán và tác động.

## 6. Bảo vệ và vận hành nguồn kiểm toán

Kế hoạch cần xác định:

```text
Sự kiện quan trọng và phạm vi phải ghi:
Dữ liệu tối thiểu, dữ liệu không được ghi hoặc cần giảm chi tiết:
Nơi lưu được phép, người xem, người quản lý và quyền thay đổi:
Cách phát hiện/đối chiếu sửa, xóa, thiếu hoặc gián đoạn nguồn:
Nguồn thời gian, mã liên kết và chất lượng dữ liệu:
Kỳ xem lại, người xử lý sai lệch, cơ chế báo sự cố:
Thời hạn lưu, cách kết thúc và căn cứ áp dụng:
Xử lý khi không ghi được dấu vết cho từng loại hành động:
```

Không tự đặt một số năm lưu cho mọi sự kiện. Mục đích điều tra, yêu cầu nghiệp vụ, dữ liệu, quy định áp dụng và chi phí cần được xác nhận bởi vai trò có trách nhiệm. Cũng không gọi một nguồn “không thể sửa” nếu chưa có cơ chế cùng bằng chứng; cần diễn đạt mức bảo vệ và khả năng phát hiện theo phạm vi có thể kiểm tra.

Nếu việc ghi dấu vết lỗi, có được tiếp tục hành động không là câu hỏi theo rủi ro và loại giao dịch. Không mặc định mọi lỗi nhật ký đều phải chặn toàn bộ hoạt động hoặc đều được bỏ qua. Với hành động tác động tiền/quyền, cần phân tích nguồn đối chiếu, khả năng truy vết và quyết định phù hợp trước phát hành.

Có log chưa có nghĩa có người xem hoặc hành động. Giao đầu mối, tiêu chí phát hiện, lịch phù hợp và quyền xử lý. Đồng thời xem việc thu thập có tạo quá nhiều dữ liệu nhạy cảm, nhiễu hoặc công sức không tương xứng hay không.

## 7. Tình huống duyệt phiếu: quyền đi cùng điều kiện

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên kiểm tra tiền là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ hoặc đổi 0 để cho qua. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Quyền phân công, quyền xem xét/chấp thuận và quyền sửa chính sách là những quyền khác nhau.

### Ma trận ví dụ cần có phạm vi giả lập riêng

Trong một tổ chức giả lập để luyện phân quyền, giả định bổ sung:

- Người đề nghị xem trạng thái phiếu của mình, không được chấp thuận khoản chi.
- TB-A là trưởng bộ phận A, chỉ được xem xét/chấp thuận phiếu đủ điều kiện thuộc A, dưới 20 triệu và được phân cho mình.
- GD có quyền xem xét/chấp thuận các phiếu đủ điều kiện từ 20 triệu của A/B khi được phân cho mình.
- KT là người kiểm tra dấu vết, chỉ được đọc bản kiểm toán đã giảm chi tiết trong phạm vi được giao; không được sửa/xóa dấu vết hoặc chấp thuận phiếu.
- Chưa có ủy quyền thay thế, quyền sửa tiền sau gửi hoặc quyền xuất chứng từ gốc được cung cấp.

Đây là **chính sách giả lập bổ sung cho bài thực hành**, không suy từ chức danh và không tự áp cho mọi tổ chức. Những quyền chưa được cung cấp không được tự coi đã có để giải bài; khi làm thật phải tìm nguồn xác nhận.

| Hành động | Người đề nghị | TB-A | GD | KT |
|---|---|---|---|---|
| Xem trạng thái phiếu của chính người đề nghị. | Trong phạm vi sở hữu. | Theo phạm vi xử lý được giao, không mặc định mọi phiếu. | Theo phạm vi xử lý được giao. | Bản kiểm toán giảm chi tiết theo nhiệm vụ. |
| Chấp thuận phiếu A dưới 20 triệu, đủ điều kiện, phân TB-A. | Không. | Có. | Không tự suy quyền này từ chức danh GD trong giả định bài. | Không. |
| Chấp thuận phiếu A/B từ 20 triệu, đủ điều kiện, phân GD. | Không. | Không. | Có. | Không. |
| Chấp thuận phiếu thiếu chứng từ hoặc tiền không hợp lệ. | Không. | Không. | Không. | Không. |
| Sửa/xóa dấu vết kiểm toán đã ghi. | Không được cung cấp quyền. | Không được cung cấp quyền. | Không được cung cấp quyền. | Không. |

Người đọc cần phân biệt “quyền không được cung cấp” với một khẳng định về mọi hệ thống thật. Không tự tạo quyền quản trị hoặc ủy quyền còn thiếu. Nếu có nhu cầu sửa dữ liệu hợp lệ, phải có cơ chế mới được phân tích và xác nhận cùng dấu vết, không xóa lịch sử để thay sự thật.

### Nguồn để đối chiếu chỉ số

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa cấp sau không xóa sai. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là lỗi dữ liệu khác.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Nhật ký phải đủ nghĩa để đối chiếu lần đầu, nhưng không cần chứa toàn bộ chứng từ. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình. Việc thêm kiểm soát và dấu vết cần được đánh giá cả khả năng dùng, hiệu năng và công sức vận hành, không được bỏ quy tắc để tối ưu tốc độ.

## 8. Hai bối cảnh độc lập về định danh và toàn vẹn

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần và bản gửi lại không tạo khoản mới, tổng hoàn đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Cần kiểm tra người/bên gửi có quyền trên đúng đơn không, mã yêu cầu nhận diện gì, nguồn kết quả tiền nào có trách nhiệm và dấu vết có liên kết các lần gửi với cùng giao dịch không. Không dùng lần truyền để tạo khoản mới; không khử trùng bằng số tiền. Cùng mã khác nội dung và gửi đồng thời cần được phân tích riêng, không cho quyền kỹ thuật thay quy tắc nghiệp vụ.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi sai thứ tự, trùng hoặc thiếu. Cần xác minh nguồn được phép gửi và phạm vi, giữ thời điểm xảy ra/nhận cùng nguồn tham chiếu. Xác nhận nguồn không có nghĩa bỏ kiểm tra dữ liệu hoặc cho bản đến sau tự thay mọi trạng thái. Không tự tạo sự kiện để lấp chỗ thiếu; ghi phần chưa rõ và người xác minh.

Các bối cảnh này không cộng số liệu hoặc áp ngưỡng duyệt phiếu sang giao dịch khác. Chúng cho thấy nhu cầu bảo mật cần gắn đúng đối tượng, hành động và bằng chứng.

## 9. Bài thực hành: đã đăng nhập vẫn có thể vượt quyền

### Đề bài và dữ liệu giả lập

Dùng quy tắc cùng chính sách bổ sung mục 7. U1 và U2 là hai người đề nghị khác nhau; mọi danh tính trong các ca đã được xác thực đúng. Dữ liệu phiếu tại thời điểm kiểm tra:

| Phiếu | Người đề nghị/đơn vị | Tiền (đồng) | Chứng từ | Phân công theo dữ liệu bài |
|---|---|---:|---|---|
| P1 | U1/A | 19.999.999 | Đủ | TB-A. |
| P2 | U1/A | 20.000.000 | Đủ | GD. |
| P3 | U2/B | 10.000.000 | Đủ | Không phân TB-A; bài chưa cung cấp người duyệt B dưới ngưỡng. |
| P4 | U1/A | 25.000.000 | Thiếu | Đáng lẽ chưa được phân cấp. |
| P5 | U1/A | 0 | Đủ | Đáng lẽ chưa được phân cấp. |

Các ca truy cập/xử lý qua API và kết quả thực tế giả lập:

| Ca | Yêu cầu | Kết quả thực tế |
|---|---|---|
| C1 | U1 xem trạng thái P1. | Trả trạng thái P1. |
| C2 | U2 thay mã trên lời gọi để xem trạng thái P1. | Trả trạng thái cùng số tiền P1. |
| C3 | TB-A chấp thuận P1. | Được thực hiện, có dấu vết người/hành động/đối tượng/kết quả. |
| C4 | TB-A chấp thuận P2. | Được thực hiện vì bên gọi gửi trường vai trò=giám đốc. |
| C5 | GD chấp thuận P2. | Được thực hiện theo phân công và điều kiện. |
| C6 | TB-A chấp thuận P3. | Bị từ chối, không thay phiếu; có dấu vết từ chối. |
| C7 | GD gửi lệnh chấp thuận P4. | Được thực hiện, ghi sẽ bổ sung chứng từ sau. |
| C8 | KT sửa/xóa dấu vết C4 để “sửa dữ liệu sai”. | Bị từ chối, có dấu vết yêu cầu và kết quả. |

Một bản ghi kiểm toán dự kiến bổ sung chứa người thực hiện, thời điểm, mã phiếu, hành động và kết quả; đồng nghiệp đề nghị ghi cả mật khẩu, mã truy cập cùng toàn bộ chứng từ vào mỗi dòng để “đủ bằng chứng”. Chưa có thời hạn lưu hoặc chính sách xử lý khi nguồn kiểm toán không sẵn trong dữ kiện.

Thực hiện:

1. Xác định kết quả đúng cho C1–C8 theo chính sách; tách lỗi lộ thông tin, vượt thẩm quyền, bỏ điều kiện nghiệp vụ và ca bị từ chối đúng.
2. Giải thích vì sao xác thực đúng hoặc ẩn nút trên giao diện chưa giải quyết C2, C4.
3. Nêu hành vi đúng của P4/P5 trong luồng tiếp nhận; không tự tạo người duyệt cho P3 từ khoảng trống dữ kiện.
4. Viết ba yêu cầu phân quyền có chủ thể, hành động, đối tượng, điều kiện và cách kiểm chứng.
5. Thiết kế dữ liệu kiểm toán tối thiểu cho C4/C7 cùng các lần bị từ chối; chỉ ra dữ liệu không nên đưa vào bản ghi theo đề nghị.
6. Lập câu hỏi mở về giữ dấu vết, quyền quản lý, xử lý sửa sai, ủy quyền và nguồn kiểm toán gián đoạn; nêu vai trò cần phối hợp.
7. Nêu bằng chứng phải có trước kết luận đã sửa lỗi; phân biệt phát hiện bằng log với ngăn hành vi sai.

Hãy tự đối chiếu trước khi đọc phần giải.

### Tự đối chiếu

**1. Kết quả các ca**

C1 phù hợp quyền U1 xem phiếu của mình. C2 phải bị từ chối trả nội dung P1 cho U2 trong phạm vi đã cho; kết quả thực tế là lộ thông tin. C3 phù hợp chính sách giả lập khi đủ điều kiện và phân đúng TB-A. C4 phải bị từ chối: TB-A không có quyền giám đốc chỉ vì gửi một trường vai trò; đúng 20 triệu thuộc GD.

C5 phù hợp quyền, phân công và điều kiện đã nêu. C6 bị từ chối đúng vì TB-A không có phạm vi P3/B; không cần tự biết ai duyệt B để kết luận TB-A chưa được phép. C7 phải bị ngăn vì P4 thiếu chứng từ, đáng lẽ trả bổ sung trước phân cấp; chức danh GD không bỏ được điều kiện. C8 từ chối phù hợp quyền KT; sửa sai nghiệp vụ không đồng nghĩa xóa dấu vết của hành vi đã xảy ra.

Có log cho C4/C7 không làm hai hành vi sai trở thành đạt. Nó hỗ trợ phát hiện, giải thích và xử lý; vẫn phải sửa kiểm soát thực thi.

**2. Điểm thực thi và nguồn quyền**

C2 cho thấy phải kiểm tra quyền trên đối tượng cụ thể qua kênh API, không chỉ biết người gọi là U2. C4 cho thấy không tin vai trò do bên gọi tự khai; cần nguồn quyền đã được xác nhận và điều kiện phiếu. Ẩn nút có thể giúp cách dùng nhưng không ngăn lời gọi trực tiếp nếu phía xử lý vẫn cho phép.

Không tự chọn một kỹ thuật xác thực hoặc sản phẩm bảo mật từ hai ca. BA đặc tả kết quả cần giữ, phối hợp chuyên môn hệ thống/bảo mật để thiết kế và kiểm chứng cơ chế phù hợp.

**3. Các phiếu chưa đủ điều kiện**

P4 tiền nguyên dương nhưng thiếu chứng từ: trả bổ sung trước chọn cấp, không phân GD. P5 số tiền 0: báo không hợp lệ trước bước chứng từ, chưa phân cấp, không đổi thành 1 đồng. P3 đủ điều kiện theo tiền/chứng từ nhưng người duyệt B dưới ngưỡng chưa được cung cấp; cần hỏi chủ quy trình/phân quyền, không tự gán TB-A hoặc GD ngoài quyền bài.

**4. Ba yêu cầu minh họa**

- Khi U2 yêu cầu xem trạng thái P1 của U1 mà không có phạm vi được giao, giải pháp không trả nội dung phiếu; kiểm tra cả lời gọi trực tiếp và các đầu ra liên quan theo phạm vi.
- Khi TB-A yêu cầu chấp thuận P2 đúng 20 triệu, giải pháp từ chối và không ghi nhận quyết định chấp thuận của TB-A; dữ liệu vai trò do người gọi gửi không làm tăng quyền.
- Với P4 thiếu chứng từ, giải pháp không cho tạo phân công/chấp thuận theo luồng đang xét, kể cả người gọi có vai trò GD; giữ nhánh trả bổ sung trước chọn cấp.

Cần liên kết nguồn chính sách, phiên bản cùng ma trận quyền; tiêu chí kiểm tra bao gồm cả hành vi bị ngăn và dữ liệu không bị lộ/thay đổi. Không kiểm tra chỉ mã phản hồi nếu phía sau vẫn có quyết định hoặc dữ liệu ngoài quyền.

**5. Bằng chứng cần giữ và bảo vệ**

Giữ danh tính từ nguồn xác nhận, hành động, mã phiếu, thời điểm, kết quả thực tế, căn cứ quyền/phiên bản phù hợp và mã liên kết; dữ liệu điều kiện cần đối chiếu như cấp, tiền/chứng từ tại thời điểm liên quan có thể được giữ hoặc tham chiếu theo quyền. Với C4/C7, phải phản ánh hành vi thực tế đã xảy ra cùng sai lệch, không sửa log thành “bị từ chối” để làm sạch lịch sử.

Ghi lần yêu cầu bị từ chối cùng kết quả trong phạm vi kiểm toán, phân biệt với thành công. Không đưa mật khẩu, mã truy cập hay toàn bộ chứng từ vào mỗi dòng. Cần dữ liệu đủ mục đích và nguồn liên kết, giảm chi tiết, quyền xem cùng cơ chế bảo vệ phù hợp.

**6. Câu hỏi mở và bước sửa**

Chủ quy trình xác nhận nguồn quyền, phạm vi B/ủy quyền và cách sửa quyết định sai; chủ dữ liệu/người kiểm toán xác định nội dung, ý nghĩa, người xem cùng thời hạn có căn cứ; chuyên môn hệ thống/bảo mật làm rõ thực thi đa kênh, bảo vệ nguồn, phát hiện thiếu/sửa trái phép và hành vi khi ghi nhận gián đoạn. Người có quyền quyết định cân nhắc rủi ro cùng điều kiện trước phát hành theo cơ chế tổ chức.

Kiểm tra lại đúng các ca C2, C4, C7 trên bản đã sửa, thêm biến thể vai trò/đối tượng/trạng thái, giữ bằng chứng không lộ hoặc thay dữ liệu ngoài quyền và dấu vết đúng. Xác minh các ca hợp lệ vẫn làm được trong điều kiện phù hợp; từ chối tất cả không chứng minh giải pháp đáp ứng công việc.

Sau dùng, theo dõi sai lệch, phản hồi, thay đổi vai trò và nguồn dấu vết có trách nhiệm. Bảo mật đạt mục đích khi quyền cùng điều kiện nghiệp vụ được thực thi, thông tin được dùng đúng phạm vi và các hành động quan trọng có thể đối chiếu; một ma trận đầy ô hoặc nhật ký nhiều dòng chưa tự chứng minh những điều đó.