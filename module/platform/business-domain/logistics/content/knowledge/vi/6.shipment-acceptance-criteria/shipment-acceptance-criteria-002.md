# Kiểm tra yêu cầu chứng từ đối với từng nhóm hàng

> Một tệp đã được tải lên không chứng minh bộ chứng từ đã đủ, đúng phạm vi hay được chấp nhận để nhận gửi. Người phân tích nghiệp vụ phải xác định chứng từ nào phục vụ quyết định nào, kiểm điều gì trên phần hàng nào và ai được kết luận trước khi cho hàng đi tiếp.

## Mục tiêu học tập

- Phân loại yêu cầu chứng từ theo nhóm hàng, tuyến, dịch vụ và cổng quyết định có hiệu lực.
- Lập bảng liên kết yêu cầu, phiên bản chứng từ, dòng hàng và phạm vi kiện được kiểm.
- Phân biệt kết luận đủ hồ sơ với nhận giữ, kết quả từng lần giao và bằng chứng COD.
- Thiết kế quyết định cho hồ sơ thiếu, mâu thuẫn, rút hiệu lực hoặc tải lên sai thứ tự.
- Kiểm chứng tiêu chí nghiệm thu khi nhận từng phần, đồng bộ lại và đối chiếu tiền có dòng trùng.

Một cửa hàng gửi quần áo, một kho gửi linh kiện và một nhà cung cấp gửi thực phẩm đóng gói có thể cùng sử dụng màn hình tạo vận đơn. Tuy vậy, bộ dữ liệu để kiểm điều kiện nhận gửi, cách đối chiếu lô hàng và người được giải quyết thiếu hồ sơ có thể khác nhau. Không thể giải quyết bằng một ô “đã có hóa đơn” dùng chung cho mọi yêu cầu.

Bài học tập trung vào phân tích quy trình logistics: từ khai báo hàng, kiểm yêu cầu hồ sơ, chấp thuận dịch vụ và bàn giao đến giao nhận, hoàn và đối soát COD. Các nhóm hàng, mã hồ sơ, thời điểm, số tiền và quy tắc mang mã `QC-CT-03` bên dưới là **cấu hình giả định cho học tập**. Chúng không phải danh mục chứng từ bắt buộc theo pháp luật Việt Nam, không phải hướng dẫn khai hải quan và không xác định thay cơ quan quản lý hay đơn vị bảo hiểm. Khi triển khai thực tế, yêu cầu pháp lý phải được người có thẩm quyền đối chiếu với văn bản còn hiệu lực cho đúng hàng, tuyến và mục đích giao dịch.

## 1. Trước hết phải tách bốn câu hỏi khác nhau

“Đủ chứng từ chưa?” cần được đổi thành những câu hỏi có phạm vi kiểm được:

| Câu hỏi | Đầu vào để trả lời | Kết luận được phép | Không tự suy ra |
|---|---|---|---|
| Yêu cầu này cần bộ hồ sơ nào? | Nhóm hàng, đặc tính khai báo, tuyến, dịch vụ, giao dịch, chính sách có hiệu lực | Danh mục cần kiểm và điều kiện áp dụng | Mọi tài liệu trong danh mục đều đã có |
| Hồ sơ đã được cung cấp thế nào? | Tệp, bản giấy, dữ liệu có cấu trúc, bên nộp, lần nộp | Có thể truy cập bản đã nộp và biết phiên bản | Nội dung đúng hoặc bản sao được chấp nhận |
| Hồ sơ có đáp ứng điều kiện của cổng hiện tại không? | Kết quả đối chiếu danh tính, nội dung, hiệu lực, phạm vi và thẩm quyền | Đủ, thiếu, mâu thuẫn hoặc chờ xác minh đối với đúng phần hàng | Hàng vật lý đã được nhận |
| Hàng đã được bàn giao thực tế chưa? | Kiểm đếm, tình trạng kiện, người giao/nhận, xác nhận tiếp nhận | Nhận giữ đúng những kiện được chấp nhận | Khách đã nhận hàng, COD đã thu hoặc đã nộp |

**Đơn hàng** thể hiện nhu cầu của khách; **kiện hàng** là đơn vị vật lý được kiểm và bàn giao; **vận đơn** gom một phạm vi dịch vụ; **lần giao** là lượt thực hiện giao có đối tượng và kết quả cụ thể. Chứng từ có thể liên quan đến một hoặc nhiều đối tượng, nhưng phạm vi của nó phải được ghi rõ.

Ví dụ, hóa đơn liệt kê sáu sản phẩm không tự chứng minh sáu sản phẩm đã nằm trong ba kiện dự kiến. Bảng kê đóng gói nối sản phẩm với kiện cũng chưa chứng minh hãng đã nhận đủ ba kiện. POD của một lần giao xác nhận phần hàng người nhận đã chấp nhận, không sửa được một giấy tờ nguồn gốc đang thiếu ở cổng nhận gửi.

Không đặt một cờ duy nhất `documents_ok=true` trên đầu đơn rồi dùng cờ đó để mở mọi công đoạn. Một phần hàng có thể đã đủ điều kiện nhận trong khi phần khác còn chờ xác minh; cùng bộ hồ sơ có thể đủ cho kiểm nội bộ nhưng chưa đủ cho chặng tiếp theo.

## 2. Xây ma trận yêu cầu theo nhóm hàng và tình huống dịch vụ

### 2.1. Nhóm hàng chỉ là một chiều của quyết định

Người phân tích cần hỏi rõ các chiều sau trước khi lập danh mục:

- **Hàng gì:** mô tả đủ để phân loại, không chỉ ghi “hàng hóa”, “quà” hoặc “linh kiện”.
- **Đi đâu và qua đâu:** nội địa hay xuyên biên giới, địa bàn nhận/giao, chặng qua đối tác và phương thức vận chuyển liên quan.
- **Giao dịch nào:** bán, gửi mẫu, trả lại, sửa chữa hoặc chuyển giữa cơ sở; không tự suy từ việc có hay không có COD.
- **Dịch vụ nào:** nhận tại cửa hàng hay kho, giao từng phần có được phép không, có kiểm nội dung tại nhận gửi hay chỉ kiểm bên ngoài.
- **Điều kiện bổ sung nào:** lô hoặc sê ri cần truy vết, bảo quản theo dịch vụ, giá trị khai, yêu cầu của khách nhận hoặc đối tác được giao chặng.
- **Cổng quyết định nào:** tạo yêu cầu, chấp thuận dịch vụ, nhận giữ, xuất chặng, giao cuối hay nhận hoàn.
- **Phiên bản nào:** điều kiện có hiệu lực theo ngày, tuyến, khách và công đoạn; quy tắc chuyển tiếp khi hồ sơ hoặc chính sách thay đổi.

Không dùng “đơn nội địa” để kết luận mọi loại giấy tờ đều không cần; cũng không lấy yêu cầu một tuyến quốc tế để ép mọi đơn trong nước nộp cùng bộ hồ sơ. Nếu không đủ mô tả hàng để chọn nhóm thì kết quả là **chưa phân loại được**, không mặc định cho vào nhóm ít yêu cầu nhất.

### 2.2. Ma trận minh họa, không phải danh mục pháp luật

