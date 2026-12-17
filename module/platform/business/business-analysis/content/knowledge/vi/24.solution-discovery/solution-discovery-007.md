# Mô tả phạm vi, giả định và cách tạo giá trị của từng phương án

Hai phương án có tên khác nhau chưa chắc giải quyết những phần việc khác nhau. Ngược lại, hai phương án cùng được gọi là “tự động hóa duyệt phiếu” có thể có phạm vi, điều kiện thành công và tác động rất khác. Nếu chỉ ghi tính năng hoặc lợi ích chung như “nhanh hơn, ít lỗi hơn”, người ra quyết định khó biết đang chọn điều gì và phải chấp nhận những điều kiện nào.

Trong khám phá giải pháp, BA cần làm cho mỗi phương án có thể được kiểm tra: phương án tác động ở đâu, thay đổi cách làm gì, dựa vào điều kiện nào và tạo ra kết quả có ích bằng cơ chế nào. Mô tả này là cầu nối giữa nhu cầu, quy trình, dữ liệu, mô hình quyết định, đặc tả yêu cầu và cách đánh giá sau thay đổi.

Bài học dùng tình huống duyệt phiếu giả lập làm ví dụ chính. Các mã phương án, kênh tiếp nhận, trường dữ liệu, năng lực hiện có và dữ liệu thực hành bổ sung là giả định học tập. Chúng không mô tả một hệ thống đã khảo sát, không đặt thêm danh sách chứng từ, thẩm quyền, SLA hoặc chỉ tiêu của một tổ chức.

## 1. Ba câu hỏi phải trả lời cho từng phương án

Một hồ sơ phương án cần liên kết ba phần:

| Phần | Câu hỏi chính | Dấu hiệu mô tả còn yếu |
|---|---|---|
| Phạm vi | Thay đổi phần nào, phục vụ ai, đi từ điểm bắt đầu đến kết quả nào? | Chỉ có tên công cụ hoặc một danh sách tính năng |
| Giả định | Điều gì phải đúng để phương án hoạt động và tạo giá trị? | Năng lực chưa kiểm chứng được viết như sự thật |
| Cách tạo giá trị | Thay đổi làm hành vi hoặc kết quả nào khác đi, nhờ đó ai được lợi? | Chỉ hứa “tối ưu”, “nhanh”, “hiệu quả” |

Ba phần không độc lập. Ví dụ, phương án chỉ sửa kiểm tra ở màn hình nhập có thể giảm lỗi trước khi gửi từ màn hình đó. Nó không tự chứng minh lỗi từ một kênh nhập khác cũng giảm. Nếu lợi ích được tính trên mọi phiếu nhưng phạm vi chỉ bao phủ một kênh, chuỗi lập luận đang thiếu điều kiện.

Một mô tả tốt cũng nêu phần bất lợi có thể phát sinh: thêm thao tác, tăng chờ ở một bước, chuyển công việc sang nhóm khác hoặc tạo phụ thuộc mới. Đó là dữ kiện để đánh đổi, không phải lý do tự động loại phương án.

## 2. Chốt điều đã biết trước khi mô tả giải pháp

Các quy tắc đã được cung cấp cho bài duyệt phiếu:

| Mã | Quy tắc đã xác nhận |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng |
| R4 | Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức cải thiện bắt buộc, thời hạn xử lý, khối lượng phiếu, danh sách chứng từ hoặc cơ chế ủy quyền được cung cấp.

Từ đó, có thể phân biệt:

- **Dữ kiện và quy tắc đã xác nhận:** R1–R4 và nhu cầu đo hai chỉ số.
- **Giả định bổ sung để nghiên cứu phương án:** ví dụ có một màn hình nhập, một kênh nhập khác hoặc một thành phần chung có thể sửa.
- **Điểm chưa rõ:** nguồn xác nhận chứng từ, khả năng thay đổi hệ thống, dữ liệu thời gian có sẵn hay không.
- **Đề xuất:** cách tổ chức một phương án, một thử nghiệm hoặc một chỉ số cụ thể.

Không đặt R1–R4 vào sổ giả định như thể nhóm có thể bỏ qua khi thấy khó triển khai. Đây là cơ sở để kiểm tra độ phù hợp của phương án.

Cũng không tự suy ra điều chưa được cung cấp. “Chưa xác minh được chứng từ” khác với “đã xác nhận thiếu chứng từ”. Nếu chưa có hợp đồng cho trạng thái chưa biết, cần làm rõ; không mặc nhiên chọn cấp chỉ vì số tiền đã đạt ngưỡng.

### Phát biểu nhu cầu mà chưa khóa giải pháp

Một phát biểu dùng trong bài có thể là:

> Cần đảm bảo việc phân cấp tuân thủ R1–R4 và có đủ bằng chứng để quan sát sai cấp lần đầu cùng thời gian chờ sau giao việc. Cần xác minh lỗi phát sinh ở đâu và những điểm vào nào phải được bao phủ trước khi chọn cách thay đổi.

Phát biểu này không tự kết luận rằng phải thay nền tảng hoặc rằng sửa một trường nhập là đủ. Nó giữ khoảng trống để khám phá phương án.

## 3. Mô tả phạm vi bằng ranh giới có thể kiểm tra

“Trong phạm vi: duyệt phiếu” là quá rộng để định hướng thiết kế hay ước lượng. Cần làm rõ các chiều sau:

