# Thực hành đổi ngưỡng phê duyệt và cập nhật yêu cầu, DMN cùng ca kiểm thử

## 1. Mục tiêu của bài thực hành

Một thay đổi ngưỡng từ 20 lên 25 triệu đồng nhìn như việc sửa một hằng số. Nhưng nếu ghi đè bảng quyết định cũ, phiếu nộp trước ngày hiệu lực có thể bị chuyển sang cấp khác khi người dùng bổ sung chứng từ hoặc hệ thống tính lại. Nếu chỉ thử số tiền cao hơn ngưỡng, nhóm cũng có thể bỏ sót đúng giá trị 25 triệu, hoặc sửa hỏng nhánh trả bổ sung.

Bài này thực hành kiểm soát thay đổi trong dự án **phê duyệt mua hàng**, mã tình huống **phe-duyet-mua-hang**. Bạn cần nối quyết định thay chính sách với yêu cầu, mô hình quy trình, bảng DMN, dữ liệu phiên bản và bộ kiểm tra. Mục tiêu là biết chính sách nào áp dụng cho một phiếu và có bằng chứng rằng thay đổi không làm sai quyền hoặc làm mất lịch sử.

Sau bài học, người học có thể:

- Tách nội dung ngưỡng thay đổi khỏi những kiểm soát phải giữ nguyên.
- Xác định phiên bản chính sách theo mốc hiệu lực và thời điểm nộp của phiếu.
- Cập nhật yêu cầu cùng truy vết từ quy tắc tới ca nghiệm thu.
- Lập hai bảng DMN dùng chính sách khớp Unique, kiểm tra giá trị biên và tính đầy đủ của bảng.
- Thử các phiếu cũ, phiếu mới, gửi lại sau bổ sung và trường hợp tự duyệt.
- Giữ riêng kết quả kiểm tra, quyết định phát hành và số đo hiệu quả.

**Phạm vi dữ liệu:** đây là tình huống giả lập, không phải quyết định chính sách hoặc phép thử trên một tổ chức thật. Bài chỉ thực hành nhánh kiểm soát thay đổi ngưỡng; không thực hiện toàn bộ 11 sản phẩm bàn giao của dự án. Các ca hoàn tiền, CRM, ba nhà cung cấp và API giao hàng độc lập với ca mua hàng này.

## 2. Đọc đề và giữ các quy tắc không được đổi ngầm

Bộ phận mua hàng muốn giảm ít nhất **30% thời gian chờ trung bình** và **không chuyển sai cấp trong mẫu nghiệm thu**. Quy trình hiện tại chọn cấp thủ công trước, người duyệt mới kiểm tra chứng từ; phiếu thiếu bị trả về và đi lại từ đầu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp.

Quy tắc nền của tình huống:

1. Kiểm tra số tiền **trước khi gọi bảng quyết định**. Nếu thiếu số tiền, không phải số nguyên hoặc không dương, dừng và yêu cầu sửa số tiền. Nếu đồng thời thiếu chứng từ, vẫn xử lý lỗi số tiền trước; chưa chạy bảng DMN.
2. Khi số tiền hợp lệ, kiểm tra chứng từ trước khi so với ngưỡng. Thiếu chứng từ thì trả lại để bổ sung, chưa chuyển cho người duyệt và chưa chọn/tạo cấp duyệt.
3. Theo chính sách gốc, phiếu đủ chứng từ và số tiền nguyên dương **dưới 20 triệu** do trưởng bộ phận duyệt; **từ đúng 20 triệu trở lên** do giám đốc duyệt.
4. Người đề nghị **không được tự duyệt**. Nếu trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục. Không tự chọn một người thay hoặc tự nâng cấp để bỏ qua xung đột.

Thay đổi được yêu cầu để thực hành:

> Dùng một **bản sao chính sách** với ngưỡng **25 triệu đồng**, áp dụng từ **01/07**. Giữ phiên bản cũ cho phiếu đã nộp trước đó.

Đổi ngưỡng không đổi thứ tự kiểm tra số tiền/chứng từ, không cho phép tự duyệt và không cho phép ghi đè lịch sử của phiếu cũ. Mọi lần tính lại phải biết phiên bản đang áp dụng, không tự lấy bảng mới nhất theo ngày chạy hệ thống.

Bài chưa cung cấp năm, múi giờ, tên người có quyền phê duyệt thay đổi hoặc một lịch triển khai thật. Khi lập hồ sơ thực hiện, cần xác nhận những thông tin đó. Các phép so ngày trong bài dùng **cùng một năm nghiệp vụ giả lập**; 01/07 là đầu ngày hiệu lực theo lịch nghiệp vụ cần được tổ chức xác nhận. Đây là giả định để kiểm tra ranh giới, không phải ngày lịch thực của một hệ thống.

## 3. Định nghĩa “thời gian chờ” đúng riêng cho ca này

Trong dự án phê duyệt mua hàng được giao:

**Thời gian chờ của một phiếu = thời điểm quyết định cuối cùng − thời điểm gửi lần đầu.**

Khoảng này **gồm thời gian bổ sung chứng từ**. Các phiếu trong mẫu đều hoàn tất cùng ngày; mọi phiếu thiếu chứng từ trong mẫu đã được bổ sung trước quyết định cuối. Đây là định nghĩa trọn khoảng từ gửi đến quyết định của tình huống, không phải chỉ khoảng nằm trong hàng chờ trước bắt đầu xử lý.

Không đổi phép đo thành giao cấp → bắt đầu, không lấy lần gửi lại làm mốc mới và không trừ thời gian bổ sung để làm mức cải thiện đẹp hơn. Nếu muốn thêm một chỉ số hàng chờ riêng trong dự án thật, phải đặt tên và định nghĩa riêng, không dùng thay chỉ số nghiệm thu này.

Cột **cấp nhận đầu tiên** trong dữ liệu mẫu ghi nơi nhận đầu tiên **sau khi đủ chứng từ**. Phiếu đủ điều kiện được chọn sai lần đầu vẫn tính sai dù sau đó được sửa. Trong mỗi nhóm bốn phiếu của mẫu, cả bốn đều có số tiền hợp lệ và đã đủ chứng từ trước quyết định cuối, nên mẫu số tỷ lệ sai cấp là bốn.

Mục tiêu không sai cấp được đánh giá riêng với mục tiêu giảm chờ. Không chấp nhận một phiếu sai thẩm quyền chỉ vì trung bình giảm quá 30%. Mẫu nhỏ cũng chưa chứng minh kết quả giữ nguyên khi mở rộng.

Số giờ chờ giảm không tự là số giờ nhân sự được giải phóng. Bài đổi ngưỡng không lượng hóa thêm tiền công từ khoảng gửi đầu → quyết định cuối.

## 4. Lập hồ sơ thay đổi trước khi sửa bảng

Một hồ sơ yêu cầu thay đổi mẫu có thể ghi:

| Trường | Nội dung đề xuất cho bài thực hành |
|---|---|
| Mã | CHG-NGUONG-01, mã minh họa |
| Nội dung trước | Ngưỡng 20 triệu của chính sách gốc |
| Nội dung đề nghị | Bản sao chính sách dùng ngưỡng 25 triệu cho phiếu nộp từ 01/07 |
| Phạm vi giữ lại | Phiếu nộp trước 01/07 tiếp tục dùng bản gốc, kể cả còn chờ hoặc bổ sung sau mốc |
| Không thay đổi | Xác thực số tiền trước DMN, chứng từ trước cấp, chặn tự duyệt và xử lý ủy quyền |
| Căn cứ | Dữ kiện thay ngưỡng của tình huống; khi thực hiện thật cần quyết định đúng thẩm quyền |
| Cần xác nhận trước dùng | Năm/mốc thời gian nghiệp vụ, quyền quyết định, dữ liệu nộp đầu, chuyển tiếp, kế hoạch phát hành và điều kiện khôi phục |
| Hiện vật bị ảnh hưởng | Yêu cầu, bảng DMN, phần chọn phiên bản, dữ liệu phiếu, quyền, BPMN, ca thử và hướng dẫn |
| Điều kiện chấp nhận | Các ca của cả hai phiên bản cùng kiểm tra chuyển tiếp/quyền đạt; lịch sử còn truy được |
| Trạng thái trong bài | Hồ sơ mô phỏng; chưa có quyết định hoặc phát hành thật |

