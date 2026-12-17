# Khảo sát tính sẵn có, chất lượng và quyền sử dụng dữ liệu

Một yêu cầu như “làm báo cáo giao hàng” không tự bảo đảm rằng dữ liệu cần thiết đã tồn tại, đáng tin và được phép dùng. API đang trả về kết quả cũng chưa đủ: dữ liệu có thể chỉ lưu bảy ngày, thiếu sự kiện trung gian hoặc chỉ được cấp cho mục đích điều vận.

Trong phân tích nghiệp vụ, khảo sát dữ liệu nhằm trả lời một câu hỏi quyết định: **với một mục đích cụ thể, dữ liệu nào đã đủ điều kiện sử dụng, dữ liệu nào cần khắc phục và ai có quyền xác nhận điều đó?** Đầu ra không phải danh sách bảng dữ liệu đơn thuần, mà là bằng chứng để chốt phạm vi, tiêu chí nghiệm thu và phương án thực hiện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một nhu cầu nghiệp vụ thành danh sách dữ liệu cần khảo sát.
- Phân biệt tính sẵn có, chất lượng và quyền sử dụng, không dùng kết quả của một mặt để suy ra hai mặt còn lại.
- Thiết kế phép đo chất lượng có phạm vi, mốc thời gian và mẫu số rõ ràng.
- Ghi nhận bằng chứng, khoảng trống, người chịu trách nhiệm và điều kiện trước khi đưa dữ liệu vào sử dụng.
- Đánh giá một nguồn sự kiện giao hàng có dữ liệu đến sai thứ tự, gửi trùng hoặc thất lạc.

## 1. Ba câu hỏi độc lập nhưng phải xét cùng nhau

| Mặt khảo sát | Câu hỏi chính | Bằng chứng cần có | Điều chưa thể kết luận |
|---|---|---|---|
| Tính sẵn có | Dữ liệu cần cho mục đích này có thể được cung cấp đúng phạm vi và thời điểm không? | Nguồn, trường dữ liệu, lịch sử, cơ chế lấy, độ trễ, đầu mối cung cấp | Có quyền truy cập thử không đồng nghĩa được khai thác chính thức |
| Chất lượng | Dữ liệu có đủ đúng, đủ đầy và nhất quán cho quyết định dự kiến không? | Kết quả kiểm tra, đối chiếu nguồn chuẩn, mẫu số, ngưỡng chấp nhận | Đúng định dạng không chứng minh phản ánh đúng thực tế |
| Quyền sử dụng | Chủ thể nào cho phép dùng phần dữ liệu nào, vào việc gì, trong giới hạn nào? | Phê duyệt, điều khoản hợp đồng, quy định và phân quyền liên quan | Tài khoản đọc được dữ liệu không tự tạo ra quyền dùng cho mục đích mới |

Một nguồn có thể “có sẵn nhưng chưa được phép dùng”, hoặc “được phép dùng nhưng chưa đủ chất lượng”. Không gom ba nhận xét thành một nhãn “dữ liệu ổn”.

BA thu thập và làm rõ bằng chứng. Chủ sở hữu nghiệp vụ xác nhận ý nghĩa và mức chấp nhận rủi ro; nhóm kỹ thuật xác nhận khả năng cung cấp và kiểm soát; các đầu mối có thẩm quyền về dữ liệu, bảo mật, pháp lý hoặc tuân thủ xác nhận quyền theo quy định thực tế của tổ chức. BA không tự cấp quyền thay họ.

## 2. Bắt đầu từ quyết định cần hỗ trợ, không bắt đầu từ việc xin toàn bộ dữ liệu

Trước khi khảo sát nguồn, viết một phát biểu sử dụng dữ liệu:

> Nhóm vận hành cần báo cáo nội bộ lúc 09:00 mỗi ngày, thể hiện số vận đơn đã giao của ngày trước và thời gian từ nhận hàng đến giao, để phát hiện tuyến cần cải thiện. Người xem chỉ cần số liệu tổng hợp, không cần số điện thoại hay địa chỉ chi tiết.