| Chiều phạm vi | Nội dung cần mô tả |
|---|---|
| Đối tượng và người dùng | Loại phiếu, vai trò tham gia và nhóm được phục vụ |
| Điểm bắt đầu/kết thúc | Nhận dữ liệu ở đâu, tạo kết quả hoặc tác động nào thì kết thúc phần thay đổi |
| Quy trình | Những bước kiểm tra, trả lại, chọn cấp và giao việc chịu tác động |
| Kênh | Màn hình, nhập hàng loạt, API hoặc kênh khác đã xác minh trong dự án |
| Dữ liệu | Số tiền, đơn vị, trạng thái chứng từ, định danh và mốc thời gian |
| Thành phần | Hệ thống nguồn, thành phần quyết định, bộ tích hợp và nơi tạo công việc |
| Trách nhiệm | Ai xác nhận dữ kiện, ai duy trì quy tắc, ai áp dụng kết quả |
| Vòng đời | Phiếu mới, gửi lại, bổ sung, sửa dữ liệu và công việc đang mở được xử lý đến đâu |
| Bằng chứng | Kết quả thô, phiên bản, dấu vết và nguồn dữ liệu đo lường |
| Áp dụng thay đổi | Phạm vi thử, điều kiện mở rộng và cách xử lý khi dừng |

Những kênh liệt kê trong bảng là ví dụ phân tích, không khẳng định hệ thống của bài có tất cả các kênh đó.

### Phân biệt trong phạm vi, ngoài phạm vi và chưa quyết định

Ba trạng thái này có ý nghĩa khác nhau:

- **Trong phạm vi:** phương án cam kết có phần việc và bằng chứng đáp ứng.
- **Ngoài phạm vi:** không thực hiện trong phương án, có lý do và hệ quả được nêu rõ.
- **Chưa quyết định hoặc hoãn:** cần thêm bằng chứng hay một quyết định tiếp theo; chưa được coi như đã giải quyết.

Ví dụ, “thay danh sách chứng từ” có thể nằm ngoài phạm vi nếu nhu cầu hiện tại chỉ dùng tình trạng đủ/thiếu đã xác nhận. Nhưng “xác định đủ hay thiếu chứng từ trước khi chọn cấp” vẫn phải có trách nhiệm rõ để thực hiện R2.

Không thể dùng câu “nguồn chứng từ ngoài phạm vi” để bỏ qua điều kiện chứng từ. Có thể không sửa nguồn đó, nhưng vẫn phải mô tả cách nhận một trạng thái đáng tin cậy và cách xử lý khi chưa có trạng thái.

### Ranh giới thay đổi khác với ranh giới kết quả

Một phương án có thể chỉ sửa bộ tích hợp nhưng vẫn chịu nghĩa vụ tạo công việc đúng cấp ở hệ thống đích. “Không sửa hệ thống công việc” không đồng nghĩa không cần kiểm tra tác động ở đó.

Cần ghi cả:

1. Những thành phần được thay đổi.
2. Những thành phần vẫn được dùng và phụ thuộc vào.
3. Kết quả từ đầu đến cuối mà phương án cần chứng minh.

Sự phân biệt này giúp tránh ước lượng một thay đổi rất nhỏ rồi bỏ quên kiểm thử và đối soát ở các điểm liên kết.

## 4. Viết giả định thành điều có thể kiểm chứng

Giả định không phải chỗ chứa mọi điều chưa biết. Một giả định có ích nêu một mệnh đề cụ thể mà phương án đang dựa vào, cùng cách kiểm tra và hệ quả nếu mệnh đề không đúng.

So sánh hai cách ghi:

| Cách ghi yếu | Cách ghi có thể kiểm tra |
|---|---|
| Hệ thống hiện tại linh hoạt | Giả định thành phần hiện có cho phép kiểm tra số tiền và chứng từ trước khi chọn cấp; cần thử thứ tự thực thi trên bản cấu hình tương ứng |
| Người dùng sẽ làm đúng | Giả định người gửi hiểu thông báo lỗi và có dữ liệu để sửa; cần quan sát thử nhiệm vụ và ghi điểm vướng |
| Có dữ liệu đo | Giả định nguồn công việc lưu thời điểm giao và bắt đầu theo cùng định danh; cần đối soát một tập bản ghi |
| Sửa màn hình sẽ hết sai cấp | Giả định mọi điểm vào liên quan đều được bao phủ hoặc đã có kiểm soát tương đương; cần kiểm kê kênh và thử cả luồng |
| Không tốn thêm công sức | Giả định kiểm tra mới không tạo thao tác lặp đáng kể; cần đo thời gian thao tác và công việc hỗ trợ |

Một số mệnh đề trong cột phải có thể bị bác bỏ ngay khi khảo sát. Đó là kết quả có ích vì giúp sửa phạm vi trước khi cam kết lợi ích.

### Sổ giả định tối thiểu

| Trường | Cách dùng |
|---|---|
| Mã | Liên kết giả định với một hoặc nhiều phương án |
| Phát biểu | Điều gì được cho là đúng, trong phạm vi nào |
| Loại | Nghiệp vụ, dữ liệu, kỹ thuật, vận hành hoặc hành vi sử dụng |
| Lý do có giả định | Bằng chứng ban đầu hoặc khoảng thông tin đang thiếu |
| Hệ quả nếu sai | Phải sửa phạm vi, mất lợi ích hay không còn khả thi |
| Cách kiểm chứng | Đọc bằng chứng được phép, thử, đối soát hoặc quan sát nhiệm vụ |
| Trách nhiệm và mốc | Vai trò thực tế cần được dự án chỉ định; thời điểm phải biết trước bước phụ thuộc |
| Kết quả | Chưa kiểm chứng, được hỗ trợ trong phạm vi thử, bị bác bỏ hoặc cần sửa |