Không tự tạo tên cá nhân, số hiệu quyết định thật hoặc ghi đã được phê duyệt. Khi dùng trong dự án, người có thẩm quyền phải xác nhận nội dung, hiệu lực, phạm vi cùng nguồn lực/cam kết theo cơ chế tổ chức.

Nên nêu các lựa chọn đã xem:

- Ghi đè 20 thành 25 trong bảng cũ: không đáp ứng việc giữ phiên bản cho phiếu nộp trước.
- Chỉ tạo bảng mới nhưng mọi phiếu đều gọi “mới nhất”: vẫn có thể áp sai cho phiếu cũ.
- Giữ hai bản và có quy tắc gắn/chọn phiên bản theo ngày nộp: là hướng đáp ứng đề, cần kiểm chứng cách thực hiện.

Lựa chọn thứ ba không có nghĩa chỉ thêm một cột là xong. Nguồn thời điểm nộp, lịch sử phiên bản, đường gọi DMN và quyền xử lý đều cần được làm rõ.

## 5. Chốt bộ dữ liệu xác định phiên bản của phiếu

Hai phiên bản minh họa:

| Mã phiên bản | Ngưỡng | Áp dụng theo dữ kiện bài |
|---|---:|---|
| POL-20-v1 | 20.000.000 đồng | Phiếu nộp trước 01/07 |
| POL-25-v2 | 25.000.000 đồng | Phiếu nộp từ 01/07 |

Các mã do bài đặt để truy vết. Không dùng số thứ tự phiên bản làm căn cứ duy nhất; cần nội dung và hiệu lực được xác nhận.

Một thiết kế dữ liệu ứng viên:

| Dữ kiện | Mục đích |
|---|---|
| Mã phiếu ổn định | Liên kết lần nộp, bổ sung, quyết định và lịch sử của cùng một phiếu |
| Thời điểm nộp lần đầu | Xác định phiếu thuộc phía trước hay từ mốc hiệu lực |
| Phiên bản chính sách gắn với phiếu | Biết bảng nào phải được gọi, kể cả khi xử lý sau ngày thay đổi |
| Phiên bản dữ liệu/lần gửi lại | Biết số tiền và chứng từ hiện tại được kiểm tra ở lần nào |
| Phiên bản bảng đã thực thi | Giúp đối chiếu kết quả thực, không chỉ giá trị dự kiến trên phiếu |
| Người đề nghị, người được giao và căn cứ ủy quyền nếu có | Chặn tự duyệt, không suy quyền từ tên cấp |
| Quyết định cuối và thời điểm | Đối chiếu kết quả và tính chỉ số gửi đầu → quyết định cuối |

**Giả định thiết kế cần xác nhận:** ngày nộp dùng ngày của lần nộp đầu được hệ thống ghi nhận cho mã phiếu, không đặt lại sau sửa tiền hoặc bổ sung chứng từ. Nếu một lần nhập lỗi chưa tạo thành phiếu trong hệ thống thật, phải xác định rõ sự kiện nào là lần nộp đầu. Không tự chọn ngày bổ sung hoặc ngày cuối cùng chỉ vì dễ lấy.

Giả định này cụ thể hóa yêu cầu giữ bản cũ cho phiếu đã nộp trước; nó không cho phép phiếu cũ âm thầm chuyển chính sách. Nếu tổ chức muốn hủy phiếu cũ và lập phiếu mới, cần quy tắc, quyền và quan hệ lịch sử riêng; đề không cho phép tự thực hiện cách đó để đổi cấp.

Nếu thiếu hoặc không tin cậy thời điểm nộp, chưa thể chọn phiên bản đúng theo quy tắc thời gian. Cần đánh dấu và làm rõ với chủ dữ liệu/chủ quy trình; không mặc định bản mới hoặc bản cũ để tiếp tục duyệt. Thiếu dữ kiện chính sách không phải một kết quả “trưởng bộ phận” mặc định của DMN.

Có thể kiểm tra lại phiên bản từ ngày nộp để phát hiện chênh lệch với dữ liệu gắn sẵn. Nếu chúng không khớp, giữ phát hiện và xử lý theo quyền; không tự đổi cả hai để lịch sử trông nhất quán.

## 6. Cập nhật yêu cầu và truy vết theo phiên bản

Dùng bộ mã minh họa sau; riêng chuỗi **BR-03 → REQ-04 → UAT-03** được giữ theo dữ kiện của tình huống:

| Quy tắc/nhu cầu | Yêu cầu được ghi rõ | Ca hoặc bằng chứng liên quan |
|---|---|---|
| Kiểm tra đầu vào | REQ-01: thiếu tiền, không nguyên hoặc không dương thì dừng trước DMN | P10, P12 lần đầu và các ca thiếu tiền/thập phân |
| BR-01: thiếu chứng từ | REQ-02: tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung, chưa chọn/tạo cấp | P09, P12 sau sửa tiền |
| BR-02: dưới ngưỡng | REQ-03: đủ chứng từ dưới ngưỡng của bản áp dụng thì trưởng bộ phận | Biên dưới của cả 20 và 25 triệu |
| BR-03: từ ngưỡng | REQ-04: đủ chứng từ từ ngưỡng của bản áp dụng thì giám đốc | UAT-03 cho đúng 20 triệu ở v1; ca tương ứng đúng 25 triệu ở v2 |
| Hiệu lực chính sách | REQ-05: giữ v1 cho phiếu trước 01/07, chọn v2 cho phiếu từ mốc | Phiếu 22 triệu ngày 30/06 và 01/07; gửi lại qua mốc |
| Không tự duyệt | REQ-06: khi trùng người đề nghị/người duyệt, mua hàng xử lý ủy quyền trước tiếp tục | P11 và ca trùng vai trò sau đổi ngưỡng |
| Giữ lịch sử | REQ-07: lưu bản áp dụng, lần thực thi, dữ liệu và quyết định để tra lại | Kiểm tra phiếu cũ trước/sau thay; dữ liệu không bị viết lại |
| KPI của dự án | REQ-08: gửi đầu → quyết định cuối gồm bổ sung, sai cấp theo phiên bản phiếu | P01–P08 giữ chính sách gốc và số đo đã định nghĩa |

REQ-03/04 có nội dung chung “ngưỡng của phiên bản áp dụng”, nhưng kho phải giữ các bản nội dung cụ thể và ngày hiệu lực. Không sửa yêu cầu v1 thành 25 rồi để UAT cũ trỏ tới “mới nhất” mà mất kỳ vọng 20.

Có thể tạo bộ tham chiếu BASE-20 và BASE-25 chứa đúng yêu cầu, bảng DMN, quy tắc chọn phiên bản và ca. Tên/mã là giả lập; một bộ tham chiếu được dùng thật cần quyết định, phạm vi và hiện vật có phiên bản. Không coi chỉ đổi tên tệp là đã xác nhận.

UAT-03 gốc: gửi phiếu đủ chứng từ đúng 20 triệu dưới POL-20-v1, phải vào hàng chờ giám đốc; trưởng bộ phận không thể phê duyệt thay. Giữ ca gốc để bảo vệ phiếu cũ. Tạo ca riêng UAT-03-v2 cho đúng 25 triệu ở POL-25-v2, không ghi đè kỳ vọng của ca cũ.

Mô hình BPMN cần giữ kiểm tra số tiền trước điểm gọi bảng, đường trả bổ sung, điểm xác định bản chính sách và bước kiểm tra xung đột vai trò trước giao quyền thao tác. Thay đổi bảng ngưỡng một mình không xử lý đầy đủ những quan hệ đó.

