# Phân biệt mô hình giao tiếp nghiệp vụ với mô hình hướng tới thực thi

Một sơ đồ giúp các bên thống nhất cách xử lý phiếu chưa chắc đã có đủ dữ liệu, điều kiện và cấu hình để một nền tảng thực hiện. Ngược lại, một tệp triển khai chạy được chưa chứng minh nó diễn đạt đúng công việc hoặc bảo vệ đầy đủ quy tắc nghiệp vụ.

Bài học thuộc chương **Mô hình BPMN** của module Business Analysis. Bạn sẽ phân biệt mục đích của hai cách mô hình hóa, bổ sung chi tiết đúng chỗ và giữ truy vết khi chuyển từ mô hình trao đổi sang thiết kế triển khai. Ví dụ chính là kiểm tra và định tuyến phiếu đề nghị; hoàn tiền và API giao hàng minh họa những rủi ro không thể giải quyết chỉ bằng hình vẽ.

## 1. Hai mục đích, cùng cần đúng nghĩa

### 1.1. Mô hình phục vụ giao tiếp nghiệp vụ

Mô hình này giúp người tham gia thống nhất mục tiêu, ranh giới, người thực hiện, công việc, nhánh quyết định, trao đổi và kết quả. Người đọc cần theo được một tình huống cụ thể, phát hiện thiếu yêu cầu và xác nhận những điều quan trọng trước khi chọn giải pháp.

“Giao tiếp nghiệp vụ” ở đây là mục đích trao đổi với các bên liên quan, không chỉ mô hình message flow giữa participant. Một sơ đồ quy trình nội bộ cũng có thể phục vụ mục đích đó.

Mức chi tiết được chọn để trả lời câu hỏi phân tích. Có thể giữ một subprocess “Kiểm tra điều kiện phiếu” và mô tả các quy tắc bên cạnh, miễn không làm người đọc hiểu sai thứ tự hoặc bỏ nhánh trả lại. Những nội dung chưa biết được đánh dấu rõ; không tự điền tên hệ thống hoặc chính sách để sơ đồ trông đầy đủ.

### 1.2. Mô hình hướng tới thực thi

Mô hình hướng tới thực thi làm rõ cách từng phần công việc được khởi tạo, nhận dữ liệu, chọn đường đi, hoàn tất, chờ và xử lý ngoại lệ trên nền tảng dự kiến. Nó cần các hợp đồng triển khai đi kèm: dữ liệu, dịch vụ, công việc con người, tương quan thông điệp, quyền thực hiện, thời gian và bằng chứng vận hành.

“Hướng tới thực thi” còn có thể là thiết kế chưa được cấu hình hoặc kiểm chứng xong. Chỉ gọi “đã sẵn sàng chạy” khi có bằng chứng theo nền tảng và phạm vi. Một hệ thống cũng có thể hiện thực quy trình bằng ứng dụng/mã riêng, không bắt buộc dùng BPMN engine; khi đó vẫn cần giữ truy vết các hành vi đã thống nhất.

