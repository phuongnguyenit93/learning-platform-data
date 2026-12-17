# Phát hiện quy tắc trùng lặp, mâu thuẫn và không còn phù hợp

Khi quy tắc được lưu ở nhiều tài liệu, màn hình, bảng quyết định và đoạn cấu hình, cùng một ý nghĩa có thể được viết nhiều cách. Một câu chữ gần giống lại có thể khác đúng một dấu bằng, một điều kiện hoặc một thời điểm hiệu lực. BA cần phát hiện những khác biệt đó trước khi chúng tạo ra phân luồng không nhất quán hoặc làm thay đổi sai lịch sử.

Không thể chỉ tìm câu trùng nhau rồi xóa, hoặc thấy hai kết quả khác nhau rồi kết luận mâu thuẫn. Cần so nghĩa, phạm vi, miền dữ liệu, hiệu lực và mục đích sử dụng. Một quy tắc cũ có thể không còn được dùng cho quyết định mới nhưng vẫn cần giữ để giải thích kết quả quá khứ.

Bài học sử dụng danh mục quy tắc giả lập cho phân luồng phiếu. Các mục sai/cũ được tạo có chủ ý để thực hành, không phải chính sách hay dữ liệu thực tế của một tổ chức.

## 1. Phân biệt các dạng vấn đề

| Dạng | Ý nghĩa | Ví dụ |
|---|---|---|
| Trùng câu chữ | Nội dung viết giống nhau | Hai bản cùng chép một câu về số nguyên dương |
| Trùng nghĩa | Cách viết khác nhưng điều kiện/kết quả tương đương trong cùng phạm vi | “Số nguyên lớn hơn 0” và “số nguyên dương” |
| Chồng lấn cùng kết quả | Có phần miền áp dụng chung và cùng kết luận, nhưng chưa chắc hoàn toàn trùng | `<20 triệu` và `<=20 triệu` cùng cho trưởng bộ phận dưới ngưỡng |
| Mâu thuẫn | Cùng điều kiện/phạm vi/hiệu lực nhưng tạo kết quả không thể đồng thời đúng theo mục tiêu | Đúng 20 triệu vừa chọn trưởng bộ phận vừa chọn giám đốc |
| Thiếu điều kiện hoặc sai miền | Quy tắc được áp dụng rộng hơn căn cứ cho phép | Chỉ nhìn tiền để chọn cấp dù chứng từ thiếu |
| Không còn áp dụng cho quyết định mới | Đã có căn cứ thay thế/hết hiệu lực hoặc phạm vi kết thúc | Phiên bản cũ được giữ để truy lịch sử |
| Chưa đủ căn cứ đánh giá | Không rõ phạm vi, nguồn hoặc thời điểm | Một bản không có thông tin hiệu lực |

Một cặp quy tắc có thể chồng lấn cùng kết quả ở phần này nhưng mâu thuẫn với quy tắc khác ở điểm biên. Không gán một nhãn duy nhất rồi bỏ qua phần khác biệt.

Cũng cần phân biệt quy tắc nghiệp vụ trùng với việc thực thi một kiểm soát ở nhiều nơi. Kiểm tra tại giao diện và tại dịch vụ có thể cùng bảo vệ một điều kiện nhưng bao phủ những đường vào khác nhau. Hợp nhất định nghĩa không tự có nghĩa bỏ một điểm kiểm soát cần thiết.

## 2. Xác định căn cứ đối chiếu của bài

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Khi so sánh, không tự thêm một ngoại lệ để làm các quy tắc đang khác nhau trở nên khớp.

Ví dụ không mặc định giám đốc được thay mọi cấp dưới, không cho phép chọn trước cấp rồi trả bổ sung và không coi hệ thống đang làm như vậy là quy tắc đúng.

Trong công việc thực tế, cần nguồn có hiệu lực và người có thể xác nhận trong phạm vi tổ chức. Với bài tập này, căn cứ trên là dữ liệu chuẩn để tự đối chiếu; các mục sai phía sau là tư liệu giả lập để tìm vấn đề.

## 3. So sánh theo cùng một khung nghĩa

Trước khi kết luận trùng/mâu thuẫn, chuẩn hóa mỗi quy tắc theo:

| Thành phần | Câu hỏi |
|---|---|
| Đối tượng | Phiếu, lượt gửi, lần phân công hay thông điệp? |
| Phạm vi | Loại việc, đơn vị, kênh hoặc tình huống nào? |
| Điều kiện trước | Tiền hợp lệ và chứng từ đủ đã được xác nhận chưa? |
| Điều kiện chính | Biểu thức ngưỡng/loại dữ liệu nào? |
| Kết quả | Chọn cấp, phân công, cho phép thao tác hay chấp thuận cuối cùng? |
| Thứ tự | Điều gì phải xảy ra trước/sau? |
| Hiệu lực | Cùng thời điểm và phiên bản áp dụng không? |
| Nguồn | Quy định đã xác nhận, lời kể, cấu hình hay hành vi quan sát? |
| Ngoại lệ | Có căn cứ thật hay mới là giả thuyết? |

“Chọn giám đốc” và “giám đốc đã duyệt” không cùng kết quả. “Một phiếu” và “một lượt gửi” có thể không cùng đơn vị. “Thiếu chứng từ” và “chưa xác minh được” không cùng trạng thái.

Nếu không rõ các thành phần này, ghi câu hỏi cần xác nhận. Không dùng việc thiếu thông tin để tự suy ra chúng giống nhau.

## 4. Chuẩn hóa thuật ngữ, đơn vị và toán tử

Một số khác biệt dễ làm sai:

| Cách diễn đạt | Ý nghĩa cần giữ |
|---|---|
| Dưới 20 triệu đồng | `< 20.000.000 đồng` |
| Không quá 20 triệu đồng | `<= 20.000.000 đồng` |
| Từ 20 triệu đồng | `>= 20.000.000 đồng` |
| Trên 20 triệu đồng | `> 20.000.000 đồng` |
| Số dương | Chưa tự có điều kiện nguyên |
| Số nguyên dương | Số nguyên và lớn hơn 0 |

Các chuyển đổi trên dùng nghĩa số trong bài. Cách hệ thống đọc chuỗi, dấu phân cách hoặc đơn vị tiền khác chưa được cung cấp, không tự chuẩn hóa đầu vào theo một quy tắc đoán.

Ví dụ “số tiền dương” không trùng nghĩa “số nguyên dương”: giá trị 1,5 đồng là phản ví dụ. Giá trị đó dương nhưng không nguyên. Không được xóa điều kiện nguyên vì phần lớn dữ liệu mẫu đều là số nguyên.

Tương tự, `không đủ` chưa luôn đồng nghĩa `thiếu` nếu hệ thống có trạng thái chưa xác minh. Cần giữ miền giá trị và ý nghĩa từng trạng thái thay vì ép về Có/Không cho dễ so.

## 5. Dùng phản ví dụ để xác định phần khác nhau

Muốn kiểm tra hai quy tắc có tương đương, hãy tìm dữ liệu làm một quy tắc áp dụng nhưng quy tắc kia không, hoặc làm kết quả khác nhau.

Với ngưỡng 20 triệu, các ca hữu ích gồm:

- 19.999.999 đồng, đủ chứng từ.
- 20.000.000 đồng, đủ chứng từ.
- 20.000.001 đồng, đủ chứng từ.
- 25.000.000 đồng, thiếu chứng từ.
- 0, số âm hoặc số dương không nguyên.

Ba ca sát biên phân biệt `<`, `<=`, `>` và `>=`. Ca thiếu chứng từ kiểm tra miền áp dụng/thứ tự. Ca tiền sai kiểm tra việc các quy tắc ngưỡng có được gọi trước điều kiện đầu vào hay không.

Không chỉ chạy đường phổ biến. Hai cách triển khai có thể giống nhau ở hàng nghìn ca dưới ngưỡng nhưng khác đúng mốc quan trọng.

Nếu quy tắc chỉ áp dụng trong một miền đã được định nghĩa rõ, có thể không cần lặp mọi điều kiện trong từng dòng bảng, nhưng danh mục phải liên kết được tới miền đó. Một câu bị tách khỏi ngữ cảnh cần được đánh giá với ngữ cảnh, không chỉ bằng phần chữ còn lại.

## 6. Danh mục giả lập để thực hành phát hiện

### Các mục ứng viên

Những mục dưới đây được tạo để phân tích. Chúng không cùng được coi là quy tắc hiện hành đúng.