Không đặt người chịu trách nhiệm hay thời hạn thực tế khi chưa được phân công. Trong tài liệu khám phá, có thể ghi “cần chỉ định” và nêu quyết định nào đang bị phụ thuộc.

Ưu tiên kiểm tra giả định vừa chưa chắc vừa có hệ quả lớn. Nếu một thành phần không thể thực hiện kiểm tra chứng từ trước khi chọn cấp, đó có thể là điều kiện làm thay đổi cấu trúc phương án. Kiểm chứng sớm thường có giá trị hơn việc làm chi tiết màn hình trong khi điều kiện này chưa rõ.

### Giả định, phụ thuộc và rủi ro liên hệ thế nào?

- **Giả định:** tin rằng nguồn chứng từ cung cấp trạng thái đủ/thiếu có thể sử dụng.
- **Phụ thuộc:** phương án cần nhận được trạng thái từ nguồn đó trước khi chọn cấp.
- **Rủi ro:** nguồn trả thiếu, trễ hoặc mâu thuẫn khiến chưa đủ căn cứ quyết định.
- **Cách xử lý cần thiết kế:** xác minh dữ liệu, quy định trạng thái chưa biết và chuyển việc cần người xử lý theo cơ chế được thống nhất.

Bốn phần giúp nhìn rõ vấn đề, nhưng không tự tạo ra đáp án nghiệp vụ cho trạng thái chưa được quy định. Không ghi một phương án xử lý đề xuất như thể đó là chính sách đã có.

## 5. Mô tả chuỗi tạo giá trị thay vì liệt kê lợi ích

Có thể dùng chuỗi:

```text
Thay đổi cụ thể
    -> hành vi hoặc năng lực thay đổi
    -> đầu ra khác đi
    -> kết quả đối với người sử dụng/quy trình
    -> giá trị cần kiểm chứng.
```

Ví dụ:

```text
Kiểm tra số nguyên dương trước chọn cấp
    -> phiếu không hợp lệ không đi vào định tuyến
    -> không tạo công việc duyệt từ dữ liệu tiền sai
    -> bớt xử lý và khắc phục công việc sai
    -> chất lượng quy trình tốt hơn, công sức làm lại có thể giảm.
```

Phần “có thể giảm” là giả thuyết giá trị. Muốn xác nhận phải đo công việc sai và công sức khắc phục tương ứng. Không được tự quy đổi tất cả thời gian chờ thành giờ lao động tiết kiệm.

### Tách đầu ra của dự án với kết quả sử dụng

| Cấp độ | Ví dụ | Chưa đủ để chứng minh điều gì? |
|---|---|---|
| Sản phẩm bàn giao | Một bộ quy tắc đã cấu hình, một thông báo nhập liệu, một bảng theo dõi | Chưa chứng minh được sử dụng đúng hoặc giảm lỗi |
| Thay đổi trong xử lý | Tiền không hợp lệ được chặn trước chọn cấp | Chưa chứng minh tổng công sức giảm |
| Kết quả nghiệp vụ | Giảm số công việc duyệt tạo trái điều kiện | Chưa chứng minh thời gian chờ của phiếu hợp lệ giảm |
| Giá trị đối với bên liên quan | Bớt làm lại, rõ căn cứ, tiếp tục xử lý đúng thẩm quyền | Cần dữ liệu và phạm vi đo để xác nhận mức độ |

“Có bảng theo dõi” là một đầu ra. Giá trị có thể đến từ việc phát hiện và xử lý sai lệch sớm hơn, nhưng chỉ khi có người nhận thông tin và một bước tiếp theo rõ ràng.

“Chọn cấp nhanh hơn” không đồng nghĩa người nhận bắt đầu sớm hơn. Nếu hàng chờ sau giao không đổi, sửa bảng quyết định có thể cải thiện độ đúng mà chưa làm giảm khoảng chờ đã chọn đo.

### Với mỗi lợi ích, chỉ rõ người nhận và điều kiện

Có thể ghi:

| Lợi ích dự kiến | Người/nhóm nhận | Cơ chế | Điều kiện cần kiểm tra |
|---|---|---|---|
| Bớt phiếu bị trả qua lại vì tiền sai | Người gửi và người tiếp nhận | Phản hồi trước khi tạo công việc | Thông báo hiểu được, có đủ dữ liệu sửa và không bị bỏ qua |
| Bớt giao sai cấp tại ngưỡng | Người nhận duyệt và nhóm theo dõi | Quy tắc 20 triệu được áp dụng nhất quán | Kênh vào, đơn vị và ánh xạ cấp đều đúng |
| Truy được nguyên nhân sai lệch | Nhóm vận hành, BA và người chịu trách nhiệm quy tắc | Liên kết dữ liệu, phiên bản, kết quả và tác động | Nhật ký đủ, đối soát được và có quyền truy cập phù hợp |
| Bớt công sức làm lại | Những nhóm thực sự phải sửa | Ngăn công việc sai thay vì sửa sau | Đo được công sức và không chuyển gánh nặng sang bước khác |

Không cộng tất cả lợi ích thành một con số tiền nếu chúng trùng nhau hoặc chưa có cách quy đổi. “Bớt công việc sai” và “bớt thời gian sửa công việc sai” có thể mô tả cùng một tác động ở hai cấp độ.

## 6. Ba hồ sơ phương án minh họa

Để mô tả cụ thể, phần này dùng **kiến trúc giả định**: có một màn hình nhập và một kênh nhận dữ liệu khác; sau tiếp nhận là thành phần kiểm tra/định tuyến và hệ thống công việc. Chưa khẳng định thành phần nào đang có lỗi hoặc có thể sửa.