OMG BPMN 2.0.2 phân biệt các phân lớp mô hình hóa như Descriptive, Analytic và Common Executable, với trọng tâm phần tử/thuộc tính khác nhau. Hai cách gọi trong bài là cách phân biệt mục đích thực hành của BA, không phải hai phân lớp chính thức được định nghĩa nguyên văn trong tiêu chuẩn. Xem [OMG BPMN 2.0.2, mục 2.2](https://www.omg.org/spec/BPMN/2.0.2/PDF#page=32).

### 1.3. So sánh theo câu hỏi phải trả lời

| Góc nhìn | Giao tiếp nghiệp vụ cần rõ | Hướng tới thực thi cần bổ sung |
|---|---|---|
| Mục tiêu/phạm vi | Bắt đầu, kết thúc, kết quả được tạo cho ai | Process instance nào được tạo; điều kiện kết thúc phạm vi thực hiện |
| Công việc | Làm gì, ai chịu trách nhiệm và khi nào đi tiếp | Cơ chế thực hiện, hợp đồng vào/ra, dấu hiệu hoàn tất, quyền thao tác |
| Quyết định | Điều kiện và kết quả có nghĩa nghiệp vụ | Kiểu dữ liệu, biểu thức/bộ quyết định, cách xử lý thiếu hoặc sai |
| Thông điệp | Bên gửi, bên nhận, nội dung và mục đích | Tên/cấu trúc, nhận diện ca, thời điểm chờ, trùng/xung đột/đến muộn |
| Công việc con người | Vai trò và kết quả cần xác nhận | Phân công theo nguồn quyền, biểu mẫu, xác minh thao tác và dữ liệu trả về |
| Thời gian | Khoảng chờ, hạn hoặc mục tiêu được xác nhận | Mốc tính, lịch, múi giờ, timer, cạnh tranh sự kiện và việc đến sau |
| Ngoại lệ | Kết quả không thông thường và trách nhiệm xử lý | Cách báo/bắt lỗi, phạm vi ngắt, retry, kết quả chưa rõ, đối soát |
| Bằng chứng | Ca kiểm chứng quy tắc và xác nhận của các bên | Kiểm tra thực thi, tích hợp, dữ liệu/tác động và khả năng theo dõi |

Chi tiết bổ sung không cho phép đổi quy tắc. Một giới hạn phần mềm là thông tin để đánh giá phương án hoặc yêu cầu thay đổi; chưa tự cho phép bỏ kiểm tra chứng từ hay chọn sai cấp.

## 2. Những trục phân biệt không nên trộn

### 2.1. Hiện trạng/tương lai khác trao đổi/thực thi

Có thể có mô hình hiện trạng để trao đổi, thiết kế tương lai để trao đổi, mô hình thực thi đang vận hành và thiết kế thực thi tương lai. Ghi nhãn mục đích, trạng thái và phiên bản để người đọc không nhầm đề xuất thành thực tế đã xảy ra.

Một mô hình hiện trạng có bước sửa thủ công hoặc công việc ngoài ứng dụng vẫn cần ghi đúng. Không tự thay tất cả thành service task chỉ vì bản tương lai dự kiến tự động hóa.

### 2.2. Công việc con người vẫn có thể thuộc quy trình được thực thi

Mô hình chạy không đồng nghĩa mọi task đều tự động. User task có thể tạo công việc để con người xử lý qua phần mềm, rồi process chờ kết quả hoàn tất. Tài liệu [Camunda: User tasks](https://docs.camunda.io/docs/components/modeler/bpmn/user-tasks/) minh họa hành vi chờ đó cùng các chi tiết phân công/biểu mẫu cần cấu hình.

Lane tên “Giám đốc” trong bản trao đổi chưa tự thiết lập quyền, nhóm người được nhận việc hoặc ai được hoàn tất task. Khi chi tiết hóa, cần nguồn phân công có hiệu lực và điều kiện kiểm tra quyền thực tế; không chỉ sao tên lane vào một trường tùy ý rồi coi đã bảo vệ thẩm quyền.

Công việc ngoài sự điều phối của engine cần được mô tả đúng giới hạn quan sát. Vẽ manual task không tự làm engine biết khi người đó thực sự hoàn tất; nếu kết quả cần điều khiển bước sau, phải có cơ chế ghi nhận hoặc nhận kết quả phù hợp với thiết kế.

### 2.3. Có XML khác đã đủ thực thi

Một công cụ có thể lưu mô hình dưới dạng BPMN XML nhưng chưa có implementation cần thiết. Cờ `isExecutable`, định danh process hoặc task type không thay dịch vụ, biểu mẫu, dữ liệu, quyền và cấu hình đang thiếu.

Ví dụ, với service task trên Camunda, engine tạo job và chờ worker xử lý/hoàn tất; task cần định nghĩa loại công việc để worker phù hợp nhận. Tên task hiển thị “Chọn cấp” chưa tạo ra thuật toán chọn cấp. Xem [Camunda: Service tasks](https://docs.camunda.io/docs/components/modeler/bpmn/service-tasks/).

Một công cụ hỗ trợ vẽ phần tử chưa chắc hỗ trợ thực thi chính phần tử đó. Cần đối chiếu engine và phiên bản được chọn. Tài liệu [Camunda: BPMN coverage](https://docs.camunda.io/docs/components/modeler/bpmn/bpmn-coverage/) là ví dụ một nền tảng công bố phạm vi mô hình hóa và phạm vi thực thi riêng.

Không suy rằng file theo chuẩn sẽ chạy giống hệt trên mọi nền tảng. Các thuộc tính mở rộng, biểu thức, tích hợp và cách quản lý công việc phải được kiểm tra khi chuyển nền tảng hoặc nâng phiên bản.

## 3. Bản giao tiếp vẫn phải giữ ngữ nghĩa BPMN

Mức tổng quan không có nghĩa được đổi loại đường nối để dễ nhìn. Trong bản trao đổi:

- Chốt participant/pool và cách chia trách nhiệm bên trong.
- Dùng sequence flow cho đường đi trong process; không kéo xuyên pool.
- Dùng message flow cho trao đổi giữa participant thích hợp; không dùng nó chỉ vì đổi người trong cùng pool.
- Phân biệt chú thích với hoạt động, điều kiện và dữ liệu vào/ra.
- Đặt tên kết thúc theo kết quả thật trong phạm vi, chưa tự coi kết thúc tiếp nhận là duyệt xong.

Đây là các ngữ nghĩa kết nối cốt lõi trong [OMG BPMN 2.0.2, mục 7.6 và 9.4](https://www.omg.org/spec/BPMN/2.0.2/PDF#page=69). Phần chi tiết có thể được đặt trong subprocess hoặc đặc tả liên kết để hình đọc được mà không làm mất nghĩa.

Một bản trao đổi có thể ghi “xử lý kết quả chứng từ” khi chưa chọn ai tự động hóa, nhưng vẫn phải biết “thiếu” dẫn tới bổ sung trước chọn cấp. Nếu không rõ nguồn đánh giá chứng từ, ghi câu hỏi mở, không dùng nhánh mặc định như thể đã đủ.

## 4. Cách nối hai mức mà không để chúng trôi khác nhau

### 4.1. Giữ mã truy vết, không bắt hai hình giống từng hộp

Một bước nghiệp vụ có thể được phân rã thành nhiều activity triển khai. Ngược lại, một dịch vụ dùng chung có thể được gọi ở nhiều vị trí. Dùng mã bước, quy tắc và ca nghiệm thu để truy vết thay vì chỉ so tên gần giống.

| Mã bước nghiệp vụ | Chi tiết triển khai có thể bổ sung | Phần nghĩa phải giữ |
|---|---|---|
| B10 — Tiếp nhận phiếu | Nhận yêu cầu, kiểm tra cấu trúc, nhận diện bản gửi, lưu dấu vết | Đúng đối tượng/lần gửi, không coi bản truyền lại là yêu cầu mới tùy ý |
| B20 — Kiểm tra điều kiện | Kiểm tra tiền, đánh giá chứng từ và các nhánh kết quả | Tiền trước, chứng từ sau; chưa đủ điều kiện thì chưa chọn cấp |
| B30 — Chọn cấp và vào hàng | Đánh giá ngưỡng, ghi quyết định thực tế, tạo lượt chờ | Đúng cấp, đúng căn cứ, không tạo nhiều hàng cho cùng tác động |
| B40 — Trả kết quả | Ghi kết quả, gửi thông báo/phản hồi, theo dõi lỗi giao nhận | Người nhận hiểu đúng trạng thái đã ghi, không nhận thông báo sai “đã duyệt” |

Các chi tiết trên là thiết kế gợi ý, cần thống nhất theo hệ thống thực tế. Mã truy vết không thay quyết định thiết kế và bằng chứng kiểm tra.

### 4.2. Làm rõ thay đổi thuộc loại nào

Phân biệt bổ sung kỹ thuật với thay đổi nghiệp vụ. Đổi tên biến để phù hợp schema có thể không đổi nghĩa; đổi “từ 20 triệu” thành “trên 20 triệu” làm đổi kết quả tại ranh giới và phải được coi là thay đổi quy tắc.

Khi phân rã phát hiện thiếu yêu cầu, ghi câu hỏi, phương án và người cần quyết định. Sau khi có quyết định, cập nhật cả mô hình trao đổi, thiết kế triển khai, quy tắc và ca nghiệm thu bị ảnh hưởng. Không chôn một chính sách mới chỉ trong biểu thức hoặc mã worker.

## 5. Ví dụ chính: cùng quy tắc phiếu, hai mức mô tả

### 5.1. Dữ kiện bắt buộc

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ, đủ chứng từ: trưởng bộ phận duyệt dưới 20 triệu đồng; giám đốc duyệt từ 20 triệu đồng |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

Phạm vi minh họa từ nhận một lần gửi tới kết quả cần sửa/bổ sung hoặc ghi nhận vào đúng hàng chờ. Phần bắt đầu xử lý được bổ sung để đo chờ; kết quả duyệt cuối, từ chối, hủy, thu hồi và thanh toán chưa được đề cung cấp.

Các chi tiết sau đều là đề xuất cần xác nhận nếu dùng thật: cách giữ mã phiếu/lần gửi, phiên bản nội dung, nguồn đánh giá chứng từ, cách ghi lượt chờ và quyền phân công người cụ thể. Không gộp chúng vào nhóm quy tắc bắt buộc.

### 5.2. Mô tả ở mức giao tiếp nghiệp vụ

Một cấu trúc đọc bằng lời, dùng để dựng mô hình BPMN phù hợp:

```text
Nhận lần gửi phiếu
→ Kiểm tra số tiền
→ Nếu không nguyên dương: trả kết quả cần sửa, chưa chọn cấp
→ Nếu hợp lệ: kiểm tra chứng từ
→ Nếu thiếu: trả yêu cầu bổ sung, chưa chọn cấp
→ Nếu đủ: chọn cấp theo ngưỡng
→ Dưới 20 triệu: ghi nhận vào hàng trưởng bộ phận
→ Từ 20 triệu: ghi nhận vào hàng giám đốc
```

Đây là đặc tả cấu trúc bằng chữ, không phải một hình BPMN hay tệp đã thực thi. Khi dựng hình, dùng activity và gateway thích hợp, giữ nhánh trả lại, participant/lane và các trao đổi đã xác định. Có thể đóng phần kiểm tra thành subprocess nhưng nội dung liên kết phải thể hiện đúng thứ tự R1–R3.

Người nghiệp vụ cần kiểm tra được các ca:

- Số tiền 0 không được đưa vào trưởng bộ phận dù nhỏ hơn 20 triệu.
- Số tiền 30 triệu nhưng thiếu chứng từ chưa được đưa vào giám đốc.
- Số tiền 19.999.999 đồng đủ điều kiện thuộc trưởng bộ phận.
- Số tiền 20.000.000 đồng đủ điều kiện thuộc giám đốc.
- Số tiền có phần thập phân không được làm tròn để vượt qua điều kiện số nguyên.

Chưa cần lộ mọi tên biến hoặc cấu hình retry để người nghiệp vụ đọc các ca này. Nhưng không được bỏ quy tắc biên chỉ vì muốn hình ngắn.

### 5.3. Bản hướng tới thực thi phải đóng các khoảng trống nào?

| Nội dung | Câu hỏi cụ thể cần giải quyết |
|---|---|
| Khởi tạo | Một lần gửi tạo process instance mới hay đi vào instance đang chờ? Cách phân biệt bản sửa với bản truyền lại? |
| Đầu vào | Trường nào mang mã phiếu, mã lần gửi, số tiền và căn cứ chứng từ? Đơn vị và kiểu gì? |
| Kiểm tra tiền | Cách nhận biết số nguyên dương trước mọi chọn cấp? Sai kiểu/thiếu/không đọc được được xử lý ở đâu? |
| Chứng từ | Ai/cơ chế nào tạo kết luận đủ/thiếu, gắn bộ chứng từ và phiên bản nào? Chưa xác minh thì đi đâu? |
| Chọn cấp | Biểu thức hay dịch vụ/bộ quyết định nào thực hiện, phiên bản và miền đầu vào nào? |
| Vào hàng | Ghi quyết định và tạo lượt thế nào; khi nào mới được trả “đã vào hàng”? |
| Công việc người duyệt | Vai trò nào được nhận/bắt đầu/hoàn tất, căn cứ quyền tại thời điểm nào? |
| Lỗi và retry | Có thể đã ghi tác động trước mất phản hồi không? Gửi lại có tạo thêm lượt, thông báo hoặc quyết định không? |
| Theo dõi | Mốc, mã liên kết và kết quả nào giúp tái tạo đường đi và chỉ số? |

Một ô chưa có đáp án không phải mặc định cho nhóm triển khai tùy chọn. Đánh dấu trạng thái làm rõ và giữ giả định có chủ sở hữu xác nhận. Nếu nó quyết định kết quả nghiệp vụ, cần giải quyết trước khi coi phạm vi triển khai đã đầy đủ.

## 6. Hợp đồng dữ liệu và điều kiện đủ chính xác

### 6.1. Ví dụ cấu trúc dữ liệu giả lập

Tên trường dưới đây là **mô hình đề xuất để thảo luận**, không phải schema bắt buộc hoặc payload hoàn chỉnh:

| Nhóm | Trường gợi ý | Nghĩa/điều kiện cần xác nhận |
|---|---|---|
| Nhận diện | `form_id` | Phiếu được theo dõi qua vòng đời; phạm vi duy nhất cần chốt |
| Lần gửi | `submission_id`, `content_version` | Nhận diện nội dung được kiểm tra; bản sửa mới khác bản truyền lại |
| Tiền | `submitted_amount`, `currency` | Giá trị đã gửi, đơn vị VND trong tình huống; giữ bằng chứng đầu vào sai riêng nếu cần |
| Chứng từ | `document_assessment`, `assessment_ref` | Kết quả đủ/thiếu/chưa xác định và căn cứ, không chỉ số tệp |
| Kết quả kiểm tra | `intake_result`, `reason` | Cần sửa tiền, cần bổ sung hoặc đủ điều kiện theo nguồn đã xác nhận |
| Định tuyến | `actual_level`, `rule_version`, `routing_id` | Cấp thực tế được chọn ở lần này và căn cứ quy tắc |
| Lượt chờ | `queue_visit_id`, `entered_at`, `started_at` | Nhận diện lượt, mốc vào hàng và mốc bắt đầu nếu đã có |
| Dấu vết | `process_definition_version`, `decision_ref` | Phiên bản thiết kế/quyết định có liên quan để giải thích kết quả |

Không mặc nhiên coi biến trong engine là nguồn dữ liệu duy nhất hoặc lưu đủ mọi thứ trong hình BPMN. Cần xác định nguồn có thẩm quyền cho từng thông tin, nơi giữ lịch sử và cách tham chiếu. Một data object trên sơ đồ giúp diễn tả nghĩa, chưa tự tạo nơi lưu hoặc phép ánh xạ của nền tảng.

### 6.2. Tách lỗi cấu trúc khỏi kiểm tra điều kiện nghiệp vụ

Đầu vào có thể thiếu trường, sai kiểu hoặc không đọc được. Cần đường phản hồi/ghi nhận rõ cho những trường hợp đó. Khi đã có giá trị để đánh giá, R1 vẫn đứng trước R2 và R3.

Ví dụ chuẩn hóa hiển thị `20000000` thành `20.000.000 đồng` không đổi nghĩa. Nhưng biến `20.000.000,5` thành 20.000.001 hoặc 20.000.000 trước khi kiểm tra là làm mất căn cứ số nguyên. Mô hình dữ liệu phải đủ biểu diễn đầu vào để không làm lỗi biến mất vì chọn kiểu chỉ chứa số nguyên ngay từ đầu mà không giữ thông tin không hợp lệ.

Có thể lưu bản nhận và lỗi trong lớp tiếp nhận, còn dữ liệu nghiệp vụ đã kiểm tra chỉ nhận giá trị hợp lệ. Đây là cách bố trí thiết kế cần xác nhận, không phải yêu cầu phải đưa dữ liệu sai vào một trường đích chỉ dành cho giá trị hợp lệ.

### 6.3. Đặc tả quyết định bằng kết quả có nghĩa

Pseudocode sau diễn tả yêu cầu logic, **không phải biểu thức FEEL hay mã triển khai có thể chép vào engine**:

```text
Nếu số tiền không là số nguyên dương:
    Kết quả = CẦN_SỬA_SỐ_TIỀN
    Chưa chọn cấp và chưa tạo hàng chờ.
Ngược lại, nếu chứng từ đã xác định thiếu:
    Kết quả = CẦN_BỔ_SUNG
    Chưa chọn cấp và chưa tạo hàng chờ.
Ngược lại, nếu chứng từ đã xác định đủ:
    Nếu số tiền < 20.000.000: cấp đúng = TRƯỞNG_BỘ_PHẬN
    Nếu số tiền >= 20.000.000: cấp đúng = GIÁM_ĐỐC
Ngược lại (chứng từ chưa có kết luận):
    Chưa có căn cứ để chọn cấp; cần đường xử lý được xác nhận.
```

Chọn DMN, biểu thức gateway hoặc dịch vụ quyết định là phương án thiết kế. Cách nào cũng cần cùng miền dữ liệu, điều kiện và ca nghiệm thu. Đặt nhãn “Gọi DMN” không chứng minh bảng quyết định đã đủ, đúng thứ tự đầu vào hoặc sử dụng đúng phiên bản.

Không lấy nhánh default làm “giám đốc cho mọi trường hợp còn lại” nếu phần còn lại gồm số tiền không hợp lệ hoặc chứng từ chưa xác định. Nếu cần một đường xử lý dữ liệu chưa rõ, đặt tên và trách nhiệm rõ, không giả làm đường đủ điều kiện.

## 7. Công việc, thông điệp và ngoại lệ cần hợp đồng thực hiện

### 7.1. Một task tự động phải có kết quả hoàn tất rõ

Với bước tạo lượt chờ, đặc tả tối thiểu cần trả lời:

- Đầu vào đã qua kiểm tra nào, nhận diện lần gửi/định tuyến nào?
- Hành động mới tạo gì, có cách nhận diện tác động đã thực hiện không?
- Kết quả thành công được ghi khi nào; chỉ tính ra cấp hay đã tạo lượt thật?
- Khi nhận cùng yêu cầu lần nữa thì trả kết quả cũ, kiểm tra xung đột hay làm gì?
- Khi không nhận được phản hồi, cách xác định kết quả thực tế trước khi thực hiện lại?
- Bằng chứng nào cho thấy không có hai lượt chờ hoặc hai thông báo ngoài ý muốn?

Không tự chia ghi quyết định và tạo lượt thành hai bước độc lập rồi giả định chúng luôn cùng thành công. Cần thiết kế tính nhất quán, khôi phục và đối soát phù hợp với hệ thống. BA làm rõ kết quả/bất biến cần bảo vệ, phối hợp nhóm kỹ thuật chọn cơ chế.

### 7.2. Task con người cần quyền và nghĩa của các mốc

Lane hoặc nhãn task không thực thi phân quyền. Cần biết ai được xem, nhận việc, bắt đầu và quyết định theo nguồn quyền đã xác nhận. Việc gợi ý một nhóm ứng viên nhận việc cũng cần được phân biệt với kiểm tra quyền ở thao tác nhạy cảm.

Nếu phạm vi bài dừng ở “người đúng cấp bắt đầu xử lý”, có thể đặc tả một thao tác ghi nhận bắt đầu với mốc riêng. Đừng lấy mốc hoàn tất một user task phê duyệt làm mốc bắt đầu chỉ vì đó là sự kiện engine có sẵn.

Khi người duyệt mở màn hình chỉ để xem, có tự là bắt đầu xử lý không? Khi người khác thay ca hoặc nhận việc rồi trả lại, mốc và trách nhiệm thay đổi thế nào? Đây là câu hỏi cần làm rõ, chưa được dữ kiện R1–R4 quyết định.

### 7.3. Message flow cần tương quan tới đúng ca

Bản nghiệp vụ có thể nói “Nhận phiếu bổ sung”. Bản hướng thực thi phải biết thông điệp nào, dữ liệu gì và liên kết với phiếu/instance đang chờ nào. Tài liệu [Camunda: Messages](https://docs.camunda.io/docs/components/concepts/messages/) minh họa việc tương quan thông điệp bằng tên và khóa theo đăng ký chờ; chi tiết đó là cơ chế nền tảng, cần cấu hình và kiểm chứng.

Hỏi cả trường hợp thông điệp tới trước điểm chờ, tới sau khi phạm vi đã kết thúc, cùng mã nhiều lần hoặc cùng mã khác nội dung. Một mũi tên message flow không tự tạo mọi chính sách này. Cũng không dùng tên người hoặc số tiền gần giống để ghép vào một phiếu khác.

### 7.4. Timer và lỗi không được tạo chính sách mới ngầm

Nếu bản trao đổi ghi “nhắc khi chờ lâu”, bản hướng thực thi cần thời hạn, mốc bắt đầu, lịch thời gian, nhắc một lần hay chu kỳ, ngắt hay không ngắt và nơi nhận. Thời hạn chưa được đề cung cấp phải giữ là đề xuất, không tự cấu hình 24 giờ rồi coi là yêu cầu chính thức.

Tương tự, cần định nghĩa lỗi nghiệp vụ đã mô hình hóa, lỗi kỹ thuật được retry và kết quả chưa rõ phải đối soát. Một retry sau timeout có thể gặp tác động đã xảy ra, nên không dùng “thất bại mạng” làm bằng chứng nghiệp vụ chưa thực hiện.

Ngắt một task hoặc process không tự đảo khoản tiền, thu hồi thông báo hoặc xóa công việc đã tạo ở hệ thống khác. Cần biết phạm vi dừng và chính sách khắc phục tương ứng. Bài không tự đặt quyền duyệt, từ chối hoặc thanh toán khi hết hạn/lỗi.

## 8. Hai rủi ro độc lập để thử mức đầy đủ của thiết kế

### 8.1. Hoàn tiền thứ hai gửi trùng

Tình huống được cung cấp: đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Bản giao tiếp cần nói rõ có hai yêu cầu nghiệp vụ khác nhau và một lần truyền lại, không phải ba lần hoàn. Bản hướng thực thi còn cần nhận diện yêu cầu, so nội dung, trạng thái giao dịch, kết quả cũ và bằng chứng ngăn tiền ra lần hai.

Nếu cả hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới, tổng đã hoàn là 500.000 đồng; số còn lại sau hoàn là 400.000 đồng. Không cộng bản truyền lại thành thêm 200.000 đồng và không coi số còn lại là lợi nhuận.

Nếu chỉ có task “Hoàn tiền” với tên đẹp và gateway “Thành công?” thì chưa đủ để xử lý mất phản hồi. Cần kiểm tra kết quả thực tế trước khi thử lại; một lần job hoàn tất không tự thay bằng chứng khoản tiền đã xác nhận. Nếu giao dịch chưa hoàn thành, chưa đủ căn cứ tính nó vào số đã hoàn.

### 8.2. API giao hàng đến muộn, trùng hoặc thiếu

Bản giao tiếp cần thể hiện đối tác gửi sự kiện và bên nhận đối soát theo mã vận đơn/mã sự kiện. Bản hướng thực thi phải làm rõ phạm vi nguồn của mã, dữ liệu gốc, mã trạng thái, thời điểm phát sinh/nhận, xử lý trùng/xung đột và cách dựng trạng thái hiện tại.

Ví dụ giả lập bổ sung: nhận `(VD-01, E-02)` đã giao, rồi `(VD-01, E-01)` đang vận chuyển xảy ra trước, rồi bản cùng nội dung của E-02. Nếu nguồn và vòng đời đã được xác nhận theo nghĩa đó, không tự lùi trạng thái chỉ vì E-01 được nhận sau, cũng không gửi thêm thông báo giao hàng cho bản trùng E-02.

Thời điểm và mã ví dụ chưa là hợp đồng phổ quát. Cần căn cứ thứ tự, phiên bản hoặc quy tắc điều chỉnh của nguồn khi có. Không kết luận E-03 thất lạc từ cách đánh mã; cần nguồn kỳ vọng và điều kiện chờ/đối soát. Một timer chỉ kích hoạt việc kiểm tra theo chính sách, chưa chứng minh sự kiện đã mất.

Hai tình huống này không được gộp vào quy tắc chọn cấp phiếu. Chúng dùng để thử câu hỏi chung: mô hình đã đủ phân biệt thông điệp, đối tượng nghiệp vụ và tác động bên ngoài hay chưa?

## 9. Kiểm chứng theo mức, không dùng một nhãn “đã chạy”

### 9.1. Các loại bằng chứng trả lời câu hỏi khác nhau

| Mức kiểm chứng | Câu hỏi được trả lời | Điều chưa tự chứng minh |
|---|---|---|
| Đọc mô hình với nghiệp vụ | Phạm vi, trách nhiệm, quy tắc và nhánh có diễn tả đúng công việc? | Dịch vụ, quyền và dữ liệu đã được triển khai đúng |
| Kiểm tra ký pháp/cấu trúc | Phần tử và đường nối có hợp lệ theo mức kiểm tra đã chọn? | Biểu thức đúng quy tắc hoặc hệ thống bên ngoài có tác động đúng |
| Kiểm tra cấu hình nền tảng | Thiếu thuộc tính, kiểu triển khai hoặc phần tử không hỗ trợ đã được phát hiện? | Mọi ca dữ liệu và lỗi vận hành đều đúng |
| Thử đường đi với dịch vụ giả lập | Process chọn nhánh, chờ và nhận kết quả theo bộ ca? | Hệ thống thật nhận/gửi và chống trùng đúng |
| Thử tích hợp trong môi trường kiểm tra | Các thành phần trao đổi và ghi tác động theo hợp đồng? | Mọi tình huống vận hành thực tế hoặc mọi phiên bản đều được bao phủ |
| Nghiệm thu nghiệp vụ có bằng chứng | Bộ ca đã thống nhất đạt kết quả quan sát được trong phạm vi? | Chưa từng có lỗi ngoài mẫu hoặc toàn sản phẩm được phê duyệt vô điều kiện |
| Theo dõi sau thay đổi | Kết quả vận hành, chênh lệch và tác động thực tế? | Nguyên nhân tự động suy ra chỉ từ một chỉ số |

Một mô hình có thể đúng về thứ tự nhưng worker kiểm tra tiền bị lỗi, hoặc worker trả kết quả đúng nhưng gateway lấy nhầm biến cũ. Vì vậy, cần thử cả đường đi, dữ liệu và tác động, không chọn riêng một mức rồi kết luận thay mọi mức khác.

### 9.2. Bộ ca chung giữ hai mức mô hình cùng nghĩa

| Mã ca | Đầu vào/điều kiện | Kết quả nghiệp vụ cần giữ | Bằng chứng khi hướng tới thực thi |
|---|---|---|---|
| AC-01 | Số tiền 0, thiếu chứng từ | Cần sửa tiền; chưa chọn cấp, chưa tạo hàng | Kết quả kiểm tra tiền, đường trả lại và không có lượt chờ |
| AC-02 | 19.999.999 đồng, thiếu chứng từ | Trả bổ sung; chưa chọn cấp | Kết quả chứng từ, thông báo có đúng ca và không có định tuyến |
| AC-03 | 19.999.999 đồng, đủ chứng từ | Chọn trưởng bộ phận, vào đúng hàng | Giá trị đã kiểm tra, quyết định thực tế và một lượt chờ phù hợp |
| AC-04 | 20.000.000 đồng, đủ chứng từ | Chọn giám đốc, vào đúng hàng | Điều kiện tại ranh giới, cấp thực tế, mốc và người đúng quyền khi bắt đầu |
| AC-05 | 20.000.000,5 đồng, đủ chứng từ | Không là số nguyên; chưa chọn cấp | Không làm tròn trước kiểm tra, giữ căn cứ đầu vào và lý do |
| AC-06 | Số tiền hợp lệ, tình trạng chứng từ chưa xác định | Chưa đủ căn cứ chọn cấp; cần quyết định đường xử lý | Có đường được xác nhận trước triển khai; không dùng default như đủ chứng từ |
| AC-07 | Tạo lượt đã thành công nhưng phản hồi bị mất, cùng yêu cầu tới lại | Không tạo thêm tác động ngoài ý muốn | Liên kết yêu cầu/kết quả cũ, số lượt thực tế và thông báo liên quan |
| AC-08 | Người không thuộc quyền được giao cố bắt đầu xử lý | Không chấp nhận thao tác trái quyền | Kết quả từ chối, trạng thái và mốc không bị sửa ngoài ý muốn |

AC-06 là ca làm lộ yêu cầu còn thiếu, không tự đặt chính sách cho “chưa xác định”. AC-07 và AC-08 là đề xuất cần chi tiết hóa hợp đồng trước khi nghiệm thu: nhận diện yêu cầu, nguồn quyền và phản hồi chưa được R1–R4 quy định đầy đủ.

Bản giao tiếp có thể dùng các ca để xác nhận nghĩa; bản triển khai cần thêm dữ liệu chuẩn bị, thao tác, kỳ vọng theo hệ thống và bằng chứng cụ thể. Không gọi chúng “đã đạt” nếu mới chỉ viết bảng, chưa thực hiện kiểm chứng.

### 9.3. Truy vết giúp biết điều gì cần sửa khi có thay đổi

| Quy tắc/mục tiêu | Mô hình giao tiếp | Thiết kế hướng thực thi | Ca/chứng cứ |
|---|---|---|---|
| R1: tiền nguyên dương trước tiên | Bước kiểm tra tiền và đường trả sửa | Kiểu đầu vào, kiểm tra, kết quả và biểu thức nhánh | AC-01, AC-05 |
| R2: thiếu chứng từ trả trước chọn cấp | Nhánh bổ sung trước bước chọn cấp | Nguồn đánh giá, miền giá trị, không có tác động vào hàng ở nhánh thiếu | AC-02, AC-06 |
| R3: dưới/từ 20 triệu | Hai miền điều kiện không chồng lấn | Quy tắc/biểu thức đúng ranh giới và ghi quyết định thực tế | AC-03, AC-04 |
| Không nhân đôi lượt khi cùng yêu cầu được nhận lại | Yêu cầu tiếp nhận lại có nghĩa rõ | Nhận diện, xử lý kết quả cũ/xung đột và nhất quán tác động | AC-07 sau khi hợp đồng được xác nhận |
| Đúng thẩm quyền | Vai trò và trách nhiệm | Phân công, nguồn quyền và kiểm tra thao tác | AC-08 sau khi hợp đồng được xác nhận |
| R4: đo chờ và sai cấp | Điểm bàn giao và mốc cần quan sát | Sự kiện/dữ liệu/lịch sử và định nghĩa chỉ số | Kiểm tra tái tính từ dữ liệu gốc |

Không nhất thiết phải giữ hai tệp sơ đồ độc lập. Có thể dùng một mô hình với các góc nhìn/phân rã và thuộc tính chi tiết, hoặc hai mô hình được quản lý liên kết. Lựa chọn nào cũng cần nguồn tham chiếu rõ, phiên bản và cách phát hiện khi một phía thay đổi.

## 10. Thiết kế khả năng đo từ mục đích nghiệp vụ

R4 nêu phải đo nhưng chưa chốt công thức. Hai định nghĩa dưới đây là **đề xuất cần xác nhận**, không phải chỉ số engine tự hiểu theo tên task.

### 10.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Bản giao tiếp cần xác định đây là chờ duyệt, khác thời gian người gửi bổ sung và thời gian đang xử lý. Bản hướng thực thi cần mã lượt, hai mốc cùng nghĩa, sự kiện ghi mốc và cách đối soát với trạng thái thật.

Ví dụ giả lập: vào hàng 09:10, người đúng cấp bắt đầu 09:40 cùng ngày thì chờ 30 phút theo thời gian liên tục. Không dùng lúc quyết định cuối cùng thay cho 09:40. Không lấy thời điểm task được tạo, nhận việc hoặc mở màn hình làm bắt đầu nếu chưa chốt cùng một định nghĩa.

Cần xác nhận lịch làm việc hay thời gian liên tục, múi giờ, lượt còn mở, lượt rời hàng vì chuyển cấp và mốc thiếu/đảo ngược. Lượt chưa bắt đầu không có thời gian chờ hoàn tất bằng 0; có thể báo tuổi chờ tại thời điểm chốt theo quy ước.

### 10.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Giữ đầu vào/căn cứ, cấp thực tế lần đầu và quy tắc khi đó. Sửa cấp sau này không xóa lỗi lần đầu. Nếu chỉ lưu cấp hiện tại hoặc cấp được tính lại đúng, không đủ để tái tạo chỉ số.

Ví dụ tập báo cáo giả lập có 4 phiếu đủ điều kiện định tuyến lần đầu, 1 phiếu sai cấp thì tỷ lệ là 25%. Một phiếu thiếu chứng từ vẫn vào hàng là vi phạm điều kiện tiếp nhận được báo riêng, không thêm vào mẫu số 4 theo định nghĩa này. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá, không tự ghi 0%.

Một dashboard có số liệu không tự chứng minh nó đo đúng định nghĩa. Cần đối chiếu từ tập phiếu đến lịch sử và phép tính, giữ kỳ/phạm vi và các trường hợp chưa đủ dữ liệu. Bằng chứng cho R4 phải nối được về sự kiện nghiệp vụ, không chỉ có thời gian chạy task kỹ thuật.

## 11. Bàn giao và thay đổi sau triển khai

### 11.1. Chọn cách phối hợp theo trách nhiệm

| Bên tham gia | Phần cần cùng xác nhận |
|---|---|
| Đại diện nghiệp vụ/chủ quy trình có thẩm quyền | Mục tiêu, quy tắc, kết quả, ngoại lệ và chính sách còn thiếu |
| Người trực tiếp làm việc | Công việc thật, dữ liệu cần, dấu hiệu bắt đầu/hoàn tất và cách xử lý khi bị kẹt |
| BA | Phạm vi, ngôn ngữ, truy vết, giả định, câu hỏi mở và ca nghiệm thu |
| Kiến trúc/nhóm phát triển/tích hợp | Hợp đồng dữ liệu, cơ chế task/message, tính nhất quán, lỗi và khả năng nền tảng |
| Người kiểm thử/nghiệm thu | Dữ liệu thử, cách tạo điều kiện, kết quả mong đợi và bằng chứng |
| Vận hành | Theo dõi, đối soát, quyền can thiệp và cách xử lý trường hợp chưa rõ |

Bảng là gợi ý phối hợp, chưa gán người cụ thể hoặc quyền duyệt thay cho tổ chức. BA không tự quyết định ngưỡng, thời hạn hay quyền xử lý chỉ vì cần hoàn tất thiết kế.

### 11.2. Phiên bản mô hình, quy tắc và ca đang chạy

Phiên bản tệp thiết kế, phiên bản process được triển khai và phiên bản quy tắc quyết định là những thông tin khác nhau. Cần xác định khi thay đổi sẽ áp cho yêu cầu mới, cho các ca đang chờ hay cho tập nào khác theo phương án đã chốt.

Không suy rằng sửa một hình rồi triển khai phiên bản mới tự cập nhật an toàn mọi ca đang chạy. Nếu cần chuyển ca sang phiên bản mới, phải đánh giá trạng thái hiện tại, dữ liệu, điểm chờ, message đã tới và tác động đã có. Phạm vi chuyển đổi cùng bằng chứng kiểm tra là một phần của kế hoạch thực hiện, chưa được quyết định trong bài này.

Một thay đổi kỹ thuật không làm đổi quy tắc vẫn có thể đổi cách ghi mốc hoặc nhận message, ảnh hưởng chỉ số và xử lý lại. Giữ bộ ca truy vết để xác định đúng phạm vi kiểm chứng lại; không kết luận chỉ nhìn nhãn bước không đổi thì hành vi không đổi.

## 12. Bài tập thực hành

Làm trước khi xem tự đối chiếu. Chỉ lập tài liệu phân tích; bài không yêu cầu triển khai, gọi API hay phát hành một luồng thật.

### Bài 1. Nhận diện mục đích và khoảng trống

Đánh giá các phát biểu:

1. “Mô hình giao tiếp chỉ cần người xem hiểu nên có thể dùng message flow giữa các lane cùng pool.”
2. “Đã chọn Service Task và ghi tên Chọn cấp thì engine biết phải áp ngưỡng 20 triệu.”
3. “Quy trình có người duyệt nên không thể là mô hình thực thi.”
4. “Xuất được BPMN XML và bật Executable nghĩa là luồng đã đủ triển khai.”
5. “Bản hướng tới thực thi cần thêm chi tiết nhưng không được âm thầm đổi kết quả tại đúng 20 triệu.”

Với mỗi câu, nêu kết luận và bằng chứng/câu hỏi cần bổ sung.

### Bài 2. Viết hai mức mô tả cho một bước

Chọn B20 “Kiểm tra điều kiện phiếu”. Viết một đoạn để nghiệp vụ xác nhận, sau đó bảng chi tiết triển khai gồm đầu vào, kết quả, cách thực hiện dự kiến, dữ liệu lịch sử, ngoại lệ và ca kiểm tra.

Phân biệt điều đã có trong R1–R4 với giả định mới về schema hoặc tự động hóa. Chưa xác định bên đánh giá chứng từ thì ghi câu hỏi, không dùng số tệp làm đáp án.

### Bài 3. Giữ đúng đường đi và ca biên

Các đầu vào độc lập:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| Q1 | 0 | Thiếu |
| Q2 | 19.999.999 | Thiếu |
| Q3 | 19.999.999 | Đủ |
| Q4 | 20.000.000 | Đủ |
| Q5 | 20.000.000,5 | Đủ |

Q5 là giá trị có phần thập phân. Ghi kết quả đúng, có hay chưa có cấp duyệt, và ít nhất một bằng chứng thực thi phải kiểm tra. Một worker ép mọi giá trị thành số nguyên trước khi kiểm tra có thể làm sai ca nào?

### Bài 4. Gửi lại sau mất phản hồi

Một worker đã tạo lượt chờ giám đốc cho một yêu cầu, nhưng phản hồi tới engine bị mất. Thiết kế đề xuất chạy lại task với mã yêu cầu mới cho nhanh.

Nêu rủi ro, dữ liệu phải tra cứu và tiêu chí tránh tác động trùng. Từ mô hình giao tiếp chỉ có một activity “Vào hàng”, cần thêm những hợp đồng nào trước khi triển khai?

Liên hệ tình huống hoàn tiền 900.000 đồng, hai khoản 300.000/200.000 đồng và bản gửi trùng yêu cầu thứ hai. Điều kiện nào cho phép kết luận số đã hoàn là 500.000 đồng?

### Bài 5. Đọc bằng chứng kiểm tra

Một nhóm đã đọc mô hình với nghiệp vụ, công cụ không báo lỗi và engine chạy hết đường thuận lợi với worker giả lập luôn trả `ĐỦ`. Họ nói đã nghiệm thu toàn bộ tiếp nhận phiếu.

Chỉ ra điều đã được chứng minh và điều chưa đủ bằng chứng. Đề xuất ít nhất bốn ca cần thêm, không lặp lại duy nhất đường thuận lợi.

### Bài 6. Thiết kế phép đo và truy vết

Phiếu vào hàng lúc 09:10, người đúng cấp bắt đầu lúc 09:40, quyết định cuối lúc 10:00 cùng ngày. Tính thời gian chờ theo mục 10 và giải thích mốc nào không được dùng thay.

Trong tập độc lập có 4 phiếu đủ điều kiện định tuyến lần đầu, 1 sai cấp rồi sửa; thêm 1 phiếu thiếu chứng từ vẫn vào hàng. Tính tỷ lệ và nêu cách báo phiếu còn lại. Giữ riêng cấp đúng tính theo quy tắc và cấp thực tế lần đầu để làm gì?

### Bài 7. Chọn cách quản lý hai mức mô hình

Đề xuất hai cách: một mô hình có nhiều góc nhìn/phân rã; hoặc hai mô hình liên kết. Với mỗi cách, nêu cách giữ phiên bản, phát hiện thay đổi quy tắc và nối ca nghiệm thu. Khi triển khai phiên bản mới, có được mặc nhiên coi mọi ca đang chạy đã đổi theo không?

## 13. Tự đối chiếu

### Bài 1

Câu 1 không đúng: mục đích trao đổi vẫn phải giữ đúng ngữ nghĩa; khác lane trong cùng pool không tự là hai participant để dùng message flow. Câu 2 chưa đủ: tên/type task chưa có thuật toán, dữ liệu, hợp đồng hay worker; cần cấu hình và kiểm tra kết quả theo R1–R3.

Câu 3 không đúng: công việc con người có thể được hệ thống tạo, phân công và chờ hoàn tất. Câu 4 không đủ: XML/cờ thực thi không thay dịch vụ, biểu thức, dữ liệu, quyền, ngoại lệ và bằng chứng kiểm chứng. Câu 5 đúng: bổ sung kỹ thuật phải giữ nghĩa đã xác nhận; đổi ranh giới ngưỡng là thay đổi nghiệp vụ cần được quyết định và truy vết.

### Bài 2

Đoạn nghiệp vụ phải nêu tiền nguyên dương trước, hợp lệ mới xét chứng từ; thiếu thì trả bổ sung; chỉ đủ điều kiện mới chọn cấp. Phần chi tiết cần cách đọc/kiểm tra dữ liệu, nguồn đánh giá chứng từ, các kết quả rõ nghĩa, dấu vết từng lần gửi và đường xử lý khi chưa có căn cứ.

Có thể đề xuất tên biến hoặc dịch vụ, nhưng đánh dấu là thiết kế chưa được dữ kiện quy định. Chứng từ đủ không suy từ tải tệp thành công. Nếu chưa có nguồn đánh giá, không được coi bản thực thi đã đủ chính sách cho mọi đầu vào.

### Bài 3

| Ca | Kết quả đúng | Bằng chứng gợi ý |
|---|---|---|
| Q1 | Cần sửa tiền, chưa chọn cấp/hàng | Kết quả R1, đường trả lại và không có tác động định tuyến |
| Q2 | Trả bổ sung, chưa chọn cấp/hàng | R1 qua, R2 thiếu, giữ kết quả và phản hồi đúng ca |
| Q3 | Đủ điều kiện, chọn trưởng bộ phận | Đầu vào/căn cứ và một quyết định, một lượt hàng đúng |
| Q4 | Đủ điều kiện, chọn giám đốc | Biểu thức ranh giới và cấp thực tế được ghi |
| Q5 | Không là số nguyên, chưa chọn cấp/hàng | Giá trị gốc không bị làm tròn để vượt qua R1 |

Ép số có phần thập phân thành số nguyên trước kiểm tra có thể che lỗi Q5. Việc 0 nhỏ hơn 20 triệu không cho phép Q1 vào trưởng bộ phận. Q2 thiếu chứng từ nên chưa chọn cấp dù số tiền hợp lệ.

### Bài 4

Mất phản hồi không chứng minh lượt chưa tạo. Mã mới có thể bị hiểu là yêu cầu mới và làm tạo lượt/thông báo lần nữa. Cần nhận diện gốc, nội dung, kết quả đã ghi, mã định tuyến/lượt và trạng thái thực tế trước khi quyết định thực hiện lại.

Hợp đồng cần nêu cách nhận diện cùng yêu cầu, xử lý cùng mã cùng nội dung và xung đột, điều kiện tạo một lượt, ghi kết quả/đối soát và cách phản hồi khi chưa rõ. Cơ chế kỹ thuật được chọn phải được thử bằng mất phản hồi sau tác động, không chỉ lỗi trước khi làm việc.

Tương tự, số đã hoàn 500.000 đồng cần hai khoản hợp lệ đã hoàn thành và bản trùng không gây tác động mới, với liên kết đúng yêu cầu/giao dịch. Ba lần nhận thông điệp không thành ba khoản tiền. Số còn lại là 400.000 đồng sau hoàn, không phải lợi nhuận.

### Bài 5

Nhóm có bằng chứng trao đổi nghiệp vụ, kết quả kiểm tra công cụ theo phạm vi của nó và một đường thuận lợi với dữ liệu giả. Chưa chứng minh kiểm tra chứng từ thật, dữ liệu sai, ca biên, quyền, xử lý lỗi hoặc tích hợp/tác động.

Có thể thêm tiền 0, tiền có phần thập phân, thiếu chứng từ, đúng 20 triệu, chứng từ chưa xác định, cùng yêu cầu nhận lại sau tác động, cùng mã khác nội dung và người sai quyền thao tác. Mỗi ca cần kết quả đã chốt và bằng chứng cụ thể; với yêu cầu còn mở, phải xác nhận chính sách trước khi gọi là nghiệm thu đạt.

### Bài 6

Thời gian chờ là 30 phút theo thời gian liên tục. Quyết định lúc 10:00 không thay mốc bắt đầu 09:40; lấy 10:00 sẽ gồm cả thời gian xử lý. Mốc tạo/nhận việc cũng chỉ dùng khi định nghĩa nghiệp vụ xác nhận đúng nghĩa.

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`. Phiếu thiếu chứng từ vẫn vào hàng báo riêng như vi phạm điều kiện tiếp nhận, không thêm vào mẫu số 4. Cấp đúng cho căn cứ đối chiếu, cấp thực tế cho thấy việc đã xảy ra; gán cả hai bằng giá trị đúng tính lại có thể che lỗi. Nếu mẫu số bằng 0 thì chưa có tập phiếu để đánh giá tỷ lệ.

### Bài 7

Một mô hình nhiều góc nhìn cần mã phần tử/quy tắc, phân rã có liên kết và thuộc tính chi tiết được quản lý phiên bản. Hai mô hình cần bảng ánh xạ bước, nguồn nghĩa và quy trình cập nhật khi một bên đổi. Cả hai dùng chung quy tắc và ca nghiệm thu để kiểm tra chênh lệch, không bắt hai hình giống từng hộp.

Triển khai phiên bản mới không tự chứng minh mọi ca đang chạy đã đổi an toàn. Cần quyết định phạm vi áp dụng, đánh giá dữ liệu, điểm chờ và tác động nếu chuyển ca, rồi kiểm chứng theo nền tảng được chọn. Không thay lịch sử cũ bằng phiên bản mới để giải thích quyết định đã xảy ra.

## 14. Sản phẩm bàn giao của BA

Bộ bàn giao nên cho người đọc biết mô hình dùng cho mục đích gì, phần nào đã xác nhận và điều gì còn thiếu để thực hiện. Có thể gồm mô hình quy trình, quy tắc, hợp đồng dữ liệu/công việc/thông điệp, bảng truy vết, ca nghiệm thu và định nghĩa đo được liên kết theo phiên bản.

Trong hồ sơ năng lực BA, chọn một nhánh như Q4 đúng 20 triệu hoặc một ca mất phản hồi để trình bày từ nhu cầu đến bằng chứng. Nêu rõ dữ liệu là giả lập và chưa triển khai thật. Cách trình bày tốt giúp người khác thấy chi tiết kỹ thuật nào phục vụ quy tắc nào, đồng thời không để tính “chạy được” thay thế việc “đạt đúng kết quả nghiệp vụ”.