Phát biểu này giúp xác định:

1. **Đối tượng và đơn vị dữ liệu:** một vận đơn, một sự kiện hay một dòng hàng?
2. **Chỉ tiêu:** “đã giao” được xác định bằng sự kiện nào; dùng ngày xảy ra sự kiện hay ngày hệ thống nhận?
3. **Phạm vi:** đơn của kênh nào, thời gian nào, có loại trừ đơn thử nghiệm không?
4. **Độ mới:** cập nhật cuối ngày có đủ hay cần gần thời gian thực?
5. **Mức chi tiết:** cần dữ liệu cá thể hay chỉ cần tổng hợp?
6. **Người dùng và hành động:** ai xem và quyết định điều gì từ kết quả?
7. **Hậu quả sai:** bỏ sót một kiện tác động ra sao; thiếu dữ liệu phải hiển thị thế nào?

### Ma trận từ nhu cầu sang dữ liệu

| Nhu cầu | Dữ liệu tối thiểu | Quy tắc ý nghĩa cần xác nhận | Rủi ro nếu thiếu |
|---|---|---|---|
| Đếm kiện đã giao trong ngày | Mã vận đơn, mã sự kiện, trạng thái, thời điểm xảy ra | Mỗi vận đơn chỉ được tính một lần theo trạng thái được chấp nhận | Đếm trùng do API gửi lại |
| Tính thời gian nhận hàng đến giao | Hai sự kiện nhận hàng và giao của cùng vận đơn | Dùng thời điểm xảy ra, cùng múi giờ, xác định cách xử lý nếu có nhiều lần nhận/giao | Thiếu một mốc làm thời gian không xác định |
| Kiểm tra độ trễ nguồn | Thời điểm xảy ra và thời điểm nhận | Đo trên sự kiện duy nhất; quy định cách chọn lần nhận đầu tiên | Nhầm thứ tự đến với trình tự nghiệp vụ |

Nếu chưa thống nhất định nghĩa “nhận hàng”, đừng đo ngay một cột có tên tương tự. Cần hỏi đó là thời điểm nhân viên nhận kiện, đối tác xác nhận hay hệ thống nhập bản ghi.

## 3. Khảo sát tính sẵn có: tìm được nguồn chưa phải đã dùng được

Một bản kiểm kê nguồn cần cho phép người khác kiểm tra lại kết luận mà không phải hỏi lại từ đầu.

### 3.1. Nội dung tối thiểu của bản kiểm kê

| Nhóm thông tin | Cần ghi cụ thể |
|---|---|
| Nhận diện | Tên nguồn, hệ thống, môi trường thử hay thật, phiên bản hoặc thời điểm khảo sát |
| Trách nhiệm | Chủ sở hữu nghiệp vụ, bên vận hành nguồn, đầu mối giải thích trường dữ liệu |
| Cấu trúc | Một dòng đại diện cho gì, khóa nhận diện, kiểu dữ liệu, đơn vị, tập giá trị trạng thái |
| Phạm vi | Khoảng lịch sử, đơn vị kinh doanh, kênh, đối tượng được bao phủ và phần bị loại |
| Cung cấp | API, tệp hay truy vấn; lịch cập nhật; giới hạn dung lượng; cách xin cấp quyền |
| Thời gian | Thời điểm xảy ra, thời điểm ghi nhận, múi giờ, độ trễ, mốc chốt số liệu |
| Khôi phục | Có lấy lại lịch sử hoặc sự kiện thất lạc không; thời hạn lưu; ai xử lý yêu cầu |
| Bằng chứng | Mẫu đã được phép dùng, mô tả trường, kết quả thử có ngày kiểm tra, phê duyệt liên quan |

Các câu trả lời như “bên kho có”, “IT lấy được” hoặc “API đầy đủ” chưa đủ cụ thể để chốt phạm vi.