### P0 — Giữ hiện trạng làm mốc so sánh

**Phạm vi:** tiếp tục cách vận hành đang quan sát, không thêm kiểm tra hay thay luồng. Việc khảo sát để mô tả hiện trạng là hoạt động khám phá dùng chung, không được giấu thành tính năng đã có của P0.

**Giả định cần kiểm tra:** dữ liệu quan sát phản ánh đúng hành vi thực tế; những loại phiếu và kênh được lấy mẫu có phạm vi đủ rõ để sử dụng làm đường cơ sở.

**Cách tạo hoặc duy trì giá trị:** tiếp tục sử dụng năng lực hiện có và tránh công sức chuyển đổi mới trong phạm vi không thay đổi. Đồng thời những lỗi, công sức làm lại và khoảng chờ hiện có có thể tiếp tục tồn tại.

**Giới hạn:** nếu đã có bằng chứng vi phạm R1–R4, P0 vẫn có ích để so sánh nhưng không đáp ứng những nghĩa vụ bị vi phạm. Công sức triển khai mới thấp không bù cho điều kiện bắt buộc.

**Bằng chứng cần có:** mô tả luồng thực tế, đầu ra, tác động, các mốc thời gian và dữ liệu chưa xác minh. Không gọi khoản chi vận hành hiện tại là 0 chỉ vì không có dự án mới.

### P1 — Phản hồi và kiểm tra sớm tại màn hình nhập

**Phạm vi thay đổi:** kiểm tra số tiền và hiển thị tình trạng chứng từ ở màn hình nhập; đưa phản hồi trước khi gửi vào luồng hiện có. Quy tắc chọn cấp cuối và tạo công việc vẫn nằm ở thành phần phía sau.

**Ngoài phạm vi thay đổi:** chưa sửa kênh nhận khác và chưa thay thành phần định tuyến. Đây là giới hạn phải công bố, không phải lý do để miễn quy tắc cho các phiếu từ kênh khác.

**Giả định then chốt:** phía sau đã thực hiện đúng R1–R4 hoặc có cơ chế tương đương được xác minh; dữ liệu đủ/thiếu chứng từ trên màn hình có nguồn đáng tin cậy; người nhập có thể hiểu và xử lý phản hồi.

**Chuỗi giá trị:** phản hồi sớm → người nhập phát hiện và sửa vấn đề trước khi gửi → giảm đầu vào cần làm lại từ màn hình → có thể giảm liên hệ và công sức sửa ở phía sau.

**Điều chưa thể hứa:** không có căn cứ nói P1 sẽ hết sai cấp trên mọi kênh hoặc giảm chờ sau giao việc. Nếu phía sau sai ngưỡng, P1 không tự sửa lỗi đó.

**Bằng chứng cần có:** thử nhiệm vụ nhập liệu, đối soát dữ liệu đi vào luồng, thử cả trường hợp bỏ qua màn hình và kiểm tra nghĩa vụ còn dựa vào phía sau. Nếu giả định phía sau đúng bị bác bỏ, phải mở rộng phương án hoặc kết hợp với thay đổi khác; P1 nguyên trạng chưa đủ.

### P2 — Thực hiện điều kiện và định tuyến tại điểm kiểm soát chung

**Phạm vi thay đổi:** thiết kế lại hoặc điều chỉnh điểm kiểm soát mà mọi kênh trong phạm vi phải đi qua trước tạo công việc. Tại đó kiểm tra tiền, xử lý tình trạng chứng từ rồi mới chọn cấp; ghi kết quả và liên kết với công việc thực tế.

**Ngoài phạm vi dự kiến:** chưa thay danh sách chứng từ, ngưỡng thẩm quyền hoặc chính sách phê duyệt; không tự thay nền tảng. Vẫn phải xác minh nguồn dữ liệu và tác động ở hệ thống công việc.

**Giả định then chốt:** có thể đưa mọi kênh cần bao phủ qua điểm kiểm soát; có thể ngăn chọn cấp khi điều kiện chưa đạt; nguồn chứng từ và các mốc theo dõi có thể tích hợp; trách nhiệm duy trì được phân định.

**Chuỗi giá trị:** một cơ chế thực thi điều kiện được áp dụng cho các kênh → đầu ra nhất quán theo R1–R4 → bớt công việc giao sai hoặc tạo trái điều kiện → có thể giảm làm lại và tăng khả năng truy nguyên.

**Giới hạn:** điểm dùng chung có thể tạo phụ thuộc mới; không mặc định nó đủ năng lực hoặc luôn sẵn có. Tác động lên thời gian chờ của người nhận còn phụ thuộc quy trình sau giao việc.

**Bằng chứng cần có:** kiểm kê điểm vào, thử điều kiện và ngưỡng, kiểm tra thứ tự, đối soát công việc, xác minh các mốc và tình huống tích hợp chưa rõ. Thiết kế điểm chung trên sơ đồ chưa chứng minh mọi kênh thực tế đi qua nó.

Ba hồ sơ cho thấy một lợi ích có thể phụ thuộc vào phần ngoài phạm vi được sửa. Phần phụ thuộc đó vẫn phải có căn cứ; không được dùng tên phương án để thay cho mô tả trách nhiệm và bằng chứng.

## 7. Nối phạm vi, giả định, giá trị và phép kiểm chứng

Một bảng liên kết giúp phát hiện lời hứa vượt phạm vi:

| Mục tiêu hoặc nghĩa vụ | Phần phương án cần có | Giả định dễ làm đứt liên kết | Bằng chứng cần thu |
|---|---|---|---|
| Không phân cấp từ tiền sai | Kiểm tra số nguyên dương trước chọn cấp | Có đường vào bỏ qua bước kiểm tra | Thử số âm, 0, phần lẻ trên các kênh và đối soát tác động |
| Thiếu chứng từ được trả trước chọn cấp | Có trạng thái đã xác minh và thứ tự điều phối đúng | Chỉ sửa phản hồi cuối, vẫn chọn cấp trước đó | Dấu vết cùng công việc đã tạo hoặc chưa tạo |
| Đúng cấp tại 20 triệu | Điều kiện ngưỡng và ánh xạ công việc chính xác | Đơn vị sai hoặc bộ tích hợp đổi cấp | Ca 19.999.999 / 20.000.000 / 20.000.001, đủ chứng từ |
| Giảm làm lại do lỗi nhập | Phản hồi có ích trước gửi và cơ chế ngăn lỗi | Người nhập không có dữ liệu để sửa hoặc làm lại ở kênh khác | Quan sát nhiệm vụ và số lượt sửa trong phạm vi |
| Đo được thời gian chờ | Liên kết mốc giao với mốc bắt đầu theo định danh | Thiếu mốc bị hiểu là chưa bắt đầu | Đối soát nguồn, trạng thái mở và bản ghi chưa rõ |
| Giảm khoảng chờ sau giao | Có cơ chế tác động đến điểm nghẽn sau giao hoặc bằng chứng phù hợp | Chỉ sửa thời gian chạy quyết định | Dữ liệu hàng chờ và cách người nhận bắt đầu, trước/sau có phạm vi rõ |

Không nhất thiết tất cả các phương án phải tạo cùng một loại lợi ích phụ. Nhưng mỗi phương án được xem là giải pháp đầy đủ phải đáp ứng nghĩa vụ bắt buộc của phạm vi đang quyết định.

### Chọn phép thử theo điểm chưa chắc

Có thể phân biệt:

- **Kiểm tra độ phù hợp:** phương án có thực hiện đúng quy tắc không?
- **Kiểm tra tính khả thi:** những phần tích hợp và ranh giới có hoạt động theo dự kiến không?
- **Kiểm tra giả thuyết giá trị:** thay đổi có tạo kết quả có ích như dự kiến không?
- **Kiểm tra tác động phụ:** có thêm thao tác, điểm chờ hoặc lỗi ở nhóm khác không?

Một bộ ca giả lập có thể hỗ trợ hai loại đầu. Muốn xác nhận công sức làm lại hoặc thời gian chờ vận hành, thường cần dữ liệu từ cách làm việc tương ứng, không chỉ đầu ra của một mô hình.

Bộ ca tối thiểu minh họa R1–R4:

| Số tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng ở số tiền; chưa chọn cấp |
| 0 | Đủ | Dừng ở số tiền; chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng ở số tiền không nguyên; chưa chọn cấp |
| 19.999.999 | Thiếu | Trả lại bổ sung trước khi chọn cấp |
| 25.000.000 | Thiếu | Trả lại bổ sung trước khi chọn cấp |

Với phiếu thiếu chứng từ, kết quả cuối “cần bổ sung” chưa đủ. Cần chứng minh không có bước chọn cấp hoặc công việc duyệt trước đó. Với số tiền không hợp lệ đi cùng thiếu chứng từ, R1 vẫn là bước kiểm tra đầu tiên.

Nếu dùng dữ liệu tự động, quy định rõ định dạng số và đơn vị. Ví dụ, số phần lẻ trong JSON dùng dấu chấm; không đưa dấu phân cách hàng nghìn vào giá trị số. Bảng trên là cách trình bày để đọc, không phải payload.

Không bổ sung một đáp án tùy ý cho dữ liệu chưa có hợp đồng. Hãy ghi phần còn cần làm rõ, rồi xác nhận quy tắc trước khi dùng làm tiêu chí nghiệm thu.

## 8. Đo giá trị bằng chỉ số có phạm vi phù hợp

Mỗi chỉ số nên nêu đối tượng, tập quan sát, mốc thời gian, nguồn và dữ liệu chưa đủ. Cách đo phải phù hợp với chuỗi tạo giá trị.

### 8.1. Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có số tiền nguyên dương, đủ chứng từ,
  đã xác minh được cấp thực tế giao lần đầu.

Tử số:
  Phiếu trong mẫu số có cấp giao lần đầu
  khác cấp theo R3 hoặc R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Một lần sửa sau đó không xóa lỗi ban đầu. Nếu có phiếu đủ điều kiện nhưng chưa xác minh được cấp, phải báo số lượng chưa rõ để người đọc biết phạm vi của tỷ lệ.

Theo dõi riêng phiếu số tiền không hợp lệ hoặc thiếu chứng từ nhưng đã bị chọn cấp. Chúng không thuộc mẫu số trên, nhưng vẫn là vi phạm không được bỏ qua.

Không báo 0% khi chưa có mẫu số đủ điều kiện. Không dùng tỷ lệ của một mẫu chọn riêng ca đáng nghi như tỷ lệ của toàn bộ quy trình.

### 8.2. Thời gian chờ

Định nghĩa giả lập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = thời điểm người nhận lần đầu bắt đầu
    - thời điểm giao lần đầu.