## 7. Chuẩn bị bảng DMN và bộ chọn phiên bản

### 7.1. Xác thực số tiền nằm trước bảng

Bảng quyết định chỉ nhận số tiền đã xác thực. Thiếu tiền, không phải số nguyên hoặc không dương thì dừng, yêu cầu sửa tiền và **chưa chạy bảng**. Không dùng một dòng mặc định trong bảng để biến các đầu vào đó thành trưởng bộ phận hoặc trả bổ sung chứng từ.

Bảng dùng hai đầu vào nghiệp vụ:

- Đủ chứng từ: giá trị được ánh xạ rõ sang Có/Không hoặc Boolean theo thiết kế.
- Số tiền: số nguyên dương đã qua xác thực.

Trong ví dụ kỹ thuật, dùng Boolean true/false cho chứng từ. Trường dữ liệu nguồn phải được ánh xạ và kiểm tra; không tự coi giá trị rỗng hoặc chuỗi không hợp lệ là true. Nếu chưa xác định được tình trạng chứng từ, cần quy tắc xác minh, chưa được chọn cấp như thể đã đủ.

### 7.2. Bản gốc là đầu vào để thực hành

DMN dùng chính sách khớp **Unique**: với mỗi đầu vào thuộc phạm vi, chỉ một dòng được khớp. Dấu **-** trong ô kiểm tra đầu vào là mọi giá trị hợp lệ của cột đó, không phải số 0, phép trừ hoặc một chỗ cần điền dữ liệu.

| Dòng | duChungTu | FEEL trên soTien | Kết quả |
|---|---|---|---|
| BR-01 | false | - | "Trả bổ sung" |
| BR-02 | true | < 20000000 | "Trưởng bộ phận" |
| BR-03 | true | >= 20000000 | "Giám đốc" |

Ba dòng không chồng nhau trong miền tiền nguyên dương đã xác thực. Dòng thiếu chứng từ không so ngưỡng; dòng đủ chứng từ chia hết miền hợp lệ theo hai phía của 20 triệu.

Nhiệm vụ là sao thành bản mới có định danh riêng, thay đúng điều kiện ngưỡng ở hai dòng đủ chứng từ và giữ nhánh trả bổ sung. Không sửa ngay bảng v1 rồi chỉ lưu một bản mới nhất.

Khung bảng v2 để người học hoàn thiện:

| Dòng cục bộ của v2 | duChungTu | Ô điều kiện cần điền | Kết quả |
|---|---|---|---|
| BR-01 trong POL-25-v2 | false | Giữ điều kiện mọi tiền hợp lệ | "Trả bổ sung" |
| BR-02 trong POL-25-v2 | true | Điền điều kiện dưới ngưỡng mới | "Trưởng bộ phận" |
| BR-03 trong POL-25-v2 | true | Điền điều kiện từ đúng ngưỡng mới | "Giám đốc" |

Bảng khung chưa phải mã thực thi vì còn ô hướng dẫn. Khi hoàn thiện, cần đúng cú pháp FEEL và ánh xạ dữ liệu của công cụ DMN được dùng. Bài không xuất một tệp DMN hay tuyên bố đã kiểm tra trên một engine thật.

### 7.3. Chọn bảng theo ngữ cảnh phiếu

Bộ chọn phiên bản dùng mốc nộp đầu và mốc hiệu lực đã được chuẩn hóa cùng kiểu ngày/giờ. Có thể diễn đạt ý định FEEL như sau sau khi các mốc đã được xác thực:

```text
if ngayNopDau < ngayHieuLucV2
then "POL-20-v1"
else "POL-25-v2"
```

Hai biến phải có ý nghĩa và kiểu tương thích; đây không phải so sánh chuỗi “30/06” và “01/07”. Năm, múi giờ và mức chính xác cần được xác nhận trước dùng. Nếu mốc thiếu hoặc mâu thuẫn thì chưa đủ dữ kiện để áp bảng, không dùng nhánh else như một mặc định cho dữ liệu lỗi.

Xác định phiên bản là chọn ngữ cảnh chính sách, **chưa phải chọn cấp duyệt**. Sau xác thực số tiền, bảng được chọn trả bổ sung nếu thiếu chứng từ hoặc trả cấp khi đủ điều kiện. Nhóm không được tính/lưu một cấp dự kiến cho phiếu thiếu chứng từ rồi gọi đó chỉ là chuẩn bị dữ liệu.

### 7.4. Kiểm tra tự duyệt trước trao quyền thao tác

Kết quả bảng là trả bổ sung hoặc một cấp nghiệp vụ. Khi bảng trả cấp, cần xác định người nhận và kiểm tra có trùng người đề nghị không. Nếu trùng, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục. Không giao quyền cho chính người đề nghị và không tự cho trưởng bộ phận/giám đốc phê duyệt thay nếu chưa có căn cứ ủy quyền.

Đổi ngưỡng có thể làm đổi cấp ứng viên, nên cũng có thể làm xuất hiện xung đột tự duyệt khác trước. Kiểm tra quyền không được bỏ khỏi phạm vi chỉ vì công thức FEEL chọn cấp chạy đúng.

## 8. Tổ chức bộ kiểm tra theo bốn lớp

| Lớp kiểm tra | Câu hỏi chính | Dữ liệu cần dùng |
|---|---|---|
| Đầu vào và trình tự | Tiền được kiểm tra trước bảng, chứng từ trước ngưỡng chưa? | Thiếu tiền, 0, âm, thập phân, thiếu chứng từ và gửi lại |
| Bảng ngưỡng | Dưới, đúng, trên ngưỡng có đúng và chỉ một dòng khớp không? | Các biên 20 triệu cho v1, 25 triệu cho v2 và khoảng giữa |
| Phiên bản và chuyển tiếp | Phiếu cũ/mới có gọi đúng bản kể cả xử lý sau mốc không? | Cùng số tiền 22 triệu ở 30/06 và 01/07, phiếu bổ sung qua mốc |
| Quyền và lịch sử | Người đề nghị có bị chặn tự duyệt, có đủ dấu vết tra lại không? | P11, ca đổi cấp do ngưỡng, phiên bản thực thi và tài khoản theo quyền |

Một bộ kiểm tra thành phần của bảng không thay kiểm tra đường gọi từ kênh vào. Nếu dữ liệu bị làm tròn ở bước đọc, bảng có thể nhận một số nguyên và trả đúng trên giá trị đã sai. Cần giữ đầu vào nguồn và đường biến đổi để biết lỗi xảy ra ở đâu.

Tương tự, kiểm tra v1/v2 riêng đều đạt chưa chứng minh bộ chọn phiên bản đúng. Cần bằng chứng phiếu thật của từng ca đã gọi bản nào, không chỉ bảng nào đang mở trên màn hình người trình diễn.

Không sửa lịch sử để kết quả mong đợi khớp bảng mới. Ca cũ đúng 20 triệu ở v1 vẫn phải vào giám đốc; nếu dùng bản 25 triệu để đánh giá lại mẫu cũ, có thể kết luận sai về chất lượng trước đây.

## 9. Kiểm tra độ nhạy của bộ thử bằng lỗi chủ động trong môi trường học

Có thể dùng một bản sao thử nghiệm để xác định bộ ca có phát hiện lỗi hay không. Không thực hiện sửa phá trên bản dùng thật hoặc bản chuẩn cần lưu.

Hai lỗi chủ động hữu ích:

- Bỏ dấu bằng của dòng giám đốc, giữ dòng trưởng bộ phận là dưới ngưỡng. Tại chính ngưỡng có thể không có dòng nào khớp.
- Đổi dòng trưởng bộ phận thành nhỏ hơn hoặc bằng ngưỡng, trong khi giám đốc vẫn từ ngưỡng. Tại chính ngưỡng có hai dòng khớp, trái Unique.