| Mã | Nội dung/ghi chú phạm vi |
|---|---|
| C01 | Số tiền hợp lệ khi là số nguyên dương |
| C02 | Số tiền hợp lệ khi là số nguyên và lớn hơn 0, cùng phạm vi C01 |
| C03 | Tiền hợp lệ, chứng từ đủ và số tiền `<20.000.000` đồng → trưởng bộ phận |
| C04 | Tiền hợp lệ, chứng từ đủ và số tiền `<=20.000.000` đồng → trưởng bộ phận |
| C05 | Tiền hợp lệ, chứng từ đủ và số tiền `>=20.000.000` đồng → giám đốc |
| C06 | Công bố áp dụng mọi lượt: chỉ cần số tiền từ 20.000.000 đồng thì chọn giám đốc, không có điều kiện tiền nguyên/chứng từ |
| C07 | Tiền hợp lệ nhưng thiếu chứng từ → trả bổ sung trước chọn cấp |
| C08 | Tiền hợp lệ nhưng thiếu chứng từ → chọn cấp theo tiền trước, rồi trả bổ sung |
| C09 | Một bảng ngưỡng 15 triệu thuộc phiên bản cũ, được giả định đã có căn cứ thay thế và chỉ giữ để giải thích kỳ lịch sử |
| C10 | Một mục không thấy xuất hiện trong tập mẫu, không có thông tin nguồn/phạm vi/hiệu lực đủ rõ |

Mốc 15 triệu của C09 chỉ là dữ kiện giả lập về lịch sử phiên bản, không phải chính sách hiện hành bổ sung cho bài. Căn cứ hiện tại của bài vẫn là mốc 20 triệu.

### Phân tích cặp và nhóm

| Mục | Kết luận trong dữ kiện đã cho | Bằng chứng/phản ví dụ |
|---|---|---|
| C01/C02 | Trùng nghĩa trong cùng phạm vi | Cùng đòi số nguyên và >0 |
| C03/C04 | Chồng lấn cùng kết quả dưới 20 triệu, nhưng không hoàn toàn trùng | Đúng 20 triệu chỉ C04 cho trưởng bộ phận |
| C04/C05 | Mâu thuẫn tại 20 triệu khi đủ điều kiện | Cùng đầu vào tạo hai cấp khác nhau |
| C03/C05 | Phân chia phù hợp miền tiền hợp lệ, chứng từ đủ | Dưới 20 và từ 20 không chồng lấn/bỏ mốc |
| C06 | Sai miền công bố áp dụng so với căn cứ | 25 triệu thiếu hoặc tiền không nguyên vẫn có thể bị chọn cấp |
| C07/C08 | Mâu thuẫn về thứ tự, dù cuối cùng có thể cùng trả bổ sung | Một bên cấm chọn trước, một bên yêu cầu chọn trước |
| C09 | Không áp dụng cho quyết định mới theo giả định hiệu lực; giữ lịch sử | Khác kỳ áp dụng nên không tự là mâu thuẫn đồng thời |
| C10 | Chưa đủ căn cứ kết luận lỗi thời hoặc không cần | Không xuất hiện trong mẫu không chứng minh phạm vi đã hết |

C06 được đánh giá là sai miền vì đề bài ghi rõ nó công bố cho mọi lượt. Nếu một bảng khác chỉ chứa điều kiện ngưỡng nhưng được gọi sau cổng hợp lệ/đủ chứng từ đã xác nhận, cần xét miền gọi đó; không kết luận chỉ dựa câu chữ rút gọn.

C07/C08 cho thấy so kết quả cuối không đủ. Trình tự thực hiện có thể là chính nội dung nghiệp vụ cần bảo vệ.

## 7. Không dùng ưu tiên kỹ thuật để che mâu thuẫn

Một bảng hoặc đoạn chương trình có thể dừng ở nhánh khớp đầu tiên. Khi đó C04/C05 có thể luôn cho ra một kết quả vì thứ tự dòng, nhưng mâu thuẫn ở định nghĩa vẫn tồn tại.

Nếu đổi vị trí dòng làm kết quả 20 triệu thay đổi, BA cần làm rõ điều kiện và quy tắc ưu tiên thực sự. Không coi “hệ thống chạy được” là bằng chứng danh mục đã nhất quán.

Quy tắc ưu tiên chỉ nên được dùng khi có căn cứ nghiệp vụ. Trong bài, thứ tự tiền trước, thiếu chứng từ trả trước chọn cấp đã được cung cấp; không tự tạo một ưu tiên khác để cho phép chọn cấp sớm.

Tương tự, một nhánh mặc định có thể làm dữ liệu chưa biết trông như được xử lý đầy đủ. Nếu “không đủ” gồm cả thiếu lẫn chưa xác minh, cần làm rõ cách xử lý thay vì đẩy tất cả sang một kết quả mặc định chưa có căn cứ.