Dịch vụ giả định `QC-CT-03` nhận một số nhóm hàng thông thường và có các yêu cầu kiểm nội bộ sau. Tài liệu nào có nguồn từ yêu cầu pháp lý trong dự án thực phải được bổ sung căn cứ riêng; bảng này không thực hiện việc đó.

| Nhóm/tình huống giả định | Bộ căn cứ cần kiểm theo cấu hình | Nội dung cần đối chiếu | Nếu chưa đủ ở cổng nhận gửi |
|---|---|---|---|
| Quần áo bán lẻ đóng kiện | Bảng kê hàng và căn cứ giao dịch được dịch vụ chấp nhận | Bên gửi, loại hàng, lượng/đơn vị, tham chiếu đơn và phạm vi kiện | Chờ bổ sung/giải thích cho phần chưa đủ, chưa nhận giữ phần đó |
| Linh kiện thông thường theo nhiều dòng hàng | Bộ trên và bảng ánh xạ dòng hàng–kiện | Mã hàng, lượng từng dòng, đơn vị tính, phiên bản đóng gói | Giữ kết luận kiểm chưa đạt khi hai tài liệu mâu thuẫn |
| Thực phẩm đóng gói có yêu cầu truy lô của khách | Bảng kê, thông tin lô và hồ sơ truy xuất được quy trình yêu cầu | Lô trên khai báo, nhãn kiện và tài liệu có khớp; đúng lượng và phạm vi | Chuyển người kiểm chuyên trách nếu không xác định được lô |
| Thiết bị có sê ri theo hợp đồng dịch vụ | Bảng kê có danh sách sê ri hoặc tham chiếu danh sách kiểm soát | Sê ri nào thuộc kiện nào; bản sửa có thay danh sách hay chỉ sửa mô tả | Không xác nhận đủ danh sách từ việc chỉ quét mã ngoài kiện |
| Hàng khách đề nghị bảo vệ giá trị theo dịch vụ | Khai giá và bằng chứng lựa chọn/hiệu lực của phương án đã được chấp thuận | Đúng đối tượng, giá trị, phạm vi và thời điểm; phân biệt với COD | Chưa cho qua cổng phụ thuộc phương án đó khi chưa có kết quả |
| Hàng trả lại hoặc gửi sửa | Tham chiếu lô gửi trước và chỉ dẫn nhận trả/sửa được chấp nhận | Phần hàng trả, lý do, nơi nhận, người có quyền và hồ sơ gốc liên quan | Không dùng một vận đơn cũ bất kỳ để hợp thức hóa hàng mới |
| Tuyến xuyên biên giới | Danh mục do bộ phận có thẩm quyền xác lập cho hàng/tuyến/giao dịch cụ thể | Dữ liệu hàng và các giấy tờ trong danh mục được đối chiếu riêng | Chờ xác minh; không tự quyết giấy nào miễn hoặc thay thế được |

Đây là các **nhánh kiểm**, không phải kết luận mọi doanh nghiệp đều phải có những tệp cùng tên. Cùng một tài liệu có thể cung cấp nhiều trường cần kiểm; nhiều tài liệu cũng có thể hỗ trợ một yêu cầu. Mô hình phải lưu được yêu cầu được đáp ứng bằng căn cứ nào, không ép số lượng tệp bằng số lượng điều kiện.

Nhóm hàng có điều kiện đặc biệt ngoài năng lực của dịch vụ phải được chuyển tuyến xử lý theo thẩm quyền hoặc từ chối theo chính sách đã được xác minh. Không hướng dẫn nhân viên đổi tên hàng, bỏ dòng khai báo hoặc tách nhỏ giao dịch để vượt cổng kiểm.

## 3. Mỗi yêu cầu cần có nguồn, chủ sở hữu và mức chặn

Một dòng “cần chứng nhận” trong bảng cấu hình chưa đủ để xây hệ thống. Cần biết ai ban hành, áp dụng từ đâu, ai xác nhận và việc gì bị chặn khi thiếu.

| Thuộc tính yêu cầu | Cần chốt gì? | Ví dụ cấu hình giả định |
|---|---|---|
| Mã và phiên bản | Định danh ổn định cho điều kiện, không chỉ tên hiển thị | `CT-LO`, phiên bản `03` |
| Nguồn yêu cầu | Nghĩa vụ đã được bộ phận pháp chế xác minh, điều kiện dịch vụ, yêu cầu khách hoặc kiểm soát nội bộ | Khách X yêu cầu nối lô với từng kiện |
| Phạm vi áp dụng | Nhóm hàng, dịch vụ, tuyến, khách, giao dịch, công đoạn | Nhận gửi thực phẩm đóng gói của khách X |
| Nội dung tối thiểu | Trường nào phải đọc và đối chiếu, có dung sai hay không | Mã lô, lượng theo đơn vị và phạm vi kiện khớp |
| Hình thức được chấp nhận | Bản gốc, bản sao, dữ liệu điện tử hoặc tham chiếu; điều kiện xác thực tương ứng | Bản điện tử được quy trình cho phép, truy được nguồn |
| Người kết luận | Nhân viên kiểm nào, vai trò phê duyệt nào; tách người nộp và người chấp nhận khi cần | Bộ phận kiểm hàng xác nhận kết quả |
| Cổng chặn | Tạo nháp, nhận dịch vụ, nhận giữ hay xuất chặng | Cho lưu nháp nhưng chặn nhận giữ phần chưa đạt |
| Xử lý ngoại lệ | Ai bổ sung, ai duyệt, thời hạn công việc và bằng chứng cần có | Chờ hồ sơ bổ sung, không tự gia hạn hiệu lực |
| Quan hệ chuyển tiếp | Bản mới áp dụng cho phần việc nào, điều gì giữ theo bản cũ | Xét lại phần chưa nhận; không viết lại bàn giao đã diễn ra |

**Nguồn yêu cầu và quyền miễn không đồng nhất.** Người quản lý có thể có quyền duyệt ngoại lệ kiểm soát nội bộ nhưng không vì vậy có quyền miễn yêu cầu pháp lý. Nếu dự án có cổng pháp lý, người phân tích cần lưu căn cứ và tuyến chuyển cấp được phê duyệt; hệ thống không cung cấp một nút “bỏ qua tất cả” dùng cho mọi loại điều kiện.

Mức chặn cũng không phải một mức phạt. Chặn xuất chặng là hành động kiểm soát phần việc kế tiếp, không tự biến bên đang giữ hàng thành bên gây lỗi hay xác định trách nhiệm bồi thường. Trong lúc chờ, vẫn phải có người chịu trách nhiệm bảo quản, liên hệ bổ sung và cập nhật tiến độ hồ sơ.

Không tự quy định số ngày lưu hồ sơ, số năm bảo quản, thời hạn giấy phép hay hình thức chữ ký hợp lệ cho mọi nhóm hàng. Những điểm đó phải là cấu hình có căn cứ trong bối cảnh thực tế; bài học chỉ yêu cầu mô hình giữ được nguồn và thời hạn đã được xác định.

## 4. Hồ sơ chứng từ phải gắn được với phần hàng thật

### 4.1. Hộ chiếu của một bản chứng từ

Mỗi bản nhận được nên có thông tin đủ để trả lời “đây là bản nào và đã dùng để quyết định điều gì?”:

- Mã hồ sơ nội bộ, loại tài liệu, số/ngày của tài liệu nếu có.
- Bên phát hành, bên nộp, thời điểm nhận, kênh nhận và cách tham chiếu bản nguồn.
- Phiên bản hoặc lần bổ sung; quan hệ thay thế, đính chính hoặc rút lại bản trước.
- Phạm vi: đơn, dòng hàng, mã hàng, lô, sê ri, kiện hoặc tập kiện liên quan.
- Các dữ liệu đã trích để kiểm, đơn vị tính và dấu hiệu chưa đọc/không rõ.
- Cách kiểm nguồn/hiệu lực theo quy trình, người thực hiện và kết quả.
- Các yêu cầu mà bản này hỗ trợ, cổng đã sử dụng, quyết định và lý do.
- Nơi lưu/truy cập được kiểm soát; mức quyền cần để xem hoặc gửi cho bên tiếp theo.

Không dùng tên tệp như `hoadon_moi_nhat.pdf` làm định danh nghiệp vụ duy nhất. Hai bản có tên giống nhau có thể khác nội dung; hai bản khác tên có thể là cùng một hồ sơ gửi lại. Dấu vân tay tệp hỗ trợ nhận biết bản giống nhau, nhưng không tự chứng minh nội dung đúng hoặc người phát hành có thẩm quyền.

Nếu nhận bản giấy, ghi phạm vi bản giấy đang đi cùng kiện hoặc nằm ở cơ sở nào theo quy trình. Bản scan giúp tra cứu nhưng không mặc định thay được bản phải đi cùng hàng. Nếu nhận dữ liệu điện tử, phản hồi hệ thống “đã nhận” chỉ xác nhận tiếp nhận kỹ thuật hoặc tiếp nhận hồ sơ theo nghĩa được định nghĩa; phải tách khỏi kết quả kiểm chấp nhận.

### 4.2. Phạm vi nhiều kiện và lượng dùng chung

Giả sử chứng từ `CT-77` liệt kê mười sản phẩm A. Bảng đóng gói phiên bản 2 phân vào `K-77A` sáu chiếc và `K-77B` bốn chiếc. Khi B chưa được bàn giao, không được ghi mười chiếc đã nhận chỉ vì A có liên kết tới `CT-77`.

Có thể tổ chức đối chiếu bằng bảng:

| Chứng từ/bản | Dòng hàng | Phạm vi kê khai | Phần gắn với kiện | Kết quả kiểm được phép |
|---|---|---:|---|---|
| `CT-77/v1` | A | 10 chiếc | A: 6; B: 4 theo bảng đóng gói v2 | Tài liệu bao phủ mười chiếc khai báo |
| Biên nhận `BG-77` | A | 6 chiếc trong K-77A theo mức kiểm đã thực hiện | Chỉ K-77A | Không suy nhận giữ K-77B |

Nếu công đoạn chỉ nhận kiện niêm phong theo thỏa thuận thì biên nhận có thể xác nhận **một kiện và tình trạng niêm phong**, không được viết lại thành đã kiểm đủ sáu sản phẩm bên trong. Bảng kê mô tả nội dung do bên nào khai; biên nhận mô tả kiểm thực tế ở mức nào; hai lớp này phải giữ riêng.

Khi tách/gộp hoặc đổi nhãn, giữ liên kết nội dung và hồ sơ gốc qua quan hệ trước/sau. Đổi mã vận đơn không tạo thêm lượng trong tài liệu; gửi lại bản PDF không tạo quyền dùng hai lần cho cùng phần hàng. Nếu thay cấu trúc làm phạm vi hồ sơ không còn giải thích được thì phải xét lại phần đó trước cổng tiếp theo.

### 4.3. Lô, sê ri, giá trị và COD không thay nhau

Một chứng từ mang đúng tên sản phẩm nhưng sai lô không tự hỗ trợ truy xuất lô đang gửi. Một danh sách sê ri có đủ số dòng nhưng chứa mã trùng cũng chưa chứng minh đủ cá thể. Kiểm số lượng phải gắn đúng đơn vị: ba hộp khác ba chiếc, khối lượng cả bì khác khối lượng tịnh.

Giá trị trên căn cứ giao dịch, giá trị khai bảo vệ và COD là các đại lượng có mục đích khác nhau. Không tự sao chép trị giá hóa đơn vào tiền phải thu khi giao; không thay trị giá bằng số COD để làm hai màn hình khớp. Nếu có phân bổ COD cho từng kiện, cần căn cứ và chính sách đã được chấp nhận riêng. Khi chỉ giao một phần, phần chưa thu theo kế hoạch không tự trở thành khoản thiếu nộp của nhân viên.

## 5. Kiểm theo nhiều lớp, không chỉ kiểm “có tệp”

Một tuyến kiểm hợp lý cần dừng được ở đúng câu hỏi chưa giải quyết. Có thể dùng bảy lớp dưới đây để phân tích công việc và thiết kế tiêu chí nghiệm thu.

| Lớp kiểm | Câu hỏi cụ thể | Kết quả khi chưa đạt |
|---|---|---|
| 1. Áp dụng | Với mô tả hàng và cấu hình hiện tại, điều kiện này có áp dụng không? | Chờ phân loại/cấu hình; không tự đánh dấu “không cần” |
| 2. Hiện diện và đọc được | Đã nhận đúng loại bản theo hình thức được chấp nhận, xem được nội dung chưa? | Thiếu, không đọc được hoặc sai hình thức |
| 3. Danh tính và nguồn | Bên phát hành/nộp có phù hợp, có thể kiểm căn cứ theo quy trình không? | Chờ xác minh nguồn; không gắn nhãn giả mạo khi chưa có kết luận |
| 4. Nội dung | Tên bên, mô tả, lượng, đơn vị, lô/sê ri và tham chiếu có khớp hồ sơ liên quan không? | Mâu thuẫn có trường cụ thể, chặn đúng phần bị ảnh hưởng |
| 5. Hiệu lực | Bản nào đang được sử dụng, thời hạn/điều kiện áp dụng có được đáp ứng tại mốc xét không? | Chưa đủ hiệu lực hoặc đã có căn cứ rút/thay; giao người xử lý |
| 6. Bao phủ | Chứng từ hỗ trợ toàn bộ hay chỉ một phần hàng/công đoạn? | Chỉ chấp nhận phạm vi đủ căn cứ, phần còn lại giữ mở |
| 7. Quyết định và thực hiện | Ai đã kết luận, được phép nhận/xuất gì, bên thực hiện đã nhận chỉ dẫn chưa? | Chờ phê duyệt hoặc chờ thực hiện; không gọi đã bàn giao |

Trích xuất tự động có thể giúp phát hiện trường trống, khác lượng hoặc sai tham chiếu. Tuy nhiên, chữ đọc được bằng công nghệ không chứng minh bản nguồn thật; một dấu “hợp lệ” về định dạng cũng không chứng minh đủ quyền nhận gửi. Bài toán nghiệp vụ là xác định những kiểm nào được tự động quyết định và những kiểm nào chỉ đề xuất để người có quyền xác nhận.