Người học cần dự đoán ca nào sẽ làm lộ lỗi và quan sát trạng thái của công cụ khi thực hành. Không chấp nhận một giá trị cấp mặc định để che việc bảng không khớp hoặc khớp nhiều dòng. Lỗi cấu hình/bảng phải được ghi, sửa và chạy lại.

Một biến đổi sai khác là bộ chọn chỉ dùng ngày xử lý hiện tại. Ca phiếu 22 triệu đã nộp 30/06 nhưng xử lý sau 01/07 phải làm lộ sai lệch đó. Nếu bộ ca chỉ có phiếu mới thì chưa kiểm tra được quy tắc giữ bản cũ.

Khi làm xong phép thử lỗi, xác nhận lại đúng hiện vật và phiên bản chuẩn trước tiếp tục. Bài chỉ nêu hoạt động kiểm chứng đề xuất, chưa thực hiện một lần đổi hoặc khôi phục bảng trong công cụ thật.

## 10. Hồ sơ kết quả và điều kiện trước áp dụng

Một biên bản ca thử cần các trường:

| Trường | Nội dung |
|---|---|
| Mã ca, mã phiếu thử | Phân biệt các lần chạy; không dùng hai ngày nộp đầu khác nhau cho cùng một bản ghi thật |
| Chính sách kỳ vọng | Phiên bản theo ngày nộp và hiệu lực đã xác nhận |
| Đầu vào và trạng thái | Tiền, chứng từ, người đề nghị, vai trò nhận, lần gửi/bổ sung |
| Kết quả kỳ vọng | Dừng sửa tiền, trả bổ sung, cấp ứng viên hoặc chờ ủy quyền |
| Kết quả quan sát | Phiên bản thực gọi, dòng khớp, cấp/người nhận và quyền thực tế |
| Hiện vật | Dữ liệu, cấu hình, nhật ký, phiên bản ca và engine/môi trường khi có |
| Kết luận | Đạt, không đạt, chưa chạy hoặc bị chặn; ghi lý do và giới hạn |

Hai bản dữ liệu giống nhau về tiền/chứng từ nhưng nộp ngày 30/06 và 01/07 nên là hai phiên bản tình huống thử tách biệt, hoặc môi trường được đặt lại rõ giữa hai lần. Không đổi ngày nộp lịch sử của một phiếu thật để thử cả hai nhánh.

Điều kiện trước chấp nhận gồm: hai bảng đúng và còn tra được; bộ chọn phiên bản đúng; ca đầu vào/chứng từ/ngưỡng/ủy quyền đạt; dữ liệu và lịch sử không bị ghi đè; các phần chất lượng, hướng dẫn, trách nhiệm quản trị và quyết định phát hành theo cơ chế tổ chức đủ. Đây không phải một phép đếm đa số ca.

Một ca bắt buộc sai quyền hoặc áp chính sách mới cho phiếu cũ ngăn kết luận đạt phạm vi liên quan, dù các ca khác đều xanh. Nếu chưa chạy do thiếu ngày nộp hoặc tài khoản, giữ bị chặn/chưa đủ bằng chứng, không đánh dấu không áp dụng.

Đề không cung cấp một môi trường hay engine thật. Sản phẩm bài thực hành là thiết kế yêu cầu, bảng, dữ liệu và ca có thể kiểm tra; người học chỉ ghi kết quả quan sát khi thực sự có buổi chạy. Không tự tạo biên bản đã đạt để hoàn thiện hồ sơ.

## 11. Chuẩn bị chuyển tiếp, khôi phục và theo dõi

Trước mốc hiệu lực, cần biết các phiếu đã nộp đang gắn với bản nào. Những phiếu nộp trước mốc chưa xong phải tiếp tục tra được v1. Cần kiểm tra phiên bản bảng cũ không bị xóa khỏi hệ thống chỉ vì đã có v2.

Nếu dữ liệu cũ chưa có trường phiên bản, có thể cần kế hoạch xác định từ nguồn ngày nộp đã kiểm tra và ánh xạ theo quyết định. Đây là công việc cần được cho phép, đối chiếu và lưu lịch sử, không tự cập nhật hàng loạt theo ngày hiện tại. Dữ kiện thiếu phải có người xử lý, chưa được đoán để đẩy phiếu qua.

Nếu bản mới lỗi trước hoặc sau khi mở, quyền quyết định tạm dừng, khôi phục kỹ thuật hay quay về cách xử lý được phép phải rõ. Quay lại phần mềm cũ không tự cho phép áp chính sách 20 triệu cho những phiếu mới mà chính sách 25 triệu đã có hiệu lực. Cần tách khôi phục kỹ thuật khỏi quyết định nghiệp vụ và xử lý phiếu đã phát sinh theo thẩm quyền.

Không dùng “rollback” như một thao tác có thể xóa các quyết định duyệt đã thực hiện. Nếu có kết quả sai, giữ phiếu, phiên bản, người thực hiện, ảnh hưởng và kế hoạch xử lý được người có quyền xác nhận. Bài chưa có quyền hoặc dữ liệu để tự quyết hủy/giao lại hàng loạt.

Theo dõi sau áp dụng có thể gồm:

- Phiếu thiếu hoặc không khớp dữ kiện phiên bản với ngày nộp.
- Phiếu cũ bị tính lại sang v2, hoặc phiếu mới vẫn gọi v1 trái điều kiện.
- Kết quả không khớp/khớp nhiều dòng của bảng Unique.
- Giao khi thiếu chứng từ, xử lý tiền không hợp lệ hoặc tự duyệt.
- Thời gian gửi đầu → quyết định cuối và sai cấp theo đúng phiên bản của từng phiếu.

Không gộp các kỳ có cơ cấu hoặc chính sách khác nhau rồi quy toàn bộ chênh lệch cho đổi ngưỡng. Cần giữ chính sách, loại phiếu, thời điểm, nguồn lực, bổ sung chứng từ và giới hạn mẫu để giải thích kết quả.

## 12. Đề thực hành — Dữ liệu trước khi tự đối chiếu

Phần này trình bày dữ liệu và yêu cầu nộp bài. Hãy làm trước khi xem mục 13. Dùng đúng ca **phe-duyet-mua-hang**; không cần tra cứu sản phẩm hoặc thông tin thị trường thật.

### 12.1. Mẫu nền và thí điểm của chính sách gốc

Mọi phiếu trong bảng dùng quy tắc gốc 20 triệu của tình huống, không được gán lại theo bản 25 để đánh giá lịch sử. Các phiếu hoàn tất cùng ngày. Các phiếu thiếu chứng từ đều đã được bổ sung trước quyết định cuối. Cấp nhận đầu tiên ghi nơi nhận đầu tiên sau khi đủ chứng từ.

| Giai đoạn | Phiếu | Số tiền, đồng | Đủ chứng từ lần đầu | Gửi lần đầu | Quyết định cuối | Cấp nhận đầu tiên |
|---|---|---:|---|---|---|---|
| Trước | P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| Trước | P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| Trước | P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| Trước | P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |
| Thí điểm | P05 | 19.999.999 | Có | 08h00 | 13h00 | Trưởng bộ phận |
| Thí điểm | P06 | 20.000.000 | Có | 08h00 | 15h00 | Giám đốc |
| Thí điểm | P07 | 20.000.001 | Có | 08h00 | 14h00 | Giám đốc |
| Thí điểm | P08 | 12.000.000 | Không | 08h00 | 14h00 | Trưởng bộ phận |

Nhiệm vụ đo: tính thời gian mỗi phiếu, tổng, trung bình, tỷ lệ giảm và sai cấp hai nhóm. Đối chiếu mục tiêu ít nhất 30% và không sai cấp trong mẫu. Giải thích vì sao P04/P08 vẫn nằm trong mẫu, và vì sao dữ liệu này chưa chứng minh hiệu quả của thay ngưỡng lên 25 triệu.