```

Báo riêng:

- Khoảng chờ đã có đủ hai mốc.
- Tuổi chờ đang mở của phiếu được xác nhận chưa bắt đầu tại mốc chốt.
- Phiếu chưa xác minh được mốc hoặc trạng thái bắt đầu.
- Dữ liệu thời gian mâu thuẫn cần đối soát.

Thiếu mốc bắt đầu không có nghĩa đã bắt đầu ngay với thời gian chờ 0. Cũng chưa đủ để khẳng định phiếu còn đang chờ.

Chờ ở người nhận sai cấp khác với chờ đến người có đúng thẩm quyền. Muốn đo chỉ số thứ hai phải có đủ mốc liên quan đến việc sửa cấp và bắt đầu ở cấp đúng.

Chưa có SLA hoặc mục tiêu giảm được xác nhận trong bài. Vì vậy số liệu mô tả không tự chứng minh đạt SLA hoặc lợi ích đã đủ lớn.

### 8.3. Công sức và tác động phụ

Nếu chuỗi giá trị hứa giảm công sức làm lại, cần đo hoạt động làm lại: ai làm, bao lâu, vì lý do gì và trên phạm vi nào. Không coi 30 phút phiếu nằm trong hàng đợi là 30 phút lao động tiết kiệm.

Một thay đổi có thể giảm lỗi nhưng tăng công sức nhập hoặc xác minh. Đo cả phần tăng và phần giảm, tránh chỉ tính phần thuận lợi. Các ước lượng trong khám phá cần được ghi là dự kiến, không phải kết quả đã đạt.

Khi so trước và sau, cần xem số lượng, loại phiếu, kênh và mức đầy đủ dữ liệu có khác không. Hai số trung bình khác nhau chưa chứng minh thay đổi là nguyên nhân.

## 9. Hai ví dụ độc lập về phạm vi và lời hứa giá trị

### 9.1. Hoàn tiền: lời hứa “không hoàn trùng” phải bao phủ tác động

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Nếu hai yêu cầu được thực hiện đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng; giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không cộng bản gửi lại thành một lần hoàn mới để ra 700.000 đồng.

Một phương án chỉ đổi phản hồi hiển thị có thể giảm sự nhầm lẫn của người dùng. Muốn hứa “không tạo khoản hoàn trùng”, phạm vi phải chỉ rõ nơi nhận diện cùng yêu cầu, nơi tạo bút toán và cách đối soát. Một phản hồi báo “đã nhận trước đó” chưa chứng minh không có bút toán lặp.

Khóa nhận diện yêu cầu và cách giữ khóa khi gửi lại cần được hợp đồng thực tế xác định. Không dùng riêng số tiền làm khóa vì hai yêu cầu khác nhau có thể cùng số tiền. Không tự tạo một chính sách hoàn tiền hoặc quyền hủy/bù giao dịch.

### 9.2. API giao hàng: xử lý thông điệp không đồng nghĩa đủ trạng thái nghiệp vụ

Dữ kiện độc lập: sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Một phương án có thể bao phủ việc nhận diện trùng bằng cặp khóa đó nhưng chưa bao phủ đối soát sự kiện thiếu. Khi ấy không được mô tả lợi ích là “trạng thái giao hàng luôn đầy đủ và đúng”.

Phải tách giả định về thứ tự nghiệp vụ, nguồn đối soát và dữ liệu chưa rõ. Không mặc định bản nhận sau cùng là sự kiện nghiệp vụ mới nhất; thiếu bản ghi cũng chưa chứng minh hoạt động chưa xảy ra.

Chưa có hợp đồng chuyển trạng thái, thời hạn chờ hoặc chính sách giao hàng được cung cấp. Ghi những nội dung đó là điểm cần xác nhận, không tự điền để hồ sơ phương án trông hoàn chỉnh.

Hai ví dụ này độc lập với duyệt phiếu. Không cộng số giao dịch hoặc sự kiện của chúng vào mẫu số sai cấp hay thời gian chờ của quy trình duyệt.

## 10. Thực hành: sửa một hồ sơ phương án đang hứa quá phạm vi

### 10.1. Dữ liệu hiện trạng giả lập

Tiếp tục dùng kiến trúc giả định gồm màn hình nhập và một kênh API. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00. Các lượt độc lập.

| Phiếu | Kênh | Số tiền, đồng | Chứng từ | Hành vi quan sát | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---|---:|---|---|---|---|
| D01 | Màn hình | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:12 |
| D02 | API | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| D03 | Màn hình | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:34 |
| D04 | API | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| D05 | Màn hình | 19.000.000 | Đủ | Giao trưởng bộ phận; mốc bắt đầu chưa xác minh | 09:30 | Chưa biết |
| D06 | Màn hình | 25.000.000 | Thiếu | Chọn giám đốc và tạo công việc, sau đó mới trả lại bổ sung | — | — |
| D07 | API | 0 | Thiếu | Kiểm tra chứng từ trước rồi trả lại; chưa chọn cấp | — | — |
| D08 | Màn hình | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng bổ sung:

- Số tiền, trạng thái chứng từ và cấp thực tế được giao của các lượt đã được xác minh như bảng.
- Với D01–D05, dấu vết xác nhận kiểm tra tiền và chứng từ trước chọn cấp. Sai cấp ở D02 không phải một trạng thái chưa rõ.
- Chưa có thời điểm người nhận ở cấp đúng bắt đầu sau khi sửa D02; chưa có mốc phê duyệt cuối.
- Dấu gạch ở D06–D08 không có nghĩa khoảng chờ bằng 0. Ba phiếu này không thuộc tập đủ điều kiện của chỉ số chờ đang xét.
- Dữ liệu không cung cấp công sức thao tác, tổng khối lượng theo kỳ hoặc SLA.
- Đây là bằng chứng giả lập để thực hành, không phải kết quả thực thi trên hệ thống thật.

### 10.2. Hai bản mô tả cần chỉnh

**Bản A — mô tả P1:**

> Sửa màn hình để kiểm tra số tiền và hiện thông báo chứng từ. Phạm vi là màn hình; API và phần định tuyến không thay đổi. Giả định người dùng sẽ làm đúng. Phương án giúp hết sai cấp trên mọi kênh và giảm thời gian chờ của toàn bộ phiếu.

**Bản B — mô tả P2:**

> Đưa các kênh qua điểm kiểm soát chung và ghi thêm nhật ký. Giả định hệ thống hiện tại làm được. Khi có nhật ký, phương án sẽ tạo giá trị vì mọi người theo dõi tốt hơn.

Cả hai bản đều là nội dung cố ý viết thiếu cho bài tập, chưa phải phương án được chấp nhận.

### 10.3. Nhiệm vụ

1. Xác định phần nào của hai bản chưa đủ cụ thể hoặc vượt phạm vi.
2. Viết lại phạm vi thay đổi, phần không thay đổi và kết quả cần chứng minh cho P1, P2.
3. Tạo ít nhất ba giả định có cách kiểm chứng; chỉ ra giả định nào cần kiểm tra sớm nhất.
4. Viết một chuỗi tạo giá trị cho từng phương án và một tác động phụ cần quan sát.
5. Dùng dữ liệu D01–D08 để lập đường cơ sở: sai cấp lần đầu, thời gian chờ đã hoàn tất, hồ sơ đang mở và dữ liệu chưa rõ.
6. Phân biệt kết luận đã có căn cứ với lời hứa cần kiểm chứng trước khi chọn triển khai.

### 10.4. Tự đối chiếu: chỗ vượt phạm vi

Bản A chỉ thay màn hình nhưng hứa kết quả trên mọi kênh. D02 và D07 đi qua API; chưa có cơ chế trong P1 xử lý hai trường hợp này. Giả định “người dùng làm đúng” cũng không giải thích cách ngăn lỗi định tuyến phía sau.

D06 và D08 cho thấy đã có sai lệch trong cách áp dụng điều kiện ở luồng hiện tại. Vì vậy, không thể mặc nhiên dựa vào giả định phía sau đã đúng R1–R4. P1 có thể là một phần hỗ trợ phản hồi sớm, nhưng chưa đủ để coi là giải pháp đầy đủ cho toàn bộ nhu cầu.

Bản A chưa có cơ chế làm người nhận bắt đầu sớm hơn sau giao việc. Lời hứa giảm chờ toàn bộ phiếu vượt bằng chứng. Cần tách việc sửa lỗi nhập, ngăn công việc sai và thay đổi hàng chờ.

Bản B chưa chỉ ra điểm kiểm soát ở đâu, kênh có thể đi vòng không, nguồn chứng từ là gì hoặc nhật ký nào cần có. “Theo dõi tốt hơn” chưa nêu người nhận, hành động tiếp theo và kết quả có ích.

Nhật ký chỉ hỗ trợ giá trị khi có thể liên kết đầu vào, phiên bản, kết quả và công việc; có người thực sự dùng bằng chứng để xác minh hoặc khắc phục. Nó không tự sửa điều kiện ngưỡng hay bảo đảm quy tắc được áp dụng.

### 10.5. Tự đối chiếu: hồ sơ phương án và giả định

Một cách viết lại P1:

> Phương án sửa màn hình nhập để phản hồi số tiền không nguyên dương và hiển thị tình trạng chứng từ có nguồn đã xác minh trước khi gửi. Phạm vi thử là người nhập qua màn hình, chưa bao phủ API hoặc sửa lỗi định tuyến phía sau. Kỳ vọng ban đầu là giảm đầu vào cần sửa từ màn hình, cần kiểm chứng bằng quan sát nhiệm vụ và số lượt làm lại. Để đáp ứng toàn bộ R1–R4, phải bổ sung hoặc xác minh cơ chế kiểm soát phía sau cho mọi kênh; dữ liệu hiện trạng đang cho thấy cơ chế đó có sai lệch.

Một cách viết lại P2:

> Phương án thiết kế điểm kiểm soát chung trước tạo công việc cho màn hình và API trong phạm vi giả định. Điểm này kiểm tra số tiền nguyên dương trước, trả phiếu thiếu chứng từ trước khi chọn cấp, rồi áp dụng ngưỡng 20 triệu cho phiếu đủ điều kiện. Kết quả cần chứng minh gồm đúng quyết định, đúng công việc thực tế và bằng chứng phục vụ đo lường. Chưa coi khả năng đưa mọi kênh qua điểm này hoặc chất lượng dữ liệu nguồn là đã được xác minh.

Ví dụ sổ giả định:

| Mã | Phương án | Giả định | Cách kiểm chứng | Hệ quả nếu không đúng |
|---|---|---|---|---|
| A01 | P1 | Người nhập có đủ thông tin để sửa vấn đề được báo | Quan sát nhiệm vụ với dữ liệu phù hợp; ghi điểm không thể tự giải quyết | Cần đổi nội dung phản hồi hoặc cơ chế nhận hỗ trợ |
| A02 | P1, P2 | Nguồn có thể cung cấp trạng thái đủ/thiếu đáng tin cậy trước chọn cấp | Đối soát nguồn, thời điểm và trạng thái; xác định trường hợp chưa biết | Chưa thể áp dụng điều kiện như dự kiến; cần thiết kế lại phần phụ thuộc |
| A03 | P2 | Màn hình và API đều có thể bắt buộc đi qua điểm kiểm soát | Kiểm kê luồng và thử các đường vào trong môi trường phù hợp | Phải mở rộng hoặc đổi cấu trúc phương án |
| A04 | P2 | Có thể ngăn chọn cấp và tạo công việc khi điều kiện chưa đạt | Thử số tiền sai, thiếu chứng từ; xem kết quả và tác động | Phương án chưa đáp ứng R1/R2 |
| A05 | Cả hai | Có thể liên kết mốc giao và bắt đầu theo phiếu/lần giao | Đối soát định danh, nguồn thời gian và dữ liệu thiếu | Chưa đủ căn cứ đo chờ theo định nghĩa đã chọn |

A02–A04 là những giả định có thể ảnh hưởng trực tiếp đến khả năng đáp ứng quy tắc của P2 nên cần ưu tiên trước các phần làm đẹp hay mô tả lợi ích định lượng. Thứ tự cụ thể phụ thuộc thông tin và khả năng thử của dự án; không có một lịch cố định được cung cấp.

Một chuỗi giá trị cho P1:

```text
Phản hồi rõ trước gửi trên màn hình
    -> người nhập nhận biết vấn đề sớm
    -> có thể giảm lượt gửi cần sửa từ kênh này
    -> có thể bớt liên hệ và công sức làm lại.
