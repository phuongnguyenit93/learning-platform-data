# Dữ kiện đầu vào để tính phí theo từng đối tượng bảo hiểm

> Một con số phí chỉ có ý nghĩa khi có thể truy ngược đến đúng người hoặc đối tượng, cấu hình bảo vệ, thời điểm và bộ quy tắc đã dùng để tính. Dữ kiện đủ cho báo giá sơ bộ chưa chắc đủ để chấp thuận bảo hiểm; phí đã tính cũng không tự chứng minh một sự kiện sau này được chi trả.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định đơn vị cần tính phí cho bảo hiểm con người, tài sản, xe và trách nhiệm, thay vì gom mọi thông tin vào một hồ sơ “khách hàng”.
- Phân biệt dữ kiện kê khai, dữ kiện dẫn xuất, lựa chọn bảo vệ, tham số biểu phí và kết quả thẩm định.
- Đặc tả nguồn, đơn vị, thời điểm, miền giá trị và trạng thái xác minh của các trường ảnh hưởng đến phí.
- Giải thích vì sao thay đổi một dữ kiện phải tạo lần tính có thể đối chiếu, không sửa mất báo giá trước đó.
- Lập bộ đầu vào tự chứa để tính thử, phát hiện thiếu dữ liệu và bàn giao đúng thẩm quyền.
- Nối báo giá với cấu hình hợp đồng được chấp thuận, nhưng vẫn tách việc tính phí khỏi việc xét quyền lợi theo phiên bản tại ngày sự kiện.

Bài học phục vụ phân tích nghiệp vụ bảo hiểm, không hướng dẫn xây mô hình định phí thống kê hoặc tư vấn mua sản phẩm cho một cá nhân. Tất cả tên người, sản phẩm, ngày, biểu phí, hệ số và phép tính trong ví dụ đều **giả định cho học tập**, không phải mức phí hoặc quy tắc của doanh nghiệp được dẫn trong tài liệu tham khảo.

## 1. Khóa đúng câu hỏi trước khi thu thập dữ kiện

### 1.1. Tính phí khác chấp thuận nhận bảo hiểm

Một hành trình thường có những quyết định liên quan nhưng không đồng nhất:

| Quyết định | Câu hỏi cần trả lời | Đầu ra có thể có |
|---|---|---|
| Kiểm tra điều kiện báo giá | Có đủ dữ kiện và có tổ hợp sản phẩm để tính không? | Thiếu dữ kiện, không hỗ trợ tự động, đủ để tính |
| Tính phí theo giả định | Với đầu vào và bộ tham số này, số phí là bao nhiêu? | Phí sơ bộ, cấu phần, giả định và phiên bản |
| Thẩm định | Có nhận rủi ro này không và theo điều kiện nào? | Chấp thuận, yêu cầu bổ sung, điều kiện riêng, quyết định khác theo thẩm quyền |
| Phát hành | Nội dung nào đã được các bên chấp thuận và ghi vào hợp đồng? | Cấu hình bảo vệ, mức phí và lịch hiệu lực được phát hành |
| Giải quyết quyền lợi | Sự kiện cụ thể thuộc cam kết nào, còn được trả bao nhiêu và trả cho ai? | Quyết định quyền lợi có căn cứ và lịch sử thanh toán |

