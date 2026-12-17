# Gán số hợp đồng và giấy chứng nhận cho đúng đối tượng

> Một số hợp đồng đúng định dạng vẫn có thể dẫn tới sai người, sai tài sản hoặc sai kỳ bảo hiểm nếu mối liên kết phía sau nó bị gán nhầm. Cần chứng minh được mỗi số nhận diện điều gì, thuộc doanh nghiệp nào, gắn với phiên bản nào và được phép xuất hiện trên tài liệu của ai; việc có số hoặc có tệp giấy chứng nhận không tự chứng minh bảo hiểm đã có hiệu lực.

## Mục tiêu học tập

- Phân biệt số hợp đồng, mã hợp đồng nội bộ, số giấy chứng nhận, mã tham gia và mã bản tài liệu.
- Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và đối tượng tài sản trước khi gán số.
- Đặc tả được quan hệ một hợp đồng với nhiều người, nhiều đối tượng hoặc nhiều giấy chứng nhận mà không tạo thêm quyền lợi ngoài thỏa thuận.
- Thiết kế kiểm tra đối chiếu giữa danh sách đã duyệt, sổ cấp số, dữ liệu hợp đồng và bản tài liệu được phát hành.
- Phân biệt cấp mới, cấp lại bản sao, sửa tài liệu, thay đổi tham gia và tái tục; bảo toàn lịch sử của các số đã sử dụng.
- Xử lý bổ sung, trùng yêu cầu, cấp một phần và kết quả trả muộn mà không đổi chủ của một số đã phát hành.
- Nối việc tra cứu số với phiên bản có hiệu lực tại ngày sự kiện và đúng sổ theo dõi hạn mức khi giải quyết quyền lợi.

## 1. Phạm vi: một định danh nghiệp vụ, không chỉ một chuỗi ký tự

Bài học tập trung vào thời điểm bộ phận phát hành biến một phương án đã đủ điều kiện thành các bản ghi và chứng từ có thể sử dụng. Công việc của BA không dừng ở câu hỏi “số hợp đồng gồm bao nhiêu ký tự”, mà phải trả lời:

1. Số này nhận diện **hợp đồng, kỳ tham gia, thành viên, giấy chứng nhận hay một bản tài liệu**?
2. Khi nhập số vào hệ thống, cần tìm đến đúng đối tượng nào trước khi hiển thị dữ liệu?
3. Một lần gửi lại có cần số mới không? Nếu cần, điều gì thực sự đã thay đổi?
4. Khi giấy chứng nhận có sai sót, phải giữ lại quan hệ cũ nào để truy nguyên?
5. Một số mới có làm thay đổi thời điểm được bảo vệ hoặc số tiền còn được chi trả không?

Không áp đặt một mẫu đánh số cho mọi doanh nghiệp. Cũng không mặc định một hợp đồng luôn chỉ có một người được bảo hiểm, hay mỗi tệp PDF tương ứng với một hợp đồng độc lập.

### 1.1 Căn cứ và giới hạn áp dụng