### 3.2. Những khoảng trống thường bị bỏ qua

- Có dữ liệu hiện tại nhưng không có lịch sử để tính đường cơ sở trước thay đổi.
- Có trạng thái cuối nhưng không có lịch sử sự kiện để đo thời gian giữa các bước.
- Có API tra cứu từng vận đơn nhưng không có cách lấy danh sách toàn bộ vận đơn thuộc phạm vi báo cáo.
- Mẫu thử thuộc một chi nhánh nên không chứng minh nguồn bao phủ tất cả chi nhánh.
- Có dữ liệu nhưng quá muộn so với thời điểm người dùng cần quyết định.
- Có thể xuất thủ công một lần nhưng chưa có cách cung cấp ổn định mỗi ngày.
- Mã vận đơn của hai nguồn không cùng quy tắc, khiến việc nối dữ liệu chưa đáng tin.

Ghi “chưa xác minh” khi chưa có bằng chứng. Không biến lời hứa sẽ bổ sung thành khả năng đã có.

## 4. Khảo sát chất lượng: đo theo mục đích, phạm vi và mẫu số

Chất lượng không phải một tỷ lệ duy nhất. Chọn các chiều phù hợp với yêu cầu rồi quy định cách đo.

| Chiều chất lượng | Ví dụ phép kiểm tra | Điểm cần tránh |
|---|---|---|
| Đầy đủ | Sự kiện bắt buộc có được nhận đủ theo danh sách đối chiếu không? | Chỉ đếm các dòng đã nhận rồi kết luận không thiếu |
| Hợp lệ | Trạng thái thuộc danh mục; thời gian đọc được; mã vận đơn không rỗng | Xem “hợp lệ” là “chính xác” |
| Duy nhất | Khóa nghiệp vụ có bị lặp do gửi lại không? | Dùng mỗi mã vận đơn làm khóa khi một vận đơn có nhiều sự kiện |
| Nhất quán | Cùng mã sự kiện có cùng trạng thái, vận đơn và thời điểm không? | Xóa trùng trước khi phát hiện hai bản cùng khóa nhưng khác nội dung |
| Kịp thời | Sự kiện đến trong giới hạn độ trễ cho phép không? | Bỏ quên các sự kiện chưa đến trong phép đánh giá toàn bộ nguồn |
| Chính xác | Trạng thái có khớp bằng chứng nghiệp vụ đáng tin cậy không? | Dùng chính nguồn đang kiểm tra làm bằng chứng xác nhận nó đúng |

### 4.1. Viết định nghĩa phép đo trước khi tính

Mỗi chỉ tiêu nên có sáu thành phần:

- **Phạm vi:** tập vận đơn và cửa sổ thời gian được kiểm tra.
- **Đơn vị đo:** dòng nhận, sự kiện duy nhất hay vận đơn.
- **Tử số:** trường hợp được tính là đạt hoặc lỗi.
- **Mẫu số:** tổng thể nào được dùng để chia.
- **Mốc chốt:** tính đến thời điểm nào; dữ liệu đến muộn có cập nhật lại không.
- **Căn cứ đối chiếu:** dùng nguồn nào để biết “đáng lẽ phải có” hoặc “đúng thực tế”.

Ví dụ:

```text
Độ bao phủ sự kiện tại mốc chốt
= Số khóa sự kiện kỳ vọng đã nhận
  / Tổng số khóa sự kiện kỳ vọng

Tỷ lệ bản nhận dư do gửi trùng
= Số dòng nhận vượt quá một dòng cho mỗi khóa, cùng nội dung
  / Tổng số dòng đã nhận

Tỷ lệ đến trong 5 phút trên tập đã nhận
= Số sự kiện duy nhất có lần nhận đầu không quá 5 phút sau khi xảy ra
  / Số sự kiện duy nhất đã nhận
```