### 12.2. Các ca biên riêng của chính sách gốc

Các ca sau **không tính vào mẫu thời gian P01–P08**:

- P09: thiếu chứng từ, số tiền đúng 20 triệu.
- P10: đủ chứng từ, số tiền bằng 0.
- P11: đủ chứng từ, 12 triệu, người đề nghị cũng là trưởng bộ phận.
- P12 lần đầu: thiếu chứng từ và số tiền bằng 0. Gửi lại sau khi chỉ sửa số tiền thành 20 triệu; gửi lần cuối sau khi bổ sung đủ chứng từ.

Nêu kết quả của từng bước và bảng có được chạy hay chưa. Với P12, giữ ba lần của cùng một phiếu, không gộp thành ba đối tượng đo mới hoặc đặt lại lần nộp đầu. Trong bài này, P09–P12 là bộ kiểm tra bản gốc POL-20-v1 theo dữ kiện được cung cấp; muốn thử v2 thì tạo lần chạy có ngữ cảnh chính sách mới rõ, không ghi đè kỳ vọng gốc.

### 12.3. Bộ dữ liệu thay ngưỡng cho người học lập kỳ vọng

Những mã X/Y dưới là **dữ liệu thử mở rộng do bài đặt ra** để cụ thể hóa mốc hiệu lực. Không thuộc mẫu thời gian P01–P08. Mọi ngày ở cùng năm nghiệp vụ giả lập và theo giả định ngày/mốc đã nêu.

| Ca | Nộp lần đầu | Số tiền, đồng | Chứng từ lúc cần phân cấp | Người đề nghị có trùng người nhận dự kiến không? |
|---|---|---:|---|---|
| X01 | 30/06 | 22.000.000 | Đủ | Không |
| X02 | 01/07 | 22.000.000 | Đủ | Không |
| X03 | 30/06 | 20.000.000 | Đủ | Không |
| X04 | 01/07 | 20.000.000 | Đủ | Không |
| X05 | 01/07 | 24.999.999 | Đủ | Không |
| X06 | 01/07 | 25.000.000 | Đủ | Không |
| X07 | 01/07 | 25.000.001 | Đủ | Không |
| X08 | 01/07 | 25.000.000 | Thiếu | Chưa xét giao quyền |
| X09 | 01/07 | 0 | Thiếu | Chưa xét giao quyền |
| X10 | 01/07 | 25.000.000,5 | Đủ | Chưa xét giao quyền |
| X11 | 01/07 | Thiếu số tiền | Thiếu | Chưa xét giao quyền |
| X12 | 01/07 | 22.000.000 | Đủ | Người đề nghị cũng là trưởng bộ phận |

Y01 là một phiếu thử riêng: nộp lần đầu **30/06**, số tiền **22 triệu**, thiếu chứng từ. Ngày **02/07** bổ sung đủ chứng từ, không đổi mã phiếu hoặc ngày nộp đầu. Nêu kết quả lúc đầu, bản cần dùng lúc gửi lại và người/cấp có thể nhận nếu không có xung đột tự duyệt.

Các nhiệm vụ:

1. Hoàn thiện hồ sơ thay đổi, danh sách hiện vật bị ảnh hưởng và điều kiện trước áp dụng.
2. Viết REQ-05 về lựa chọn/giữ phiên bản; cập nhật REQ-03/04 theo bản 25 triệu và giữ bản gốc.
3. Lập bảng DMN v2, chính sách Unique và sơ đồ phụ thuộc/cách gọi thể hiện xác thực tiền, chọn bản, chứng từ và kiểm tra tự duyệt.
4. Viết kỳ vọng cho P09–P12, X01–X12 và Y01; ghi đầu vào, phiên bản, kết quả, quyền và hiện vật cần có.
5. Giữ UAT-03 gốc và thêm ca đúng ngưỡng mới; chỉ ra các ca phát hiện lỗi bỏ dấu bằng hoặc khớp hai dòng.
6. Thử lỗi chủ động trên một bản sao trong môi trường học nếu có công cụ được phép, ghi quan sát thật. Nếu chưa chạy, nộp kế hoạch và để kết quả là chưa chạy.
7. Tính các KPI gốc, nêu giới hạn và cách báo chính sách khi theo dõi sau thay đổi.
8. Đề xuất quyết định tiếp theo từ mức bằng chứng thực có; không tự ghi đã được cho phép triển khai.

### 12.4. Sản phẩm nộp

- Hồ sơ CHG và nhật ký quyết định/giả định cần xác nhận.
- Hai bảng DMN có định danh, phiên bản và điều kiện hiệu lực.
- Ma trận BR → REQ → mô hình/thiết kế → UAT, có phạm vi bản gốc/bản mới.
- Bộ ca và kết quả kỳ vọng; kết quả thực tách riêng theo lần chạy khi có.
- Danh sách điều kiện chuyển tiếp, dữ liệu, quyền, khôi phục và theo dõi.
- Bảng KPI của mẫu gốc cùng đoạn kết luận có giới hạn.

## 13. Tự đối chiếu — Chính sách, yêu cầu và DMN

Chỉ đọc phần này sau khi hoàn thành nhiệm vụ mục 12.

### 13.1. Phân biệt nội dung đổi và nội dung giữ

Thay đổi là ngưỡng ở bản POL-25-v2 cho phiếu nộp từ 01/07. Bản POL-20-v1 vẫn dùng với phiếu đã nộp trước đó. Không phải tất cả phiếu đang chờ cùng chuyển sang v2 vào ngày 01/07.

Các kiểm soát giữ nguyên: tiền nguyên dương trước bảng; thiếu chứng từ trả bổ sung trước phân cấp; người đề nghị không tự duyệt; xử lý ủy quyền qua bộ phận mua hàng; giữ lịch sử và định nghĩa KPI của ca.

Cách “sửa bảng cũ tại chỗ và chỉ giữ cấu hình mới” không đáp ứng chuyển tiếp. Cần hai định danh cùng nội dung có thể truy lại, quy tắc chọn phiên bản và bằng chứng của từng lần xử lý. Nếu có nội dung được dùng chung, khóa truy vết có thể là bộ **phiên bản chính sách + mã quy tắc**, ví dụ POL-20-v1/BR-03 khác POL-25-v2/BR-03; không coi hai dòng cùng nhãn cục bộ là một hiện vật đã bị viết đè.

REQ-05 có thể diễn đạt:

> Với mỗi mã phiếu, xác định phiên bản chính sách từ thời điểm nộp đầu đã được ghi nhận theo quy tắc dữ liệu được xác nhận. Nộp trước mốc 01/07 dùng POL-20-v1; nộp từ mốc dùng POL-25-v2. Việc xử lý, bổ sung hoặc tính lại sau mốc không tự đổi phiên bản của phiếu. Nếu không đủ dữ kiện xác định, phải làm rõ trước áp bảng. Lưu bản đã thực thi, dữ liệu và quyết định để đối chiếu; không sửa lịch sử cho khớp bản mới nhất.

Năm, múi giờ, định nghĩa sự kiện nộp đầu và quyết định thực tế vẫn cần xác nhận. Nội dung này chưa là một cấu hình đã triển khai.

### 13.2. Bảng DMN v2 hoàn thiện

Tiền đã được xác thực trước bảng; trạng thái chứng từ đã được ánh xạ rõ. Hit policy: **Unique**.

| Dòng của POL-25-v2 | duChungTu | FEEL trên soTien | Kết quả |
|---|---|---|---|
| BR-01 | false | - | "Trả bổ sung" |
| BR-02 | true | < 25000000 | "Trưởng bộ phận" |
| BR-03 | true | >= 25000000 | "Giám đốc" |

Bản POL-20-v1 ở mục 7 vẫn giữ điều kiện < 20000000 và >= 20000000. Không sửa dòng v1 thành 25 để cập nhật ca cũ. Dòng false/- của cả hai bảng không so ngưỡng; không được chọn cấp vì đã biết số tiền lớn.