NAIC phân biệt *underwriting* là đánh giá việc nhận bảo hiểm và *rating* là xác định phí. Bài học dùng sự phân biệt đó để đặt ranh giới hệ thống, không lấy cách dùng một yếu tố định phí tại Hoa Kỳ làm quyền thu thập hoặc áp dụng yếu tố đó ở Việt Nam. [Nguồn: NAIC — Credit-Based Insurance Scores](https://content.naic.org/insurance-topics/credit-based-insurance-scores).

Ví dụ, hệ thống có thể tính được phí chuẩn nhưng vẫn cần thẩm định do một câu trả lời kê khai. Ngược lại, “không tính tự động được” không tự có nghĩa là khách hàng không được nhận bảo hiểm. Cần một trạng thái chuyển xử lý, không ép mọi tình huống vào có phí hoặc bị từ chối.

### 1.2. Tỷ lệ phí không phải tổng phí phải đóng

Tỷ lệ có đơn vị như phần trăm số tiền bảo hiểm mỗi năm, đồng trên một nghìn đồng bảo hiểm hoặc phí cố định theo người và kế hoạch. Tổng phí là kết quả áp dụng đúng đơn vị, hệ số, thời hạn và các cấu phần được quy định.

Texas Department of Insurance phân biệt tỷ lệ theo đơn vị phơi nhiễm với khoản phí của hợp đồng, đồng thời lưu ý công thức giữa các doanh nghiệp có thể khác nhau. Đây là ví dụ bối cảnh Texas, không phải biểu phí hay thủ tục áp dụng tại Việt Nam. [Nguồn: How are your auto and homeowners insurance costs calculated?](https://www.tdi.texas.gov/consumer/how-are-your-auto-and-homeowners-insurance-costs-calculated.html).

Vì vậy, chỉ lưu `rate = 1.8` là chưa đủ. Phải biết đó là 1,8%, 1,8‰ hay 1,8 đồng cho mỗi đơn vị nào. Cũng cần biết tỷ lệ đã chứa hệ số rủi ro hay chưa để tránh nhân một lần nữa.

### 1.3. Định nghĩa “đối tượng tính phí” ở cấp phù hợp

Không lấy mã bên mua làm khóa duy nhất cho mọi dòng phí:

- Một bên mua có thể mua cho nhiều người, mỗi người có tuổi, nghề và quyền lợi khác nhau.
- Một địa điểm có thể gồm nhà, hàng hóa và thiết bị với cơ sở định giá khác nhau.
- Một hợp đồng xe có thể gồm nhiều xe, người điều khiển và nhóm quyền lợi.
- Một tổ chức có thể có nhiều hoạt động, địa bàn, cơ sở hoặc đơn vị tính phơi nhiễm trách nhiệm.
- Một nhóm có thể có biểu phí theo từng thành viên, theo nhóm tuổi hoặc một cơ chế tập thể đã được chấp thuận. Không tự chọn cách cộng chỉ vì đã có danh sách người.

Đầu tiên cần chỉ ra: **dòng phí nào đang gắn với người, tài sản, xe, địa điểm, hoạt động hoặc nhóm nào?** Sau đó mới xác định trường bắt buộc cho dòng đó.

## 2. Phân lớp dữ kiện để không tính hai lần hoặc suy nhầm vai trò

### 2.1. Sáu lớp đầu vào cần tách biệt

| Lớp | Ví dụ minh họa | Người hoặc nguồn có thể xác nhận | Điều không được tự làm |
|---|---|---|---|
| Nhận diện chủ thể và đối tượng | Mã người, ngày sinh, tài sản, địa điểm, xe | Hồ sơ kê khai và nguồn được phép kiểm chứng | Dùng người trả tiền thay cho người được bảo hiểm |
| Đặc điểm rủi ro | Công việc thực tế, mục đích sử dụng, kết cấu, hoạt động | Câu hỏi sản phẩm, khảo sát, chứng cứ được phép dùng | Suy nhóm rủi ro chỉ từ chức danh hoặc tên công ty |
| Lựa chọn bảo vệ | Kế hoạch, quyền lợi, số tiền, khấu trừ, giới hạn | Phương án khách hàng đề nghị và cấu hình hợp lệ | Coi nhu cầu được ghi nhận là quyền lợi đã tham gia |
| Ngữ cảnh giao dịch | Mua mới, tăng bảo vệ, tái tục, ngày dự kiến hiệu lực | Hồ sơ giao dịch, lịch sử hợp đồng | Dùng biểu phí mua mới cho mọi thay đổi |
| Quy tắc và tham số | Cách tính tuổi, phiên bản biểu phí, bảng hệ số | Chủ sở hữu sản phẩm/định phí được phân quyền | Cho người nhập hồ sơ tùy ý sửa tham số chuẩn |
| Kết quả đánh giá đã có | Nhóm thẩm định được chấp thuận, điều kiện riêng | Quyết định hợp lệ của bộ phận có thẩm quyền | Biến một câu trả lời kê khai thành mức phụ phí tự đặt |

Một hệ số được tra từ bảng không phải dữ kiện khách hàng đã khai. Bản ghi tính phí nên lưu được cả giá trị gốc, quy tắc dẫn xuất và kết quả tra để người sau có thể giải thích thay đổi.

### 2.2. Vai trò của các bên không thay thế nhau

Giả sử Hùng đề nghị mua, Lan là người được bảo hiểm, Thu được chỉ định cho quyền lợi tử vong, và công ty của Hùng chuyển phí hộ. Không vì công ty chuyển tiền mà lấy ngành nghề của công ty làm nghề của Lan, hoặc coi công ty là bên mua. Cũng không lấy tuổi Hùng để tính một dòng bảo vệ sức khỏe cho Lan.

Một người có thể giữ nhiều vai trò, nhưng mỗi quan hệ cần được ghi theo đúng hợp đồng và quyền lợi. Người thụ hưởng không mặc nhiên là người nhận mọi khoản hoàn trả chi phí. Người nộp báo giá cũng không mặc nhiên có quyền đồng ý thay đổi cho tất cả người trong danh sách.

Nguồn thuật ngữ AIA Việt Nam minh họa sự tách biệt các chủ thể và định nghĩa tuổi bảo hiểm theo mốc riêng của sản phẩm. Khi đặc tả thực tế, phải đọc quy tắc của chính sản phẩm; không khái quát định nghĩa tuổi từ một nguồn thành quy tắc của mọi hợp đồng. [Nguồn: AIA Việt Nam — Thuật ngữ bảo hiểm](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/thuat-ngu-bao-hiem.html).

### 2.3. Mỗi dữ kiện quan trọng cần cả nội dung và ngữ cảnh

Một từ điển dữ kiện do nhóm phân tích xây dựng có thể gồm:

| Thuộc tính của trường | Ý nghĩa cần đặc tả |
|---|---|
| Tên và định nghĩa | Trường nói về ai/cái gì; dùng trong quyết định nào |
| Kiểu và đơn vị | Ngày, thời điểm, VND, m², người, doanh thu/năm, giới hạn/một sự kiện |
| Nguồn | Người kê khai, tài liệu, khảo sát hoặc hệ thống được phép truy xuất |
| Thời điểm mô tả | Giá trị đúng ở ngày nào hoặc trong khoảng nào |
| Thời điểm ghi nhận | Lúc hệ thống biết và lưu giá trị đó |
| Điều kiện bắt buộc | Bắt buộc cho sản phẩm, quyền lợi và loại giao dịch nào |
| Trạng thái xác minh | Kê khai, đã kiểm tra, cần làm rõ, có mâu thuẫn |
| Quy tắc dẫn xuất | Cách tính tuổi, phân nhóm, quy đổi đơn vị, làm tròn |
| Hành vi khi thay đổi | Tính lại, chuyển thẩm định, cần xác nhận lại, không tác động báo giá đã phát hành |
| Quyền truy cập | Ai được xem, sửa và dùng cho mục đích đã xác định |

Không thu thập thêm dữ liệu nhạy cảm chỉ vì “sau này có thể hữu ích”. Cần gắn yêu cầu dữ liệu với mục đích nghiệp vụ hợp lệ và quy trình được tổ chức chấp thuận; trường không cần cho bước hiện tại có thể chưa được yêu cầu.

## 3. Đầu vào cho bảo hiểm con người và nhóm nhiều người

### 3.1. Tính tuổi theo quy tắc, không theo năm hiện tại

Các dữ kiện có thể cần gồm ngày sinh, mốc tính tuổi, quy ước tuổi và ngày dự kiến bắt đầu bảo vệ. Nếu chỉ nhận tuổi đã làm tròn mà không giữ căn cứ, khi đổi ngày hiệu lực sẽ không biết phải tính lại thế nào.

Trong một sản phẩm giả định dùng tuổi tại sinh nhật vừa qua:

```text
Ngày sinh: 10/07/1990
Hiệu lực dự kiến 01/07/2027: chưa tới sinh nhật 2027 → 36 tuổi
Hiệu lực dự kiến 15/07/2027: đã qua sinh nhật 2027 → 37 tuổi
```

Đây là quy ước của ví dụ. Sản phẩm khác có thể dùng quy ước hoặc mốc khác; phải lấy đúng quy tắc được duyệt. Ngày tạo báo giá, ngày thu tiền và ngày hiệu lực không được tự coi là cùng một mốc.

### 3.2. Đặc điểm rủi ro và kết quả thẩm định

Tùy sản phẩm và nguồn quy tắc hợp lệ, thông tin cần thiết có thể liên quan công việc thực tế, hoạt động thường xuyên, câu trả lời sức khỏe hoặc các yếu tố khác. Danh sách cụ thể phải được xác định cho sản phẩm, không dùng một biểu mẫu chung để hỏi mọi người mọi thứ.

Cần tách:

1. Câu hỏi chính xác mà khách hàng được yêu cầu trả lời.
2. Nội dung khách hàng đã trả lời và thời điểm trả lời.
3. Chứng cứ hoặc thông tin bổ sung đã nhận.
4. Kết luận chuyên môn được người có thẩm quyền ban hành.
5. Cách kết luận đó được ánh xạ vào tham số định phí hoặc điều kiện bảo vệ.

Ví dụ, “làm trong công ty xây dựng” chưa cho biết một người làm kế toán văn phòng hay thường làm việc trên cao. Không tự thay câu trả lời của khách hàng bằng nghề có hệ số thấp hơn để báo giá đẹp. Khi thiếu dữ kiện, kết quả đúng có thể là yêu cầu làm rõ hoặc chuyển thẩm định, không phải gán hệ số 1.

### 3.3. Cấu hình quyền lợi và lịch đóng phí

Bộ đầu vào cần thể hiện rõ:

- Sản phẩm chính và sản phẩm bổ sung nào được đề nghị cho người nào.
- Kế hoạch và phạm vi địa lý liên quan nếu sản phẩm dùng chúng.
- Số tiền, giới hạn, khấu trừ, đồng chi trả hoặc đơn vị ngày/lần có tham gia vào bảng phí.
- Thời hạn bảo hiểm, thời hạn đóng phí và ngày bắt đầu dự kiến.
- Định kỳ phí, tiền tệ và cơ chế quy đổi phí theo kỳ.
- Tổ hợp có thỏa các điều kiện kết hợp trước khi tính hay không.

Không phải mọi lựa chọn đều tác động trực tiếp đến phí. Nếu biểu phí không quy định hệ số cho một trường, không tự thêm. Ngược lại, một thay đổi không đổi phí vẫn có thể làm thay đổi phạm vi bảo vệ và cần xác nhận.

### 3.4. Danh sách nhóm phải đủ để áp dụng đúng cơ chế nhóm

Cần phân biệt cơ chế định phí theo từng người, theo nhóm tuổi, theo số lượng được chốt hoặc phương pháp tập thể khác đã được duyệt. Không lấy tuổi trung bình rồi tra biểu cá nhân nếu quy tắc không cho phép.

Ví dụ độc lập, biểu phí giả định theo người:

| Thành viên | Nhóm tuổi đã xác định đúng | Phí năm theo đúng kế hoạch |
|---|---|---:|
| A | Nhóm 30 tuổi | 4.000.000 VND |
| B | Nhóm 50 tuổi | 8.000.000 VND |
| Tổng hai người | Cộng hai dòng phí, không dùng tuổi bình quân | 12.000.000 VND |

Nếu thêm/bớt thành viên giữa kỳ, phải xác định mốc, cách tính phần kỳ, cơ chế điều chỉnh và điều kiện hiệu lực từ nguồn sản phẩm. Không mặc nhiên chia phí năm cho 365 hoặc hoàn phí theo số ngày còn lại.

## 4. Đầu vào cho tài sản, xe và trách nhiệm

### 4.1. Tài sản: giá trị cần bảo vệ khác số tiền được đề nghị

Một dòng tài sản có thể cần được nhận diện theo địa điểm, loại tài sản và quyền lợi. Các trường tùy sản phẩm có thể gồm mô tả tài sản, mục đích sử dụng, kết cấu, cơ sở định giá, giá trị kê khai, số tiền đề nghị, phạm vi rủi ro và các biện pháp bảo vệ cần xác minh.

| Dữ kiện | Câu hỏi phải làm rõ |
|---|---|
| Địa điểm | Nơi tài sản tọa lạc hay địa chỉ liên hệ của bên mua? |
| Giá trị | Giá thay thế, giá trị hiện tại hay cơ sở khác theo sản phẩm? |
| Số tiền đề nghị | Cho toàn bộ tài sản, một hạng mục hay một lớp quyền lợi? |
| Mục đích sử dụng | Nhà ở, kho hàng, cửa hàng hay hoạt động kết hợp? |
| Kết cấu và tình trạng | Đang mô tả công trình nào, ở thời điểm nào, nguồn khảo sát nào? |
| Khấu trừ và giới hạn | Theo tài sản, sự kiện, địa điểm hoặc toàn kỳ? |

Không dùng diện tích làm số tiền bảo hiểm nếu thiếu quy tắc chuyển đổi hoặc giá trị đơn vị được xác nhận. Nếu gồm nhiều địa điểm, cần biết yếu tố địa bàn áp dụng riêng từng nơi hay theo cách tổng hợp nào; không lấy địa chỉ trụ sở thay cho toàn bộ nơi được bảo vệ.

### 4.2. Xe: nhận diện xe không đồng nghĩa với nhận diện mọi yếu tố sử dụng

Tùy sản phẩm, đầu vào có thể liên quan loại xe, giá trị, năm hoặc tình trạng xe, mục đích sử dụng, địa bàn, người điều khiển hoặc lịch sử cần thiết theo quy tắc. Đây là nhóm trường cần khảo sát, không phải khẳng định mọi sản phẩm đều được phép hoặc cần dùng tất cả yếu tố đó.

Một xe chuyển từ sử dụng cá nhân sang kinh doanh vận tải có thể cần quy trình đánh giá lại theo điều kiện hợp đồng. Ghi ngày thay đổi và nguồn xác nhận; không chỉ sửa một nhãn trên hồ sơ khách hàng rồi làm mất cấu hình trước đó.

### 4.3. Trách nhiệm: số tiền định phí có thể là một đơn vị phơi nhiễm

Dòng phí trách nhiệm có thể dựa trên hoạt động và một thước đo như doanh thu, quỹ lương, số người hoặc đơn vị hoạt động, tùy sản phẩm. Phải đọc định nghĩa mẫu số và phạm vi thay vì chọn đại lượng sẵn có trong hệ thống kế toán.

Ví dụ những câu hỏi cần chốt:

- Doanh thu của pháp nhân nào, tại địa bàn nào, trong kỳ nào?
- Số tiền là dự kiến hay đã quyết toán; có điều chỉnh sau kỳ không?
- Hoạt động nào được tính, có hoạt động cần chuyển thẩm định không?
- Đồng tiền và cách quy đổi là gì?
- Giới hạn trách nhiệm, khấu trừ và phạm vi địa lý được đề nghị là gì?

Nếu mức phí tối thiểu được tính cho một hợp đồng, không áp dụng lại mức tối thiểu cho từng dòng rồi cộng, trừ khi quy tắc quy định như vậy. Nếu thiếu doanh thu, không thay bằng 0 để máy chạy.

## 5. Luồng chuẩn hóa, kiểm tra và đóng băng lần tính

### 5.1. Dùng trạng thái thiếu dữ kiện có ý nghĩa

Cần phân biệt `chưa được hỏi`, `chưa trả lời`, `không áp dụng`, `đã trả lời không`, `đang xác minh` và `mâu thuẫn`. Chúng không phải các cách viết khác nhau của giá trị 0 hoặc câu trả lời “không”.

| Tình trạng | Ví dụ | Hành vi được đặc tả |
|---|---|---|
| Đủ để tính sơ bộ | Có ngày sinh và cấu hình; một câu hỏi sẽ được xác minh ở bước thẩm định | Chỉ xuất báo giá theo giả định được cho phép, đánh dấu giới hạn |
| Thiếu bắt buộc cho tính | Không có cơ sở giá trị của tài sản | Yêu cầu trường thiếu; không xuất phí như kết quả hợp lệ |
| Ngoài miền tự động | Hoạt động cần đánh giá riêng | Chuyển đúng thẩm quyền, không kết luận tự động về nhận bảo hiểm |
| Mâu thuẫn | Hai ngày sinh khác nhau từ hai nguồn | Giữ cả dấu vết, làm rõ trước bước bị ảnh hưởng |
| Không áp dụng | Trường người điều khiển đối với dòng bảo hiểm nhà | Không ép nhập dữ kiện giả chỉ để qua kiểm tra |

### 5.2. Thứ tự kiểm tra giúp giải thích kết quả

```mermaid
flowchart TD
    A["Nhận yêu cầu và định danh đối tượng"] --> B["Chọn sản phẩm, giao dịch và ngày dự kiến"]
    B --> C["Thu thập đúng bộ dữ kiện có nguồn"]
    C --> D["Chuẩn hóa đơn vị và dẫn xuất có phiên bản"]
    D --> E{"Đủ, nhất quán, trong miền xử lý?"}
    E -->|"Thiếu hoặc xung đột"| F["Làm rõ, lưu giả định hoặc chuyển thẩm định"]
    F --> C
    E -->|"Đủ cho lần tính"| G["Khóa biểu phí và cấu hình quyền lợi"]
    G --> H["Tính từng cấu phần theo đúng thứ tự"]
    H --> I["Lưu đầu vào, phép tính và báo giá phiên bản"]
    I --> J["Giải thích điều kiện và bàn giao chấp thuận"]
```

Một sơ đồ luồng không thay thế bảng điều kiện. Nhóm phân tích còn phải chỉ rõ trường nào chặn tính, trường nào chỉ cho phép báo giá sơ bộ và trường nào cần đánh giá chuyên môn.

### 5.3. Lần tính phải là một ảnh chụp có thể phục dựng

Bản ghi kết quả tối thiểu nên nối được:

```text
Mã yêu cầu và số lần tính
Đúng đối tượng và cấu hình đề nghị
Giá trị đầu vào đã dùng, nguồn và trạng thái xác minh
Mốc tính tuổi, thời hạn và định kỳ
Phiên bản danh mục, biểu phí, hệ số và quy tắc làm tròn
Kết quả từng cấu phần, tổng trước/sau điều chỉnh được phép
Giả định, phần chưa thẩm định và điều kiện sử dụng kết quả
Người hoặc cơ chế tạo, thời điểm tạo, quan hệ với lần tính trước
```

Không lưu chỉ tổng phí rồi hy vọng biểu phí hiện tại tái tạo đúng số cũ. Cũng không cần mở mọi tài liệu nhạy cảm cho mọi người đọc báo giá: bản ghi kết quả có thể tham chiếu nguồn có kiểm soát truy cập.

Khi sửa dữ kiện, tạo phiên bản mới có lý do. Phiên bản cũ vẫn cho biết lúc đó đã tính trên cơ sở nào, nhưng không được tiếp tục trình bày như báo giá hiện hành nếu điều kiện sử dụng đã thay đổi.

## 6. Ví dụ hoàn chỉnh: ba loại đối tượng, ba bộ đầu vào

### 6.1. Phạm vi giả định và ba sổ tính độc lập

Một doanh nghiệp nhỏ đề nghị ba phương án bảo vệ: con người cho Lan, một kho hàng và trách nhiệm của hoạt động kinh doanh. Ba phần dưới đây là **ba ca định phí độc lập**, không phải ba quyền lợi tự động ghép chung hoặc một bộ điều kiện sản phẩm thật.

Tất cả kết quả là VND, không bao gồm thuế hoặc khoản thu nào ngoài dữ kiện đề bài. Không dùng ví dụ để kết luận mức thuế áp dụng trong thực tế. Các bộ quy tắc học tập được giả định đã chốt đúng thẩm quyền cho phép tính.

| Mã | Đối tượng tính | Chủ thể liên quan | Bộ quy tắc |
|---|---|---|---|
| Q-H | Lan, quyền lợi con người theo kế hoạch H | Hùng là bên mua; công ty chuyển tiền hộ; Thu được chỉ định cho quyền lợi tử vong | H-R1 |
| Q-P | Kho K1 tại địa điểm L1 | Doanh nghiệp là bên mua; đầu mối khảo sát không mặc nhiên có quyền chấp thuận mọi thay đổi | P-R1 |
| Q-L | Hoạt động X của doanh nghiệp trong kỳ đề nghị | Pháp nhân được đề nghị bảo vệ và phạm vi hoạt động đã xác định | L-R1 |

### 6.2. Ca Q-H: sửa nghề làm thay đổi phí, không đổi người

Dữ kiện đã có:

| Trường | Giá trị và quy tắc học tập |
|---|---|
| Người được bảo hiểm | Lan; ngày sinh 10/07/1990 |
| Ngày bắt đầu dự kiến | 01/07/2027 |
| Tuổi định phí | Sinh nhật vừa qua tại ngày bắt đầu: 36 |
| Cấu hình | Quyền lợi H cơ bản và quyền lợi bổ sung R cho chính Lan |
| Phí nền cơ bản | 4.800.000/năm cho cấu hình đã chọn |
| Hệ số tuổi | Nhóm 36 tuổi: 1,10; nhóm 37 tuổi: 1,20 |
| Hệ số nghề | Nhóm O1: 1,00; nhóm O2: 1,20; việc ánh xạ nghề đã được xác nhận riêng |
| Phí R | 900.000/năm, cố định trong bài, không nhân hai hệ số trên |
| Thứ tự | Chỉ phần cơ bản nhân tuổi và nghề, rồi cộng R |
| Định kỳ | Nếu đóng tháng, mỗi kỳ bằng 0,09 lần tổng phí năm theo quy tắc giả định |
| Kết quả thẩm định | Chưa có điều chỉnh riêng nào khác; báo giá không thay quyết định chấp thuận |

Báo giá Q-H.1 dùng mô tả ban đầu O1:

```text
Cơ bản = 4.800.000 × 1,10 × 1,00 = 5.280.000
Tổng phí năm = 5.280.000 + 900.000 = 6.180.000
```

Sau đó Lan làm rõ công việc thực tế; nhóm có thẩm quyền xác nhận thuộc O2. Dữ kiện mới tạo Q-H.2, không sửa mất Q-H.1:

```text
Cơ bản = 4.800.000 × 1,10 × 1,20 = 6.336.000
Tổng phí năm = 6.336.000 + 900.000 = 7.236.000
Chênh lệch so với Q-H.1 = 7.236.000 - 6.180.000 = 1.056.000
Mỗi kỳ tháng = 7.236.000 × 0,09 = 651.240
Tổng 12 kỳ tháng = 651.240 × 12 = 7.814.880
```

Chênh lệch định kỳ trong giả định không phải lỗi làm tròn: 12 × 0,09 bằng 1,08. Không thay quy tắc bằng phép chia 12. Nếu công ty chuyển khoản hộ, điều đó không đổi tuổi hay hệ số nghề của Lan và không tự làm công ty thành người thụ hưởng.

**Nhánh độc lập đổi ngày.** Nếu sau đó chỉ đổi ngày dự kiến sang 15/07/2027, giữ O2 và mọi giả định khác, tuổi là 37:

```text
Cơ bản = 4.800.000 × 1,20 × 1,20 = 6.912.000
Tổng năm = 6.912.000 + 900.000 = 7.812.000
```

Q-H.3 phải lưu ngày và hệ số tuổi mới. Không cộng mức chênh lệch của hai lần tính vào nhau rồi coi là một phụ phí độc lập.

### 6.3. Ca Q-P: khóa giá trị, đơn vị tỷ lệ và địa điểm

Giả định một dòng bảo vệ kho K1:

| Trường | Giá trị |
|---|---:|
| Số tiền được đề nghị và được dùng trong phép tính | 2.000.000.000 VND |
| Tỷ lệ nền mỗi năm | 0,18%, tương đương 0,0018 |
| Hệ số kết cấu đã xác minh | 1,25 |
| Hệ số địa bàn L1 đã xác minh | 1,20 |
| Thời hạn tính | Một năm đầy đủ theo P-R1 |
| Quy tắc khác | Không có hệ số, phí tối thiểu hoặc khoản khác trong ca này |

```text
Phí nền = 2.000.000.000 × 0,0018 = 3.600.000
Phí Q-P = 3.600.000 × 1,25 × 1,20 = 5.400.000
```

Nếu người nhập gõ `0,18` và chương trình coi đó là số thập phân 18%, kết quả lệch 100 lần. Từ điển dữ liệu và màn hình phải cùng hiểu một cách biểu diễn.

Nếu số 2 tỷ mới là ước tính chưa xác minh, báo giá cần giữ trạng thái và giả định tương ứng; không tự ghi là giá trị được chấp thuận. Nếu tài sản được chuyển sang địa điểm L2, cần quy trình cập nhật theo sản phẩm, không áp hệ số L1 chỉ vì mã K1 không đổi.

### 6.4. Ca Q-L: định nghĩa quỹ lương và mức tối thiểu

Quy tắc học tập L-R1 dùng quỹ lương dự kiến của hoạt động X trong một năm, phạm vi và cách xác định quỹ đã được mô tả cho đúng pháp nhân. Không có hoạt động khác trong ca.

```text
Quỹ lương dự kiến = 12.000.000.000 VND/năm
Tỷ lệ = 0,08% = 0,0008
Hệ số ngành đã xác định = 1,10
Phí tối thiểu cho toàn bộ Q-L = 8.000.000 VND

Phí trước tối thiểu = 12.000.000.000 × 0,0008 × 1,10
                    = 10.560.000
Phí Q-L = max(10.560.000, 8.000.000) = 10.560.000
```

Không thay quỹ lương bằng doanh thu chỉ vì cả hai đều là tiền theo năm. Nếu quỹ lương chưa biết, không nhập 0 rồi áp mức tối thiểu như một báo giá chắc chắn. Việc điều chỉnh theo số thực tế sau kỳ, nếu có, phải được đặc tả từ điều khoản; ca hiện tại không tự tạo cơ chế đó.

### 6.5. Sản phẩm bàn giao: bảng giải thích thay đổi

| Phương án | Dữ kiện quyết định | Kết quả | Giới hạn ý nghĩa |
|---|---|---:|---|
| Q-H.1 | O1, tuổi 36, H-R1 | 6.180.000/năm | Lần tính cũ theo nghề ban đầu |
| Q-H.2 | O2, tuổi 36, H-R1 | 7.236.000/năm | Lần tính mới theo nghề đã làm rõ |
| Q-H.3 | O2, tuổi 37 do đổi ngày, H-R1 | 7.812.000/năm | Nhánh ngày khác, không cộng dồn với Q-H.2 |
| Q-P | K1/L1, 2 tỷ, P-R1 | 5.400.000/năm | Chỉ cho ca tài sản độc lập đã nêu |
| Q-L | Hoạt động X, quỹ lương 12 tỷ, L-R1 | 10.560.000/năm | Chỉ cho cơ sở phơi nhiễm đã định nghĩa |

Bốn điểm phân tích quan trọng:

1. **Khóa đúng đối tượng:** người trả phí, tài sản, hoạt động và người được bảo hiểm không được thay thế nhau trong công thức.
2. **Truy nguyên được hệ số:** số 1,20 phải đi cùng loại hệ số, bản nguồn và dữ kiện dẫn đến nó; không chỉ lưu một trường “hệ số tăng”.
3. **Tái tạo được lần tính:** thay nghề hoặc ngày dự kiến phải giải thích được chênh lệch, không viết lại lịch sử để mọi lần trông giống nhau.
4. **Giữ ranh giới quyết định:** có kết quả số không đồng nghĩa đã chấp thuận, đã phát hành hoặc đã phát sinh nghĩa vụ chi trả.

### 6.6. Theo dấu sang hợp đồng và hồ sơ quyền lợi mà không dùng nhầm dữ kiện

Giả sử từ phương án con người, hợp đồng được chấp thuận và phát hành với một quyền lợi hoàn trả chi phí giả định. Bộ quy tắc quyền lợi này **không phải công thức định phí H-R1**:

- V1 áp dụng cho sự kiện từ 01/07/2027: khấu trừ 1 triệu/sự kiện, doanh nghiệp trả 80% phần chi phí hợp lệ sau khấu trừ, hạn mức chung 100 triệu/năm bảo hiểm theo Lan cho các quyền lợi đã xác định.
- V2 có hiệu lực cho sự kiện từ 01/10/2027, tăng hạn mức lên 150, không hồi tố trong giả định này.
- Sự kiện A xảy ra 20/09/2027. Hồ sơ nhận 15/10, chi phí hợp lệ 30 triệu; các hồ sơ khác đã chi 70, không có giữ chỗ khác.
- Sau lần chi đầu, bổ sung hợp lệ cùng sự kiện làm tổng chi phí tăng lên 45. Lan là người nhận khoản hoàn trả theo hồ sơ; Thu được chỉ định cho quyền lợi tử vong không mặc nhiên nhận khoản này.

Đơn vị phần sau là **triệu đồng**:

```text
Lần đầu, dùng V1:
  Trước hạn mức = (30 - 1) × 80% = 23,2
  Khả dụng cho A = 100 - 70 = 30
  Duyệt và đã trả A = min(23,2; 30) = 23,2
  Khả dụng còn lại = 100 - 70 - 23,2 = 6,8

Sau bổ sung, chưa có hồ sơ khác dùng 6,8:
  Tổng trước hạn mức của A = (45 - 1) × 80% = 35,2
  Trần tổng dành được cho A = 100 - 70 = 30
  Tổng quyền lợi A sau bổ sung = min(35,2; 30) = 30
  Khoản chi thêm = 30 - 23,2 = 6,8
```

Không trừ khấu trừ thêm lần nữa cho cùng sự kiện, không cộng lại hóa đơn đã dùng và không dùng V2 vì ngày tiếp nhận là tháng 10. Bộ đầu vào báo giá mới có thể dùng cấu hình đề nghị hiện tại; quyết định quyền lợi A vẫn phải nối với phiên bản hợp đồng và sự kiện đã xác minh.

**Nhánh cạnh tranh độc lập.** Nếu trước đợt bổ sung A, hồ sơ B đã được phân bổ giữ 5 trong cùng hạn mức, còn 1,8 cho chi bổ sung A. Khi A được tăng và trả 1,8, tổng A là 25; sổ gồm 70 đã chi khác, 25 của A và 5 đang phân bổ B, tổng sử dụng/phân bổ 100. Nếu sau đó B bị từ chối dứt điểm và đúng quy trình giải phóng 5, A có thể được xét tăng thêm tối đa 5 theo dữ kiện không đổi, để tổng A đạt 30. Không cộng nhánh này với nhánh chưa có B, và không coi khoản giữ chỗ là khoản đã trả.

Điểm nối giữa hai giai đoạn là **cấu hình đã chấp thuận có lịch sử**, không phải lấy số phí đã thu để suy số tiền phải bồi thường. Bằng chứng bổ sung cho một sự kiện cũng không tự sửa ngày hiệu lực hoặc biểu phí của hợp đồng.

### 6.7. Tiêu chí nghiệm thu có thể dùng để kiểm thử nghiệp vụ

Bảng dưới là sản phẩm bàn giao cho đúng các ca giả định ở mục 6. Mỗi hàng độc lập trừ khi nêu rõ quan hệ phiên bản; đơn vị phí là VND, còn quyền lợi ở các hàng AC-08 đến AC-10 là triệu đồng. Điều kiện “đã xác minh” không được suy ra chỉ từ việc một trường đã có giá trị.

| Mã | Given — Dữ kiện đã có | When — Tác động cần kiểm thử | Then — Kết quả quan sát được |
|---|---|---|---|
| AC-01 | Q-H có Lan sinh 10/07/1990, hiệu lực 01/07/2027, O1 và H-R1 | Tính lần đầu | Lưu tuổi 36, phí cơ bản 5.280.000, R 900.000 và tổng năm 6.180.000; Hùng/công ty chuyển tiền không thay dữ kiện của Lan |
| AC-02 | Q-H.1 đã lưu; nghề thực tế được xác nhận O2, các trường khác giữ nguyên | Tính lại | Tạo Q-H.2 tổng năm 7.236.000, chênh 1.056.000; giữ nguyên đầu vào, phép tính và dấu vết Q-H.1, đồng thời chỉ rõ lần hiện hành |
| AC-03 | Q-H.2 dùng quy tắc đóng tháng 0,09; phí R cố định | Chọn lịch đóng tháng | Mỗi kỳ 651.240, tổng 12 kỳ 7.814.880; không chia tổng năm cho 12 và không nhân hệ số nghề vào R |
| AC-04 | Nhánh độc lập giữ O2, chỉ đổi hiệu lực sang 15/07/2027 | Tính báo giá mới | Q-H.3 dùng tuổi 37, hệ số tuổi 1,20 và tổng năm 7.812.000; không cộng chênh lệch các nhánh thành phụ phí |
| AC-05 | Nghề Lan chỉ ghi “nhân viên”, chưa đủ ánh xạ theo quy tắc đã duyệt | Yêu cầu kết quả chắc chắn | Trả trạng thái cần làm rõ/chuyển đúng thẩm quyền và trường còn thiếu; không tự gán O1 hoặc hệ số 1 để xuất phí hợp lệ |
| AC-06 | Q-P có 2 tỷ, tỷ lệ hiển thị 0,18%, hai hệ số 1,25 và 1,20 | Chuẩn hóa và tính | Ghi được tỷ lệ thập phân 0,0018, tổng 5.400.000 và L1; nếu đầu vào không xác định được đơn vị thì chặn bước tính bị ảnh hưởng, không đoán tỷ lệ |
| AC-07 | Q-L có quỹ lương đúng phạm vi 12 tỷ và L-R1; ca kiểm thử biên độc lập thay quỹ lương bằng 5 tỷ | Áp mức tối thiểu 8 triệu cho toàn Q-L | Ca gốc trả 10.560.000; ca biên trước tối thiểu 4.400.000, sau tối thiểu 8.000.000; quỹ lương chưa biết không được xử lý như 0 |
| AC-08 | Sự kiện A ngày 20/09, V1 giới hạn 100, đã chi khác 70, chi phí A 30, không giữ chỗ | Nhận hồ sơ ngày 15/10 và xét lần đầu | Dùng V1, trả A 23,2 cho người nhận hoàn trả đã xác minh; còn 6,8, không dùng V2 hoặc đổi người nhận thành Thu |
| AC-09 | A đã nhận 23,2; bổ sung hợp lệ làm tổng chi phí thành 45, không có B | Xét bổ sung rồi gửi lại chính chứng từ đã dùng | Lần bổ sung chi thêm 6,8, tổng A 30; lần gửi trùng không tăng chi phí hoặc phát sinh chi mới, có liên kết tới chứng từ/hồ sơ gốc |
| AC-10 | Nhánh độc lập A đã nhận 23,2, chi khác 70, B đang phân bổ 5 từ cùng hạn mức V1 | Xét bổ sung A trong khi nhiều hồ sơ cùng dùng hạn mức | Đối chiếu sổ hiện hành tại thời điểm xác nhận phân bổ, chỉ tăng A tối đa 1,8; tổng đã chi và đang phân bổ không vượt 100. Nếu dữ liệu sổ đã thay đổi, kiểm lại trước xác nhận; chỉ xét thêm tối đa 5 sau khi B được giải phóng đúng quy trình |

Các tiêu chí kiểm cả **số tiền, trạng thái, phiên bản và dấu vết**, không chỉ so tổng phí. Với AC-10, cơ chế kiểm soát phải ngăn hai hồ sơ cùng nhận phần khả dụng đã được hồ sơ kia phân bổ; cách triển khai do nhóm hệ thống lựa chọn nhưng phải kiểm thử được tình huống cạnh tranh. Việc một lần tính đạt các tiêu chí này vẫn không thay thế quyết định thẩm định hay quyết định quyền lợi có thẩm quyền.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa |
|---|---|---|
| Lấy ngày sinh bên mua tính cho mọi dòng con người | Phí của người được bảo hiểm bị sai | Gắn mỗi dòng với đúng người và quan hệ tham gia |
| Lưu tuổi mà không giữ ngày sinh, mốc và quy tắc | Đổi ngày hiệu lực không tái tạo được tuổi | Lưu giá trị gốc, dẫn xuất và phiên bản quy tắc |
| Gán nghề từ tên công ty hoặc chức danh chung | Phân nhóm rủi ro sai hoặc bỏ qua thông tin cần thẩm định | Thu thập nhiệm vụ thực tế theo bộ câu hỏi được phép |
| Dùng 0 cho dữ kiện chưa biết | Máy xuất phí tối thiểu hoặc phí bằng 0 không có căn cứ | Tách thiếu dữ liệu với giá trị số hợp lệ |
| Không ghi đơn vị tỷ lệ | Phí lệch nhiều lần nhưng công thức vẫn chạy | Quy định rõ %/‰/đơn vị tiền trên phơi nhiễm |
| Nhân mọi cấu phần cùng một hệ số | Phụ phí hoặc quyền lợi cố định bị tính lặp | Mô tả phạm vi hệ số và thứ tự theo từng cấu phần |
| Chia phí năm cho 12 dù có hệ số định kỳ | Lịch đóng phí sai và không khớp báo giá | Dùng quy tắc định kỳ đã duyệt, kiểm tổng kỳ |
| Cộng phí theo người dù cơ chế nhóm khác | Sai mức chào và sai điều chỉnh thành viên | Xác nhận phương pháp nhóm trước khi tổng hợp |
| Dùng địa chỉ bên mua cho mọi tài sản | Áp sai yếu tố địa điểm | Nhận diện vị trí của đúng tài sản và thời gian |
| Dùng doanh thu thay quỹ lương | Áp đúng tỷ lệ lên sai cơ sở | Định nghĩa mẫu số, kỳ, pháp nhân và phạm vi |
| Ghi đè lần báo giá trước khi sửa dữ kiện | Không giải thích được chênh lệch hoặc nội dung đã tư vấn | Tạo lần tính mới có quan hệ và lý do thay đổi |
| Coi phí tính được là chấp thuận hoặc cam kết chi trả | Bỏ thẩm định và áp sai điều khoản khi có sự kiện | Tách trạng thái tính phí, phát hành và quyền lợi |

## 8. Bài thực hành

Bốn bài sau độc lập; không cộng số liệu giữa các bài. Các hệ số, đơn vị và người tham gia đều là giả định, không dùng để báo giá thật.

### Bài 1. Chọn đúng người và đúng trạng thái dữ liệu

Hùng đề nghị mua quyền lợi con người cho Lan, ngày sinh 10/07/1990; dự kiến bắt đầu 01/07/2027. Công ty Hùng trả tiền hộ; Thu được chỉ định cho quyền lợi tử vong. Sản phẩm giả định dùng tuổi sinh nhật vừa qua tại ngày bắt đầu. Nghề Lan mới ghi “nhân viên”, chưa đủ phân nhóm theo bộ câu hỏi của sản phẩm.

Lập bảng: dữ kiện, đối tượng gắn với dữ kiện, đã đủ để dùng chưa và bước tiếp theo. Xử lý ngày sinh, tuổi, nghề, người chuyển tiền và người thụ hưởng. Giải thích vì sao chưa được tự gán hệ số nghề 1.

### Bài 2. Tính và so sánh hai lần báo giá con người

Ca riêng có phí nền cơ bản 3.000.000 VND/năm, hệ số tuổi 1,20. Hệ số nghề ban đầu 1,00; sau xác minh là 1,10. Phí quyền lợi bổ sung cố định 600.000/năm, không nhân hai hệ số đó. Mỗi kỳ quý bằng 0,27 lần tổng phí năm. Không có khoản khác.

Tính tổng năm trước/sau thay nghề, chênh lệch năm, mỗi kỳ quý và tổng bốn kỳ của báo giá mới. Nêu các thông tin phải giữ để giải thích thay đổi.

### Bài 3. Hai cơ sở tiền tệ không được dùng thay nhau

Hai ca độc lập trong cùng bài, đều không có thuế hay khoản khác ngoài đề:

- Tài sản P có số tiền tính phí 1.500.000.000 VND, tỷ lệ 0,20%/năm, hệ số kết cấu 1,20, hệ số địa bàn 1,10; không phí tối thiểu.
- Trách nhiệm L dùng quỹ lương dự kiến 5.000.000.000 VND/năm, tỷ lệ 0,06%, hệ số hoạt động 1,20 và phí tối thiểu 4.000.000 VND cho toàn L.

Tính phí P và L. Nếu quỹ lương L chưa được kê khai, có được thay bằng 0 rồi kết luận phí là 4 triệu không? Nếu doanh thu có sẵn là 8 tỷ, có được tự thay vào không?

### Bài 4. Không dùng báo giá mới để xét sự kiện cũ

Hợp đồng giả định của Lan có V1 cho sự kiện trước 01/10/2027: khấu trừ 2 triệu/sự kiện, trả 80% sau khấu trừ, hạn mức chung 50 triệu/năm. V2 tăng hạn mức lên 80 cho sự kiện từ 01/10, không hồi tố. Sự kiện A ngày 20/09, nhận hồ sơ 15/10. Chi phí hợp lệ ban đầu 22; các hồ sơ khác đã chi 30, không giữ chỗ. Sau khi chi A đúng quyết định đầu, chứng từ hợp lệ cùng sự kiện tăng tổng chi phí lên 32; không có hồ sơ khác thay đổi giữa hai lần xét. Lan là người nhận hoàn trả đã được xác minh.

Đơn vị là triệu đồng. Tính lần chi đầu, tổng quyền lợi sau bổ sung và khoản chi thêm. Nêu cách xử lý nếu đợt gửi sau chỉ là chứng từ đã tính, và giải thích vì sao báo giá tăng quyền lợi tạo tháng 10 không làm V2 áp dụng cho A. Bàn giao thêm ba tiêu chí Given–When–Then để kiểm thử chọn phiên bản, bổ sung hợp lệ và chứng từ trùng; mỗi tiêu chí phải nêu số tiền hoặc trạng thái có thể đối chiếu.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Dữ kiện | Đối tượng và cách dùng | Trạng thái/bước tiếp theo |
|---|---|---|
| Ngày sinh Lan | Người được bảo hiểm của dòng con người | Đối chiếu nguồn theo quy trình, không lấy ngày sinh Hùng |
| Tuổi | Dẫn xuất cho Lan tại 01/07/2027 theo quy ước đề | 36; giữ mốc và cách tính |
| Nghề “nhân viên” | Công việc Lan thực hiện | Chưa đủ phân nhóm; hỏi đúng nội dung cần làm rõ hoặc chuyển thẩm định |
| Công ty chuyển tiền hộ | Nguồn/chủ thể thực hiện thanh toán | Không thay người được bảo hiểm hoặc tự đổi bên mua; xác minh vai trò cần thiết |
| Thu được chỉ định | Gắn với quyền lợi tử vong trong đề | Không suy Thu nhận mọi khoản quyền lợi hoặc được dùng tuổi Thu tính cho Lan |

Hệ số 1 là một giá trị định phí chứ không phải ký hiệu “chưa biết”. Tự gán nó làm báo giá có vẻ chắc chắn dù thiếu căn cứ. Có được xuất báo giá giả định hay không còn tùy quy tắc bước báo giá; nếu được, phải nêu giả định và giới hạn rõ ràng.

**Bài 2**

```text
Trước thay đổi = 3.000.000 × 1,20 × 1,00 + 600.000 = 4.200.000
Sau thay đổi  = 3.000.000 × 1,20 × 1,10 + 600.000 = 4.560.000
Chênh lệch năm = 360.000
Mỗi kỳ quý mới = 4.560.000 × 0,27 = 1.231.200
Tổng bốn kỳ = 1.231.200 × 4 = 4.924.800
```

Giữ người/cấu hình, dữ kiện nghề ban đầu và sau xác minh, nguồn và thời điểm, hệ số đã tra, phiên bản biểu phí, cách áp dụng cho từng cấu phần, định kỳ, quy tắc làm tròn và quan hệ hai lần báo giá. Không nhân thêm hệ số nghề vào 600.000 nếu đề đã xác định cố định.

**Bài 3**

```text
P: 1.500.000.000 × 0,002 × 1,20 × 1,10 = 3.960.000
L trước tối thiểu: 5.000.000.000 × 0,0006 × 1,20 = 3.600.000
L sau tối thiểu: max(3.600.000; 4.000.000) = 4.000.000
```

Thiếu quỹ lương không phải giá trị 0. Cần làm rõ theo định nghĩa nguồn; không phát hành kết quả tính hợp lệ từ một giá trị giả. Doanh thu và quỹ lương cùng đơn vị tiền nhưng khác ý nghĩa, nên không thay nhau trừ khi nguồn quy tắc thực sự cho phép một cơ sở khác và được xác nhận đúng thẩm quyền. P và L là hai ca riêng, không cộng rồi áp một mức tối thiểu chung.

**Bài 4**

```text
Lần đầu:
  Trước hạn mức = (22 - 2) × 80% = 16
  Khả dụng cho A = 50 - 30 = 20
  Duyệt và đã chi A = 16

Sau bổ sung:
  Trước hạn mức của toàn A = (32 - 2) × 80% = 24
  Trần tổng dành được cho A = 50 - 30 = 20
  Tổng quyền lợi A = min(24; 20) = 20
  Chi thêm = 20 - 16 = 4
  Tổng dùng hạn mức = 30 + 16 + 4 = 50
```

Không tính một khấu trừ mới cho cùng sự kiện. Nếu là chứng từ đã dùng, đối chiếu và liên kết hồ sơ gốc, không tăng chi phí hợp lệ hoặc tạo chi mới. A thuộc V1 theo ngày sự kiện và điều kiện không hồi tố của đề. Ngày tạo báo giá hoặc ngày nhận hồ sơ tháng 10 không tự sửa cam kết đã áp dụng cho sự kiện 20/09. Người nhận vẫn cần theo quyền lợi và bằng chứng đã xác minh; con số báo giá không thay thế quyết định chi trả.

Ba tiêu chí bàn giao có thể là:

- **Given** A xảy ra 20/09, nhận ngày 15/10 và V2 không hồi tố; **When** xét lần đầu với chi phí 22 và đã chi khác 30; **Then** ghi căn cứ V1, duyệt/chi 16 và còn hạn mức 4. Chọn phiên bản theo sự kiện và điều kiện đề bài, không theo ngày nhận.
- **Given** A đã chi 16, không có hồ sơ khác thay đổi và bổ sung hợp lệ nâng tổng chi phí lên 32; **When** tính lại toàn sự kiện; **Then** tổng A là 20, chỉ chi thêm 4 và hạn mức còn 0. Đây là phần tăng của cùng sự kiện, không trừ khấu trừ lần hai.
- **Given** chứng từ gửi sau có cùng định danh và đã được ghi nhận trong chi phí hợp lệ của A; **When** kiểm chứng đợt gửi; **Then** đánh dấu trùng/liên kết nguồn gốc, không tăng tổng chi phí và không tạo khoản chi mới. Gửi lại giấy tờ không làm phát sinh một quyền lợi mới.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao bộ đầu vào nên được xác định theo dòng người/tài sản/hoạt động thay vì chỉ theo mã khách hàng?
2. Ngày sinh khác tuổi định phí ở điểm nào? Khi đổi ngày dự kiến, thông tin nào phải được xét lại?
3. Một câu trả lời sức khỏe hoặc nghề nghiệp khác kết quả thẩm định như thế nào?
4. Vì sao cùng giá trị `1,8` nhưng thiếu đơn vị tỷ lệ có thể làm sai phí nghiêm trọng?
5. Có thể dùng tổng phí năm chia cho số kỳ để suy mọi lịch đóng phí không?
6. Khi khách hàng nộp hồ sơ quyền lợi sau ngày tăng bảo vệ, có được dùng ngay cấu hình và báo giá mới không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Một khách hàng có thể liên quan nhiều đối tượng và nhiều vai trò. Các yếu tố tính phí có phạm vi riêng; khóa sai dẫn đến tuổi người này, địa điểm khác hoặc cơ sở hoạt động không liên quan được dùng chung. Cần nhận diện dòng tính và cấu hình trước khi thu thập dữ kiện.
2. Ngày sinh là dữ kiện gốc; tuổi định phí là kết quả từ ngày sinh, mốc và quy ước sản phẩm. Đổi ngày dự kiến có thể đổi tuổi, nhóm hệ số, biểu phí đủ điều kiện và cấu hình cho phép. Không mặc định lúc nào cũng đổi, mà phải kiểm đúng nguồn quy tắc.
3. Câu trả lời là thông tin được kê khai có nguồn và thời gian; kết quả thẩm định là quyết định chuyên môn theo thẩm quyền. Không tự biến câu trả lời thành phụ phí hoặc chấp thuận. Cũng không sửa câu trả lời gốc để nó phù hợp với nhóm phí mong muốn.
4. 1,8%, 1,8‰ và 1,8 đồng/đơn vị không tương đương. Phải có đơn vị, cơ sở nhân, kỳ và cách chuyển đổi thống nhất ở dữ liệu, màn hình và phép tính.
5. Không. Sản phẩm có thể có hệ số định kỳ hoặc cơ chế riêng. Cần dùng quy tắc được duyệt và giải thích tổng tiền theo các kỳ; không coi chênh lệch do quy tắc là lỗi số học, cũng không áp hệ số kỳ lên sai cấu phần.
6. Không tự động. Cần xác định sự kiện, người/quyền lợi, bộ tài liệu và sửa đổi có hiệu lực theo phạm vi tại thời điểm liên quan, cùng dữ liệu sử dụng hạn mức khi quyết định. Báo giá mới là đề nghị tính phí cho cấu hình khác; nó không tự hồi tố hoặc chứng minh khoản phải chi cho sự kiện cũ.

</details>

## 10. Checklist rà soát bộ đầu vào tính phí

- [ ] Mỗi dòng phí gắn với đúng người, tài sản, xe, địa điểm hoặc hoạt động cần bảo vệ.
- [ ] Vai trò bên mua, người được bảo hiểm, người thụ hưởng và người chuyển tiền được tách rõ.
- [ ] Bộ trường bắt buộc được xác định theo sản phẩm, quyền lợi và giao dịch, không hỏi chung tùy tiện.
- [ ] Ngày sinh, mốc và quy tắc tuổi đủ để tái tạo giá trị định phí.
- [ ] Đặc điểm rủi ro có nguồn và trạng thái xác minh, không suy từ nhãn mơ hồ.
- [ ] Cấu hình bảo vệ và tổ hợp sản phẩm đã được kiểm tra trước bước bị ảnh hưởng.
- [ ] Giá trị, số tiền, đơn vị phơi nhiễm, đồng tiền và kỳ được định nghĩa đúng.
- [ ] Phần trăm, phần nghìn, hệ số và khoản cố định không bị đánh đồng.
- [ ] Thiếu dữ kiện, không áp dụng và giá trị bằng 0 có trạng thái riêng.
- [ ] Quy tắc tính theo người, nhóm, tài sản hoặc hoạt động đã được xác nhận.
- [ ] Phiên bản biểu phí, hệ số, thứ tự tính và làm tròn được lưu cùng kết quả.
- [ ] Thay dữ kiện tạo lần tính mới, không sửa mất báo giá trước.
- [ ] Phí sơ bộ, điều kiện thẩm định và cấu hình phát hành không được trình bày như cùng một trạng thái.
- [ ] Có thể theo dấu sang hợp đồng lịch sử mà không dùng báo giá mới xét sự kiện cũ.
- [ ] Hồ sơ bổ sung, yêu cầu trùng và hạn mức chung được mô tả như kiểm soát quyền lợi, không tự biến thành công thức tính phí.
- [ ] Người đọc được biết giả định, phần chưa xác minh và việc cần bàn giao tiếp theo.

## 11. Ghi nhớ

Bộ đầu vào tốt không phải bộ có nhiều trường nhất. Nó là bộ dữ kiện đủ cho đúng quyết định, gắn đúng đối tượng, có đơn vị, nguồn, thời gian và cách xử lý phần chưa biết.

Phải giữ đường truy nguyên từ kê khai đến giá trị dẫn xuất, tham số, phép tính và báo giá. Sau khi phát hành, cấu hình được chấp thuận trở thành phần của lịch sử hợp đồng; xét quyền lợi cần thêm sự kiện, chứng cứ, người nhận và sổ hạn mức, không thể suy từ số phí hoặc báo giá hiện hành.

## Tài liệu tham khảo

Các nguồn sau đã được mở đối chiếu ngày 17/12/2026. Chúng hỗ trợ khái niệm và cách đặt câu hỏi; toàn bộ sản phẩm, biểu phí, hệ số và ví dụ tính trong bài là giả định, không trích bảng phí của các tổ chức này.

1. [AIA Việt Nam — Thuật ngữ bảo hiểm](https://www.aia.com.vn/vi/tro-giup/hieu-ve-bao-hiem/thuat-ngu-bao-hiem.html): ví dụ về chủ thể, tuổi bảo hiểm, bảng minh họa và bộ tài liệu hợp đồng. Cần kiểm định nghĩa của đúng sản phẩm thay vì áp chung trang thuật ngữ.
2. [Texas Department of Insurance — How are your auto and homeowners insurance costs calculated?](https://www.tdi.texas.gov/consumer/how-are-your-auto-and-homeowners-insurance-costs-calculated.html): phân biệt tỷ lệ và tổng phí; minh họa những nhóm yếu tố gắn với đối tượng trong bối cảnh Texas. Không dùng làm danh sách yếu tố được phép áp dụng ở Việt Nam.
3. [NAIC — Credit-Based Insurance Scores](https://content.naic.org/insurance-topics/credit-based-insurance-scores): phân biệt underwriting và rating, nhấn mạnh tính phụ thuộc bối cảnh của dữ liệu dùng cho quyết định. Bài học không đề xuất dùng điểm tín dụng hay nhập các thông tin không được quy trình và quy định áp dụng cho phép.