Phép đo thứ ba có điều kiện “trên tập đã nhận”. Nó không đo được độ trễ của sự kiện thất lạc. Phải báo kèm độ bao phủ, không dùng nó để tuyên bố toàn bộ nguồn đáp ứng thời hạn.

### 4.2. Phân biệt lỗi dữ liệu với đặc tính truyền nhận

API có thể chuyển sự kiện đến sai thứ tự dù thời điểm xảy ra vẫn đúng. BA cần phân biệt:

- **Thứ tự xảy ra:** nghiệp vụ diễn ra lúc nào.
- **Thứ tự nhận:** hệ thống tiêu thụ nhận được sự kiện lúc nào.
- **Gửi lại:** nhiều lần truyền cùng một sự kiện.
- **Mất sự kiện:** thiếu sự kiện được nguồn đối chiếu xác nhận phải có.
- **Xung đột:** cùng khóa sự kiện nhưng nội dung khác nhau.

Khóa nhận diện trong khảo sát này là cặp **mã vận đơn và mã sự kiện**. Đây là giả định phải được nhà cung cấp nguồn xác nhận, không phải quy tắc mặc định cho mọi API.

Gửi trùng cùng nội dung không tạo thêm một lần giao. Nhận trạng thái giao trước trạng thái nhận hàng cũng không tự chứng minh quá trình giao hàng bị đảo ngược. Ngược lại, thiếu một sự kiện không cho phép BA tự điền thời điểm hoặc coi thời gian xử lý bằng không.

### 4.3. Mẫu khảo sát phải bộc lộ giới hạn

Một mẫu nhỏ giúp khám phá cấu trúc và lỗi; nó không chứng minh tỷ lệ lỗi của toàn bộ hệ thống. Khi mở rộng khảo sát, cần cân nhắc ngày cao điểm, chi nhánh, nhà vận chuyển, kênh, ca đêm và trường hợp ngoại lệ.

Nếu chỉ có dữ liệu đã xử lý thành công, báo cáo phải nêu nguy cơ bỏ sót nhóm thất bại. Nếu chưa có nguồn đối chiếu độc lập, đánh dấu độ đầy đủ hoặc độ chính xác là chưa xác minh thay vì ghi 100%.

## 5. Khảo sát quyền sử dụng: tách quyền đọc khỏi quyền dùng

Đừng hỏi chung “có được dùng dữ liệu không?”. Hãy hỏi theo **nguồn, trường dữ liệu, mục đích, đối tượng nhận và thời hạn**.

### 5.1. Ma trận quyền sử dụng

| Nội dung cần xác nhận | Câu hỏi khảo sát |
|---|---|
| Mục đích | Quyền hiện có phục vụ điều vận, báo cáo nội bộ hay một mục đích khác? Mục đích mới đã được chấp thuận chưa? |
| Phạm vi trường | Chỉ cần mã và thời gian hay còn có thông tin cá nhân, vị trí, nội dung nhạy cảm? |
| Chủ thể sử dụng | Nhóm nào được xem dữ liệu thô, nhóm nào chỉ được xem kết quả tổng hợp? |
| Chia sẻ | Được chuyển cho nhà cung cấp báo cáo hoặc hệ thống khác không? Có giới hạn bên nhận không? |
| Lưu giữ | Lưu bản gốc và bản sao bao lâu, ở đâu, xóa hoặc xử lý khi hết hạn bằng cách nào? |
| Kiểm soát | Ai phê duyệt truy cập, có ghi nhận truy cập và rà soát thu hồi quyền không? |
| Căn cứ | Phê duyệt hoặc điều khoản nào bao phủ đúng trường dữ liệu và cách dùng đang đề xuất? |

Các nghĩa vụ cụ thể phụ thuộc loại dữ liệu, hợp đồng và quy định áp dụng. Khi chưa rõ, ghi thành điều kiện cần xác nhận với đầu mối có thẩm quyền trước khi sử dụng dữ liệu thật.

### 5.2. Giảm dữ liệu ngay từ yêu cầu