```

Cần quan sát tác động phụ: thời gian nhập có tăng, người gửi có bị kẹt khi không thể xác minh chứng từ hay chuyển sang kênh khác không.

Một chuỗi giá trị cho P2:

```text
Điều kiện và ngưỡng được thực thi trước tạo công việc
trên các kênh đã bao phủ
    -> giảm công việc tạo trái điều kiện hoặc sai cấp
    -> bớt xử lý và khắc phục ở nơi nhận
    -> tăng độ đúng và có thể giảm công sức làm lại.
```

Cần quan sát tác động phụ: thêm điểm phụ thuộc, độ sẵn sàng của nguồn dữ liệu, thời gian tiếp nhận và công sức xử lý tình huống chưa đủ căn cứ. Không đặt SLA hoặc đáp án tự động cho các tình huống chưa được quy định.

### 10.6. Tự đối chiếu: đường cơ sở

D02 sai cấp lần đầu: đủ chứng từ, đúng 20 triệu nhưng giao trưởng bộ phận. D06 vi phạm thứ tự của R2. D07 không kiểm tra số tiền trước theo R1. D08 bị chọn cấp dù tiền có phần lẻ, không hợp lệ theo R1.

Tập đủ điều kiện và đã xác minh được cấp lần đầu gồm D01–D05: 5 phiếu. Trong tập có D02 sai cấp.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

Không gọi bốn sai lệch D02, D06, D07, D08 là bốn phiếu sai cấp trong mẫu số này. Ba phiếu sau thuộc nhóm điều kiện hoặc thứ tự cần báo riêng.

Ba khoảng chờ đã hoàn tất:

```text
D01: 09:12 - 09:00 = 12 phút.
D02: 09:23 - 09:05 = 18 phút.
D03: 09:34 - 09:10 = 24 phút.