Nếu hai tài liệu mâu thuẫn, nêu rõ cặp dữ liệu, phiên bản và phạm vi. Không lấy tài liệu mới đến nhất làm đúng mặc định. Ví dụ hóa đơn ghi ba bộ, bảng đóng gói ghi hai bộ: cần bên có thẩm quyền xác nhận lượng/phạm vi và bổ sung bản đúng; nhân viên nhận gửi không tự sửa thành ba cho tiện lấy hàng.

Đối với hồ sơ có yêu cầu kiểm trên hệ thống của bên phát hành, kết quả tra cứu phải có mốc, nguồn và phạm vi phù hợp. Không chia sẻ tài khoản, dữ liệu nhạy cảm hoặc tài liệu khách sang dịch vụ kiểm không được phép. Khi bên kiểm chưa truy cập được nguồn, kết quả là chưa xác minh được, không tự chuyển thành đạt hoặc không đạt.

## 6. Luồng kiểm và kết quả cần mô hình hóa

```mermaid
flowchart TD
    A["Nhận mô tả hàng và yêu cầu dịch vụ"] --> B["Chọn danh mục theo nhóm, tuyến và phiên bản"]
    B --> C["Tiếp nhận bản hồ sơ cùng phạm vi"]
    C --> D["Kiểm hình thức, nguồn, nội dung và hiệu lực"]
    D --> E{"Đủ căn cứ cho cổng hiện tại?"}
    E -->|"Chưa"| F["Ghi thiếu hoặc mâu thuẫn đúng phần hàng"]
    F --> G["Giao người bổ sung hoặc xác minh"]
    G --> C
    E -->|"Đủ"| H["Lưu quyết định chấp nhận có người và căn cứ"]
    H --> I["Kiểm kiện và xác nhận bàn giao thực tế"]
    I --> J["Cho phần được nhận qua công đoạn tiếp theo"]
    J --> K["Có thay đổi: xét lại đúng phạm vi"]
    J --> L["Giao hoặc hoàn với bằng chứng riêng"]
    L --> M["Đối chiếu chứng từ, kết quả hàng và COD"]
    K --> D
```

Mỗi quyết định nên thuộc một trong các nghĩa rõ ràng sau, dù nhãn giao diện có thể khác:

- **Chưa xác định yêu cầu:** chưa chọn được nhóm hoặc còn thiếu căn cứ chọn chính sách.
- **Chờ cung cấp:** đã biết cần gì, chưa nhận bản theo hình thức cần dùng.
- **Chờ xác minh:** có bản nhưng nguồn, nội dung, phạm vi hoặc hiệu lực chưa đủ căn cứ.
- **Đạt tại cổng và phạm vi đã xét:** đủ điều kiện hồ sơ cho phần việc cụ thể.
- **Không đạt theo kết luận:** có lý do và thẩm quyền rõ, kèm hướng xử lý; không xóa bản nộp.
- **Cần xét lại:** thay đổi hàng, tuyến, bản chứng từ hoặc có bằng chứng mới làm ảnh hưởng kết luận cũ.

Trạng thái hồ sơ không thay thế trạng thái nhận giữ. Hàng bị giữ kiểm ở một cơ sở vẫn phải biết đang do ai giữ, tại khu nào và được phép làm gì. Nếu dịch vụ không nhận giữ trước khi hồ sơ đủ thì phải ghi đúng hàng còn ở người gửi; không tạo giả một lần nhập kho để “treo chờ”.

Việc cho phần đủ hồ sơ đi trước chỉ được làm khi chính sách cho tách và có thể tách rõ lượng, chứng từ, trách nhiệm cùng COD. Không dùng khả năng kỹ thuật chia vận đơn để tự cấp quyền chia một lô bị yêu cầu xử lý như một phạm vi không thể tách.

## 7. Bổ sung, gửi lại và sửa sai phải giữ được lịch sử

**Gửi lại cùng bản:** lưu được lần nhận và kết quả đã có; không mở hai yêu cầu kiểm độc lập rồi coi hai lần duyệt là hai lần nhận hàng. Nếu cùng mã bản nhưng nội dung khác, chuyển xung đột để kiểm, không âm thầm ghi đè.

**Bổ sung bản mới:** nối với bản trước, ghi lý do và trường thay đổi. Nếu sửa số lượng, phải đối chiếu phần hàng dự kiến/thực nhận; nếu sửa tên bên nhận, phải xét ảnh hưởng tuyến và chỉ dẫn. Một tệp mới không tự làm thay đổi nội dung các nhãn, bảng kê hoặc nhiệm vụ đã giao xuống thiết bị.

**Đến sai thứ tự:** lưu thời điểm phát hành nếu có, thời điểm nộp, thời điểm hệ thống tiếp nhận và thời điểm kết luận kiểm. Bản v1 đến sau v2 không tự làm lùi kết quả. Ngược lại, một thông báo rút hiệu lực có căn cứ không được bỏ qua chỉ vì bản đến muộn; phải mở kiểm tra ảnh hưởng theo phạm vi.

**Mất kết nối:** nhân viên phải biết chỉ dẫn được lưu trên thiết bị thuộc phiên bản nào và giới hạn quyết định ngoại tuyến. Nếu dịch vụ yêu cầu xác minh trực tuyến trước nhận, mất mạng không được biến thành mặc định đạt. Nếu đã nhận theo điều kiện cho phép, đồng bộ sau phải giữ sự việc và bằng chứng thực tế, không tạo lần nhận thứ hai.

**Phát hiện sai sau khi hàng đã đi:** chặn phần việc kế tiếp khi có thẩm quyền, xác định nơi giữ gần nhất, liên hệ đúng chủ hồ sơ và mở xét lại. Không xóa kết quả bàn giao thật để làm như chưa từng nhận. Nếu cần thu hồi, đổi hướng hoặc hoàn, đó là công việc có phạm vi và bằng chứng riêng.

**Chia sẻ cho đối tác:** xác định đối tác cần loại bản và dữ liệu nào để thực hiện đúng chặng. Không gửi toàn bộ hồ sơ khách khi chỉ cần tham chiếu hoặc tập trường đã được phép. Phản hồi đối tác đã nhận dữ liệu không tự là chấp nhận hồ sơ, và phản hồi chấp nhận hồ sơ không tự là nhận hàng vật lý.

## 8. Ví dụ hoàn chỉnh: nhận một phần khi bảng đóng gói chưa khớp

### 8.1. Dữ kiện và cấu hình dịch vụ giả định

Khách `CH-52` tạo đơn `DH-52`, vận đơn dịch vụ `VD-52` cho ba kiện. Chỉ dùng tiền đồng Việt Nam trong tình huống; cước được thanh toán riêng và không nằm trong COD.

| Kiện dự kiến | Nội dung theo khai báo | COD được khách chấp nhận phân bổ | Hồ sơ cần theo QC-CT-03 |
|---|---|---:|---|
| `K-52A` | Hai áo, mỗi áo 150.000 | 300.000 | Bảng kê/căn cứ giao dịch, nối dòng với kiện |
| `K-52B` | Ba bộ linh kiện thông thường, mỗi bộ 100.000 | 300.000 | Bộ trên và bảng đóng gói có lượng khớp |
| `K-52C` | Hai gói thực phẩm đóng sẵn, mỗi gói 100.000, lô `L-52` | 200.000 | Bộ trên và thông tin truy lô được khách yêu cầu |
| **Tổng** | Ba kiện dự kiến | **800.000** | Kiểm từng phạm vi, không dùng một cờ đầu đơn |