Điều 17–18 của Luật Kinh doanh bảo hiểm, đọc theo Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, giúp phân biệt nội dung hợp đồng với hình thức chứng minh việc giao kết. Điều 42 đặt bối cảnh một hợp đồng bảo hiểm nhóm có nhiều người tham gia. Từ đó, BA cần đối chiếu quan hệ giữa các chủ thể, đối tượng, quyền lợi và thời hạn, không suy quyền lợi chỉ từ một số in trên giấy. Các điều này không quy định một thuật toán cấp số dùng chung cho mọi sản phẩm. [Văn bản hợp nhất trên Cổng Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Một ví dụ sản phẩm riêng: Điều 8 khoản 3 trong bản quy tắc bảo hiểm tai nạn con người do Bảo Minh công bố trên website nêu danh sách người được bảo hiểm của hợp đồng nhóm và việc cấp giấy chứng nhận cho từng cá nhân khi có yêu cầu. Đây là tài liệu sản phẩm lịch sử ban hành năm 2014, chỉ dùng để thấy quan hệ hợp đồng–danh sách–chứng nhận có thể khác quan hệ một-một; không dùng toàn bộ điều kiện cũ làm quy tắc hiện hành. [Bản quy tắc, trang PDF 7](https://baominh.com.vn/uploads/source/File%20t%C3%A0i%20li%E1%BB%87u/con%20nguoi/tu%20nguyen/Quy-tac-BHTNCN-1.pdf#page=7).

Trang giới thiệu PRUOnline của Prudential mô tả việc quản lý nhiều hợp đồng trong một tài khoản khách hàng. Ví dụ này cho thấy tài khoản truy cập và hợp đồng là những lớp khác nhau; không suy ra quy tắc cấp số hoặc quyền truy cập của mọi chủ thể ở mọi doanh nghiệp. [Quản lý hợp đồng với PRUOnline](https://www.prudential.com.vn/vi/cham-soc-khach-hang/quan-ly-hop-dong-truc-tuyen-pruonline/).

Toàn bộ tên, mã, bảng quyền, ngưỡng và sản phẩm trong các ví dụ tiếp theo đều **giả lập để học phân tích nghiệp vụ**. Cách cấp số, điều kiện phát hành, thủ tục sửa sai và hiệu lực thực tế phải được xác nhận bằng hồ sơ sản phẩm, thỏa thuận và thẩm quyền áp dụng.

## 2. Sáu lớp định danh dễ bị gộp nhầm

| Lớp | Nhận diện điều gì? | Ví dụ giả lập | Không được suy ra |
|---|---|---|---|
| Mã yêu cầu tham gia | Một hồ sơ hoặc ý định mua trước khi phát hành | APP-108 | Đã tồn tại hợp đồng hoặc đã được bảo vệ |
| Mã hợp đồng nội bộ | Một thực thể hợp đồng trong hệ thống nguồn | POL-108 | Là chuỗi khách hàng nhìn thấy hoặc tự thay đổi khi đổi định dạng số |
| Số hợp đồng công bố | Số nghiệp vụ dùng trên chứng từ, tra cứu và trao đổi | GQ-2027-00108 | Duy nhất trên toàn thị trường, hoặc chứa đầy đủ thông tin hiệu lực |
| Mã tham gia/đối tượng | Một quan hệ tham gia hoặc đối tượng trong hợp đồng | COV-108-03 | Tương đương mã khách hàng; một người có thể có nhiều quan hệ tham gia |
| Mã và số giấy chứng nhận | Một chứng nhận trong phạm vi sản phẩm đã xác định | CERT-108-03 / GX-2027-0108-03 | Một hợp đồng mới, một hạn mức mới hoặc một người mới |
| Mã bản tài liệu | Một lần biểu diễn nội dung đã chốt của chứng từ | DOC-108-03/v1 | Một lần cấp mới quyền bảo hiểm mỗi khi tải hoặc in |

Các mã nội bộ trong bài là nhãn nghiệp vụ, không phải đề xuất bắt buộc về cơ sở dữ liệu. Dự án có thể dùng cách lưu khác nhưng vẫn phải chứng minh được các quan hệ trên.

### 2.1 Có thể trùng chuỗi hiển thị nhưng không trùng đối tượng nhận diện

Hai doanh nghiệp khác nhau đều có thể dùng chuỗi `000108`. Khi tích hợp, chỉ lưu chuỗi đó mà bỏ doanh nghiệp phát hành sẽ làm kết quả tra cứu mơ hồ.

Trong một doanh nghiệp, số có thể duy nhất toàn hệ thống hoặc chỉ duy nhất trong một miền số đã được phê duyệt. BA phải xác nhận miền đó, ví dụ doanh nghiệp phát hành + dòng số + năm cấp. Không tự thêm mã chi nhánh vào khóa nhận diện nếu quy tắc thực tế cấp số tập trung; cũng không bỏ mã miền khi các hệ thống cũ cho phép trùng chuỗi.

Số giấy chứng nhận có thể chỉ duy nhất **trong một hợp đồng**. Khi đó tra cứu bằng số giấy chứng nhận phải kèm số hợp đồng hoặc một mã tham chiếu đủ phân biệt. Nếu muốn cho phép nhập một số đơn lẻ, phải có cách phân giải được kiểm chứng hoặc trả về yêu cầu bổ sung thông tin, không tự chọn bản đầu tiên.

### 2.2 Không lấy thông tin cá nhân làm cơ chế “đảm bảo duy nhất”

Ghép số giấy tờ định danh, ngày sinh hoặc số điện thoại vào số hợp đồng có thể làm lộ dữ liệu và không giải quyết được việc thay giấy tờ hay dùng chung liên hệ. Tên người càng không phải định danh ổn định.

Thiết kế số công bố nên cân nhắc khả năng đọc, trao đổi và xác minh, nhưng quyền xem thông tin phải được kiểm tra riêng. Người biết số không vì thế có quyền xem bộ hợp đồng, thông tin sức khỏe hoặc danh sách cả nhóm.

## 3. Đúng chủ thể trước, đúng số sau

### 3.1 Vai trò trong hợp đồng không phải thuộc tính vĩnh viễn của khách hàng

Một người có thể là bên mua trong hợp đồng A, người được bảo hiểm trong hợp đồng B và người thụ hưởng của một quyền lợi thuộc hợp đồng C. Không được lấy vai trò ở lần tra cứu trước để gán vào lần phát hành sau.

| Thành phần cần xác định | Câu hỏi đối chiếu | Hậu quả khi gán sai |
|---|---|---|
| Bên mua bảo hiểm | Ai giao kết theo tư cách đã xác nhận? | Số hợp đồng xuất hiện trong hồ sơ của người không phải bên mua |
| Người được bảo hiểm | Rủi ro liên quan đến ai theo đúng quyền lợi? | Giấy chứng nhận cho A nhưng gắn số tham gia của B |
| Người thụ hưởng | Chỉ định áp dụng cho quyền lợi nào, của người nào, ở phiên bản nào? | Gửi hoặc gán quyền nhận tiền theo một quan hệ không phù hợp |
| Người đại diện/người nộp | Người này có quyền thực hiện hành động gì? | Nhân viên hành chính bị tạo thành người được bảo hiểm hoặc có quyền xem quá mức |
| Đối tượng tài sản | Tài sản, địa điểm, phần quyền lợi hay trách nhiệm nào được nhận? | Số của xe này xuất trên giấy của xe khác |
| Người nhận tài liệu | Ai được nhận bản nào qua kênh nào? | Phát hành đúng nhưng giao sai người, tạo sự cố dữ liệu |

Thông tin liên hệ giống nhau chỉ là một dữ kiện hỗ trợ. Không gộp hai người do cùng số điện thoại, không tách một người thành hai chỉ vì vừa đổi giấy tờ.

### 3.2 Bảo hiểm nhóm: công ty mua không đồng nghĩa công ty là mọi người được bảo hiểm

Một hợp đồng nhóm có thể gắn với một tổ chức mua và nhiều quan hệ tham gia. Nếu sản phẩm cấp giấy chứng nhận theo từng người, mỗi giấy phải liên kết với đúng dòng tham gia đã duyệt, không liên kết theo vị trí dòng của tệp tải lên.

Thành viên có thể có người phụ thuộc. Mã nhân viên của người lao động không tự nhận diện người phụ thuộc; cần quan hệ phụ thuộc, danh tính riêng và điều kiện tham gia riêng. Quan hệ gia đình không chứng minh tự động được bảo vệ từ ngày người lao động bắt đầu tham gia.

Nhân sự phụ trách nhận danh sách của doanh nghiệp không tự là bên thụ hưởng. Quyền nhận báo cáo quản trị nhóm cũng không tự bao gồm quyền nhận toàn bộ thông tin riêng của từng thành viên.

### 3.3 Tài sản: một địa chỉ không phải một đối tượng duy nhất

Hai xe cùng chủ, hai kho cùng khu công nghiệp hoặc nhiều hạng mục tại một địa điểm vẫn có thể cần định danh riêng. Ngược lại, một chiếc xe đổi biển số không nhất thiết trở thành một tài sản mới. BA cần xác định bằng chứng nối định danh cũ–mới và thủ tục được phép.

Với tài sản, mô tả tối thiểu phải phù hợp loại đối tượng: mã tài sản đã xác minh, thông tin nhận diện phù hợp, địa điểm hoặc phạm vi sử dụng nếu có ý nghĩa và quyền lợi gắn với nó. Không dùng trường “người được bảo hiểm” để thay toàn bộ danh mục tài sản.

## 4. Xác định quan hệ hợp đồng–chứng nhận theo sản phẩm

Trước khi thiết kế màn hình cấp số, cần lập bảng quan hệ đầu ra.

| Mô hình giả lập | Hợp đồng | Giấy chứng nhận/tài liệu | Điểm phải làm rõ |
|---|---|---|---|
| Cá nhân, một người được bảo hiểm | Một hợp đồng | Một bộ chứng từ, có thể nhiều tệp | Tệp bổ trợ không tạo thêm hợp đồng |
| Gia đình có nhiều người tham gia | Một hợp đồng | Theo hộ hoặc từng người tùy sản phẩm | Mỗi quyền lợi vẫn gắn đúng người và thời gian |
| Nhóm người lao động | Một hợp đồng nhóm | Có thể chứng nhận theo từng thành viên | Quan hệ với danh sách tham gia đã duyệt |
| Đội xe | Một hợp đồng hoặc nhiều hợp đồng theo cấu hình sản phẩm | Chứng nhận theo xe hoặc cấu trúc khác | Không suy “một xe = một hợp đồng” khi chưa xác nhận |
| Tài sản nhiều địa điểm | Một hợp đồng và bảng kê | Chứng nhận hoặc lịch biểu theo phạm vi thỏa thuận | Giới hạn chung và giới hạn từng địa điểm không bị nhân lên |
| Tái tục | Theo quy tắc sản phẩm và hệ thống | Số mới hoặc giữ số với kỳ mới | Kỳ quyền lợi và lịch sử phải phân biệt được dù giữ chuỗi số |

Đây là **các khả năng để hỏi và kiểm chứng**, không phải mô tả sản phẩm thực của một doanh nghiệp.

Một tài liệu tổng hợp có thể chứa nhiều người. Một người cũng có thể xuất hiện trong nhiều hợp đồng hợp lệ. Do đó, phát hiện trùng phải so đúng **ý định, hợp đồng, kỳ và phạm vi tham gia**, không chặn mọi lần xuất hiện của cùng một người.

### 4.1 Ba bảng đối chiếu BA cần chốt

1. **Bảng phạm vi:** mỗi hợp đồng/kỳ gồm những người hoặc đối tượng nào, quyền lợi nào, ngày nào.
2. **Bảng nhận diện:** mỗi thực thể được dùng mã nội bộ và số công bố nào, trong miền nào.
3. **Bảng tài liệu:** bản nào biểu diễn phạm vi nào, dùng mẫu và nội dung phiên bản nào, được giao cho ai.

Không thay bảng phạm vi bằng danh sách tên tệp. Một tệp có tên đúng vẫn có thể chứa sai số hoặc sai đối tượng bên trong.

## 5. Vòng đời của số và vòng đời của bảo hiểm phải tách riêng

### 5.1 Trạng thái cấp số

| Trạng thái minh họa | Ý nghĩa nghiệp vụ | Hành động được phép theo quy tắc case |
|---|---|---|
| Chưa cấp | Chưa có số giữ hoặc số chính thức | Kiểm tra điều kiện và yêu cầu cấp |
| Đã giữ | Một số được dành cho đúng yêu cầu và phạm vi | Tiếp tục xử lý hoặc giải phóng/đánh dấu bỏ theo chính sách |
| Đã gán và ghi nhận | Đã chốt quan hệ số–thực thể trong sổ nguồn | Trả lại cùng kết quả khi gửi lại đúng thao tác |
| Đã dùng trên chứng từ | Số xuất hiện trong bản tài liệu đã được phát hành | Không chuyển sang một chủ thể khác bằng sửa trực tiếp |
| Bị đánh dấu không sử dụng | Số đã giữ nhưng không hoàn thành theo quy tắc | Giữ lý do và lịch sử; cách tái sử dụng nếu có phải được phê duyệt |
| Được thay thế/đính chính | Có quan hệ sửa sai hoặc thay chứng từ hợp lệ | Tìm được bản cũ và bản đang áp dụng, không xóa dấu vết |

Các nhãn trên là đề xuất đặc tả. Không dùng chúng để suy “hợp đồng đã có hiệu lực”, “khách hàng đã nhận” hoặc “đã chấm dứt”.

**Ví dụ:** một số được giữ lúc 09:00, hợp đồng được ghi lúc 10:00, giấy chứng nhận được tạo lúc 10:15, ngày bảo hiểm bắt đầu là 01/01 năm sau. Bốn thời điểm này có ý nghĩa khác nhau. Tự đổi ngày bắt đầu thành 10:15 chỉ vì lúc đó tệp được sinh là sai.

### 5.2 Khoảng trống dãy số không tự là thất thoát hợp đồng

Nếu số đã giữ cho hồ sơ không đạt bước cuối, có thể xuất hiện khoảng trống. Cần báo cáo số bị bỏ, lý do, tác nhân và thời điểm, thay vì tự tái sử dụng để làm dãy “đẹp”.

Bài không quy định mọi sản phẩm bắt buộc cấm tái sử dụng mọi số đã giữ. Cần xác nhận chính sách. Tuy nhiên, **một số đã xuất hiện trên chứng từ phát hành cho đối tượng A không được âm thầm đổi chủ thành B**. Nếu quy trình sửa sai yêu cầu thay số, quan hệ cũ–mới và lý do phải được lưu, không để cùng một số cũ kể hai lịch sử mâu thuẫn.

### 5.3 Đừng đồng nhất cấp lại với tham gia mới

- Tải lại đúng tài liệu đã phát hành: trả lại tài liệu có thể xác minh, không tạo bảo vệ mới.
- In thêm bản sao: theo quy tắc bản sao và quyền nhận, không mặc định cấp số hợp đồng mới.
- Sửa lỗi trình bày: phân loại phạm vi sửa, phê duyệt và quan hệ phiên bản; không tự thay quyền lợi.
- Thêm người hoặc thêm tài sản: tạo hoặc cập nhật quan hệ tham gia theo thủ tục, không chỉ chèn tên vào tệp.
- Tái tục: xác định kỳ và điều kiện mới; giữ số hay đổi số không quyết định tính liên tục quyền lợi.

## 6. Bộ dữ liệu để chứng minh việc gán đúng

Không bắt buộc BA quyết định tên bảng kỹ thuật. Đặc tả cần làm rõ ý nghĩa và nguồn của dữ liệu.

| Nhóm | Nội dung tối thiểu có thể cần | Nguồn kiểm chứng |
|---|---|---|
| Miền phát hành | Doanh nghiệp, hệ thống nguồn, loại/mẫu số | Chính sách cấp số và danh mục đã duyệt |
| Hợp đồng/kỳ | Mã nội bộ, số công bố, sản phẩm/phiên bản, kỳ | Bản hợp đồng được chốt |
| Đầu vào | Hồ sơ nguồn, phương án, quyết định, lần đủ điều kiện | Bộ bàn giao phát hành đã xác nhận |
| Chủ thể | Mã bên mua; mã người và vai trò | Hồ sơ định danh và quan hệ đã duyệt |
| Đối tượng | Mã tham gia hoặc mã tài sản; quan hệ phụ thuộc nếu có | Danh sách/phạm vi đã chấp thuận |
| Phạm vi quyền lợi | Nhóm quyền lợi, điều kiện riêng, ngày bắt đầu/kết thúc | Bản quyền lợi áp dụng cho đúng đối tượng |
| Chứng nhận | Mã chứng nhận, số hiển thị, hợp đồng cha, đối tượng được biểu diễn | Sổ chứng nhận nguồn |
| Bản tài liệu | Mã bản, loại bản, mẫu, phiên bản nội dung, dấu kiểm tra nội dung nếu dùng | Kho tài liệu và bản đã duyệt |
| Quan hệ lịch sử | Cấp lại, thay thế, sửa sai, số cũ–mới, thời điểm áp dụng | Hồ sơ thay đổi được phê duyệt |
| Tác nhân và kết quả | Người/hệ thống yêu cầu, người phê duyệt, quyền, thời điểm, kết quả ghi | Nhật ký nghiệp vụ và bằng chứng tiếp nhận |
| Phân phối | Người nhận, phạm vi tài liệu, kênh, kết quả giao | Quyền nhận và sổ giao nhận |

Không cần nhân bản toàn bộ dữ liệu nhạy cảm vào mọi sổ. Có thể dùng tham chiếu tới bản đã chốt với quyền truy cập phù hợp, miễn người có thẩm quyền tái dựng được căn cứ tại lần phát hành.

### 6.1 Các khóa đối chiếu không được nhầm

- Mã khách hàng dùng để nhận diện người hoặc tổ chức, không tự xác định quyền lợi.
- Mã nhân viên là mã của tổ chức mua, cần đi cùng phạm vi tổ chức và khoảng thời gian; không coi mã đó là duy nhất toàn thị trường.
- Mã tham gia nối người/đối tượng với đúng hợp đồng và kỳ, không được tạo bằng số thứ tự sau khi sắp xếp bảng.
- Mã bản tài liệu phân biệt nội dung cũ–mới; đổi mẫu trình bày không tự tạo một mã tham gia mới.
- Khóa yêu cầu cấp lại nhận diện một thao tác, không thay thế khóa phát hiện hai hồ sơ khác nhau cùng đề nghị một phạm vi.

### 6.2 Tại sao phải lưu nguồn và phiên bản?

Khách hàng đổi địa chỉ sau phát hành không có nghĩa bản hợp đồng cũ từng ghi địa chỉ mới. Danh sách nhóm bổ sung người ngày 15/01 không có nghĩa người đó đã có trên danh sách ngày 01/01. Khi tái dựng, cần xem được thông tin nào là hiện hành, thông tin nào đã được sử dụng trên bản phát hành và thay đổi nào có hiệu lực cho sự kiện đang xét.

## 7. Luồng gán số và kiểm tra tài liệu

```mermaid
flowchart TD
    A["Nhận bộ đủ điều kiện phát hành"] --> B["Xác định hợp đồng kỳ và miền cấp số"]
    B --> C["Khóa tập chủ thể và đối tượng đã duyệt"]
    C --> D{"Đủ căn cứ và không có xung đột?"}
    D -- "Không" --> E["Giữ chờ và nêu rõ mục cần xử lý"]
    D -- "Có" --> F["Tra yêu cầu cũ hoặc giữ số theo phạm vi"]
    F --> G["Lập ánh xạ số hợp đồng chứng nhận đối tượng"]
    G --> H["Sinh bản dự thảo từ ánh xạ đã kiểm tra"]
    H --> I{"Khớp nguồn và còn đúng phiên bản?"}
    I -- "Không" --> E
    I -- "Có" --> J["Chốt bản ghi và chứng từ theo thẩm quyền"]
    J --> K["Đối chiếu kết quả ghi và bản tài liệu"]
    K --> L["Bàn giao đúng người nhận và phạm vi"]
    L --> M["Theo dõi giao nhận và lịch sử thay đổi"]
```

### 7.1 Ba lớp kiểm tra bổ sung cho nhau

**Lớp 1: dữ liệu nguồn.** Người, tài sản, kỳ, quyền lợi đã đúng chưa? Nếu nguồn nhầm, bản PDF “khớp nguồn” vẫn có thể sai nghiệp vụ. Phải xác nhận nguồn đó là nguồn đã được duyệt chứ không phải tệp tiện lấy nhất.

**Lớp 2: ánh xạ.** Một số đang liên kết với đúng hợp đồng, chứng nhận, đối tượng và phạm vi chưa? Cần kiểm tra cả chiều đi và chiều ngược: từ đối tượng tìm số; từ số quay về đối tượng.

**Lớp 3: biểu diễn và giao nhận.** Nội dung tài liệu, đường dẫn tải, mã tra cứu và người nhận có cùng trỏ tới ánh xạ đó không? Một mã QR đúng định dạng nhưng dẫn tới người khác là lỗi nghiêm trọng, không phải chỉ lỗi trình bày.

### 7.2 Xử lý kết quả từng phần

Một lô 100 người có 98 giấy chứng nhận thành công không được mặc định là hoàn thành 100 người. Sản phẩm có thể cho phép phát hành phần hợp lệ hoặc buộc cả bộ cùng chốt. BA phải xác nhận rõ:

- Đơn vị được chốt là hợp đồng, nhóm đối tượng hay từng quan hệ tham gia?
- Ai có quyền chấp thuận phát hành một phần?
- Dữ liệu và phí của phần chưa xong được xử lý ra sao?
- Danh sách giao khách hàng thể hiện đủ trạng thái từng người không?
- Lần thử lại chỉ xử lý phần chưa có kết quả, hay cần tái kiểm tra cả bộ vì nguồn đã đổi?

Không để trạng thái của cả lô che mất người bị thiếu hoặc người đã được cấp hai lần.

## 8. Ví dụ hoàn chỉnh: một hợp đồng nhóm, hai người trùng tên và một người phụ thuộc

### 8.1 Đầu vào đã được xác nhận trong tình huống giả lập

Doanh nghiệp bảo hiểm giả lập `INS-Q` chuẩn bị phát hành sản phẩm nhóm `NH-Q/v3` cho Công ty An Hòa. Đây là nhóm người lao động có sẵn; tình huống chỉ giả định bộ phận có thẩm quyền đã xác nhận điều kiện nhóm và tham gia, không yêu cầu người học tự đưa ra kết luận pháp lý đó.

| Thành phần | Dữ kiện case |
|---|---|
| Hồ sơ và phương án | APP-108, PLAN-108/v4 |
| Bên mua | ORG-AH, Công ty An Hòa |
| Người liên hệ hồ sơ | HR-09, nhân viên nhân sự được quyền nộp và nhận báo cáo quản trị đã giới hạn, không nằm trong danh sách được bảo hiểm của case |
| Quyết định và danh sách | DEC-108/4 và ROSTER-108/v4 đã được xác nhận đúng thẩm quyền |
| Căn cứ đủ điều kiện | READY-108/6 xác nhận các điều kiện chặn theo NH-Q/v3 và kênh nhóm đã đạt, kèm tham chiếu nguồn phí/khai báo/quyết định; không có yêu cầu bổ sung còn mở |
| Quy tắc số | NUM-Q/2: số hợp đồng duy nhất trong INS-Q; mỗi quan hệ tham gia có một số chứng nhận trong kỳ; tải lại không cấp số mới |
| Mã hợp đồng | POL-108; số đã giữ GQ-2027-00108 |
| Kỳ hợp đồng | Từ 01/01/2027 đến hết 31/12/2027 theo case |
| Ngày thực hiện phát hành | 28/12/2026, trước ngày bắt đầu bảo hiểm |
| Quyền tác nhân | OPS-07 được lập ánh xạ và dự thảo; ISS-02 được phê duyệt phát hành; quyền giao tài liệu được kiểm tra riêng |

Danh sách đã duyệt gồm bốn quan hệ tham gia. Mọi năm sinh chỉ là dữ kiện phân biệt trong bài; hệ thống thực tế không được chỉ dựa vào tên và năm sinh để xác minh danh tính.

| Mã tham gia | Mã người đã đối chiếu | Nhãn mô tả giả lập | Mã phía bên mua | Phương án | Khoảng tham gia đã duyệt |
|---|---|---|---|---|---|
| COV-108-01 | P-101 | Nguyễn Minh An, sinh 1988 | M-017 | A, giới hạn y tế 100 triệu/năm/người | 01/01–31/12/2027 |
| COV-108-02 | P-102 | Trần Ngọc Mai, sinh 1991 | M-031 | B, giới hạn y tế 150 triệu/năm/người | 01/01–31/12/2027 |
| COV-108-03 | P-103 | Nguyễn Minh An, sinh 1992 | M-044 | A, giới hạn y tế 100 triệu/năm/người | 01/01–31/12/2027 |
| COV-108-04 | P-104 | Người phụ thuộc của P-102, danh tính riêng đã đối chiếu | D-031-1 | C, giới hạn y tế 50 triệu/năm/người | 15/01–31/12/2027 |

Trong case, hồ sơ chỉ định người thụ hưởng cho quyền lợi tử vong tai nạn của P-101 có tham chiếu `BEN-101/v1` tới P-106; quyền lợi đó được quản lý riêng, không phải các giới hạn y tế trong bảng. P-106 không vì được chỉ định mà trở thành thành viên được bảo hiểm hoặc người nhận mọi tài liệu nhóm. Các quyền lợi khác không tự lấy chỉ định này.

### 8.2 Lỗi được phát hiện trước khi phát hành

Sổ giữ số `RES-108/1` đã dành bốn số chứng nhận cho bốn mã tham gia. Tuy nhiên, bộ tạo tài liệu nhận một tệp được sắp xếp lại theo họ tên rồi ghép số theo vị trí dòng.

- Dự thảo d1 của `CERT-108-01` in tên/năm sinh của P-103 nhưng mang số dự kiến của COV-108-01.
- Dự thảo d1 của `CERT-108-03` in thông tin P-101 nhưng mang số dự kiến của COV-108-03.
- Hai người đều có phương án A và giới hạn 100 triệu, nên so tổng tiền hoặc đếm bốn tệp không phát hiện được lỗi.
- Cả hai dự thảo vẫn chưa được phê duyệt, chưa gửi ra ngoài và chưa trở thành bản chứng nhận đã phát hành theo dữ kiện case.

Nếu chỉ kiểm tra chuỗi số duy nhất hoặc tổng bốn giới hạn là `100 + 150 + 100 + 50 = 400 triệu`, hệ thống vẫn có thể cho qua. Tổng 400 triệu ở đây chỉ là phép kiểm tra các dòng, **không phải một hạn mức chung được tự tạo** cho nhóm.

### 8.3 Phân tích và ba quyết định thiết kế

**Quyết định 1: ghép theo mã tham gia ổn định, không theo vị trí.** Dùng COV-108-01…04 đã liên kết với mã người và phiên bản danh sách. Sắp xếp để hiển thị không làm thay đổi mối liên kết. Hai người trùng tên vẫn có hai quan hệ tham gia hợp lệ.

**Quyết định 2: tách bản dự thảo lỗi khỏi chứng nhận phát hành.** Giữ lịch sử dự thảo d1 bị loại khỏi phát hành với lý do `OBJECT_BINDING_MISMATCH`. Tạo lại dự thảo d2 đúng nguồn; không xóa sự cố và cũng không ghi rằng đã thu hồi một chứng nhận hợp lệ khi case chưa từng phát hành d1. Các số giữ được tiếp tục dùng đúng đối tượng ban đầu theo NUM-Q/2, không bị đổi chủ.

**Quyết định 3: đối chiếu phạm vi tham gia trước khi giao tài liệu.** COV-108-04 bắt đầu ngày 15/01, không được lấy ngày 01/01 của hợp đồng cha. Dữ liệu tải cho P-104 hoặc người đại diện được phép phải đúng phạm vi của người phụ thuộc. Báo cáo HR-09 không chứa tài liệu riêng về chỉ định người thụ hưởng P-101.

Ba lựa chọn xử lý ba rủi ro khác nhau: sai quan hệ số–người, sai lịch sử tài liệu và sai phạm vi/quyền nhận. Một kiểm tra duy nhất về số không thay thế được cả ba.

### 8.4 Kết quả đã chốt trong case

Lúc 10:20 ngày 28/12/2026, OPS-07 hoàn thành đối chiếu; ISS-02 phê duyệt đúng bộ nguồn và tài liệu theo quyền đã nêu. Ảnh chụp kiểm tra giả lập `SNAP-NUM108/6` liên kết PLAN-108/v4, DEC-108/4, ROSTER-108/v4, READY-108/6, NUM-Q/2, RES-108/1, CHECK-108/2 và đúng bốn dự thảo d2 đã sửa. Ngay lúc ghi, hệ thống nguồn kiểm tra lại các số vẫn thuộc đúng hợp đồng/COV trong miền cấp số, chưa bị gán cho thực thể khác; bộ căn cứ và quyền lập/duyệt vẫn hợp lệ. `ISSUE-108/1` được ghi thành công cho đúng ảnh chụp và được hệ thống nguồn xác nhận; không dùng kết quả kiểm tra trước đó để bỏ qua xung đột số vừa phát sinh. Bốn bản phát hành đầu tiên là v1; d1/d2 chỉ là các lần dự thảo, không được nhầm với v1/v2 của chứng từ đã phát hành.

| Mã chứng nhận | Số chứng nhận | Đối tượng liên kết | Mã bản phát hành | Khoảng tham gia trên bản |
|---|---|---|---|---|
| CERT-108-01 | GX-2027-0108-01 | COV-108-01 / P-101 | DOC-108-01/v1 | 01/01–31/12/2027 |
| CERT-108-02 | GX-2027-0108-02 | COV-108-02 / P-102 | DOC-108-02/v1 | 01/01–31/12/2027 |
| CERT-108-03 | GX-2027-0108-03 | COV-108-03 / P-103 | DOC-108-03/v1 | 01/01–31/12/2027 |
| CERT-108-04 | GX-2027-0108-04 | COV-108-04 / P-104 | DOC-108-04/v1 | 15/01–31/12/2027 |

Cả bốn cùng thuộc POL-108 / GQ-2027-00108 và kỳ 2027, nhưng có quan hệ tham gia, phương án và khoảng tham gia như đã duyệt. Số hợp đồng cha không thay thế các khác biệt này.

Bản bàn giao giả lập `HANDOFF-NUM108/01` có nội dung hoàn chỉnh:

| Thành phần | Kết quả và bằng chứng trong case |
|---|---|
| Hợp đồng nguồn | INS-Q / POL-108 / GQ-2027-00108 / kỳ 2027 |
| Bộ căn cứ | SNAP-NUM108/6 liên kết PLAN-108/v4, DEC-108/4, ROSTER-108/v4, READY-108/6, NUM-Q/2, RES-108/1, CHECK-108/2 và bốn dự thảo d2; nền và quyền được kiểm tra lại khi ghi |
| Đối chiếu đối tượng | CHECK-108/2 xác nhận bốn chiều COV–người–số–tài liệu; không thiếu, không nhân đôi; P-101 và P-103 đã phân biệt đúng |
| Tài liệu | MANIFEST-108/1 chứa đúng bốn bản DOC-108-01…04/v1 và quan hệ với CERT tương ứng; d1 bị loại khỏi bộ gửi |
| Thẩm quyền và ghi nhận | OPS-07 lập, ISS-02 duyệt; ISSUE-108/1 có xác nhận ghi nguồn, không chỉ là thông báo đã chạy tác vụ |
| Thời gian | Đã thực hiện phát hành 28/12/2026; khoảng tham gia từng người giữ như danh sách, không tự đổi thành ngày tạo tệp |
| Giao cho bộ phận phục vụ | SERV-03 đã tiếp nhận đúng bộ bằng RCPT-NUM108/01; chịu trách nhiệm giao theo quyền nhận đã được xác nhận |
| Giao khách hàng | Chưa có bằng chứng đã giao tới từng người; phải theo dõi riêng, không dùng RCPT của SERV-03 thay biên nhận khách hàng |
| Điểm còn mở | Kết quả giao cuối; không còn xung đột ánh xạ trong bộ đã phát hành |

### 8.5 Nhánh ngoại lệ cần xử lý

1. **Nếu d1 đã được gửi nhầm:** dừng phân phối tiếp, xác định người nhận/phạm vi lộ dữ liệu và chuyển quy trình xử lý sự cố cùng sửa sai được phê duyệt. Không chỉ thay tệp tại đường dẫn rồi coi chưa từng xảy ra.
2. **Nếu phát hiện nhầm người sau khi phát hành:** giữ liên kết cũ để điều tra, cô lập việc sử dụng sai, xác định thủ tục đính chính/thay thế và ảnh hưởng hợp đồng. Không chuyển số chứng nhận của người A sang người B bằng sửa trường người.
3. **Nếu v5 thay người hoặc ngày bắt đầu trước lúc chốt:** kết quả kiểm tra v4 không đủ cho v5; giữ lịch sử và đánh giá lại phạm vi, phí, quyền, số đã giữ và tài liệu cần tạo.
4. **Nếu mất phản hồi sau yêu cầu ghi:** đối soát ISSUE-108/1 và khóa yêu cầu tương ứng; chưa biết thất bại hay thành công thì chưa tự cấp POL thứ hai.
5. **Nếu chỉ một chứng nhận tạo được:** theo dõi từng phần và quy tắc chốt lô NH-Q/v3; không báo bốn người đều có tài liệu. Case gốc đã chốt đủ bốn, không dùng nhánh này để sửa kết quả gốc.
6. **Nếu sổ nguồn báo một số đã gắn thực thể khác trước lúc ghi:** chặn kết quả dự kiến, lưu cả nguồn kỳ vọng lẫn kết quả đối soát và chuyển người có quyền xử lý xung đột. Không giành lại số bằng đổi chủ, tự cấp số khác để lách lỗi hoặc coi kết quả của thực thể khác là thành công cho APP-108. Đây là tình huống cần điều tra, không phải quan hệ hợp lệ mới của case gốc.

### 8.6 Tiêu chí nghiệm thu mẫu

| Mã | Given — dữ kiện | When — hành động | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC01 | P-101 và P-103 trùng tên nhưng có COV và mã người khác nhau | Đổi thứ tự hiển thị danh sách | Số và tài liệu vẫn gắn đúng COV, không hoán đổi theo vị trí |
| AC02 | Dự thảo d1 có số của COV-108-01 nhưng in dữ liệu P-103 | Chạy đối chiếu trước phát hành | Chặn bộ sai, ghi rõ trường và nguồn không khớp; không coi tổng tiền đúng là đủ |
| AC03 | COV-108-04 bắt đầu 15/01/2027 | Tạo chứng nhận dưới hợp đồng bắt đầu 01/01 | Giữ 15/01 trên chứng nhận và sổ tham gia, không thừa kế ngày cha ngoài quy tắc |
| AC04 | Đã ghi ISSUE-108/1 cho khóa yêu cầu K108 và bộ nội dung đã chốt | Nhận lại cùng khóa/cùng nội dung | Trả về đúng hợp đồng và bốn chứng nhận cũ, không tạo thêm tham gia |
| AC05 | K108 đã gắn bộ v4 | Nhận K108 nhưng nội dung là v5 | Báo xung đột, không ghi v5 dưới kết quả v4 hoặc tự cấp lại im lặng |
| AC06 | HR-09 chỉ có quyền báo cáo quản trị giới hạn | Yêu cầu tải bộ riêng của một thành viên | Chỉ cung cấp phạm vi đã được phép; không cấp quyền từ việc biết số |
| AC07 | Đã có DOC-108-02/v1 và khách hàng cần tải lại cùng bản | Thực hiện tải lại | Không tạo số hợp đồng, số chứng nhận hoặc hạn mức mới |
| AC08 | COV-108-01 đã có số chứng nhận phát hành | Một yêu cầu khác muốn gán số đó cho P-103 | Chặn đổi chủ trực tiếp và chuyển xử lý theo quy trình sửa sai |
| AC09 | Một người có hai hợp đồng hợp lệ, khác kỳ hoặc khác phạm vi | Kiểm tra trùng | Không gộp chỉ vì cùng mã người; đánh giá đúng ý định và phạm vi |
| AC10 | Đã có RCPT-NUM108/01 của SERV-03, chưa có kết quả giao cuối | Xem tiến độ giao chứng từ | Hiển thị đã nhận nội bộ, chưa xác nhận từng khách hàng đã nhận |
| AC11 | CHECK-108/2 đã khớp nhưng trước khi ghi, sổ nguồn báo số của COV-108-03 đang gắn thực thể khác | Chốt từ SNAP-NUM108/6 | Chặn xung đột số, giữ bằng chứng hai phía và chuyển xử lý có quyền; không đổi chủ hoặc trả kết quả thực thể khác như thành công cho COV-108-03 |

## 9. Bổ sung, gửi trùng và sửa sai sau phát hành

### 9.1 Bổ sung không mặc định tạo số hợp đồng mới

Khách hàng bổ sung một giấy tờ để hoàn thành hồ sơ đang chờ thường vẫn thuộc ý định cũ. Tuy vậy, bổ sung có thể dẫn đến đổi người, đổi quyền lợi hoặc thay thời gian, nên không thể chỉ căn cứ tên thư mục “bổ sung”.

Cần ghi rõ tài liệu mới trả lời mục nào, thuộc chủ thể nào, thay thế hay bổ sung bằng chứng nào, áp dụng cho phiên bản nào và có làm mất giá trị kết quả đủ điều kiện trước đó không. Chỉ khi loại thay đổi đã xác định mới quyết định giữ số, lập chứng nhận mới hay chuyển luồng khác.

### 9.2 Ba loại trùng cần tách

| Dạng | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Gửi lại cùng thao tác | Cùng khóa và cùng nội dung đã chốt | Đối soát/trả lại kết quả cũ, không cấp mới |
| Hồ sơ khác mã nhưng cùng ý định | Hai kênh nộp cho cùng đối tượng, kỳ và gói đề nghị | Xác minh nguồn và chủ sở hữu xử lý, không tự coi mã khác là hợp đồng mới |
| Tham gia nhiều hợp đồng hợp lệ | Khác ý định hoặc phạm vi được cho phép | Giữ riêng, đánh giá nghĩa vụ cộng gộp theo đúng sản phẩm nếu có |

Đừng dùng một trường “trùng khách hàng” cho cả ba dạng. Nó vừa có thể chặn bảo hiểm hợp lệ, vừa bỏ lọt cấp trùng do một người bị tạo hai mã khách hàng.

### 9.3 Chỉ đổi tên tài liệu không sửa được sai phạm vi

Nếu người được bảo hiểm bị gán nhầm, phải xem tác động lên sổ hợp đồng, sổ tham gia, chứng từ, cổng khách hàng, phí, hạn mức và các hệ thống nhận dữ liệu. Đổi tên PDF hoặc sửa một trường hiển thị không bảo đảm các nơi khác đã đúng.

Với sửa sai đã phát hành, bản đặc tả cần trả lời:

- Ai xác nhận sai sót và ai phê duyệt hướng sửa?
- Sai ở định danh người, ánh xạ số, nội dung tài liệu hay phạm vi giao kết?
- Bản cũ bị đánh dấu thế nào; bản mới liên kết và có hiệu lực khi nào?
- Ai đã nhận bản cũ, cần thông báo/thu hồi/thay thế phạm vi nào theo quy trình áp dụng?
- Có hồ sơ quyền lợi hoặc giao dịch nào đang dùng liên kết sai không?
- Bằng chứng nào xác nhận sửa tại nguồn và các điểm nhận đã được đối soát?

Không tự kết luận hợp đồng vô hiệu hoặc hủy quyền lợi chỉ từ lỗi số. Đánh giá pháp lý và nghiệp vụ phải theo thẩm quyền, căn cứ và từng trường hợp.

## 10. Nối số hợp đồng với phiên bản hiệu lực và hạn mức khi giải quyết quyền lợi

### 10.1 Một số chỉ là điểm vào tra cứu

Quy trình giải quyết quyền lợi cần đi tiếp từ số đến:

1. Đúng doanh nghiệp và hợp đồng nguồn.
2. Đúng kỳ, người hoặc đối tượng bị ảnh hưởng.
3. Khoảng tham gia và phiên bản có hiệu lực tại ngày xảy ra sự kiện.
4. Quyền lợi, loại trừ, khấu trừ, giới hạn và các điều kiện liên quan.
5. Lịch sử hồ sơ đã nhận, phần bổ sung, yêu cầu trùng và sổ hạn mức phù hợp.

Tìm được một giấy chứng nhận có tên khách hàng không tự trả lời mọi câu hỏi trên.

Với case chính, sự kiện của P-104 ngày 10/01/2027 không được tự áp dụng khoảng tham gia bắt đầu 01/01 của hợp đồng cha. Sự kiện ngày 20/01 thì đã nằm sau ngày bắt đầu riêng 15/01, nhưng vẫn phải xét các điều kiện và phạm vi khác. Hai nhận xét thời gian này chưa phải kết luận có hay không chi trả toàn bộ hồ sơ.

### 10.2 Cấp lại chứng nhận không nhân đôi hạn mức

Ví dụ độc lập, không cộng với case nhóm ở mục 8: quyền lợi bồi hoàn y tế `BEN-X` của P-X thuộc hợp đồng `PX`, kỳ 2027 có hạn mức năm giả lập 120 triệu. `CERT-X/v1` được thay bằng bản `CERT-X/v2` chỉ để sửa lỗi địa chỉ, không đổi phạm vi hay hạn mức. Sổ duy nhất `LIMIT-PX-PXPERSON-BENX-2027` đã chi 40 triệu và đang giữ 25 triệu cho hồ sơ A.

- Số còn có thể phân bổ theo quy tắc giữ của ví dụ: `120 − 40 − 25 = 55 triệu`.
- Không tạo thêm 120 triệu vì có v2 hoặc số tài liệu mới.
- Bản bổ sung của hồ sơ A liên kết về hồ sơ A, không tạo một khoản giữ thứ hai nếu vẫn cùng nghĩa vụ.
- Nếu một hồ sơ B có số đủ điều kiện 70 triệu và quy tắc cho phép giữ tối đa phần còn lại, đề xuất giữ 55 triệu, phần chưa phân bổ 15 triệu. Đây chưa phải xác nhận thanh toán.
- Nếu một tác vụ khác giữ thêm 10 triệu trước lúc B chốt, kết quả 55 triệu dựa trên sổ cũ phải được kiểm tra lại; khả dụng mới là 45 triệu nếu không có thay đổi khác.

Mỗi sản phẩm có cách áp dụng khấu trừ, đồng chi trả, giới hạn phụ và giữ tiền khác nhau. Bài chỉ minh họa quan hệ định danh–sổ hạn mức: **đúng giấy chứng nhận nhưng sai khóa hạn mức vẫn có thể chi vượt**.

### 10.3 Giữ lịch sử khi tái tục hoặc đổi hệ thống

Nếu giữ cùng số công bố qua nhiều năm, phải chọn đúng kỳ trước khi tính. Nếu đổi số khi chuyển hệ thống, bảng số cũ–mới phải chỉ rõ đó là cùng hợp đồng chuyển đổi hay một hợp đồng khác. Không nhân đôi nghĩa vụ khi hai hệ thống cùng gửi dữ liệu của một thực thể.

Kết quả tra cứu lịch sử cần nói rõ thông tin của thời điểm sự kiện, không âm thầm thay bằng toàn bộ dữ liệu hiện tại. Có thể hiển thị kèm hiện trạng, nhưng hai lớp phải được phân biệt.

## 11. Màn hình và báo cáo giúp phát hiện sai đối tượng

### 11.1 Đừng chỉ hiện số và tên

Màn hình đối chiếu dành cho người có quyền nên đặt cạnh nhau:

- Số hợp đồng, kỳ và doanh nghiệp phát hành.
- Vai trò của chủ thể đang xem.
- Mã tham gia hoặc đối tượng; dữ kiện phân biệt đã được kiểm tra, được che bớt theo quyền.
- Số chứng nhận, phạm vi quyền lợi và khoảng tham gia riêng.
- Phiên bản danh sách/phương án nguồn và bản tài liệu.
- Trạng thái cấp số, phát hành, hiệu lực, giao tài liệu trên các trục riêng.
- Cảnh báo sai khác và hành động tiếp theo, không chỉ mã lỗi kỹ thuật.

Trên màn hình khách hàng, chỉ hiện dữ liệu được phép. Không dùng việc hiện đầy đủ giấy tờ của hai người cùng tên để “giúp chọn đúng” trong một tra cứu công khai.

### 11.2 Báo cáo đối soát cần đếm đúng đơn vị

| Chỉ tiêu | Đơn vị cần nêu | Không nên hiểu thành |
|---|---|---|
| Hợp đồng đã ghi | Hợp đồng/kỳ theo định nghĩa báo cáo | Số lượng tệp sinh ra |
| Đối tượng đã được gán đúng | Quan hệ tham gia hoặc đối tượng được duyệt | Số tên duy nhất trong tệp |
| Chứng nhận đã phát hành | Chứng nhận nghiệp vụ | Số lần tải bản sao |
| Tài liệu chưa giao | Bản cần giao cho đúng người nhận | Hợp đồng chưa có hiệu lực trong mọi trường hợp |
| Số giữ chưa sử dụng | Số và miền cấp số | Hợp đồng mất tích hoặc bị hủy |
| Sai khác chưa xử lý | Loại sai và phạm vi ảnh hưởng | Một nhãn “lỗi phát hành” không xác định người chịu trách nhiệm |

Đối soát cần phát hiện cả bản ghi không có tài liệu, tài liệu không có bản ghi đúng, sai quan hệ người–số và bản phát hành chưa được đẩy tới hệ thống tra cứu theo cam kết. Không sửa bằng cách tự tạo hợp đồng còn thiếu khi chưa xác minh nguồn.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Dùng tên làm khóa ghép số | Hai người trùng tên bị tráo chứng nhận | Dùng mã người và mã tham gia đã xác minh, kiểm tra hai chiều |
| Ghép theo số thứ tự sau sắp xếp | Lô đủ dòng nhưng số thuộc sai người | Giữ khóa nguồn qua mọi bước, sắp xếp chỉ để hiển thị |
| Mọi thành viên dùng ngày bắt đầu hợp đồng cha | Người tham gia muộn có vẻ được bảo vệ sớm hơn | Lưu khoảng tham gia riêng và quy tắc kế thừa rõ ràng |
| Người nhận email bị gán thành người được bảo hiểm | Sai vai trò và lộ dữ liệu | Tách vai trò, thẩm quyền thao tác và quyền nhận tài liệu |
| Coi một tài khoản là một hợp đồng | Bỏ sót hoặc trộn nhiều hợp đồng của khách hàng | Lưu quan hệ tài khoản–quyền–hợp đồng, không gộp định danh |
| Mỗi lần thử lại cấp một số mới | Tạo hợp đồng/chứng nhận trùng | Đối soát yêu cầu, khóa và nội dung; trả đúng kết quả trước |
| Cùng khóa nhưng nhận nội dung mới vẫn báo thành công cũ | Khách hàng tưởng bản mới đã phát hành | Báo xung đột phiên bản và điều phối thay đổi đúng luồng |
| Tải bản sao tạo thêm tham gia | Nhân đôi quyền lợi và báo cáo | Tách bản tài liệu khỏi thực thể bảo hiểm |
| Đổi chủ số đã phát hành bằng sửa trực tiếp | Hai người cùng nắm chứng từ có lịch sử mâu thuẫn | Luồng sửa sai có phê duyệt và quan hệ cũ–mới |
| So tổng giới hạn thay cho so đối tượng | Không phát hiện tráo hai người cùng phương án | Kiểm tra từng COV–người–số–bản tài liệu |
| Một lô có vài kết quả thì báo hoàn thành cả lô | Người thiếu giấy không được phát hiện | Theo dõi đơn vị chốt và phần thành công/chưa rõ riêng |
| Giấy chứng nhận mới tạo sổ hạn mức mới | Chi vượt qua nhiều bản hoặc số thay thế | Khóa hạn mức theo quyền lợi thực, đối chiếu quan hệ thay thế |
| Biết số thì cho tải toàn bộ hợp đồng | Lộ dữ liệu người khác | Xác minh quyền tại từng hành động và phạm vi tài liệu |
| Hủy/đánh lại dãy để không còn số bỏ | Mất dấu vết cấp số và sai báo cáo | Quản lý số bỏ cùng lý do; tái sử dụng chỉ theo chính sách được duyệt |

## 13. Bài thực hành

Năm bài dưới đây **độc lập**, không cộng dồn dữ liệu với nhau hoặc với ví dụ mục 8. Mọi mã và số liệu đều giả lập. Hãy làm trước khi mở đáp án.

### Bài 1 — Hai người cùng tên, hai giấy chứng nhận

Doanh nghiệp `INS-Z` có POL-Z và kỳ 2027. Danh sách ROSTER-Z/v2 đã duyệt:

| Mã tham gia | Mã người | Tên hiển thị | Nhãn phân biệt đã đối chiếu | Số được giữ |
|---|---|---|---|---|
| CZ-01 | PZ-01 | Lê Minh | hồ sơ định danh REF-A | GZ-001 |
| CZ-02 | PZ-02 | Lê Minh | hồ sơ định danh REF-B | GZ-002 |

Hai người đều phương án A. Tài liệu dự thảo hiện có: GZ-001 chứa REF-B, GZ-002 chứa REF-A. Chưa bản nào được phát hành hoặc gửi. Chính sách số cho phép sửa dự thảo và giữ số đúng COV gốc.

**Yêu cầu:** chỉ ra lỗi; lập bảng gán đúng gồm số, mã tham gia, mã người và dữ liệu nhận diện cần dùng; nêu hai kiểm tra khiến lỗi không tái diễn. Có cần tự hủy cả hai số không?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Lỗi là tráo ánh xạ ở lớp tài liệu, không phải trùng tên hay hai tham gia không hợp lệ.

| Số | Quan hệ đúng | Người đúng | Nguồn nhận diện |
|---|---|---|---|
| GZ-001 | CZ-01 | PZ-01 | REF-A trong ROSTER-Z/v2 và hồ sơ đã đối chiếu |
| GZ-002 | CZ-02 | PZ-02 | REF-B trong ROSTER-Z/v2 và hồ sơ đã đối chiếu |

Tạo lại dự thảo từ khóa CZ ổn định; đối chiếu từ số ra COV/người và từ COV ra tài liệu. Đổi thứ tự danh sách phải không thay quan hệ. Tổng số tệp và phương án đều đúng vẫn chưa đủ.

Không tự hủy số vì chính sách đã cho giữ đúng COV gốc và chưa có phát hành/giao. Giữ dấu vết dự thảo lỗi; chỉ xử lý số khác nếu phát hiện điều kiện khác theo quy trình, không tự thêm vào đề.

</details>

### Bài 2 — Một tổ chức, một người phụ thuộc và ba vai trò

Hợp đồng nhóm giả lập `PG-22`, kỳ 01/01–31/12/2027, do Công ty Hòa Nam `ORG-HN` mua. Người lao động `P-N` có quan hệ `CN`, bắt đầu 01/01. Người phụ thuộc `P-D`, quan hệ riêng `CD`, bắt đầu 01/03 theo danh sách được duyệt. `HR-H` là người liên hệ có quyền nhận báo cáo số lượng và trạng thái, không có quyền nhận giấy chứng nhận cá nhân. `P-B` được chỉ định thụ hưởng quyền lợi tử vong của P-N; không nằm trong danh sách tham gia. Sản phẩm giả lập yêu cầu chứng nhận riêng cho CN và CD; bên nhận tài liệu cá nhân đã được xác minh bằng quyền `REC-N` cho P-N và `REC-D` cho người đại diện hợp lệ của P-D.

**Yêu cầu:** lập hai dòng chứng nhận về hợp đồng cha, người, ngày bắt đầu và người nhận hợp lệ. Giải thích vì sao không cấp thêm chứng nhận tham gia cho HR-H/P-B; sự kiện của P-D ngày 15/02 cần kiểm tra gì?

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Chứng nhận cần lập | Hợp đồng cha | Người/quan hệ | Bắt đầu riêng | Quyền giao |
|---|---|---|---|---|
| Chứng nhận cho CN | PG-22, kỳ 2027 | P-N / CN | 01/01/2027 | REC-N, đúng tài liệu của P-N |
| Chứng nhận cho CD | PG-22, kỳ 2027 | P-D / CD | 01/03/2027 | REC-D, đúng người đại diện và phạm vi đã xác minh |

Đề chưa cho số nên không cần bịa một số đã được cấp. Có thể đề xuất định dạng nhưng phải ghi là đề xuất, không coi đó là kết quả nguồn.

HR-H là người liên hệ, P-B là người thụ hưởng một quyền lợi: cả hai không tự là người được bảo hiểm. Không dùng quyền báo cáo của HR-H thay quyền nhận cá nhân.

Ngày 15/02 nằm trước ngày bắt đầu riêng 01/03 của CD. Phải tra đúng kỳ/quan hệ và căn cứ có hiệu lực tại sự kiện, không lấy ngày 01/01 của PG-22 hoặc ngày P-N bắt đầu. Dữ kiện thời gian chưa cho phép kết luận mọi khả năng chi trả khác ngoài phạm vi đề.

</details>

### Bài 3 — Phản hồi thất lạc và nội dung đã thay đổi

Lần yêu cầu `REQ-33`, khóa `K33`, bộ nội dung `PACK-33/v1` đã gửi tới sổ nguồn lúc 09:00 nhưng phía gửi không nhận được phản hồi. Lúc 09:05, đối soát nguồn xác nhận POL-33 / số P33 và CERT-33 / số C33 đã được ghi thành công cho đúng `K33 + PACK-33/v1`. Lúc 09:06 nhận lại cùng K33/v1. Lúc 09:10 nhận K33 nhưng bộ nội dung là v2 với người được bảo hiểm khác. Quy tắc giả lập cấm cùng khóa mang nội dung khác; thay người phải xét lại hồ sơ, không sửa chủ của số đã phát hành.

**Yêu cầu:** nêu kết quả cho từng mốc 09:00, 09:05, 09:06 và 09:10; phân biệt điều đã biết với điều chưa có bằng chứng. Viết hai tiêu chí Given–When–Then.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

- 09:00: trạng thái phía gửi là chưa rõ kết quả, không được tự kết luận nguồn thất bại và cấp số khác.
- 09:05: có bằng chứng ghi thành công POL-33/P33 và CERT-33/C33 cho đúng bộ v1. Chưa có dữ kiện chứng minh giao khách hàng hoặc hiệu lực bảo hiểm.
- 09:06: trả lại kết quả v1 đã xác nhận; không tạo hợp đồng/chứng nhận mới.
- 09:10: báo xung đột khóa–nội dung, giữ nguyên kết quả v1 và chuyển xử lý thay người theo quy trình; không đổi người dưới P33/C33 bằng cập nhật trực tiếp.

GWT 1: Given K33/v1 đã ghi thành công với P33/C33, When gửi lại cùng K33/v1, Then trả cùng mã nguồn và số đã ghi, không tăng số tham gia.

GWT 2: Given K33 đã gắn v1, When nhận K33/v2 có người khác, Then chặn gán đè, ghi căn cứ xung đột và chuyển tác nhân được quyền xử lý; không báo v2 đã phát hành từ kết quả v1.

</details>

### Bài 4 — Sửa địa chỉ không tạo lại hạn mức

Quyền lợi bồi hoàn giả lập BEN-44 của P-44, hợp đồng POL-44, kỳ 2027 có giới hạn năm 200 triệu. Chứng nhận bản cũ DOC-44/v1 được thay bằng DOC-44/v2 vì sửa lỗi địa chỉ; quyết định sửa xác nhận **không đổi người, phạm vi, kỳ hoặc hạn mức**. Sổ L44/r7 đã chi 70 triệu và giữ 30 triệu cho hồ sơ A. Một tệp bổ sung A-SUP được xác minh thuộc đúng hồ sơ A, không tạo nghĩa vụ giữ mới. Hồ sơ B có khoản đủ điều kiện 130 triệu trước xét hạn mức; quy tắc giả lập cho phép giữ B tối đa số còn khả dụng. Không có khấu trừ hay giới hạn phụ khác trong bài.

**Yêu cầu:** xác định sổ cần dùng, phần khả dụng, mức đề xuất giữ cho B và phần chưa phân bổ. Nếu C giữ thêm 20 triệu và chốt L44/r8 trước B, kết quả cho B cần thay đổi thế nào? Nêu vì sao không lấy DOC làm khóa hạn mức.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Cả hai bản tài liệu phải nối về cùng nghĩa vụ và sổ L44 theo POL-44 / P-44 / BEN-44 / kỳ 2027. Khả dụng theo r7 là `200 − 70 − 30 = 100 triệu`. A-SUP không giữ thêm 30 triệu. Đề xuất giữ B 100 triệu, phần chưa phân bổ 30 triệu; chưa phải quyết định chi tiền.

Nếu C đã giữ thêm 20 triệu hợp lệ, r8 cho khả dụng `200 − 70 − 30 − 20 = 80 triệu`. Không chốt kết quả 100 của r7; kiểm tra lại trên nền r8, đề xuất giữ B tối đa 80 triệu, phần chưa phân bổ 50 triệu nếu dữ kiện khác không đổi.

DOC là bản biểu diễn có thể đổi khi sửa địa chỉ, không phải nghĩa vụ bảo hiểm mới. Dùng DOC làm khóa mới sẽ tạo hai quỹ 200 triệu sai thỏa thuận. Vẫn phải giữ quan hệ v1–v2 để truy nguyên lịch sử, không xóa bản cũ.

</details>

### Bài 5 — Thiết kế bảng đối chiếu và bàn giao một lô đội xe

Sản phẩm đội xe giả lập `FLEET-Q/v2` cho phép một hợp đồng gồm nhiều xe, chứng nhận riêng từng xe. Hợp đồng `PF-55`, số công bố `FQ-55`, bên mua `ORG-F`, kỳ 2027. Phạm vi đã duyệt `SCHED-55/v3` gồm:

| Mã tham gia | Mã xe ổn định | Dữ kiện nhận diện đã kiểm tra | Khoảng riêng | Số chứng nhận đã giữ |
|---|---|---|---|---|
| CF-1 | VEH-A | REF-CHASSIS-A, biển hiển thị AA-01 | 01/01–31/12/2027 | F55-01 |
| CF-2 | VEH-B | REF-CHASSIS-B, biển hiển thị AA-02 | 01/02–31/12/2027 | F55-02 |

Đầu vào sẵn sàng là READY-55/r4, nguồn và danh tính xe đã được người có quyền xác nhận; OPS-F được lập bộ, ISS-F được duyệt và SERV-F được nhận bàn giao nội bộ. Bên mua chỉ có quyền nhận hai chứng nhận của chính hợp đồng này. Bộ dự thảo DRAFT-55/1 bị hoán đổi số: xe A in F55-02, xe B in F55-01; ngày bắt đầu của xe B lại in 01/01. Chưa phát hành hoặc giao; quy tắc cho giữ số gốc khi sửa dự thảo. Quy tắc số giả lập NUM-F/2 yêu cầu số chứng nhận duy nhất trong PF-55 và không được đổi chủ số đã ghi; việc phát hiện xung đột phải được xử lý có thẩm quyền, không tự chọn một số mới để bỏ qua.

Hãy xét riêng năm nhánh, không cộng dồn:

- A: sửa dự thảo đúng SCHED-55/v3; mọi nguồn và quyền vẫn hợp lệ; chưa có chứng cứ ghi hoặc giao.
- B: sau khi kiểm tra v3, có v4 đã được duyệt đổi ngày riêng của VEH-B thành 15/02 trước lúc chốt.
- C: đã gửi yêu cầu chốt khóa KF55 nhưng mất phản hồi; chưa đối soát kết quả nguồn.
- D: nguồn xác nhận KF55 với bộ v3 đã ghi thành công, mã ISSUE-55/1 và hai bản DOC-F1/v1, DOC-F2/v1 đúng ánh xạ; SERV-F trả RCPT-F55/1 cho đúng bộ; chưa có bằng chứng giao bên mua.
- E: SCHED-55/v3 và dữ liệu xe không đổi, nhưng kiểm tra nguồn ngay trước chốt báo F55-02 đã được ghi cho CF-X/VEH-X trong cùng PF-55, không phải CF-2/VEH-B. Chưa có quyết định sửa sai hoặc số thay thế được duyệt; đây là xung đột cần xác minh, không phải bằng chứng VEH-B đã được cấp đúng.

**Đầu ra:** lập bảng đối chiếu đúng cho hai xe; bảng quyết định năm nhánh; bản bàn giao đã điền chỉ cho nhánh D, chỉ rõ điểm còn mở; ít nhất bốn GWT bao phủ sai đối tượng, thay phiên bản, mất phản hồi và xung đột số tại lúc chốt. Không coi việc đặt tên một mã là bằng chứng mã đó đã được ghi.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Ánh xạ đúng: PF-55/FQ-55/CF-1/VEH-A/REF-CHASSIS-A dùng F55-01, bắt đầu 01/01. PF-55/FQ-55/CF-2/VEH-B/REF-CHASSIS-B dùng F55-02, bắt đầu 01/02 theo v3. Sắp thứ tự tệp không được đổi các liên kết; cùng bên mua không làm hai xe thành một đối tượng.

| Nhánh | Kết luận có căn cứ | Hành động tiếp |
|---|---|---|
| A | Có thể đưa bộ dự thảo đúng vào cổng chốt; chưa được nói đã phát hành hoặc giao | Kiểm tra cuối bộ nguồn/quyền, ghi và xác minh kết quả |
| B | Kết quả kiểm tra v3 không bao phủ ngày mới của v4 | Giữ lịch sử, đánh giá ảnh hưởng và kiểm tra lại, tạo đúng bộ theo quyết định mới; không âm thầm dùng kết quả v3 |
| C | Chưa rõ có ghi thành công hay không | Đối soát KF55 và nội dung ở nguồn, không tạo hợp đồng/số mới chỉ vì hết thời gian chờ |
| D | Đã ghi nguồn và chuyển nội bộ đúng bộ; chưa biết bên mua đã nhận | Lập bàn giao với kết quả đã có, theo dõi giao cuối theo quyền |
| E | F55-02 ở nguồn không thuộc CF-2/VEH-B dù danh sách v3 không đổi; chưa chứng minh cấp đúng cho xe B | Chặn chốt, lưu đối soát kỳ vọng CF-2/VEH-B với nguồn CF-X/VEH-X và chuyển người có quyền; không đổi chủ, tự cấp số thay hoặc báo toàn lô thành công |

Bản bàn giao đề xuất cho D có thể đặt nhãn HANDOFF-F55/1, nhưng phải chỉ rõ đây là nhãn bài làm, chưa phải bằng chứng có bản ghi đó ngoài đề. Nội dung: hợp đồng PF-55/FQ-55, SCHED-55/v3 và READY-55/r4; hai ánh xạ xe–số như trên; ISSUE-55/1 xác nhận ghi; DOC-F1/v1 và DOC-F2/v1 đúng bộ; OPS-F/ISS-F đúng vai trò đã cho; SERV-F nhận qua RCPT-F55/1. Điểm còn mở là giao cho bên mua. Không bịa biên nhận bên mua, không tự khẳng định ngày hiệu lực chỉ từ ISSUE.

GWT 1: Given draft hoán đổi F55-01/F55-02 và ngày xe B sai, When đối chiếu với SCHED-55/v3, Then chặn cả sai đối tượng lẫn sai ngày, nêu nguồn từng lỗi.

GWT 2: Given đã kiểm tra v3 nhưng v4 đổi ngày VEH-B trước chốt, When ghi kết quả, Then không công bố bộ v3 là kết quả của v4, chuyển đánh giá lại và giữ lịch sử.

GWT 3: Given KF55 mất phản hồi chưa đối soát, When xử lý lại, Then kiểm tra kết quả nguồn và nội dung trước, không tự cấp số hợp đồng/chứng nhận khác.

GWT 4: Given v3 không đổi nhưng nguồn gắn F55-02 với CF-X/VEH-X, When chốt cho CF-2/VEH-B, Then chặn xung đột và lưu bằng chứng hai phía; không trả kết quả CF-X như thành công cho CF-2 hoặc tự đổi chủ số.

Có thể thêm GWT 5: Given nhánh D chỉ có RCPT nội bộ, When báo trạng thái khách hàng, Then không hiển thị bên mua đã nhận chứng từ.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao số hợp đồng không nên là căn cứ duy nhất để tra cứu trong một cổng tích hợp nhiều doanh nghiệp?
2. Hai người cùng tên, cùng phương án và cùng bên mua cần được phân biệt ở những quan hệ nào?
3. Một hợp đồng nhóm và bốn giấy chứng nhận có nhất thiết là năm hợp đồng không?
4. Khác biệt giữa tạo lại dự thảo chưa phát hành và sửa một chứng nhận đã gửi là gì?
5. Có thể suy ngày bắt đầu bảo hiểm của người phụ thuộc từ ngày cấp số không?
6. Một khách hàng gửi lại cùng khóa nhưng nội dung khác cần được xử lý thế nào?
7. Vì sao cấp lại tài liệu sửa địa chỉ không được tạo thêm hạn mức năm?
8. Biên nhận của bộ phận phục vụ chứng minh được điều gì và chưa chứng minh điều gì về giao khách hàng?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi</summary>

1. Chuỗi số có thể trùng giữa doanh nghiệp hoặc miền số. Cần xác định nguồn phát hành, hợp đồng/kỳ và quyền truy cập; không chọn bản đầu tiên trùng chuỗi.
2. Mã người đã xác minh, mã tham gia, hợp đồng/kỳ, quyền lợi, khoảng tham gia và quan hệ với số/tài liệu. Không chỉ thêm năm sinh vào tên rồi coi đã xác minh đầy đủ.
3. Không. Chứng nhận có thể biểu diễn từng quan hệ tham gia dưới một hợp đồng; mô hình cụ thể do sản phẩm quy định. Số lượng tệp càng không phải số lượng hợp đồng.
4. Dự thảo chưa phát hành có thể sửa theo quy tắc soạn thảo và vẫn giữ lịch sử lỗi. Bản đã phát hành/gửi có dấu vết và ảnh hưởng rộng hơn, cần quy trình sửa sai, thẩm quyền, liên kết bản cũ–mới và kiểm tra người đã nhận.
5. Không. Ngày gán số, ngày phát hành và thời điểm bắt đầu bảo vệ là các trường khác nhau, phải lấy căn cứ của đúng quan hệ tham gia.
6. Không trả kết quả cũ như thành công cho nội dung mới; xác định xung đột, giữ kết quả gốc và chuyển luồng thay đổi hoặc yêu cầu mới phù hợp.
7. Vì bản tài liệu mới không đồng nghĩa một nghĩa vụ bảo hiểm mới; vẫn phải dùng sổ theo hợp đồng, đối tượng, quyền lợi, kỳ và quy tắc áp dụng.
8. Chứng minh bộ phận đó đã tiếp nhận đúng bộ trong phạm vi bằng chứng. Chưa chứng minh từng khách hàng đã nhận, đã đọc, đã chấp thuận hoặc hợp đồng có hiệu lực vì các việc đó có căn cứ riêng.

</details>

## 15. Checklist nghiệm thu đặc tả

- [ ] Đã xác định số công bố nhận diện hợp đồng, kỳ, tham gia, chứng nhận hay bản tài liệu.
- [ ] Có quy tắc miền duy nhất và cách xử lý số giống nhau từ nhiều nguồn.
- [ ] Mỗi số truy ngược được về đúng doanh nghiệp, thực thể và kỳ.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, người đại diện và người nhận tài liệu được phân biệt.
- [ ] Người hoặc tài sản đã được nối bằng nguồn nhận diện được duyệt, không chỉ theo tên/liên hệ.
- [ ] Đã xác nhận mô hình một–nhiều hoặc nhiều–nhiều của sản phẩm, không tự áp quan hệ một–một.
- [ ] Ánh xạ dựa trên mã tham gia/đối tượng ổn định, không theo vị trí dòng sau sắp xếp.
- [ ] Khoảng tham gia riêng không bị thay bởi ngày hợp đồng cha hoặc ngày tạo tệp.
- [ ] Trạng thái giữ số, ghi nguồn, phát hành, hiệu lực và giao tài liệu được tách.
- [ ] Sổ cấp số có thể giải thích số bỏ, số thay thế và số đã xuất hiện trên chứng từ.
- [ ] Có đối soát gửi lại cùng nội dung và chặn cùng khóa khác nội dung.
- [ ] Phân biệt yêu cầu trùng với nhiều hợp đồng hợp lệ của cùng một đối tượng.
- [ ] Có kiểm tra dữ liệu nguồn, ánh xạ, nội dung bản tài liệu và mã tra cứu/đường dẫn.
- [ ] Đã nêu đơn vị chốt, quy tắc lô một phần và trách nhiệm cho phần chưa rõ kết quả.
- [ ] Sửa sai đã phát hành giữ được quan hệ cũ–mới và kiểm tra phạm vi đã phân phối.
- [ ] Quyền xem/tải/gửi được kiểm tra riêng, không được cấp từ việc biết số.
- [ ] Cấp lại hoặc đổi số không tự tạo thêm hạn mức, không nhân đôi nghĩa vụ giữa các hệ thống.
- [ ] Tra cứu quyền lợi đi tới đúng phiên bản tại ngày sự kiện và kiểm tra hồ sơ bổ sung/trùng cùng sổ hạn mức.
- [ ] Bản bàn giao có kết quả đã chứng minh, người nhận và điểm còn mở; không tự tạo biên nhận.
- [ ] Có tiêu chí nghiệm thu cho trùng tên, thay danh sách, người phụ thuộc tham gia muộn và phản hồi thất lạc.

## 16. Tài liệu tham khảo và cách sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 17–18 và Điều 42 cho nội dung, bằng chứng giao kết và bối cảnh hợp đồng nhóm. Nguồn không được dùng để gán một định dạng số bắt buộc cho mọi doanh nghiệp.
2. [Bảo Minh — Quy tắc bảo hiểm tai nạn con người, bản ban hành năm 2014, Điều 8 khoản 3, trang PDF 7](https://baominh.com.vn/uploads/source/File%20t%C3%A0i%20li%E1%BB%87u/con%20nguoi/tu%20nguyen/Quy-tac-BHTNCN-1.pdf#page=7). Chỉ tham khảo cấu trúc danh sách nhóm và khả năng chứng nhận theo cá nhân trong tài liệu sản phẩm lịch sử; phải kiểm tra bản thực sự áp dụng khi làm dự án.
3. [Prudential Việt Nam — Quản lý và tra cứu hợp đồng với PRUOnline](https://www.prudential.com.vn/vi/cham-soc-khach-hang/quan-ly-hop-dong-truc-tuyen-pruonline/). Tham khảo việc một tài khoản có thể quản lý nhiều hợp đồng; không suy ra quy tắc cấp số, mô hình nhóm hoặc quyền xem dữ liệu của mọi vai trò.

Các ví dụ, thuật ngữ định danh nội bộ, sơ đồ, bảng quyết định và GWT trong bài là thiết kế học tập độc lập. Trước khi áp dụng, cần xác nhận quy tắc sản phẩm, hồ sơ thỏa thuận và quyền thực hiện tại đơn vị; không dùng số hợp đồng hay bản chứng nhận mới thay thế việc đọc căn cứ bảo hiểm ở đúng thời điểm.