## 8. Xác định quy tắc không còn phù hợp bằng hiệu lực và mục đích

Có thể có căn cứ thay thế khi:

- Có phiên bản mới được xác nhận thay bản cũ trong cùng phạm vi.
- Phạm vi nghiệp vụ hoặc đối tượng áp dụng đã kết thúc theo quyết định có căn cứ.
- Quy tắc chỉ bù cho một điều kiện cũ không còn tồn tại và đã kiểm chứng không mang mục đích khác.
- Mục bị trùng nghĩa đã có bản chuẩn thay thế và quan hệ sử dụng được quản lý.

Không đủ căn cứ nếu chỉ vì ít dùng, tên cũ, công cụ mới không có trường tương ứng hoặc người phân tích chưa hiểu mục đích.

Một quy tắc không dùng cho quyết định mới có thể vẫn cần cho:

- Giải thích tại sao một trường hợp lịch sử đi theo nhánh đó.
- Đối soát phiên bản dữ liệu/quy tắc đã sử dụng.
- Xử lý việc đang mở theo chính sách chuyển tiếp được xác nhận.
- Kiểm chứng thay đổi và tránh áp bản hiện tại ngược vào quá khứ.

Với C09, không xóa dấu vết bản cũ chỉ vì mốc hiện tại là 20 triệu. Cũng không để bản cũ tiếp tục được dùng cho quyết định mới nếu đã có căn cứ thay thế. Hai yêu cầu này cần cùng được quản lý.

## 9. Ghi phát hiện để người khác xử lý được

Một bản ghi nên có:

| Trường | Nội dung minh họa |
|---|---|
| Mã phát hiện | F-20 |
| Các mục liên quan | C04/C05 và căn cứ ngưỡng hiện tại |
| Loại vấn đề | Mâu thuẫn tại biên |
| Phạm vi/hiệu lực | Cùng lượt tiền hợp lệ, chứng từ đủ, cùng kỳ đang đánh giá |
| Ca tái hiện | Số tiền 20.000.000 đồng |
| Kết quả hiện có | C04 cho trưởng bộ phận, C05 cho giám đốc |
| Kết quả theo căn cứ | Giám đốc |
| Ảnh hưởng | Phân cấp không nhất quán, có thể phụ thuộc thứ tự thực thi |
| Hướng xử lý | Bỏ/thay C04 trong phạm vi hiện tại theo quy trình xác nhận, giữ C03/C05 phù hợp |
| Nơi cần kiểm tra | Bảng quyết định, cấu hình, yêu cầu, ca và dữ liệu đối soát có liên quan |
| Bằng chứng sau sửa | Ca dưới/đúng/trên ngưỡng và phiên bản thực dùng đúng |

Nếu chưa rõ nguồn hoặc phạm vi, ghi cần xác nhận thay vì tự kết luận một mục sai. Người có thể xác nhận và trách nhiệm sửa phải được ánh xạ theo cơ cấu thực tế, không mặc định người viết danh mục có quyền thay quy tắc.

## 10. Hợp nhất hoặc thay thế mà không làm mất kiểm soát

Một cách xử lý có thể gồm:

1. Xác nhận loại vấn đề, căn cứ và phạm vi.
2. Chọn định nghĩa chuẩn hoặc phát biểu cần sửa theo thẩm quyền thực tế.
3. Giữ mã cũ và quan hệ tới bản chuẩn/bản thay thế, không làm mất nguồn lịch sử.
4. Xác định mọi nơi sử dụng: BPMN, DMN/bảng quyết định, cấu hình, dữ liệu, hướng dẫn và ca kiểm chứng.
5. Cập nhật phần liên quan, giữ phiên bản và chính sách hiệu lực được xác nhận.
6. Kiểm chứng ca phân biệt, đường bị ảnh hưởng và dữ liệu lịch sử/việc đang mở cần giữ.
7. Theo dõi kết quả mới và các phần chưa đủ bằng chứng.

Với C01/C02, có thể dùng một định nghĩa nghiệp vụ chuẩn rồi để các điểm thực thi cùng liên kết tới nó. Không suy ra phải xóa kiểm tra ở dịch vụ vì giao diện cũng kiểm tra: đường gọi khác có thể cần được bảo vệ.