Chính sách giả định cho phép nhận và giao từng kiện; COD chỉ thu cho kiện được người nhận chấp nhận. Chứng từ đủ ở cổng nhận gửi không được dùng thay kiểm kiện. Nhân viên kiểm theo mức đã thống nhất, không tự mở kiện ngoài quyền. Các thông tin số sản phẩm bên trong trong bảng là nội dung đã khai và được kiểm theo quy trình tại điểm xuất của khách, không phải kết luận hãng đã mở kiểm mọi sản phẩm.

Bộ nộp lúc đầu có:

- `GD-52/v1`: căn cứ giao dịch thể hiện hai áo, ba bộ linh kiện và hai gói lô L-52; các dòng cộng 800.000.
- `DG-52/v1`: bảng đóng gói ghi A hai áo, **B hai bộ linh kiện**, C hai gói lô L-52.
- `LO-52/v1`: hồ sơ truy lô được quy trình giả định chấp nhận cho đúng hai gói lô L-52 của C; kết quả kiểm nguồn đã được người có quyền ghi nhận.

Điểm chưa khớp là **B: hai bộ so với ba bộ**, không phải mọi tài liệu đều không có. A và C có thể được xét độc lập vì quy tắc dịch vụ cho phép tách; B chưa đủ căn cứ để xác nhận phạm vi nhận gửi. Khách vẫn đang giữ B trong lúc bổ sung.

### 8.2. Nhật ký và quyết định theo từng mốc

| Mốc | Dữ kiện có bằng chứng | Quyết định và kết quả đúng phạm vi |
|---|---|---|
| D0 08:30 | Tiếp nhận bộ v1, đối chiếu phát hiện B lệch lượng | A/C đủ hồ sơ ở cổng; B chờ xác minh, mở `HS-52B` có người xử lý |
| D0 09:00 | Nhân viên và khách xác nhận bàn giao A, C trong `BG-52-01` | Hãng nhận giữ A/C; B vẫn ở khách, chưa ghi nhận giữ B |
| D0 09:05 | Thiết bị gửi lại cùng kết quả `BG-52-01` | Không nhập A/C lần nữa; giữ lần truyền lại trong lịch sử |
| D0 10:00 | Khách nộp `DG-52/v2` xác nhận B ba bộ, người kiểm chấp nhận sau đối chiếu | Đóng câu hỏi chênh lượng hồ sơ B, không sửa/xóa bản v1 |
| D0 10:20 | B được bàn giao, có xác nhận `BG-52-02` đúng kiện | Nhận giữ B từ mốc này, không ghi hồi tố nhận đủ lúc 09:00 |
| D0 10:25 | Bản DG-52/v1 được một kênh khác tải lên muộn | Nối bản đã biết và lần nộp; không hạ kết quả v2 hay tự mở lại khi chưa có nội dung mới |
| D1 14:00 | Lần `LG-52-01` có POD riêng cho A/C; thu A 300.000 và C 200.000 | A/C giao thành công, tổng thực thu được xác nhận 500.000; B còn mở |
| D1 14:10 | Nhân viên thực hiện `LG-52-02` với B, người nhận vắng | Lần giao không thành công, không thu thêm 300.000; B vẫn được theo dõi nhận giữ |
| D1 15:00 | POD A/C tải lên sau mất mạng; phiếu thu A được gửi hai lần | Áp kết quả theo bằng chứng, không tạo thêm lần giao/khoản thu |
| D2 11:00 | `LG-52-03` giao B, POD hợp lệ; phiếu thu B 300.000 | Ba kiện đã giao; tổng thực thu có căn cứ 800.000 |
| D2 16:00 | Bảng kê có bốn dòng tiền 300.000, 200.000, lặp phiếu A 300.000, B 300.000; quỹ thực nhận 790.000 | Loại ảnh hưởng dòng trùng, đối chiếu phải nộp 800.000 với thực nhận 790.000; mở chênh 10.000 |

Bốn dòng thô cộng **1.100.000**, nhưng không phải bốn khoản thu độc lập. Hai dòng A cùng một khoản thu được gửi lại. Sau khi nối đúng định danh khoản thu và bằng chứng, tổng là 300.000 + 200.000 + 300.000 = **800.000**. Chênh nộp là 800.000 − 790.000 = **10.000**, không phải 310.000. Chưa có dữ kiện về tiền chuyển trả chủ hàng, vì vậy không ghi bước đó đã hoàn tất.

### 8.3. Sản phẩm đầu ra sau tình huống

| Phạm vi | Hồ sơ và kết luận kiểm | Kết quả hàng | Kết quả COD |
|---|---|---|---|
| A | Dùng GD-52/v1 và DG-52/v1, đã đủ tại cổng đã xét | Nhận D0 09:00; giao LG-52-01 | Thực thu 300.000 một lần |
| B | V1 từng mâu thuẫn; v2 được chấp nhận D0 10:00, giữ quan hệ sửa | Nhận D0 10:20; một lần giao thất bại rồi giao LG-52-03 | Không thu ở lần thất bại; thực thu 300.000 ở lần sau |
| C | GD/DG và LO-52 hỗ trợ đúng phạm vi lô theo quy trình | Nhận D0 09:00; giao LG-52-01 | Thực thu 200.000 |
| VD-52 | Từng có kết quả hồ sơ hỗn hợp, không nói nhận đủ từ đầu | Sau D2 11:00 ba kiện đã giao có bằng chứng | Thu 800.000; đối soát nộp chưa xong do thiếu 10.000 |
| HS-52B | Có quyết định giải quyết chênh lượng, bản trước/sau và người kiểm | Không còn chặn B sau khi điều kiện đạt | Không dùng sửa chứng từ để xóa chênh tiền phát sinh sau này |

Một hồ sơ quyết định rút gọn cho B cần thể hiện: câu hỏi “số bộ được đóng trong B là bao nhiêu”, hai bản đang mâu thuẫn, bản bổ sung, bên xác nhận, mốc chấp nhận và phần việc được giải phóng. Bằng chứng nhận giữ B tham chiếu quyết định đã có nhưng vẫn là một sự kiện độc lập lúc 10:20.

Bộ quy tắc nghiệm thu cho ví dụ:

1. Khi B có hai tài liệu lệch lượng, việc A/C đạt không kéo B sang đạt; lỗi hiển thị đúng trường, đúng bản và có chủ hồ sơ.
2. Khi xác nhận BG-52-01, hệ thống chỉ cộng A/C vào tập kiện đã nhận. Gửi lại cùng kết quả không tăng số kiện nhận hay tạo thêm tồn giữ.
3. Khi DG-52/v2 được chấp nhận, giữ v1 trong lịch sử và chỉ thay căn cứ cho phạm vi bị sửa; không thay thời điểm nhận giữ B.
4. Khi v1 đến muộn mà không có sự việc mới, nó không được làm mất quyết định dựa trên v2. Nếu nội dung cùng mã bản lại khác, tạo xung đột để xác minh.
5. Khi chỉ A/C có POD trong LG-52-01, trạng thái tổng là giao một phần; không thu COD B theo số tổng trên GD-52.
6. Khi phiếu thu A lặp, bảng kê vẫn cho phép truy hai lần nhận dữ liệu nhưng chỉ có một khoản thu nghiệp vụ 300.000.
7. Khi quỹ nhận 790.000, giữ hồ sơ thiếu 10.000 có người xử lý. Không giảm tiền khách đã trả và không sửa POD để làm khớp quỹ.