Nếu báo cáo chỉ cần số kiện và thời gian giao, đừng xin toàn bộ hồ sơ khách hàng “để sau này có thể dùng”. Chỉ lấy phần cần thiết làm giảm phạm vi phê duyệt, rủi ro truy cập và chi phí kiểm soát.

Một số lựa chọn cần được thẩm định:

- Nhận bảng tổng hợp từ nguồn thay vì sao chép dữ liệu chi tiết.
- Chỉ cung cấp các trường cần cho phép đo và loại bỏ số điện thoại, địa chỉ chi tiết.
- Dùng dữ liệu giả lập để thiết kế, thử giao diện và thảo luận định nghĩa.
- Giới hạn người xem, thời gian lưu và khả năng xuất dữ liệu.
- Xác nhận riêng trước khi chuyển dữ liệu sang bên thứ ba.

Che tên hoặc thay mã không tự bảo đảm không thể nhận diện lại một người. Nó cũng không tự hợp thức hóa việc thu thập hay chia sẻ chưa được phép.

## 6. Quy trình khảo sát và hồ sơ bàn giao

### Bước 1: Chốt mục đích và điều kiện sử dụng

Ghi chỉ tiêu, người dùng, mức chi tiết, mốc cung cấp và rủi ro nếu sai. Những câu chưa trả lời được trở thành câu hỏi cần xác nhận.

### Bước 2: Lập danh mục nguồn ứng viên

Với mỗi nguồn, xác định chủ sở hữu và bằng chứng hiện có. Phân biệt nguồn chuẩn của từng trường, bản sao và dữ liệu tính toán. Không mặc định hệ thống có nhiều trường nhất là nguồn đáng tin nhất.

### Bước 3: Xác nhận quyền trước khi lấy mẫu dữ liệu thật

Xin phạm vi tối thiểu được phép khảo sát. Nếu chưa có quyền, vẫn có thể làm rõ cấu trúc qua tài liệu và dùng dữ liệu giả lập; không tự lấy toàn bộ bản xuất để “kiểm tra trước”.

### Bước 4: Kiểm tra và ghi nhận kết quả

Đo theo định nghĩa đã thống nhất, lưu mô tả truy vấn hoặc thao tác kiểm tra, thời điểm chạy, phạm vi và kết quả. Dữ liệu minh họa trong hồ sơ cũng phải tuân theo quyền chia sẻ.

### Bước 5: Đánh giá tác động theo từng chỉ tiêu

Một sự kiện nhận hàng bị thiếu có thể không làm thiếu số kiện đã giao, nhưng khiến thời gian nhận đến giao không tính được cho vận đơn đó. Gắn lỗi với yêu cầu bị ảnh hưởng thay vì dán nhãn cả nguồn “hỏng”.

### Bước 6: Chốt phương án xử lý và trách nhiệm

| Khoảng trống | Phương án có thể xem xét | Bằng chứng hoàn tất |
|---|---|---|
| Thiếu lịch sử | Lấy lại dữ liệu, dùng nguồn thay thế hoặc thu hẹp kỳ báo cáo được chấp thuận | Đối chiếu phạm vi lịch sử thực nhận |
| Trùng sự kiện | Xác nhận khóa và quy tắc xử lý bản gửi lại với nhóm kỹ thuật | Bộ kiểm thử chứng minh không đếm trùng, có phát hiện xung đột |
| Thiếu quyền cho mục đích mới | Xin phê duyệt hoặc thiết kế lại theo tập dữ liệu được phép | Phê duyệt bao phủ đúng mục đích, trường và người nhận |
| Thiếu mốc thời gian | Bổ sung nguồn, sửa thu thập hoặc báo rõ chỉ tiêu chưa xác định | Kiểm tra mốc đã có và công thức được xác nhận |

Đây là phương án đề xuất, không phải quyền tự đổi phạm vi hoặc chấp nhận rủi ro. Mỗi việc cần người chịu trách nhiệm, ngày dự kiến và người xác nhận đóng.