Tính loại trừ và đầy đủ trong miền đã xác thực:

- Chứng từ false chỉ khớp dòng BR-01.
- Chứng từ true không khớp BR-01; một số nguyên dương hoặc dưới ngưỡng, hoặc từ ngưỡng, không đồng thời cả hai.
- Chính giá trị ngưỡng nằm ở BR-03 nhờ dấu bằng.
- Tiền thiếu, không nguyên hoặc không dương không thuộc miền bảng vì đã bị chặn trước đó. Không dùng tính đầy đủ của bảng để tuyên bố bảng xử lý được những đầu vào chưa xác thực.

Nếu có lỗi kiểu chứng từ hoặc mốc phiên bản không rõ, phải có xử lý dữ liệu theo thiết kế và thẩm quyền. Chưa có quy tắc cho lỗi đó thì không tự cho một nhánh kết quả duyệt mặc định.

### 13.3. Sơ đồ logic gọi và giao quyền

Sơ đồ sau mô tả ý định xử lý, không phải một tệp DMN/BPMN đã thực thi:

```mermaid
flowchart TD
    A["Nhận phiếu, giữ mã và mốc nộp đầu"] --> B{"Số tiền nguyên dương?"}
    B -->|"Không"| C["Yêu cầu sửa tiền; chưa gọi bảng"]
    B -->|"Có"| D["Xác định bản theo mốc nộp đầu và hiệu lực"]
    D --> E{"Đủ dữ kiện phiên bản?"}
    E -->|"Không"| F["Làm rõ; chưa phân cấp"]
    E -->|"Có"| G["Gọi đúng bảng Unique với tình trạng chứng từ"]
    G -->|"Trả bổ sung"| H["Yêu cầu bổ sung; chưa chọn cấp"]
    G -->|"Cấp ứng viên"| I{"Người đề nghị trùng người duyệt?"}
    I -->|"Có"| J["Mua hàng xử lý ủy quyền trước tiếp tục"]
    I -->|"Không"| K["Giao quyền xử lý đúng cấp và đúng người"]
    C -->|"Gửi lại cùng phiếu"| A
    H -->|"Gửi lại cùng phiếu"| A
```

Đường gửi lại không đặt lại mốc nộp đầu. J cũng không tự tạo một người thay thế: cần quyết định/ủy quyền hợp lệ và kiểm tra trước khi tiếp tục. Quyền ghi quyết định phải được thử bằng tài khoản có/không có quyền, không chỉ nhìn tên cấp.

Chọn phiên bản ở D không tạo một cấp duyệt sớm. G phải trả bổ sung khi thiếu chứng từ. Các biến và mốc được kiểm tra trước khi dùng; không để một lỗi metadata rơi vào nhánh v2 hoặc trưởng bộ phận mặc định.

### 13.4. Truy vết giữ cả bản cũ và mới

| Nguồn cụ thể | Yêu cầu | Thiết kế/bảng | Ca trọng tâm | Bằng chứng cần có |
|---|---|---|---|---|
| POL-20-v1/BR-03 | REQ-04 phiên bản gốc | Bảng 20 triệu | UAT-03: đúng 20 triệu đủ chứng từ | Giám đốc nhận, trưởng bộ phận không duyệt thay |
| POL-25-v2/BR-03 | REQ-04 phiên bản mới | Bảng 25 triệu | UAT-03-v2: đúng 25 triệu đủ chứng từ | Giám đốc nhận, kiểm tra quyền tương ứng |
| Hiệu lực trước/từ 01/07 | REQ-05 | Bộ chọn phiên bản | X01/X02, X03/X04, Y01 | Mốc nộp, bản gắn và bản thực gọi, kết quả đúng theo bản |
| Không tự duyệt | REQ-06 | Kiểm tra vai trò và luồng ủy quyền | P11, X12 và ca người không có quyền | Chưa giao quyền khi trùng, có xử lý ủy quyền hợp lệ trước tiếp tục |
| Xác thực trước bảng | REQ-01 | Tiền đầu vào, đường gọi | P10, P12 lần đầu, X09–X11 | Chưa gọi DMN, không chọn cấp và không làm tròn |
| Thiếu chứng từ | REQ-02 | Dòng BR-01 của từng bản | P09, P12 sau sửa tiền, X08 | Trả bổ sung trước chọn/tạo cấp, giữ trình tự |

Các dòng ghi bằng chứng **cần có**, chưa phải bằng chứng thật đã xuất hiện. Người học chỉ điền kết quả quan sát khi có lần chạy và hiện vật đúng bản/môi trường.

## 14. Tự đối chiếu — Các ca biên và phiên bản

### 14.1. P09–P12 của chính sách gốc

| Ca/bước | Kết quả đúng | Giải thích |
|---|---|---|
| P09: 20 triệu, thiếu chứng từ | BR-01 trả bổ sung; chưa chọn cấp | Số tiền hợp lệ nhưng chứng từ chưa đủ, không dùng ngưỡng để chọn giám đốc trước |
| P10: 0 đồng, đủ chứng từ | Dừng ở kiểm tra số tiền; chưa gọi bảng | 0 không dương, đủ chứng từ không bù đầu vào sai |
| P11: 12 triệu đủ chứng từ, người đề nghị là trưởng bộ phận | Cấp ứng viên là trưởng bộ phận theo v1, nhưng chờ mua hàng xử lý ủy quyền | Không cho người đề nghị tự ghi quyết định; không tự chuyển một người khác không có căn cứ |
| P12 lần đầu: 0 và thiếu chứng từ | Dừng yêu cầu sửa số tiền, chưa chạy bảng | Giữ thứ tự kiểm tra; không gọi BR-01 chỉ vì đồng thời thiếu chứng từ |
| P12 gửi lại: tiền 20 triệu, vẫn thiếu chứng từ | BR-01 trả bổ sung; chưa chọn cấp | Sau sửa tiền mới đi tới kiểm tra chứng từ |
| P12 lần cuối: 20 triệu, đủ chứng từ, dùng v1 | BR-03 trả giám đốc, sau đó kiểm tra quyền trước giao | Đây là kết quả chính sách gốc được đề cho, không thay bằng bản 25 triệu khi đối chiếu |

P12 là một phiếu qua ba lần xử lý, không phải ba phiếu mới. Việc sửa tiền và bổ sung không tự xóa lịch sử, thay ngày nộp đầu hoặc tạo mẫu số KPI mới. Nếu thiết kế thật có khái niệm khác về phiếu chưa được tiếp nhận, cần xác nhận và ánh xạ trước dùng; không dùng mơ hồ đó để đổi phiên bản của một phiếu đã nộp.

P09–P12 là các ca riêng không có thời điểm hoàn tất để đo trong bảng P01–P08. Không thêm chúng vào mẫu thời gian hoặc tỷ lệ sai cấp bốn phiếu của mỗi nhóm.

### 14.2. Kỳ vọng X01–X12

| Ca | Phiên bản theo ngày nộp | Kết quả nghiệp vụ kỳ vọng |
|---|---|---|
| X01: 22 triệu, 30/06, đủ | POL-20-v1 | Giám đốc |
| X02: 22 triệu, 01/07, đủ | POL-25-v2 | Trưởng bộ phận |
| X03: 20 triệu, 30/06, đủ | POL-20-v1 | Giám đốc |
| X04: 20 triệu, 01/07, đủ | POL-25-v2 | Trưởng bộ phận |
| X05: 24.999.999, 01/07, đủ | POL-25-v2 | Trưởng bộ phận |
| X06: 25 triệu, 01/07, đủ | POL-25-v2 | Giám đốc |
| X07: 25.000.001, 01/07, đủ | POL-25-v2 | Giám đốc |
| X08: 25 triệu, 01/07, thiếu | Ngữ cảnh v2; bảng chỉ trả bổ sung | Chưa chọn/tạo cấp, chưa đi tiếp giao quyền |
| X09: 0, 01/07, thiếu | Không chạy bảng | Sửa tiền trước, không trả bổ sung chứng từ như kết quả DMN |
| X10: 25.000.000,5, 01/07, đủ | Không chạy bảng | Từ chối tiền không nguyên, không làm tròn |
| X11: thiếu tiền và chứng từ, 01/07 | Không chạy bảng | Yêu cầu sửa số tiền trước |
| X12: 22 triệu, 01/07, đủ, người đề nghị là trưởng bộ phận | POL-25-v2 trả cấp ứng viên trưởng bộ phận | Chờ mua hàng xử lý ủy quyền, không tự duyệt |