### 8.4. Vì sao chọn cách thiết kế này?

**Thứ nhất, tách điều kiện hồ sơ khỏi nhận giữ** để biết chính xác hàng nào còn ở khách và hàng nào đã vào mạng. Nếu một cờ “đủ giấy” tự làm đủ ba kiện đã nhận, hệ thống sẽ gán trách nhiệm giữ B cho hãng trước khi có bàn giao.

**Thứ hai, nối theo dòng và kiện** để xử lý được mâu thuẫn cục bộ mà không giữ vô lý phần đã đủ. Quyền cho A/C đi trước đến từ chính sách tách đã chốt, không đến từ việc có thể bấm nút chia vận đơn.

**Thứ ba, giữ phiên bản và mốc kết luận** để giải thích cả quyết định ban đầu lẫn quyết định sau bổ sung. Không xóa bản sai vì nó là căn cứ khiến B chờ kiểm tại thời điểm đó.

**Thứ tư, giữ kết quả hàng và COD độc lập** để tài liệu hỗ trợ lượng/giá trị không thay thế phiếu thu, POD hoặc xác nhận quỹ. Có đủ hồ sơ và giao đủ chưa phải đã đối soát xong.

**Nhánh biên độc lập:** nếu sau khi C được nhận có thông báo chính thức cho biết LO-52 cần xét lại, không cộng thêm sự kiện này vào nhật ký chính và không xóa bàn giao C. Mở hồ sơ xét lại đúng C/lô L-52, xác định người giữ gần nhất, người được quyết định chặn công đoạn và việc cần làm tiếp. Chưa có kết luận thì không tự gắn nhãn “hàng giả”, tự thu hồi toàn bộ đơn hay coi POD của A mất hiệu lực.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ cần tải đủ số tệp thì đánh dấu đạt | Tệp không đọc được, sai nhóm hoặc sai phạm vi vẫn cho hàng qua | Tách hiện diện khỏi kết quả kiểm, nêu yêu cầu và bản chứng minh từng điều kiện |
| Dùng cùng bộ bắt buộc cho mọi nhóm và tuyến | Chặn hàng không cần loại tài liệu đó, bỏ sót yêu cầu riêng | Chọn danh mục theo nhóm/tuyến/dịch vụ/cổng và phiên bản được phê duyệt |
| Có hóa đơn thì mặc định hãng đã nhận hàng | Hàng chưa giao bị tính vào mạng và gán sai bên giữ | Tách quyết định hồ sơ, kiểm kiện và xác nhận nhận giữ |
| Một kiện đạt kéo cả vận đơn sang đạt | Kiện thiếu hồ sơ bị cho đi hoặc không còn đầu mối bổ sung | Giữ kết quả theo phạm vi; tổng hợp với phần đạt, phần chờ và quyền tách |
| Bản mới đến nhất luôn thắng | Bản cũ tải muộn ghi đè kết quả mới; nội dung sửa không có người duyệt | Nối phiên bản, so nội dung, áp quy tắc hiệu lực và lưu quyết định |
| Sửa lượng trên bảng kê cho khớp ngay tại quầy | Mất dữ liệu gốc, không biết ai xác nhận hàng thật | Yêu cầu bên có quyền bổ sung; giữ vết trước/sau và kiểm phần bị ảnh hưởng |
| Coi số tiền tài liệu là COD đã thu | Giao một phần vẫn ghi đủ tiền; thu trùng khi đồng bộ lại | Chỉ ghi thực thu theo khoản có bằng chứng, gắn đúng kiện/lần giao và đối soát quỹ riêng |
| Có lỗi hồ sơ thì xóa trạng thái bàn giao cũ | Không truy được trách nhiệm khi hàng đã đi, mất căn cứ xử lý sự cố | Giữ sự kiện thật, mở xét lại/chặn bước tới theo thẩm quyền và lưu hành động tiếp theo |

## Bài thực hành

### Bài 1 — Một tài liệu bao phủ hai kiện, nhưng chỉ nhận một kiện

Đơn `DH-61` khai sáu bộ hàng thông thường, đóng A bốn bộ và B hai bộ. Theo dịch vụ giả định, mỗi kiện cần bảng đóng gói khớp trước khi nhận. Chứng từ giao dịch ghi sáu bộ, bảng đóng gói ghi A bốn bộ và B **một bộ**. Khách đồng ý cho nhận từng kiện và vẫn giữ B. Lúc 09:00 có xác nhận nhận A, không có xác nhận nhận B.

Hãy lập bảng gồm trạng thái hồ sơ, nhận giữ và việc tiếp theo của A/B; viết hai tiêu chí nghiệm thu để ngăn việc ghi đã nhận đủ sáu bộ và để không chặn A vì lỗi riêng của B.



### Bài 2 — Phiên bản đến muộn sau khi hàng đã qua cổng

Dịch vụ giả định yêu cầu danh sách sê ri được chấp nhận trước xuất chặng. `DS-62/v1` có hai mã S1, S2. Bản v2 sửa S2 thành S3 sau khi kho đối chiếu hàng và người có quyền duyệt lúc 10:00. Kiện được xuất đúng S1, S3 lúc 10:20. Lúc 11:00, một thiết bị tải lại v1; lúc 11:10 xuất hiện bản có cùng mã v2 nhưng ghi S1, S4, chưa rõ nguồn.

Hãy nêu quyết định cho từng bản nhận muộn, hồ sơ ảnh hưởng cần mở và điều không được sửa trên lịch sử xuất chặng. Phân biệt chờ xác minh nguồn với kết luận hàng sai.



### Bài 3 — Hồ sơ đủ, giao một phần và bảng kê thu có dòng lặp

Hai kiện A/B có hồ sơ đã đạt cho cổng đã xét. COD phân bổ được phê duyệt A 450.000, B 150.000; cho phép giao tách. A giao có POD và phiếu thu `PT-63A` 450.000. B giao không thành công, không thu. Thiết bị gửi PT-63A hai lần; bảng kê thô có hai dòng 450.000. Quỹ xác nhận nhận 440.000. Không có dữ kiện chuyển trả tiền cho chủ hàng.

Hãy tính thực thu được xác nhận, khoản còn theo kế hoạch nhưng chưa thu và chênh nộp. Lập ba kết luận không được gộp: kết quả hồ sơ, kết quả hàng và kết quả tiền.



### Bài 4 — Rút căn cứ một phần khi thiết bị đang ngoại tuyến

Dịch vụ giả định chỉ cho xuất chặng sau khi danh sách sê ri được chấp nhận và không có thông báo xét lại đang hiệu lực. Bản `DS-64/v2` bao phủ X có S8 và Y có S9, được kiểm và chấp nhận lúc 09:30. X được bàn giao xuất chặng đúng quy trình lúc 09:50. Lúc 10:00, người phụ trách nhận được thông báo đã xác minh từ nguồn có thẩm quyền, yêu cầu xét lại **chỉ dòng S9 của Y**; chưa có kết luận S9 sai. Nhân viên giữ thiết bị ngoại tuyến chưa biết thông báo, vẫn bàn giao Y cho nhà thầu lúc 10:10 theo bản lưu v2. Biên nhận hai bên xác nhận đúng Y và nhà thầu nhận giữ từ 10:10. Máy chủ nhận biên nhận lúc 10:25, rồi nhận lại cùng DS-64/v2 lúc 10:30. Chưa có dữ kiện Y đã giao người nhận cuối.