### Bước 7: Đưa kết luận vào yêu cầu và nghiệm thu

Hồ sơ bàn giao tối thiểu gồm:

1. Mục đích và định nghĩa chỉ tiêu.
2. Danh mục nguồn, trường và ý nghĩa.
3. Phạm vi, phương pháp, kết quả kiểm tra và giới hạn của mẫu.
4. Ma trận quyền sử dụng cùng bằng chứng hoặc mục còn chờ.
5. Danh sách khoảng trống, tác động, phương án, chủ trách nhiệm và điều kiện chốt.
6. Kết luận theo từng cách dùng: đủ điều kiện, đủ khi hoàn tất điều kiện, hoặc chưa đủ.

Tiêu chí nghiệm thu phải kiểm tra được. Ví dụ: “Với bộ kiểm thử đã xác định, nhận lại cùng mã vận đơn và mã sự kiện, cùng nội dung không làm tăng số kiện; trường hợp thiếu mốc nhận hàng hiển thị chưa xác định, không ghi thời gian bằng 0.”

## 7. Thực hành: một nguồn giao hàng đã đủ điều kiện chưa?

### 7.1. Đề bài và dữ liệu giả lập

Bạn là BA khảo sát nguồn API cho báo cáo nội bộ. Hai chỉ tiêu cần xem xét độc lập:

- Số vận đơn đã giao trong ngày.
- Thời gian từ nhận hàng đến giao của từng vận đơn, sau đó mới tổng hợp.

Dữ liệu dưới đây hoàn toàn giả lập. Tất cả thời điểm xảy ra và nhận đều thuộc ngày **10/06/2026**, cùng múi giờ UTC+7. Chốt khảo sát lúc **09:00 ngày 11/06/2026**. Các dòng được xếp theo thứ tự nhận.

Quy ước của tình huống:

- Khóa sự kiện là cặp mã vận đơn và mã sự kiện.
- `CREATED`: tạo vận đơn; `PICKED_UP`: nhận hàng; `DELIVERED`: giao thành công.
- Danh sách đối chiếu do bên nguồn xác nhận có đúng ba vận đơn VD101, VD102, VD103. Mỗi vận đơn có đúng ba sự kiện đã xảy ra trong ngày: tạo, nhận hàng và giao thành công.
- Các mã sự kiện kỳ vọng lần lượt là E101-1 đến E101-3, E102-1 đến E102-3 và E103-1 đến E103-3. Đây là tập **chín sự kiện kỳ vọng**, không phải số suy ra từ bản nhận.
- Hai dòng cùng khóa E102-2 có cùng nội dung nghiệp vụ. Không có dòng trùng nào khác.
- Danh sách đối chiếu xác nhận tập sự kiện kỳ vọng, chưa phải bằng chứng độc lập xác nhận độ chính xác của mọi thời điểm.

| Dòng | Mã vận đơn | Mã sự kiện | Trạng thái | Xảy ra lúc | Nhận lúc |
|---:|---|---|---|---|---|
| 1 | VD101 | E101-1 | CREATED | 08:00 | 08:01 |
| 2 | VD102 | E102-1 | CREATED | 09:00 | 09:01 |
| 3 | VD102 | E102-2 | PICKED_UP | 09:30 | 09:31 |
| 4 | VD102 | E102-2 | PICKED_UP | 09:30 | 09:34 |
| 5 | VD103 | E103-1 | CREATED | 10:00 | 10:01 |
| 6 | VD101 | E101-3 | DELIVERED | 11:00 | 11:01 |
| 7 | VD101 | E101-2 | PICKED_UP | 08:30 | 11:05 |
| 8 | VD102 | E102-3 | DELIVERED | 12:00 | 12:02 |
| 9 | VD103 | E103-3 | DELIVERED | 13:00 | 13:01 |

Hồ sơ quyền được cung cấp:

- Mẫu giả lập được phép dùng cho bài tập.
- Quyền truy cập nguồn thật hiện có chỉ được xác nhận cho nhóm điều vận xử lý giao hàng.
- Chưa có bằng chứng phê duyệt nhóm phân tích sử dụng dữ liệu thật cho báo cáo này.
- Chưa xác nhận việc chuyển dữ liệu thật sang công cụ báo cáo của nhà cung cấp bên ngoài.
- Chưa xác nhận thời hạn lưu bản sao cho mục đích báo cáo. Không có thông tin nào trong đề cho phép tự đặt thời hạn.

### 7.2. Nhiệm vụ

1. Ghi ba kết luận riêng về tính sẵn có, chất lượng và quyền sử dụng.
2. Tính số sự kiện duy nhất nhận được, độ bao phủ sự kiện và tỷ lệ bản nhận dư do gửi trùng.
3. Tính tỷ lệ đến trong 5 phút trên các sự kiện duy nhất đã nhận, sử dụng lần nhận đầu tiên.
4. Chỉ ra trường hợp sai thứ tự, trùng và thiếu theo đúng khóa.
5. Xác định chỉ tiêu nào tính được từ mẫu, chỉ tiêu nào chỉ tính được một phần. Không tự bù dữ liệu.
6. Lập ít nhất ba việc cần giải quyết, mỗi việc có người chịu trách nhiệm và bằng chứng đóng.
7. Viết một kết luận ngắn cho người ra quyết định, tách việc thử với dữ liệu giả lập khỏi việc dùng dữ liệu thật.

Dừng ở đây để tự làm trước khi đọc phần đối chiếu.

### 7.3. Tự đối chiếu kết quả

**Nhận diện và chất lượng**

- Có 9 dòng nhận nhưng chỉ **8 sự kiện duy nhất**. E102-2 của VD102 có một bản nhận dư.
- Độ bao phủ sự kiện tại mốc chốt: **8/9 ≈ 88,89%**.
- Tỷ lệ bản nhận dư do gửi trùng: **1/9 ≈ 11,11%**. Đây là tỷ lệ trên dòng nhận, không phải tỷ lệ vận đơn bị trùng.
- VD101 nhận E101-3 trước E101-2. Thời điểm xảy ra vẫn cho thấy nhận hàng lúc 08:30 rồi giao lúc 11:00. Không kết luận nghiệp vụ diễn ra ngược.
- Thiếu E103-2 của VD103. Vì tập kỳ vọng đã được xác nhận và mốc chốt đã qua, có bằng chứng thiếu sự kiện tại mốc khảo sát; chưa đủ bằng chứng nói nguyên nhân thất lạc nằm ở bên nào.
- E101-2 đến muộn **155 phút**. Bảy sự kiện duy nhất còn lại đến trong 1–2 phút. Tỷ lệ trong 5 phút trên tập đã nhận là **7/8 = 87,5%**. Không suy ra sự kiện thiếu cũng đạt thời hạn.

**Khả năng phục vụ chỉ tiêu**

| Chỉ tiêu | Kết quả trên mẫu | Giới hạn |
|---|---|---|
| Số vận đơn có sự kiện giao thành công trong ngày | 3 vận đơn | Kết quả mô tả mẫu, chưa chứng minh khả năng bao phủ và độ chính xác của toàn bộ nguồn thật |
| Thời gian nhận đến giao của VD101 | 150 phút | Dùng thời điểm xảy ra 08:30 và 11:00, không dùng thứ tự nhận |
| Thời gian nhận đến giao của VD102 | 150 phút | Bản gửi trùng E102-2 không tạo thêm một lần nhận hàng |
| Thời gian nhận đến giao của VD103 | Chưa xác định | Thiếu mốc nhận hàng; không dùng thời điểm tạo thay thế nếu chưa có quy tắc được chấp thuận |