Trung bình = (12 + 18 + 24) / 3
           = 18 phút.
```

D04 có tuổi chờ đang mở được xác nhận là `10:00 - 09:20 = 40 phút`. Báo riêng; chưa phải khoảng chờ hoàn tất.

D05 chưa xác minh được mốc bắt đầu. Không gán 0 hoặc khẳng định đang chờ 30 phút. D05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã được xác minh.

Khoảng chờ 18 phút của D02 thuộc người nhận lần đầu, không phải thời gian đến người có đúng thẩm quyền. Chưa đủ dữ liệu để tính chỉ số thứ hai, thời gian phê duyệt cuối hay tuân thủ SLA.

Đây là đường cơ sở của bộ dữ liệu học tập. Nó chưa cho biết P1 hoặc P2 sẽ cải thiện bao nhiêu; hai phương án còn cần kiểm chứng.

## 11. Lưu hồ sơ phương án để tiếp tục ra quyết định

Một mẫu dùng lại:

```text
Mã và tên phương án:
Nhu cầu cùng quy tắc bắt buộc:
Người/nhóm được phục vụ:

Phạm vi thay đổi:
Điểm bắt đầu và kết quả kết thúc:
Kênh, dữ liệu và thành phần được bao phủ:
Phần không thay đổi nhưng còn phụ thuộc:
Ngoài phạm vi và hệ quả:
Phần chưa quyết định:

Cơ chế xử lý và trách nhiệm:
Giả định then chốt:
Bằng chứng đã có và giới hạn:
Câu hỏi cần làm rõ:

Chuỗi tạo giá trị:
Người nhận lợi ích:
Chỉ số, tập quan sát và nguồn:
Tác động phụ cần đo:
Công sức/chi phí đã biết và phần chưa có căn cứ:

Phép kiểm chứng tiếp theo:
Điều kiện tiếp tục, sửa phạm vi hoặc loại phương án:
Trách nhiệm và mốc cần dự án chốt:
Phiên bản hồ sơ và lý do cập nhật:
```

Khi giả định bị bác bỏ, cập nhật cả phạm vi và lời hứa giá trị. Nếu phát hiện P1 cần thêm kiểm soát phía sau, không giữ nguyên ước lượng cũ rồi âm thầm thêm phần việc. Nếu P2 không bao phủ được một kênh, không tiếp tục trình bày lợi ích như thể mọi phiếu đã nằm trong phạm vi.

Mỗi hồ sơ cần đủ rõ để người khác truy được từ kết quả mong muốn đến thay đổi, điều kiện và bằng chứng. Khi đó việc chọn phương án dựa trên một lập luận có thể kiểm tra, đồng thời tạo sẵn căn cứ để nghiệm thu và đánh giá giá trị sau thay đổi.