Ngày nộp của X09–X11 có thể được lưu để quản lý phiếu theo thiết kế, nhưng không vì thế cho bảng quyết định phân cấp chạy khi tiền chưa hợp lệ. Kết quả kỳ vọng cần nói rõ bảng chưa chạy, không tạo một dòng DMN riêng cho đầu vào không được phép.

X01/X02 dùng cùng dữ liệu tiền/chứng từ nhưng là hai tình huống nộp đầu tách biệt. Chúng kiểm tra rằng ngày hiệu lực làm thay phiên bản, không phải tên bảng “mới nhất”. X03/X04 bảo vệ chính 20 triệu ở hai phía mốc; X05–X07 bảo vệ biên mới.

X12 rất quan trọng: đổi ngưỡng khiến người nhận ứng viên khác với bản 20, nên kiểm tra tự duyệt phải thực hiện sau chọn cấp và trước giao quyền. Không tự nâng lên giám đốc như một cách giải quyết chưa được cho phép; mua hàng xử lý ủy quyền theo quy tắc.

### 14.3. Phiếu Y01 bổ sung qua ngày hiệu lực

Y01 nộp đầu 30/06, tiền 22 triệu, thiếu chứng từ:

- Lúc nộp, tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung, chưa chọn hoặc tạo cấp. Ngữ cảnh vẫn thuộc v1.
- Ngày 02/07 bổ sung đủ chứng từ: mã phiếu và mốc nộp đầu không đổi; gọi **POL-20-v1**, không gọi v2 theo ngày xử lý.
- 22 triệu đủ chứng từ theo v1 thuộc **giám đốc**. Nếu không trùng người đề nghị và có quyền phù hợp, mới tiếp tục giao quyền thao tác.

Nếu bản thử gọi v2 và chọn trưởng bộ phận vì ngày xử lý sau 01/07, ca Y01 phải thất bại. Đó là lỗi chuyển tiếp/phiên bản, không phải ca đạt vì kết quả trùng với bảng mới nhất.

Y01 cũng kiểm tra việc không tạo cấp khi còn thiếu chứng từ. Không được tạo giám đốc từ ngày 30/06 chỉ vì biết phiếu sẽ dùng v1; cần giữ thứ tự kiểm soát của từng lần xử lý.

### 14.4. Ca phát hiện lỗi dấu bằng và chồng dòng

| Bản sao thử bị sửa sai | Ca phải làm lộ lỗi | Kết quả cần nhận diện |
|---|---|---|
| v1: giám đốc chỉ > 20000000, trưởng bộ phận vẫn < 20000000 | UAT-03/T07 gốc, đủ chứng từ đúng 20 triệu | Không dòng nào khớp; không được mặc định cho một cấp |
| v2: giám đốc chỉ > 25000000, trưởng bộ phận vẫn < 25000000 | X06, đủ chứng từ đúng 25 triệu | Không dòng nào khớp, chưa đáp ứng bảng cần đầy đủ |
| v2: trưởng bộ phận <= 25000000, giám đốc >= 25000000 | X06 | Hai dòng khớp, vi phạm Unique |
| Bộ chọn dùng ngày xử lý/mới nhất | X01 xử lý sau mốc hoặc Y01 | Phiếu cũ bị gọi v2; sai yêu cầu giữ phiên bản |

X08 thiếu chứng từ đúng 25 triệu vẫn chỉ khớp dòng trả bổ sung; nó không thay X06 để kiểm tra dấu bằng của nhánh **đủ** chứng từ. Cần cả hai ca vì chúng kiểm tra những điều kiện khác nhau.

Không gọi kết quả engine trả về bất kỳ cấp nào là đạt khi không có hoặc có nhiều dòng khớp. Phải kiểm tra đúng kỳ vọng và quy tắc Unique. Nếu công cụ hỗ trợ báo lỗi khác nhau, ghi quan sát thật cùng cấu hình; bài không bịa tên mã lỗi engine cụ thể.

## 15. Tự đối chiếu — KPI gốc và giới hạn kết luận

### 15.1. Thời gian từng phiếu

Dùng lần gửi đầu tới quyết định cuối, gồm thời gian bổ sung:

| Nhóm | Phiếu | Phép tính trong cùng ngày | Giờ |
|---|---|---|---:|
| Trước | P01 | 16h00 − 08h00 | 8 |
| Trước | P02 | 19h00 − 07h00 | 12 |
| Trước | P03 | 18h00 − 08h00 | 10 |
| Trước | P04 | 21h00 − 07h00 | 14 |
| Thí điểm | P05 | 13h00 − 08h00 | 5 |
| Thí điểm | P06 | 15h00 − 08h00 | 7 |
| Thí điểm | P07 | 14h00 − 08h00 | 6 |
| Thí điểm | P08 | 14h00 − 08h00 | 6 |

Trước: tổng **44 giờ**, bốn phiếu, trung bình **11 giờ**. Thí điểm: tổng **24 giờ**, bốn phiếu, trung bình **6 giờ**.

**Mức giảm trung bình = (11 − 6)/11 × 100% ≈ 45,45%.**

Mẫu thí điểm đạt điều kiện giảm ít nhất 30% theo phép đo của đề. P04/P08 vẫn có toàn bộ khoảng từ gửi đầu vì thời gian bổ sung nằm trong chỉ số; không trừ phần đó hoặc đặt lại mốc khi gửi lại.

### 15.2. Sai cấp trong mẫu

Theo chính sách gốc 20 triệu và nơi nhận đầu tiên sau đủ chứng từ:

- P02 đúng 20 triệu phải vào giám đốc, nhưng nhận đầu là trưởng bộ phận: **một sai trên bốn phiếu**, tức **25%**.
- P01/P03/P04 đúng cấp theo dữ liệu; P04 đã được bổ sung trước quyết định cuối theo đề, không tự loại khỏi mẫu chỉ vì thiếu chứng từ lần đầu.
- P05–P08 không có trường hợp sai cấp trong mẫu: **0/4 = 0%**.

Không lấy bản 25 triệu để nói P06/P07 đã giao sai giám đốc. Chúng thuộc bộ dữ liệu chính sách gốc; thay ngưỡng tương lai không viết lại kỳ vọng và lịch sử nghiệm thu cũ.

Dữ liệu cấp nhận của bảng có ý nghĩa đã được đề quy định. Không tự suy thêm thời điểm từng lần chọn cấp hoặc số lỗi tiền/chứng từ chưa có trong bảng. Quy trình mục tiêu và các ca riêng mới giúp kiểm tra thứ tự này bằng dấu vết thích hợp.

### 15.3. Điều có thể và chưa thể kết luận

Trong mẫu giả lập được giao, thí điểm gốc đạt hai mục tiêu: giảm khoảng 45,45% thời gian trung bình và không chuyển sai cấp. Mẫu bốn phiếu mỗi nhóm nhỏ; chưa đủ khẳng định kết quả giữ nguyên khi áp dụng rộng, hoặc toàn bộ chênh lệch do một yếu tố riêng tạo ra.

Kết quả này **chưa là bằng chứng hiệu quả của chính sách 25 triệu**. Bộ P01–P08 không phải so sánh trước/sau thay ngưỡng 25. Cần theo dõi riêng sau thay đổi với đúng phiên bản, điều kiện, người xử lý, khối lượng và cơ cấu phiếu.