Độ bao phủ của chỉ tiêu thời gian trên mẫu là **2/3 vận đơn ≈ 66,67%**. Nếu báo trung bình của hai vận đơn tính được là 150 phút, phải ghi rõ chỉ bao phủ 2/3 vận đơn. Không đặt nhãn đó thành thời gian trung bình đầy đủ của cả ba vận đơn.

**Quyền sử dụng và việc cần làm**

| Việc cần giải quyết | Đầu mối đề xuất | Bằng chứng cần có |
|---|---|---|
| Xác minh sự kiện E103-2 và khả năng cung cấp lại | Đầu mối nguồn API cùng nhóm tích hợp | Bản sự kiện hoặc kết quả điều tra, đối chiếu lại đủ khóa kỳ vọng |
| Xác nhận khóa, quy tắc gửi lại và xử lý đến muộn | Chủ sở hữu nguồn và nhóm kỹ thuật | Quy tắc được thống nhất, bộ kiểm thử cho trùng/sai thứ tự/xung đột |
| Phê duyệt báo cáo nội bộ trên dữ liệu thật tối thiểu | Chủ sở hữu dữ liệu và đầu mối có thẩm quyền | Phê duyệt bao phủ mục đích, trường, nhóm xem và thời hạn lưu |
| Làm rõ sử dụng công cụ bên ngoài nếu vẫn chọn phương án đó | Chủ sở hữu dữ liệu, bảo mật và đầu mối hợp đồng | Xác nhận phạm vi bên nhận và kiểm soát được chấp thuận |

Một kết luận phù hợp:

> Mẫu giả lập đủ để thiết kế phép đo và kiểm thử các tình huống trùng, sai thứ tự và thiếu sự kiện. Trên mẫu, số kiện đã giao tính được; thời gian nhận đến giao chỉ tính được cho 2/3 vận đơn. Chưa đủ cơ sở chốt sử dụng dữ liệu thật: quyền cho mục đích báo cáo, lưu bản sao và phương án chia sẻ bên ngoài còn chưa được xác nhận. Cần hoàn tất các điều kiện này và khảo sát mẫu nguồn thật được cấp phép trước khi quyết định triển khai.

## 8. Các lỗi BA cần tránh

- **“Có bảng rồi nên làm được.”** Cần kiểm tra trường, lịch sử, khóa, cách lấy và thời điểm cung cấp.
- **“Không rỗng nên đủ.”** Số dòng nhận không cho biết số sự kiện đáng lẽ phải nhận.
- **“Định dạng đúng nên dữ liệu đúng.”** Kiểu dữ liệu chỉ là một lớp kiểm tra.
- **“Một nguồn có lỗi thì mọi chỉ tiêu đều bỏ.”** Phải phân tích tác động theo từng cách sử dụng.
- **“Báo cáo vẫn ra số nên đạt.”** Số tính được trên một tập thiếu có thể gây hiểu nhầm nếu giấu độ bao phủ.
- **“Tôi đọc được nên nhóm khác dùng được.”** Quyền kỹ thuật và quyền cho mục đích cụ thể là hai việc khác nhau.
- **“Chuyển cho nhà cung cấp để họ xử lý giúp.”** Đây là một cách chia sẻ cần được xác nhận riêng, không phải bước kỹ thuật mặc nhiên.
- **“Có phương án sửa là đã đủ điều kiện.”** Chỉ đóng khoảng trống khi có bằng chứng hoàn tất và xác nhận đúng thẩm quyền.

## Ghi nhớ

Khảo sát dữ liệu có giá trị khi biến nhận xét mơ hồ thành kết luận kiểm chứng được: **nguồn nào, dùng cho việc gì, trên phạm vi nào, chất lượng ra sao, được ai cho phép và còn điều kiện nào chưa đạt**. BA không cần tự sửa mọi lỗi dữ liệu, nhưng phải làm rõ lỗi ảnh hưởng yêu cầu nào, ai xử lý và bằng chứng nào cho phép đi tiếp.

