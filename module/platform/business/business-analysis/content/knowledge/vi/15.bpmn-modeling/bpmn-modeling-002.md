# Sử dụng pool, lane, task và subprocess để mô tả trách nhiệm

Một sơ đồ quy trình hữu ích phải trả lời được ba câu hỏi: ai tham gia, ai thực hiện công việc và công việc đang được mô tả ở mức chi tiết nào. Trong BPMN, pool, lane, task và subprocess hỗ trợ các câu hỏi đó theo những cách khác nhau. Nếu dùng chúng như các hình trang trí tương đương, sơ đồ có thể trông rõ ràng nhưng vẫn gây hiểu nhầm về trách nhiệm và điểm bàn giao.

Với Business Analyst (BA), việc chọn đúng các phần tử này giúp nối kết thông tin khảo sát với yêu cầu triển khai: nhóm nào tiếp nhận phiếu, ai bổ sung hồ sơ, ai có trách nhiệm ra quyết định và phần nào cần mở chi tiết để đặc tả. Bài học sử dụng tình huống duyệt phiếu đề nghị chi để thực hành. Đây là mô hình phục vụ phân tích nghiệp vụ; một sơ đồ BPMN chưa tự xác định đầy đủ quyền truy cập, cấu hình hệ thống hay tiêu chí nghiệm thu.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt participant được thể hiện bằng pool với vai trò nội bộ được thể hiện bằng lane.
- Đặt task vào đúng nơi thực hiện và đặt tên task theo kết quả nghiệp vụ cần tạo ra.
- Chọn giữa task và subprocess dựa trên mục đích, mức chi tiết của mô hình.
- Dùng sequence flow và message flow đúng ranh giới.
- Mô tả điểm bàn giao giữa các vai trò mà không suy diễn thêm quyền duyệt hoặc chính sách chưa được xác nhận.
- Gắn dữ liệu trách nhiệm, thời điểm phân công và thời điểm bắt đầu xử lý với việc đo thời gian chờ, tỷ lệ sai cấp.

## 2. Bốn phần tử giải quyết bốn nhu cầu khác nhau

| Phần tử | Ý nghĩa chính | Câu hỏi giúp trả lời | Điều không thể kết luận chỉ từ hình vẽ |
|---|---|---|---|
| Pool | Thể hiện một participant trong mô hình cộng tác | Những bên nào tham gia và trao đổi với nhau? | Mỗi phòng ban bắt buộc phải có một pool riêng |
| Lane | Phân vùng các hoạt động trong một process, thường theo vai trò hoặc đơn vị chịu trách nhiệm | Hoạt động này thuộc trách nhiệm thực hiện của vai trò nào? | Vai trò đó có mọi quyền truy cập, quyền phê duyệt hoặc trách nhiệm pháp lý liên quan |
| Task | Một hoạt động không được phân rã thêm trong mô hình hiện tại | Cần hoàn thành công việc cụ thể nào? | Công việc luôn ngắn, chỉ có một thao tác màn hình hoặc không thể phân rã ở mô hình khác |
| Subprocess | Một hoạt động có cấu trúc quy trình bên trong | Có thể gom nhóm những bước nào để đọc tổng quan và mở chi tiết khi cần? | Đây là một participant khác hoặc một đơn vị tổ chức mới |

Pool và lane giúp diễn đạt ranh giới tham gia, trách nhiệm. Task và subprocess giúp diễn đạt công việc, mức phân rã. Không thể dùng một chiều để thay thế chiều còn lại: tạo thêm lane không làm công việc chi tiết hơn; tạo subprocess không tự trả lời ai thực hiện các bước bên trong.

## 3. Pool: xác định bên tham gia và ranh giới quy trình

### 3.1. Bắt đầu từ phạm vi khảo sát

Pool biểu diễn một participant. Participant có thể là một tổ chức, một vai trò hoặc một bên tham gia khác, tùy phạm vi mô hình. Không có quy tắc rằng mỗi người, mỗi phòng ban hay mỗi phần mềm đều phải là một pool.

Ví dụ, nếu BA khảo sát một quy trình duyệt chi nội bộ được điều phối xuyên suốt trong doanh nghiệp, có thể dùng một pool **Doanh nghiệp — xử lý phiếu đề nghị chi**. Người đề nghị, kế toán tiếp nhận, trưởng bộ phận và giám đốc là các lane trong pool đó.

Nếu phạm vi mở rộng sang trao đổi với ngân hàng, ngân hàng có thể là một participant riêng. Khi đó, một pool khác thể hiện ngân hàng và message flow thể hiện thông điệp giữa doanh nghiệp với ngân hàng. Việc mở rộng này chỉ có ý nghĩa khi nghiệp vụ thực sự có tương tác cần mô tả; không cần đưa ngân hàng vào bài toán chỉ vì phiếu đề nghị chi có số tiền.

BA nên xác định trước:

1. Điểm bắt đầu và kết thúc của quy trình đang phân tích.
2. Bên nào thực hiện quy trình thuộc phạm vi mô hình.
3. Bên nào tương tác nhưng có quy trình riêng, ngoài phạm vi điều phối đang mô tả.
4. Bên nào cần mở các bước nội bộ và bên nào chỉ cần thể hiện giao tiếp.

### 3.2. Pool có chi tiết và pool không mở chi tiết

Một pool có thể hiển thị quy trình bên trong, thường được gọi là cách nhìn white box. Một pool không hiển thị quy trình bên trong là cách nhìn black box: người đọc biết participant tồn tại và trao đổi thông điệp, nhưng không biết hoặc không cần biết các bước nội bộ của bên đó.

Ví dụ giả định ngoài quy trình duyệt chi: doanh nghiệp gửi yêu cầu xác minh cho một đối tác dịch vụ và nhận kết quả. Nếu BA chỉ khảo sát phía doanh nghiệp, có thể để pool đối tác không mở chi tiết. Không tự điền các bước xử lý nội bộ của đối tác khi chưa có dữ liệu khảo sát.

### 3.3. Phần mềm không mặc nhiên là participant riêng

Nếu hệ thống nội bộ chỉ tự động thực hiện một bước trong quy trình của doanh nghiệp, BA có thể mô tả bước đó bằng task phù hợp trong cùng process. Việc hệ thống có màn hình, API hoặc cơ sở dữ liệu riêng chưa đủ để kết luận cần một pool riêng.

Nếu mục tiêu phân tích là sự cộng tác giữa các hệ thống có quy trình riêng, việc mô hình hóa chúng bằng các participant riêng có thể phù hợp. Cần nêu rõ ranh giới đã chọn và giữ nhất quán. Không vừa dùng một hệ thống như lane thực hiện nội bộ, vừa dùng chính nó như một pool độc lập cho cùng một trách nhiệm mà không giải thích sự khác nhau.

## 4. Lane: làm rõ trách nhiệm trong một quy trình

### 4.1. Chọn một tiêu chí phân vùng dễ hiểu

Lane thường mang tên vai trò như **Người đề nghị**, **Kế toán tiếp nhận**, **Trưởng bộ phận**, **Giám đốc**. Cách đặt tên theo vai trò giúp mô hình tiếp tục có ý nghĩa khi nhân sự thay đổi.

Có thể phân vùng theo đơn vị hoặc tiêu chí khác nếu phù hợp mục đích khảo sát. Tuy nhiên, sơ đồ cần giải thích tiêu chí đó. Một tập lane gồm “Phòng tài chính”, “Nguyễn Văn A”, “ERP” và “Xử lý nhanh” đang trộn đơn vị, cá nhân, công cụ và nhóm ưu tiên; người đọc khó biết vị trí của task thực sự mang ý nghĩa gì.

Trong bài học, lane trả lời câu hỏi **vai trò nào thực hiện hoạt động**. Những trách nhiệm khác, như chủ sở hữu quy trình, người chịu trách nhiệm cuối cùng, người được tham vấn hoặc người nhận thông báo, có thể cần một bảng trách nhiệm riêng. Không nên suy ra toàn bộ quan hệ đó chỉ từ vị trí của một task.

### 4.2. Một task cần có người thực hiện rõ ràng

Task **Bổ sung chứng từ** thuộc lane Người đề nghị nếu người đề nghị thực hiện công việc này. Task **Kiểm tra chứng từ** thuộc lane Kế toán tiếp nhận nếu kế toán là người kiểm tra. Hai hoạt động sử dụng cùng một hồ sơ nhưng không có cùng trách nhiệm.

Nếu mô tả ban đầu ghi “kế toán và người đề nghị xử lý hồ sơ”, BA cần hỏi rõ kết quả từng bên tạo ra. Có thể phải tách thành các task như **Yêu cầu bổ sung chứng từ**, **Bổ sung chứng từ** và **Kiểm tra chứng từ bổ sung**. Không đặt một task nằm lưng chừng giữa hai lane để thay cho việc làm rõ trách nhiệm.

Nếu nghiệp vụ thực sự đòi hỏi nhiều người tham gia một hoạt động, cần mô tả cơ chế tham gia hoặc phân rã phù hợp. Không tự biến sự phối hợp thành hai bước bắt buộc hay xử lý song song khi chưa có căn cứ.

### 4.3. Lane không thay thế quy tắc cấp quyền

Đặt task **Xem xét và quyết định phiếu** vào lane Giám đốc diễn đạt vai trò thực hiện. Nó chưa trả lời được:

- Ai được thay giám đốc khi vắng mặt?
- Hệ thống xác thực người dùng và kiểm tra vai trò như thế nào?
- Người lập phiếu có được đồng thời là người duyệt hay không?
- Có cơ chế ủy quyền, giới hạn riêng hoặc kiểm soát xung đột lợi ích hay không?

Đó là các yêu cầu cần khảo sát riêng. Trong tình huống của bài học, chỉ sử dụng quy tắc cấp duyệt đã được cung cấp; không bổ sung cơ chế ủy quyền hoặc ngoại lệ.