Với C04, sửa về điều kiện phù hợp và kiểm tra mốc 20 triệu. Không chỉ đặt C05 lên trước để che kết quả sai mà vẫn giữ hai phát biểu hiện hành mâu thuẫn.

Với C08, thay hành vi chọn cấp trước bằng trả bổ sung trước, theo căn cứ bài. Chưa có chính sách để cho phép một ngoại lệ “phiếu gấp” hoặc duyệt thay.

Với C10, hành động đầu tiên là làm rõ nguồn/phạm vi/hiệu lực và nơi dùng. Không xóa vì không xuất hiện trong tập nhỏ.

## 11. Bảo vệ đơn vị và dữ liệu khi rà soát quy tắc

Một số trùng lặp bề ngoài thực chất là nhầm đơn vị:

- Cùng một phiếu có nhiều lượt gửi hợp lệ.
- Cùng lượt có nhiều lần phân công do sửa sau.
- Cùng yêu cầu có nhiều event vòng đời.
- Cùng event được truyền lại nhiều lần.

Ví dụ độc lập giả lập: đơn hàng 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Không tạo khoản thứ ba do bản gửi lại, nhưng cũng không xóa yêu cầu hoàn 200.000 đồng hợp lệ vì cùng mã đơn hàng.

Với API giao hàng, đối soát theo mã vận đơn + mã sự kiện khi event tới sai thứ tự, gửi trùng hoặc thất lạc. Khác vận đơn không gộp chỉ vì cùng mã sự kiện; cùng cặp khóa khác nội dung cần đối soát. Mã event không tự là thứ tự thời gian, và thiếu event chưa chứng minh hoạt động không xảy ra.

Các ví dụ này độc lập với phân luồng phiếu. Khi rà soát, cần giữ đúng khái niệm trước khi kết luận dữ liệu hoặc quy tắc trùng nhau.

## 12. Chỉ số sau sửa cần giữ lịch sử lần đầu

Định nghĩa dùng trong bài:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

Tập quan sát giả lập gồm 12 lượt: hai lượt tiền sai bị chặn, hai lượt thiếu được trả trước chọn cấp và tám lượt hợp lệ, đủ chứng từ có phân công đầu tiên. Trong nhóm tám lượt, hai lượt sai cấp. Sáu lượt đã bắt đầu có tổng chờ 120 phút; hai lượt còn chưa bắt đầu tại mốc chốt có tuổi chờ 25 và 75 phút. Các dữ kiện được giả định đủ, cùng cơ sở thời gian và liên kết đúng lần phân công.

Sai cấp lần đầu là 2/8 = 25%. Trung bình chờ đã hoàn tất là 120/6 = 20 phút. Tuổi chờ mở 25/75 phút báo riêng, không điền 0 hoặc đưa vào trung bình như đã bắt đầu. Chưa có SLA để gọi 75 phút là vi phạm thời hạn.

Nếu hai lượt sai đã được chuyển lại đúng cấp, tỷ lệ sai lần đầu của chính tập lịch sử vẫn là 25%. Không sửa cấp đầu tiên thành cấp mới để báo 0%. Sau thay đổi, dùng một tập mới có phạm vi rõ để đánh giá hiệu quả, vẫn giữ số đếm/mẫu số và trường hợp đang mở.

Nếu muốn đo chờ tới khi đúng cấp bắt đầu, cần mốc tương ứng. Không dùng mốc người nhận sai cấp bắt đầu để thay thế. Việc dọn danh mục không tự tạo dữ liệu lịch sử còn thiếu.

## 13. Bài thực hành

### Đề bài

Dùng C01–C10 và căn cứ hiện tại của bài. Thực hiện:

1. Phân loại trùng nghĩa, chồng lấn, mâu thuẫn, sai miền, lịch sử hoặc chưa đủ căn cứ; một mục có thể có nhiều quan hệ.
2. Viết phản ví dụ phân biệt C03/C04 và C01 với câu “số tiền chỉ cần dương”.
3. Nêu vì sao C04/C05 không hết mâu thuẫn chỉ bằng đổi thứ tự dòng.
4. Với C06, chỉ ra hai loại đầu vào làm nó vượt miền được phép. Trường hợp nào cần xét thêm ngữ cảnh gọi trước khi phán xét một dòng ngưỡng rút gọn?
5. Với C07/C08, mô tả ca chứng minh sai thứ tự dù trạng thái cuối giống nhau.
6. Viết bản ghi phát hiện cho C04/C05, có phạm vi, ca, căn cứ, ảnh hưởng và nơi cần xem lại.
7. Đề xuất cách hợp nhất C01/C02 mà không tự bỏ điểm kiểm soát cần thiết ở nhiều đường vào.
8. Giải thích vì sao C09 cần giữ lịch sử và C10 chưa được xóa chỉ vì không thấy trong mẫu.
9. Tính chỉ số của tập 12 lượt và nêu kết quả khi hai sai lịch sử đã được sửa sau.
10. Liệt kê điều cần xác nhận trước thay hiệu lực/quyền hoặc áp dụng thay đổi cho việc đang mở.