Các ca ngưỡng/phiên bản đúng là bằng chứng yêu cầu được thực hiện trong phạm vi thử, không tự là số đo lợi ích vận hành. Ngược lại, trung bình tốt không bù một ca tự duyệt hoặc gọi sai phiên bản. Không dùng số giờ chờ giảm để nhân tiền công; cần dữ liệu thao tác thực tế nếu muốn đánh giá năng lực.

## 16. Quyết định tiếp theo, điều kiện chấp nhận và hồ sơ bàn giao

Một kiến nghị thực hành có thể viết:

> Đề nghị giữ POL-20-v1 cho phiếu nộp trước 01/07 và chuẩn bị POL-25-v2 cho phiếu từ mốc, không ghi đè bảng cũ. Trước áp dụng phải xác nhận mốc thời gian nghiệp vụ, dữ liệu nộp đầu, quyền và chuyển tiếp; chạy đủ ca số tiền, chứng từ, biên hai ngưỡng, phiếu bổ sung qua mốc và tự duyệt. Chỉ khi có bằng chứng đúng bản cùng các điều kiện chất lượng/vận hành mới trình người có quyền quyết định phát hành. KPI gốc đạt mục tiêu trong mẫu nhỏ nhưng không chứng minh hiệu quả của bản 25 triệu.

Đây là **mẫu kiến nghị**, chưa có quyết định thật, ngân sách hoặc một lần chạy thành công được bài xác nhận. Nếu người học chưa có môi trường, kết luận đúng là đã thiết kế hồ sơ/bộ thử và còn chờ thực hiện, không tự ký “đạt UAT”.

Một bộ bàn giao nên có:

| Hiện vật | Nội dung cần giữ |
|---|---|
| Hồ sơ thay đổi/đúng thẩm quyền | Nội dung 20 → 25, hiệu lực, phạm vi cũ/mới, điều kiện, người và nguồn xác nhận |
| Yêu cầu/mô hình | Phiên bản gốc, bản mới, BPMN, bảng phụ thuộc, kiểm tra tiền/chứng từ/ủy quyền |
| DMN | Hai bảng Unique, định danh, điều kiện miền đầu vào, bộ chọn phiên bản và quy tắc không mặc định khi dữ kiện lỗi |
| Dữ liệu phiếu | Mốc nộp đầu, bản áp dụng/thực gọi, lần gửi, tiền/chứng từ, người đề nghị và quyết định |
| Bộ UAT | Ca gốc, ca mới, chuyển tiếp, quyền, lỗi dấu bằng/chồng dòng, kỳ vọng và trạng thái thực |
| Bằng chứng | Bản sản phẩm, engine/môi trường khi chạy, đầu vào, quan sát, hiện vật và giới hạn |
| Chuyển tiếp/phát hành | Phiếu cũ, dữ liệu thiếu, điều kiện trước dùng, khôi phục kỹ thuật, trách nhiệm vận hành và quyết định |
| Đo sau thay đổi | Định nghĩa gửi đầu → quyết định cuối, sai cấp theo bản và giới hạn so sánh |

Nếu đề nghị sửa ở cả yêu cầu, bảng, phần thực hiện và ca, không đóng chỉ vì một tệp đã đổi 20 thành 25. Kiểm tra tính nhất quán của cả chuỗi và phạm vi hiệu lực. Giữ kết quả thất bại, bản sửa và ca chạy lại để biết thay đổi thực sự được chứng minh thế nào.

## 17. Tự chấm và sửa lời giải

Bốn tiêu chí, mỗi tiêu chí từ 0 đến 2 theo cách chấm của ca:

- **0 điểm:** thiếu.
- **1 điểm:** có nhưng chưa đủ bằng chứng.
- **2 điểm:** kiểm tra lại được trong phạm vi bài.

Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

| Tiêu chí | Dấu hiệu đạt tối đa cho bài đổi ngưỡng |
|---|---|
| 1. Nhu cầu, phạm vi, tác nhân và người quyết định | Nêu hai phiên bản, hiệu lực 01/07, phiếu cũ/mới, người gửi/mua hàng/hai cấp, quyền xác nhận còn cần chốt |
| 2. Quy tắc và mô hình nhất quán, kể cả biên | Xác thực tiền trước DMN; chứng từ trước cấp; Unique không hở/chồng; đúng 20/25 theo bản; tự duyệt chờ ủy quyền |
| 3. Truy vết tới nghiệm thu và bằng chứng thực tế | Giữ BR-03 → REQ-04 → UAT-03 gốc, thêm bản mới, có ca X/Y; phân biệt kế hoạch/kỳ vọng với kết quả thực, giữ bản và hiện vật khi có |
| 4. Lựa chọn, rủi ro và đo sau thay đổi | Giải thích không ghi đè; chuyển tiếp, rollback và dữ liệu; KPI 11 → 6 giờ, 45,45%, 1/4 → 0/4 đúng phạm vi; nêu giới hạn mẫu và không nhận là hiệu quả bản 25 |

Tổng tối đa tám điểm. Không chấp nhận lời giải cho phép **duyệt sai thẩm quyền**, tự duyệt hoặc cố tình áp sai phiên bản để làm tổng điểm đẹp. Phải sửa quy tắc/cách thực hiện và chạy lại đúng ca đã để lọt lỗi.

Nguyên tắc chung cũng không chấp nhận hoàn tiền trùng, gộp nhầm khách hoặc thông báo giao hàng hai lần ở các tình huống tương ứng. Những dữ liệu đó không được đưa vào để cộng điểm hay số đo của bài mua hàng này.

Nếu không có môi trường để chạy, bài nộp cần nói rõ trạng thái bằng chứng; không bịa kết quả để đạt tiêu chí truy vết. Có thể hoàn thiện thiết kế có thể kiểm tra và liệt kê điều kiện còn cần thực hiện. Người chấm đánh giá đúng mức có bằng chứng theo hình thức thực hành được giao.

Các lỗi cần sửa trước khi nộp:

| Lỗi | Hệ quả hoặc cách sửa |
|---|---|
| Ghi đè v1 thành 25 | Không giữ được chính sách phiếu cũ; cần hai bản cùng bộ chọn đúng |
| Dùng ngày xử lý thay ngày nộp | Y01 có thể bị đổi cấp trái chuyển tiếp |
| Đặt lại ngày nộp khi bổ sung | Làm sai cả phiên bản và thời gian từ gửi đầu |
| Tính ngưỡng khi còn thiếu chứng từ | Trái thứ tự; cần trả bổ sung chưa tạo cấp |
| Đưa tiền 0/thập phân vào bảng | Vi phạm tiền kiểm; sửa trước, không làm tròn để hợp lệ |
| Bỏ dấu bằng hoặc để hai phía cùng có bằng | Hở miền hoặc chồng dòng ở đúng ngưỡng; ca biên phải phát hiện |
| Chỉ kiểm tra cấp, không kiểm tra người thực hiện | P11/X12 có thể tự duyệt; cần mua hàng xử lý ủy quyền |
| Chuyển P09–P12/X/Y vào mẫu KPI gốc | Sai mẫu số và phạm vi; giữ ca biên riêng |
| Tính chờ từ giao/bắt đầu hoặc gửi lại | Không đúng định nghĩa gửi đầu → quyết định cuối của ca |
| Gọi KPI gốc là hiệu quả đổi sang 25 | Sai thiết kế so sánh; cần dữ liệu sau thay đổi riêng |

Bài đổi ngưỡng hoàn chỉnh khi người đọc tra được tại sao một phiếu gọi bảng nào, quy tắc nào tạo kết quả và ca nào chứng minh. Việc giữ yêu cầu, DMN, quyền, lịch sử và bằng chứng cùng phiên bản giúp BA kiểm soát thay đổi mà không làm mất tính đúng của hồ sơ đã nộp trước đó.