## 5. Sequence flow và message flow: nhìn ranh giới trước khi nối

| Quan hệ cần diễn đạt | Cách nối phù hợp | Ví dụ |
|---|---|---|
| Thứ tự thực hiện giữa các hoạt động trong cùng pool | Sequence flow | Kế toán phân công phiếu → trưởng bộ phận xem xét phiếu |
| Chuyển từ lane này sang lane khác trong cùng pool | Vẫn là sequence flow | Người đề nghị bổ sung chứng từ → kế toán kiểm tra lại |
| Trao đổi giữa các participant thuộc các pool khác nhau | Message flow | Doanh nghiệp gửi yêu cầu → đối tác tiếp nhận yêu cầu |
| Hồ sơ được một task sử dụng hoặc tạo ra | Có thể thể hiện bằng data object và data association | Task kiểm tra chứng từ sử dụng bộ chứng từ của phiếu |

Hai nguyên tắc cần giữ:

- Sequence flow không đi xuyên từ pool này sang pool khác.
- Message flow không dùng để nối hai lane trong cùng pool.

Trong nghiệp vụ, hai nhân viên có thể gửi email cho nhau. Điều đó không làm message flow trở thành cách nối đúng giữa hai lane nội bộ. Sơ đồ vẫn dùng sequence flow để thể hiện thứ tự trong process; phương tiện bàn giao như email có thể được diễn đạt trong task hoặc phần mô tả.

Nếu có hai pool riêng, mỗi pool có luồng điều khiển của mình. Một bên gửi thông điệp và bên kia tiếp nhận thông điệp; không nối hai bên bằng một đường sequence flow liên tục như thể chúng dùng chung một process.

Data association cũng không thay thế sequence flow. Hình tài liệu nối với task chỉ nói về dữ liệu liên quan, không khẳng định task nào chạy trước task nào.

## 6. Task: mô tả một kết quả công việc ở mức đang phân tích

### 6.1. Đặt tên bằng động từ và đối tượng

Tên task nên giúp người đọc hiểu công việc cần hoàn thành, không chỉ biết đối tượng xuất hiện ở bước đó.

| Tên còn mơ hồ | Tên rõ hơn | Kết quả cần hiểu được |
|---|---|---|
| Hồ sơ | Kiểm tra tính đầy đủ của chứng từ | Có kết luận chứng từ đủ hay thiếu |
| Trưởng bộ phận | Xem xét và quyết định phiếu | Có quyết định của cấp được phân công |
| Hệ thống | Phân công phiếu đến cấp duyệt | Có vai trò nhận phiếu và thời điểm phân công |
| Cập nhật | Ghi nhận quyết định xử lý phiếu | Quyết định được lưu gắn với mã phiếu |

Task thường thể hiện bằng hình chữ nhật bo góc. Khi cần, kiểu task bổ sung thông tin về cách thực hiện. Chẳng hạn, user task mô tả công việc của con người được hỗ trợ bởi ứng dụng; service task mô tả công việc do dịch vụ hoặc ứng dụng tự động thực hiện. Không cần chọn một kiểu tự động hóa chỉ để sơ đồ trông đầy đủ.

Trong ví dụ, **Phân công phiếu đến cấp duyệt** có thể do kế toán làm hoặc do hệ thống thực hiện. Dữ kiện nghiệp vụ chưa quyết định kiến trúc này. Bài học sẽ nêu rõ giả định khi chọn kế toán làm người phân công, thay vì biến giả định đó thành yêu cầu bắt buộc.

### 6.2. Một task không nhất thiết là một thao tác màn hình

**Xem xét và quyết định phiếu** có thể bao gồm đọc hồ sơ, xem số tiền và nhập kết quả. Nếu mục đích là làm rõ điểm bàn giao giữa các vai trò, một task có thể đủ.

Nếu mục đích là đặc tả quy trình xem xét có nhiều bước độc lập, nhiều điều kiện hoặc nhiều người tham gia, cần mở chi tiết hơn. Quyết định dùng task hay subprocess dựa vào thông tin người đọc cần, không dựa vào số phút thực hiện hoặc số lần bấm nút.

Gateway và task cũng không thay thế nhau. Gateway rẽ nhánh theo điều kiện đã có; task tạo ra công việc hoặc kết quả cần thiết. Một gateway ghi “Số tiền hợp lệ?” không tự bảo đảm có cơ chế kiểm tra dữ liệu. Mô hình cần làm rõ bước kiểm tra và giá trị kết quả được dùng để chọn nhánh.

## 7. Subprocess: giữ sơ đồ tổng quan gọn và vẫn truy được chi tiết

### 7.1. Khi nào nên gom thành subprocess?

Có thể dùng subprocess khi một nhóm bước có mục đích rõ ràng, có đầu vào, đầu ra và cần được đọc ở hai mức chi tiết.

Ví dụ, **Kiểm tra điều kiện đầu vào của phiếu** gồm:

1. Kiểm tra số tiền có phải số nguyên dương hay không.
2. Chỉ khi số tiền hợp lệ, kiểm tra chứng từ.
3. Trả về kết quả để quy trình bên ngoài xử lý tiếp.

Tên subprocess diễn đạt mục đích của cả nhóm. Các bước bên trong giải thích cách đạt mục đích đó. Không gom những hoạt động không liên quan chỉ vì chúng nằm gần nhau trên trang.

### 7.2. Thu gọn và mở rộng không phải hai quy trình khác nhau

Subprocess thu gọn thường có dấu cộng nhỏ ở phần dưới của hình hoạt động. Người đọc biết có chi tiết bên trong nhưng chưa nhìn thấy chúng. Subprocess mở rộng hiển thị các bước bên trong khung của nó.

Hai cách hiển thị phải nhất quán về đầu vào, đầu ra và ý nghĩa nghiệp vụ. Không để sơ đồ tổng quan nói “đủ điều kiện mới chọn cấp duyệt” nhưng sơ đồ chi tiết lại phân công người duyệt trước khi kiểm tra chứng từ.

| Nội dung cần thống nhất | Ví dụ trong bài |
|---|---|
| Đầu vào | Phiếu cùng số tiền và thông tin chứng từ hiện có |
| Công việc bên trong | Kiểm tra số tiền; nếu hợp lệ thì kiểm tra chứng từ |
| Kết quả đầu ra | Số tiền không hợp lệ; thiếu chứng từ; đủ điều kiện |
| Điều kiện hoàn tất | Có một kết quả kiểm tra để luồng bên ngoài chọn nhánh tiếp theo |
| Trách nhiệm | Theo giả định của bài, kế toán tiếp nhận thực hiện các bước kiểm tra |

### 7.3. Giữ đúng ranh giới của subprocess

Với subprocess nhúng trong process đang mô tả, sequence flow ở mức ngoài nối vào hoặc ra chính subprocess. Luồng chi tiết bên trong nối giữa các phần tử bên trong. Không kéo một sequence flow từ task ở ngoài xuyên qua khung để nối thẳng vào một task bên trong.

Subprocess không tạo ra một participant mới. Nó vẫn thuộc process và pool đang chứa nó. Trong ví dụ này, cả hai bước kiểm tra do cùng một vai trò thực hiện nên vị trí ở lane Kế toán tiếp nhận tương đối đơn giản. Với nhóm công việc có nhiều vai trò, phần chi tiết cần chỉ rõ trách nhiệm của từng bước; không suy ra rằng tất cả các bước đều do một người làm chỉ vì sơ đồ tổng quan đang thu gọn.

Một subprocess thông thường có thể có nhiều đường xử lý nội bộ. Nếu các nhánh bên trong cần dẫn đến những xử lý khác nhau ở mức ngoài, phải mô tả dữ liệu kết quả hoặc cơ chế tương ứng. Không coi mỗi end event bên trong tự động là một cổng riêng nối ra ngoài. Ví dụ dưới đây dùng một giá trị **kết quả kiểm tra** và gateway bên ngoài để phân nhánh.

## 8. Ví dụ xuyên suốt: phân định trách nhiệm trong duyệt phiếu đề nghị chi

### 8.1. Dữ kiện bắt buộc của tình huống

Quy trình phải tôn trọng thứ tự sau:

1. Trước tiên, kiểm tra số tiền phải là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay thế giá trị để phiếu vượt qua kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**, bao gồm đúng 20.000.000 đồng: giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

“Chọn cấp duyệt” là xác định nơi chịu trách nhiệm xem xét, không phải tự động chấp thuận khoản chi. Dữ kiện cũng chưa nêu chi tiết điều kiện để cấp duyệt đồng ý hay từ chối.

### 8.2. Giả định mô hình hóa để thực hành

Để có một mô hình đủ cụ thể, bài học sử dụng các giả định sau; chúng cần được xác nhận nếu áp dụng vào doanh nghiệp thực tế:

- Phạm vi là quy trình nội bộ, từ lúc gửi phiếu đến khi cấp có trách nhiệm hoàn tất quyết định.
- Một pool đại diện cho doanh nghiệp. Bốn lane là Người đề nghị, Kế toán tiếp nhận, Trưởng bộ phận và Giám đốc.
- Kế toán tiếp nhận kiểm tra đầu vào và phân công cấp duyệt.
- Nếu số tiền không hợp lệ, phiếu được trả cho người đề nghị sửa rồi gửi kiểm tra lại. Đây là cách xử lý được chọn cho bài thực hành; dữ kiện bắt buộc chỉ quy định phải kiểm tra số tiền trước.
- Sau khi sửa số tiền hoặc bổ sung chứng từ, phiếu đi qua lại bước kiểm tra đầu vào. Cách này bảo đảm sử dụng số tiền và hồ sơ tại lần gửi lại.
- Quy trình dừng ở việc hoàn tất quyết định, chưa mô tả thanh toán.

### 8.3. Bảng phần tử ở mức tổng quan