### Gợi ý tự đối chiếu

**Phân loại/phản ví dụ.** C01/C02 trùng nghĩa cùng phạm vi. C03/C04 chỉ chồng lấn một phần; đúng 20 triệu khác nhau. C04/C05 mâu thuẫn ở mốc đó. C06 công bố quá rộng; C07/C08 mâu thuẫn thứ tự. C09 là bản lịch sử theo giả định, không áp cho quyết định mới. C10 chưa đủ dữ liệu. Giá trị 1,5 đồng phân biệt dương với nguyên dương.

**Ưu tiên/miền.** Đổi thứ tự dòng có thể che một kết quả nhưng không sửa định nghĩa mâu thuẫn. C06 có thể chọn cho phiếu 25 triệu thiếu chứng từ hoặc một giá trị từ 20 triệu nhưng không nguyên. Nếu một bảng chỉ được gọi sau cổng hợp lệ/đủ chứng từ đã xác nhận, cần xét miền đó trước khi kết luận câu ngưỡng rút gọn là sai. Trong đề, C06 đã công bố mọi lượt nên không có ngữ cảnh giới hạn để viện dẫn.

**Thứ tự.** Ca 25 triệu, tiền hợp lệ nhưng thiếu chứng từ phải trả trước chọn cấp. Nếu đã chọn giám đốc rồi trả, trạng thái cuối giống nhưng vi phạm đã xảy ra. Cần dấu vết thứ tự đáng tin, không chỉ ảnh trạng thái cuối.

**Xử lý.** Bản ghi có thể theo mẫu phần 9. Hợp nhất C01/C02 về định nghĩa chuẩn, giữ mã/liên kết cũ và ca kiểm chứng; các điểm thực thi vẫn được giữ theo yêu cầu bao phủ. C09 giữ để giải thích lịch sử/hiệu lực. C10 cần nguồn, phạm vi, nơi dùng và tình trạng thay thế; chưa đủ căn cứ xóa.

**Chỉ số.** Sai cấp 2/8 = 25%, chờ hoàn tất trung bình 20 phút; tuổi chờ mở 25/75 phút báo riêng. Sửa hai lượt sau đó không làm sai cấp lần đầu của tập lịch sử thành 0. Chưa có dữ liệu tới đúng cấp bắt đầu hoặc SLA để kết luận thêm. Một tập mới sau sửa cần định nghĩa và số đếm riêng.

**Nội dung còn mở.** Người có thẩm quyền xác nhận, ngày/điều kiện hiệu lực, cách áp dụng cho việc đang mở, danh mục chứng từ, quyền duyệt thay và hành vi xử lý tiền sai chưa được cung cấp đầy đủ. Không tự thêm một ngoại lệ hoặc ngày hiệu lực để làm danh mục khớp.

## 14. Giữ kết luận có phạm vi và có thể kiểm tra lại

Một đợt rà soát nên để lại danh sách cặp/nhóm đã xem, kết luận, ca phân biệt, nguồn, phiên bản và quyết định xử lý. Các mục còn chưa rõ cần có câu hỏi và trách nhiệm làm rõ theo cơ cấu thực tế, không bị gộp vào nhóm đã xử lý.

Sau thay đổi, kiểm tra lại nơi sử dụng và dấu vết vận hành có liên quan. Một danh mục sạch không đủ nếu cấu hình vẫn dùng bản cũ; một cấu hình đúng cũng chưa giải thích được quá khứ nếu mã/phiên bản đã bị xóa.

Phát hiện quy tắc trùng, mâu thuẫn hoặc không còn áp dụng là kiểm tra ý nghĩa trong ngữ cảnh. Khi BA giữ rõ điều kiện, phạm vi, hiệu lực và lịch sử, việc hợp nhất hoặc thay thế quy tắc có thể giảm không nhất quán mà vẫn bảo vệ kiểm soát và bằng chứng cần thiết.