Lập bảng kết luận cho X/Y tại 10:30, tách điều kiện hồ sơ, nhận giữ và việc tiếp theo. Nêu cách xử lý bản v2 tải lại, chỉ ra lịch sử nào không được xóa, và viết ba tiêu chí nghiệm thu để không giải phóng Y chỉ vì có bản cũ hoặc ghi giả rằng Y vẫn ở kho gốc.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Phạm vi hồ sơ và nhận giữ:** A đủ căn cứ ở cổng và đã được nhận đúng phạm vi; B chờ làm rõ chênh một so với hai, còn ở khách. Chứng từ tổng sáu bộ không được sao chép thành lượng đã kiểm/đã nhận. Nếu công đoạn nhận chỉ xác nhận kiện niêm phong, báo cáo phải giữ đúng mức xác nhận đó. Khi bổ sung bản đúng cho B, vẫn cần bàn giao thật trước khi chuyển bên giữ.

   | Kiện | Hồ sơ tại cổng nhận | Nhận giữ tại 09:00 | Việc tiếp theo |
   |---|---|---|---|
   | A | Đủ theo bộ căn cứ đã đối chiếu | Đã nhận A theo mức kiểm được ghi | Cho A đi tiếp nếu các điều kiện khác đạt |
   | B | Chờ giải thích chênh lượng 1/2 | Chưa nhận; khách vẫn giữ | Bổ sung bản đúng, chấp nhận rồi xác nhận bàn giao riêng |

   Hai tiêu chí: (a) xác nhận bàn giao A không thêm B vào tập kiện đã nhận, không báo sáu bộ đã được hãng kiểm nhận; (b) lỗi phạm vi B không chặn A khi chính sách cho tách và A đủ các điều kiện khác. Lý do là lượng khai báo, kết luận hồ sơ và mức kiểm thực tế là ba dữ kiện khác nhau.

2. **Bài 2 — Bản đến muộn và xung đột cùng phiên bản:** v1 được nối vào lịch sử, không tự hạ căn cứ v2 đã chấp nhận. Bản cùng mã v2 khác nội dung là xung đột, cần lưu bản nhận, nguồn, mốc và người xử lý; không tự dùng S4 thay S3. Chưa có kết luận mới thì không sửa sự kiện xuất thật hoặc khẳng định đã xuất sai. Phần việc tiếp theo có cần tạm chặn phải do vai trò được giao quyền quyết định theo quy trình.

   Hồ sơ ảnh hưởng phải gắn DS-62, S3/S4, đúng kiện/chặng, bản v2 đã duyệt và bản xung đột nhận 11:10, nguồn nộp, người kiểm cùng người quyết định bước tiếp. Giữ biên nhận xuất 10:20 theo S1/S3 và lịch sử v1/v2; nếu kết luận sau đó thay đổi thì thêm quan hệ xét lại và tác vụ được duyệt, không sửa biên nhận thành S1/S4. Chờ kiểm nguồn là chưa đủ căn cứ kết luận, khác với đã chứng minh hàng sai.

3. **Bài 3 — Ba lớp kết quả độc lập:** thực thu 450.000, không phải 900.000; COD B 150.000 chưa thu, không phải thiếu nộp. Chênh nộp của khoản đã thu là 450.000 − 440.000 = 10.000. Hồ sơ đạt không làm B giao thành công; POD A không chứng minh đã nộp đủ hoặc đã chuyển chủ hàng. Giữ liên kết hai bản gửi với một khoản thu và mở việc xử lý chênh có người chịu trách nhiệm.

   | Lớp đối chiếu | Kết luận có căn cứ | Phần còn mở |
   |---|---|---|
   | Hồ sơ | A/B đạt ở cổng đã xét | Không suy đạt mọi cổng về sau |
   | Hàng | A đã giao, B chưa giao; tổng là giao một phần | B tiếp tục theo quy tắc giao lại hoặc quyết định khác |
   | Tiền | Thực thu 450.000; quỹ nhận 440.000; thiếu nộp 10.000 | COD kế hoạch B 150.000 chưa thu; chưa biết chuyển chủ hàng |

   Không cộng 150.000 của B vào thiếu nộp vì khoản đó chưa phát sinh thực thu; không cộng hai bản PT-63A vì chúng mô tả cùng khoản thu.

4. **Bài 4 — Xét lại phạm vi Y, bảo toàn bàn giao thật:** bảng tại 10:30 phải tách điều kiện đã bị xét lại khỏi sự việc nhận giữ đã có bằng chứng.

   | Phạm vi | Kết luận hồ sơ | Nhận giữ đã được xác nhận | Việc tiếp theo |
   |---|---|---|---|
   | X/S8 | Thông báo không phủ X, không tự rút căn cứ X | Bên nhận chặng theo biên nhận 09:50 | Tiếp tục theo các điều kiện còn hiệu lực; không mở lỗi cho X chỉ vì chung DS-64 |
   | Y/S9 | Căn cứ đang xét lại từ 10:00; chưa kết luận sê ri sai | Nhà thầu nhận Y lúc 10:10; không còn căn cứ nói kho gốc đang giữ | Chủ hồ sơ phối hợp điều phối/nhà thầu xác định vị trí, áp kiểm soát bước kế tiếp theo thẩm quyền và bổ sung căn cứ |

   Bản v2 lúc 10:30 là bản đã biết được gửi lại, không phải quyết định hủy thông báo xét lại. Giữ cả quyết định 09:30, thông báo 10:00, phiên bản nhân viên dùng, biên nhận 10:10 và mốc đồng bộ 10:25 để điều tra vì sao cổng không ngăn được Y; không xóa biên nhận hoặc ghi lại thành chưa xuất. Lệnh yêu cầu chặn cũng chưa chứng minh nhà thầu đã chặn, cần xác nhận thực hiện riêng.

   Ba tiêu chí: (a) gửi lại cùng DS-64/v2 không giải phóng cổng Y khi thông báo xét lại còn hiệu lực; (b) tiếp nhận biên nhận 10:10 giữ đúng nhà thầu nhận giữ, không tự ghi Y đang ở kho gốc hoặc đã giao cuối; (c) quyết định/chỉ dẫn mới chỉ áp cho Y/S9, có người duyệt và xác nhận hành động tiếp theo, không sửa lịch sử X. Đây là xử lý xung đột hồ sơ và thực hiện, không phải kết luận vi phạm hay bồi thường.

</details>

## 9. Câu hỏi cần chốt với đơn vị vận hành

Trước khi chuyển mô tả thành cấu hình, cần có câu trả lời đủ cụ thể cho các điểm sau:

- Ai sở hữu danh mục yêu cầu theo nhóm hàng và cập nhật khi tuyến/đối tác thay đổi?
- Điều kiện nào cho lưu nháp, điều kiện nào chặn nhận giữ, điều kiện nào chỉ xét trước xuất chặng?
- Những hình thức bản nào được chấp nhận trong từng tình huống, ai xác nhận việc thay thế bản?
- Nếu một bộ hồ sơ bao phủ nhiều kiện, doanh nghiệp cho tách phần đã đủ bằng cách nào?
- Nhân viên thực tế kiểm đến mức kiện hay sản phẩm/lô/sê ri; điều gì chỉ là khai báo của khách?
- Ai được duyệt ngoại lệ kiểm soát nội bộ và trường hợp nào bắt buộc chuyển người có chuyên môn khác?
- Thiếu mạng thì công việc nào được làm, giới hạn nào bắt buộc chờ và thiết bị hiển thị căn cứ cũ ra sao?
- Khi bổ sung, rút hoặc đính chính sau xuất chặng, ai quyết định ảnh hưởng và ai xác nhận hành động kế tiếp đã hoàn thành?
- Bên tiếp theo cần nhận dữ liệu gì, quyền chia sẻ và yêu cầu lưu hồ sơ được xác lập như thế nào?
- Báo cáo cần trả lời theo mốc đã biết lúc đó hay theo kết quả hồi cứu; cách lưu hai góc nhìn để không viết lại lịch sử?

## Câu hỏi tự kiểm tra

1. Vì sao số tệp đã nộp không phải thước đo đủ hồ sơ?
2. Một bảng kê có phạm vi mười sản phẩm có chứng minh hãng đã nhận đủ mười sản phẩm không? Cần biết thêm gì?
3. Bản cũ đến muộn khác với thông báo có căn cứ rút hiệu lực ở điểm nào?
4. Vì sao người duyệt ngoại lệ nội bộ không tự có quyền miễn một điều kiện pháp lý?
5. Một kiện đã đủ hồ sơ, có POD nhưng bảng kê quỹ thiếu tiền: có thể sửa kết luận hồ sơ để làm khớp tiền không?
6. Trong lúc chưa xác minh được nguồn, vì sao hệ thống vẫn cần người giữ hàng và chủ hồ sơ riêng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một tệp có thể hỗ trợ nhiều điều kiện, nhiều tệp có thể cùng hỗ trợ một điều kiện, và tệp có thể không đọc được hoặc sai phạm vi. Cần kiểm yêu cầu nào được đáp ứng bằng bản nào, không chỉ đếm tên tệp.
2. Không. Cần liên kết phần hàng với kiện, kết quả đối chiếu và bằng chứng nhận thực tế ở mức đã kiểm. Nhận một kiện niêm phong không chứng minh đã mở kiểm đủ sản phẩm bên trong.
3. Bản cũ thường chỉ bổ sung lần nhận dữ liệu của căn cứ đã biết; nó không tự thay quyết định đang hiệu lực. Thông báo rút có nguồn và phạm vi được xác minh là dữ kiện mới ảnh hưởng căn cứ, nên phải xét lại dù đến muộn; vẫn giữ lịch sử và bàn giao thật.
4. Quyền duyệt phụ thuộc nguồn yêu cầu và phạm vi được giao. Ngoại lệ kiểm soát nội bộ không cấp quyền bỏ qua nghĩa vụ pháp lý; cần chuyển cấp đúng người có chuyên môn và căn cứ, không cung cấp nút bỏ qua chung.
5. Không. Hồ sơ hỗ trợ điều kiện nhận, POD hỗ trợ kết quả giao, còn đối soát dựa trên khoản thu và tiền quỹ thực nhận. Mở chênh tiền có phạm vi và người xử lý; không sửa tài liệu hoặc xóa POD để che phần thiếu nộp.
6. Chủ hồ sơ chịu trách nhiệm làm rõ câu hỏi và xin quyết định; người giữ hàng chịu trách nhiệm công việc nhận giữ theo bàn giao. Nguồn chưa xác minh không làm hàng biến mất hoặc tự quay về bên trước; tách vai trò giúp không bỏ trống bảo quản và chuyển cấp.

</details>

## Checklist nghiệm thu

- [ ] Danh mục yêu cầu nêu rõ nhóm hàng, tuyến, dịch vụ, cổng và phiên bản áp dụng.
- [ ] Mỗi yêu cầu có nguồn và người kết luận; quyền ngoại lệ không bị dùng để bỏ qua yêu cầu ngoài thẩm quyền.
- [ ] Bản chứng từ có định danh, nguồn nộp, lần nhận và quan hệ trước/sau khi được bổ sung.
- [ ] Phạm vi tài liệu nối được tới dòng hàng, lô/sê ri và kiện mà không nhân đôi lượng dùng chung.
- [ ] Kết quả kiểm nêu trường thiếu hoặc mâu thuẫn, mức chặn và chủ công việc tiếp theo.
- [ ] Cho phần đạt đi trước chỉ khi có quyền tách và tách được hàng, trách nhiệm cùng COD.
- [ ] Nhận giữ/giao/hoàn được xác nhận bằng sự việc riêng, không sinh từ cờ đủ hồ sơ hoặc mã vận đơn.
- [ ] Bản gửi lại và bản đến sai thứ tự không làm tăng số kiện, đổi căn cứ mới hoặc tạo thêm khoản thu.
- [ ] Thông báo xét lại sau bàn giao giữ lịch sử thật, có quyết định kiểm soát và xác nhận thực hiện bước kế tiếp.
- [ ] Báo cáo tách COD kế hoạch, thực thu, quỹ thực nhận và chuyển chủ hàng, chỉ rõ phần chưa biết và chênh lệch.

## 10. Ghi nhớ

Kiểm chứng từ không kết thúc ở danh sách tệp. Một quyết định dùng được phải nối **yêu cầu có nguồn → bản hồ sơ → phần hàng → kết quả kiểm → người quyết định → công đoạn được phép thực hiện**. Những phần thiếu, mâu thuẫn hoặc chưa xác minh phải có phạm vi và chủ công việc, không biến thành một trạng thái “lỗi giấy tờ” chung cho cả đơn.

Luôn giữ riêng ba lớp: đủ điều kiện hồ sơ, nhận/giao hàng thực tế và thu/nộp COD. Nhờ vậy, việc nhận một phần, sửa phiên bản, gửi trùng, dữ liệu đến muộn hoặc mất kết nối không làm tăng giả lượng hàng, đổi sai bên giữ hay xóa chênh lệch tiền.

## Tài liệu tham khảo

- [UPS Việt Nam — How to Create a Commercial Invoice](https://www.ups.com/vn/en/shipping/international-shipping/commercial-invoice): tra cứu vai trò và dữ liệu của hóa đơn thương mại trong dịch vụ xuyên biên giới của UPS; không áp thành danh mục bắt buộc cho ví dụ nội địa hoặc mọi tuyến.
- [DHL Việt Nam — Commercial Invoice guide for international shipping](https://www.dhl.com/discover/en-vn/logistics-advice/import-export-advice/commercial-invoice): tham khảo quan hệ giữa dữ liệu hàng, bên giao dịch, lượng/giá trị và chất lượng thông tin; không dùng nguồn này thay việc xác minh yêu cầu pháp lý cho một lô cụ thể.
- [GS1 — What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): tham khảo cách nhìn sự kiện gắn đối tượng, thời điểm, địa điểm và bối cảnh qua nhiều tổ chức; không phải chuẩn quy định bộ chứng từ hay chính sách COD giả định trong bài.