| Mã | Phần tử | Tên | Vị trí/trách nhiệm |
|---|---|---|---|
| S01 | Start event | Bắt đầu lập phiếu | Lane Người đề nghị |
| T01 | Task | Lập và gửi phiếu | Người đề nghị |
| SP01 | Subprocess | Kiểm tra điều kiện đầu vào của phiếu | Kế toán tiếp nhận |
| G01 | Exclusive gateway | Kết quả kiểm tra? | Đặt theo bố cục gần SP01; không phải người ra quyết định riêng |
| T02 | Task | Sửa số tiền và gửi lại phiếu | Người đề nghị |
| T03 | Task | Bổ sung chứng từ và gửi lại phiếu | Người đề nghị |
| G02 | Exclusive gateway | Số tiền thuộc ngưỡng nào? | Chỉ đến đây sau kết quả đủ điều kiện |
| T04 | Task | Phân công phiếu cho trưởng bộ phận | Kế toán tiếp nhận |
| T05 | Task | Xem xét và quyết định phiếu | Trưởng bộ phận |
| T06 | Task | Phân công phiếu cho giám đốc | Kế toán tiếp nhận |
| T07 | Task | Xem xét và quyết định phiếu | Giám đốc |
| G03 | Exclusive gateway hợp luồng | Hợp hai nhánh quyết định | Hợp các nhánh thay thế nhau, không chờ đồng thời hai cấp duyệt |
| E01 | End event | Hoàn tất quyết định về phiếu | Kết thúc đường xử lý tương ứng |

Gateway được đặt trong bố cục lane nhưng bản thân việc đặt hình không có nghĩa một cá nhân thực hiện công việc đánh giá. Task kiểm tra và quy tắc điều kiện mới giải thích nguồn dữ liệu dùng để rẽ nhánh.

Sơ đồ chữ sau chỉ minh họa logic và trách nhiệm, **không phải bản vẽ dùng đầy đủ ký pháp BPMN**:

```text
[Người đề nghị] Lập và gửi phiếu
                   |
                   v
[Kế toán]      Kiểm tra điều kiện đầu vào (subprocess)
                   |
                   v
               Kết quả kiểm tra?
                   |
                   +-- Số tiền không hợp lệ
                   |      -> [Người đề nghị] Sửa số tiền, gửi lại
                   |      -> Kiểm tra điều kiện đầu vào
                   |
                   +-- Thiếu chứng từ
                   |      -> [Người đề nghị] Bổ sung chứng từ, gửi lại
                   |      -> Kiểm tra điều kiện đầu vào
                   |
                   +-- Đủ điều kiện
                          -> Phân nhánh theo số tiền
                             |
                             +-- < 20.000.000 đồng
                             |   -> [Kế toán] Phân công trưởng bộ phận
                             |   -> [Trưởng bộ phận] Xem xét, quyết định
                             |
                             +-- >= 20.000.000 đồng
                                 -> [Kế toán] Phân công giám đốc
                                 -> [Giám đốc] Xem xét, quyết định

Hai nhánh quyết định hợp lại -> Hoàn tất quyết định về phiếu
```

Khi dựng bản BPMN, các đường trên là sequence flow vì tất cả các vai trò thuộc cùng pool. Không tạo message flow giữa Kế toán tiếp nhận với Trưởng bộ phận hoặc Giám đốc.

### 8.4. Mở chi tiết SP01

Bên trong subprocess **Kiểm tra điều kiện đầu vào của phiếu**, có thể mô tả:

| Thứ tự | Hoạt động hoặc điều kiện | Kết quả và hướng xử lý |
|---|---|---|
| 1 | Bắt đầu kiểm tra | Nhận dữ liệu của lần gửi hiện tại |
| 2 | Task: Kiểm tra số tiền | Xác định số tiền có phải số nguyên dương |
| 3 | Exclusive gateway: Số tiền hợp lệ? | Không hợp lệ: ghi kết quả “Số tiền không hợp lệ” rồi kết thúc subprocess; hợp lệ: tiếp tục |
| 4 | Task: Kiểm tra chứng từ | Xác định hồ sơ đủ hay thiếu chứng từ theo dữ kiện tình huống |
| 5 | Exclusive gateway: Đủ chứng từ? | Thiếu: ghi kết quả “Thiếu chứng từ”; đủ: ghi kết quả “Đủ điều kiện” |
| 6 | Kết thúc subprocess | Trả kết quả cho G01 ở mức ngoài |

Việc ghi kết quả có thể được thể hiện bằng task phù hợp hoặc mô tả trong đầu ra hoạt động, tùy mức chi tiết cần dùng. Ba kết quả được nêu rõ để người vẽ không bỏ sót nhánh, không phải ba quy trình độc lập.

Tại mức tổng quan, G01 kiểm tra giá trị kết quả do SP01 tạo ra. G02 chỉ xét ngưỡng tiền khi kết quả là **Đủ điều kiện**. Phiếu 20.000.000 đồng nhưng thiếu chứng từ phải đi nhánh bổ sung, chưa được tạo phân công giám đốc.

## 9. Gắn điểm bàn giao với dữ liệu đo lường

Đường nối qua lane cho thấy công việc chuyển trách nhiệm, nhưng muốn đo thời gian chờ cần biết sự kiện nào đánh dấu bắt đầu và kết thúc khoảng chờ.

Bài thực hành sử dụng quy ước:

```text
Thời gian chờ tại hàng đợi duyệt
  = Thời điểm thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi duyệt

Tỷ lệ sai cấp
  = Số phiếu đủ điều kiện bị phân công sai ở lần phân công đầu
    / Số phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đây là quy ước đo của bài thực hành. Khi khảo sát thực tế, BA cần xác nhận cách tính theo giờ lịch hay giờ làm việc, phạm vi kỳ đo và cách ghi nhận các lần chuyển giao. Không tự bổ sung một mức thời gian cam kết khi chưa có dữ kiện.

| Điểm cần ghi nhận | Trách nhiệm/sự kiện gắn với mô hình | Ý nghĩa |
|---|---|---|
| Kết quả kiểm tra đầu vào | SP01 hoàn tất | Chứng minh phiếu đủ điều kiện trước khi chọn cấp |
| Cấp được phân công lần đầu | T04 hoặc T06 hoàn tất phân công | Đối chiếu với cấp đúng theo số tiền |
| Thời điểm vào hàng đợi | Phiếu được phân công đến cấp duyệt | Bắt đầu tính thời gian chờ tại hàng đợi |
| Thời điểm bắt đầu xem xét | Cấp được phân công thực sự bắt đầu xử lý T05 hoặc T07 | Kết thúc khoảng chờ |
| Thời điểm hoàn tất quyết định | T05 hoặc T07 hoàn tất | Gồm cả phần xử lý sau khi bắt đầu, không thay thế thời điểm bắt đầu xem xét |

Các cách đọc dữ liệu cần nhất quán:

- Phiếu đã phân công nhưng chưa bắt đầu xem xét tại thời điểm chốt báo cáo: báo số lượng đang chờ và tuổi hàng đợi. Không ghi thời gian chờ bằng 0.
- Phiếu đã bắt đầu nhưng thiếu dấu thời gian: đây là thiếu dữ liệu; không gộp thành “chưa bắt đầu”.
- Phiếu chưa đủ điều kiện mà đã được phân công: ghi nhận lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số tỷ lệ sai cấp ở trên.
- Phiếu được sửa cấp sau lần phân công sai: vẫn ghi nhận sai ở lần phân công đầu.
- Không có phiếu đủ điều kiện đã phân công: tỷ lệ sai cấp chưa xác định vì mẫu số bằng 0.
- Thời gian người đề nghị chuẩn bị hoặc bổ sung hồ sơ không thuộc khoảng chờ duyệt nêu trên. Có thể đo riêng nếu mục tiêu phân tích cần đến.

Từ sơ đồ, BA có thể trao đổi chính xác với nhóm triển khai về nơi phát sinh sự kiện phân công và bắt đầu xem xét. Việc này hữu ích hơn yêu cầu chung chung “hệ thống phải đo được thời gian xử lý”.

## 10. Những lỗi mô hình thường gặp

| Lỗi | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Tạo một pool cho mọi phòng ban chỉ vì khác tên đơn vị | Làm sai ranh giới cộng tác và gây khó nối luồng nội bộ | Xác định participant theo phạm vi; dùng lane cho vai trò nội bộ khi phù hợp |
| Nối sequence flow qua hai pool | Gộp hai process thành một luồng điều khiển không đúng | Dùng tương tác gửi/nhận và message flow giữa participant |
| Dùng message flow giữa hai lane cùng pool | Nhầm chuyển việc nội bộ với giao tiếp giữa participant | Dùng sequence flow; diễn đạt phương tiện gửi ở mức mô tả công việc |
| Đặt task duyệt vào lane Người đề nghị | Hiểu sai ai thực hiện quyết định | Đặt theo vai trò thực hiện đã được xác nhận |
| Cho gateway thay toàn bộ bước kiểm tra | Không rõ dữ liệu điều kiện được tạo ở đâu | Làm rõ task kiểm tra và kết quả đầu ra |
| Tạo cấp duyệt rồi mới trả hồ sơ thiếu chứng từ | Vi phạm thứ tự kiểm soát đầu vào | Chỉ đi đến phân nhánh cấp duyệt sau khi số tiền hợp lệ và đủ chứng từ |
| Dùng nhánh “trên 20 triệu” cho giám đốc | Bỏ sót đúng 20 triệu | Ghi điều kiện “từ 20.000.000 đồng” hoặc “>= 20.000.000” |
| Đặt tên mọi hoạt động là “Xử lý phiếu” | Không thấy điểm bàn giao hay kết quả từng vai trò | Đặt tên theo động từ và đối tượng; phân rã khi cần |
| Thu gọn subprocess rồi bỏ toàn bộ trách nhiệm chi tiết | Người đọc không biết ai làm các bước bên trong | Cung cấp phần mở chi tiết với trách nhiệm tương ứng |
| Dùng thời điểm hoàn tất quyết định để tính chờ | Cộng cả thời gian xem xét vào hàng đợi | Ghi nhận riêng lúc bắt đầu xem xét |

## 11. Thực hành

Phần này chỉ chứa đề bài. Phần tự đối chiếu được đặt riêng phía sau để người học có thể hoàn thành trước khi xem đáp án.

### Bài 1. Dựng mô hình trách nhiệm

Dùng đúng dữ kiện duyệt chi ở mục 8.1 và các giả định mô hình hóa ở mục 8.2.

Yêu cầu:

1. Vẽ một pool với bốn lane tương ứng các vai trò.
2. Đặt các task kiểm tra, bổ sung, phân công và quyết định vào đúng lane.
3. Dùng subprocess cho kiểm tra điều kiện đầu vào và trình bày thêm phần mở chi tiết.
4. Ghi rõ điều kiện trên các nhánh. Thể hiện đường quay lại sau khi sửa số tiền hoặc bổ sung chứng từ.
5. Đánh dấu nơi ghi nhận thời điểm phân công và nơi ghi nhận thời điểm bắt đầu xem xét.
6. Giải thích vì sao chuyển việc từ kế toán sang giám đốc trong mô hình này dùng sequence flow.

Không bổ sung ngân hàng, thanh toán, ủy quyền hoặc cấp duyệt khác vào mô hình.

### Bài 2. Lần theo từng phiếu

Mỗi hàng dưới đây là một phiếu độc lập tại lần gửi hiện tại. “Đủ” và “Thiếu” là kết quả đánh giá chứng từ đã cho, không cần tự định nghĩa thêm danh mục chứng từ.

| Mã phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| P01 | 0 | Đủ |
| P02 | -1.000 | Đủ |
| P03 | 19.500.000,5 | Đủ |
| P04 | 19.999.999 | Đủ |
| P05 | 20.000.000 | Đủ |
| P06 | 20.000.000 | Thiếu |
| P07 | 21.000.000 | Đủ |

Với mỗi phiếu, hãy nêu:

- Điều kiện đầu tiên cần kiểm tra và kết quả.
- Có đi đến bước chọn cấp duyệt ở lần gửi này không?
- Vai trò tiếp theo phải thực hiện công việc gì?

Giải thích riêng hai trường hợp P05 và P06 để thấy tác động của chứng từ tại cùng một số tiền.

### Bài 3. Đọc dữ liệu tại điểm bàn giao

Các thời điểm trong bảng thuộc cùng một ngày, tính theo giờ lịch. Chốt báo cáo lúc **10:00**. Đây là dữ liệu độc lập với Bài 2.

| Mã | Số tiền, đồng | Chứng từ tại lúc phân công | Cấp được phân công lần đầu | Lúc phân công | Tình trạng bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.500.000 | Đủ | Trưởng bộ phận | 09:00 | Bắt đầu lúc 09:12 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | Bắt đầu lúc 09:20 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:10 | Bắt đầu lúc 09:25 |
| H04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu tại 10:00 |
| H05 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu nhưng thiếu thời điểm |
| H06 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu tại 10:00 |

Yêu cầu:

1. Xác định phiếu bị sai cấp ở lần phân công đầu và tính tỷ lệ sai cấp theo quy ước mục 9.
2. Chỉ ra lỗi kiểm soát đầu vào và giải thích cách xử lý khi tính tỷ lệ sai cấp.
3. Tính thời gian chờ của những phiếu đủ điều kiện có đủ hai mốc thời gian, rồi tính trung bình trên đúng tập đó.
4. Báo riêng phiếu đủ điều kiện đang chờ và trường hợp thiếu dữ liệu thời điểm.
5. Nêu các task hoặc sự kiện nghiệp vụ phải có dấu thời gian để tạo báo cáo này.

## 12. Tự đối chiếu

### Đối chiếu Bài 1

Một mô hình phù hợp có một pool doanh nghiệp và bốn lane: Người đề nghị, Kế toán tiếp nhận, Trưởng bộ phận, Giám đốc. Không cần pool cho từng phòng ban.

Người đề nghị lập, gửi, sửa số tiền và bổ sung chứng từ. Theo giả định thực hành, kế toán kiểm tra đầu vào và phân công phiếu. Trưởng bộ phận hoặc giám đốc thực hiện việc xem xét, quyết định theo nhánh được chọn.

Subprocess kiểm tra phải đi theo thứ tự số tiền trước, chứng từ sau. Ở mức ngoài, kết quả không hợp lệ hoặc thiếu chứng từ đưa phiếu quay lại người đề nghị. Chỉ kết quả đủ điều kiện mới đến gateway chia ngưỡng tiền. Điều kiện dưới 20.000.000 và từ 20.000.000 vừa bao phủ trường hợp đủ điều kiện, vừa không chồng lấn.

Hai nhánh cấp duyệt là các nhánh thay thế nhau cho một lần phân công. Chúng không yêu cầu cả trưởng bộ phận và giám đốc cùng duyệt một phiếu. Hợp luồng bằng exclusive gateway không có ý nghĩa đợi đủ hai người.

Các lần chuyển trách nhiệm đều trong cùng pool nên dùng sequence flow. Thời điểm đưa vào hàng đợi gắn với phân công; thời điểm hết chờ gắn với lúc thực sự bắt đầu xem xét.

### Đối chiếu Bài 2

| Phiếu | Kết quả lần kiểm tra này | Đi đến chọn cấp? | Công việc tiếp theo |
|---|---|---|---|
| P01 | Số tiền không hợp lệ vì bằng 0 | Không | Người đề nghị sửa số tiền, gửi lại theo giả định của bài |
| P02 | Số tiền không hợp lệ vì âm | Không | Người đề nghị sửa số tiền, gửi lại |
| P03 | Số tiền không hợp lệ vì có phần thập phân | Không | Người đề nghị sửa số tiền, không làm tròn tự động |
| P04 | Số nguyên dương và đủ chứng từ | Có | Kế toán phân công trưởng bộ phận; trưởng bộ phận xem xét |
| P05 | Số nguyên dương và đủ chứng từ | Có | Kế toán phân công giám đốc; giám đốc xem xét |
| P06 | Số tiền hợp lệ nhưng thiếu chứng từ | Không | Trả người đề nghị bổ sung chứng từ, rồi kiểm tra lại |
| P07 | Số nguyên dương và đủ chứng từ | Có | Kế toán phân công giám đốc; giám đốc xem xét |

P05 thuộc giám đốc vì ngưỡng từ 20.000.000 đồng có bao gồm giá trị bằng 20.000.000. P06 chưa đến chọn cấp, dù biết số tiền của phiếu bằng ngưỡng đó. Dùng số tiền để tạo trước phân công giám đốc cho P06 vẫn vi phạm thứ tự yêu cầu.

### Đối chiếu Bài 3

H01 đến H05 là năm phiếu đủ điều kiện đã có lần phân công đầu. Trong nhóm này, H02 bị phân công sai: số tiền đúng 20.000.000 đồng phải đến giám đốc. Vì vậy:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

H06 chưa đủ chứng từ mà đã được phân công. Đây là một lỗi kiểm soát đầu vào, cần được ghi nhận riêng. Không đưa H06 vào tử số hoặc mẫu số tỷ lệ sai cấp theo quy ước đã cho, dù cấp giám đốc tương ứng với ngưỡng tiền sau khi phiếu đủ điều kiện.

Thời gian chờ quan sát được của các phiếu đủ điều kiện có đủ hai mốc:

| Phiếu | Phép tính | Thời gian chờ |
|---|---|---:|
| H01 | 09:12 − 09:00 | 12 phút |
| H02 | 09:20 − 09:05 | 15 phút |
| H03 | 09:25 − 09:10 | 15 phút |

Trung bình của đúng ba phiếu này là **(12 + 15 + 15) / 3 = 14 phút**. Đây là số đo trên nhóm có đủ dữ liệu, không phải thời gian chờ hoàn chỉnh của cả năm phiếu đủ điều kiện. Sai cấp của H02 vẫn được báo riêng; phép tính thời gian không xóa lỗi phân công.

H04 là một phiếu đủ điều kiện đang chờ tại 10:00, với tuổi hàng đợi **40 phút** kể từ 09:20. Chưa có thời gian chờ kết thúc để đưa vào trung bình trên.

H05 đã bắt đầu xem xét nhưng thiếu thời điểm. Báo một trường hợp thiếu dữ liệu, không coi H05 là đang chờ và không gán thời gian bằng 0. H06 tiếp tục xuất hiện trong báo cáo lỗi đầu vào; không gộp vào số phiếu đủ điều kiện đang chờ.

Để có dữ liệu, cần ghi nhận kết quả kiểm tra của SP01, cấp và thời điểm phân công tại T04/T06, cùng thời điểm thực sự bắt đầu xem xét tại T05/T07. Nếu muốn đo thêm thời gian xử lý sau khi bắt đầu, phải ghi nhận cả lúc hoàn tất quyết định.

## 13. Áp dụng vào tài liệu BA

Khi đưa mô hình vào bộ yêu cầu, BA nên ghi kèm phạm vi pool, ý nghĩa các lane, tên và kết quả của các task, liên kết giữa subprocess tổng quan với phần chi tiết, điều kiện rẽ nhánh và các giả định còn cần xác nhận.

Người đọc cần lần theo được một phiếu cụ thể qua các vai trò mà không phải đoán: ai kiểm tra dữ liệu, ai sửa hồ sơ, lúc nào được phân công và cấp nào ra quyết định. Từ đó, nhóm triển khai có căn cứ xây dựng luồng xử lý, còn bên nghiệm thu có thể kiểm tra các trường hợp biên như đúng 20.000.000 đồng hoặc thiếu chứng từ trước khi phân công.