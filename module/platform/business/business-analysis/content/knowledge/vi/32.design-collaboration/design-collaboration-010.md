# Theo dõi tính nhất quán giữa thiết kế, quy trình To-Be và DMN

Một bộ tài liệu có thể nhất quán ở buổi rà soát đầu tiên nhưng lệch sau vài lần sửa thiết kế. Nút mới gọi quyết định sớm hơn, API đổi nghĩa một trường hoặc bảng quyết định đổi ranh giới mà quy trình chưa cập nhật. Nếu chỉ kiểm tra từng tài sản riêng lẻ, nhóm có thể không thấy sự thay đổi tại điểm nối.

Theo dõi nhất quán là duy trì câu trả lời cho hai câu hỏi: **những phiên bản nào đang được dùng cùng nhau, và cùng một tình huống có còn tạo hành vi theo nguồn nghiệp vụ đã xác nhận không?** Hoạt động này tiếp diễn trong thiết kế, phát triển, nghiệm thu và khi có thay đổi sau bàn giao.

Bài dùng mô hình, mã và dữ liệu giả lập. Các sơ đồ, bảng quyết định dạng diễn giải và hồ sơ theo dõi chưa phải tệp BPMN/DMN thực thi được kiểm chứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt quy trình mong muốn To-Be, thiết kế giải pháp, mô hình quyết định và hành vi đã triển khai.
- Chọn bộ phiên bản làm căn cứ để đối chiếu.
- Xác định các điểm nối cần giữ nhất quán qua thay đổi.
- Duy trì ma trận truy vết và danh sách sai lệch có phạm vi.
- Kiểm tra điều kiện tiên quyết, dữ liệu, ranh giới, đầu ra và cách dùng quyết định.
- Phân biệt sửa lỗi biểu diễn với đề nghị thay đổi nghiệp vụ.
- Xác nhận việc xử lý sai lệch bằng bằng chứng phù hợp, không chỉ bằng trạng thái hoàn tất.

IIBA mô tả duy trì yêu cầu và thiết kế là giữ tính chính xác, nhất quán trong và sau sáng kiến thay đổi. Vì vậy, một lần rà soát không thay cho việc tiếp tục quản lý những nội dung và quan hệ bị tác động khi thiết kế phát triển. [IIBA — Maintain Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=38)

## 2. Ba biểu diễn và một thực tế vận hành

| Thành phần | Câu hỏi chính | Điều cần tránh suy ra |
|---|---|---|
| Quy trình To-Be | Công việc mong muốn diễn ra theo thứ tự và trách nhiệm nào? | Sơ đồ tương lai đã được triển khai đầy đủ |
| Thiết kế giải pháp | Giao diện, dữ liệu, API và thành phần thực hiện điều gì? | Một bản mẫu đẹp đã thực thi quy tắc |
| Mô hình quyết định/DMN | Dựa trên dữ kiện nào để đưa kết luận gì? | Có kết luận là hành động đã xảy ra |
| Hành vi vận hành | Hệ thống/người dùng thực tế làm gì và có bằng chứng nào? | Hành vi hiện tại luôn là quy tắc đúng |

To-Be có thể được mô hình hóa bằng BPMN; DMN dùng cho mô hình quyết định. OMG công bố đặc tả của hai ký pháp này. Bài tập trung vào nghĩa và quan hệ giữa các biểu diễn, không trình bày đầy đủ cú pháp của chuẩn. [OMG — BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2), [OMG — DMN 1.5](https://www.omg.org/spec/DMN/1.5)

### 2.1. To-Be là mô tả mong muốn có phạm vi

Một To-Be có thể là phương án đang đề xuất, phương án đã được xác nhận làm căn cứ hoặc một phạm vi đã triển khai một phần. Cần ghi tình trạng thực tế.

Không tự coi mọi nội dung trong sơ đồ tương lai là quyết định đã có hiệu lực. Cũng không dùng thiết kế đang chạy để âm thầm viết lại To-Be nhằm làm tài liệu trông khớp.

### 2.2. Nhất quán không có nghĩa giống hệt nhau

Quy trình có thể quản lý thứ tự kiểm tra, DMN chỉ chọn cấp cho đầu vào đã đủ điều kiện, còn thiết kế quản lý cách truyền dữ kiện và dùng kết quả. Không cần mỗi tài sản lặp toàn bộ logic.

Nhưng điều kiện nào không xuất hiện trong một tài sản phải có nơi kiểm soát phù hợp và quan hệ rõ. Câu “bên kia đã kiểm tra” không đủ nếu không biết bên nào, dữ liệu gì và tại điểm nào.

### 2.3. Kết luận, hành động và trạng thái là các loại khác nhau

Ví dụ:

- “Giám đốc” là kết luận về cấp phù hợp.
- “Đã giao cho cấp giám đốc” là hành động thực tế cần bằng chứng.
- “Giám đốc bắt đầu xử lý” là một mốc khác.
- “Đã phê duyệt” là kết quả nghiệp vụ cuối của phạm vi tương ứng.

Nếu thiết kế hiển thị tên cấp dưới nhãn “đã duyệt”, sự sai lệch về nghĩa có thể lan tới người dùng, dữ liệu và báo cáo dù bảng quyết định đúng.

## 3. Chọn bộ phiên bản làm căn cứ

### 3.1. Đối chiếu những bản nào?

Cần biết ít nhất:

- Nguồn quy tắc và phạm vi đã xác nhận.
- Phiên bản To-Be được dùng.
- Phiên bản thiết kế liên quan.
- Phiên bản mô hình quyết định.
- Hợp đồng dữ liệu và quy tắc ánh xạ.
- Các ca kiểm chứng làm căn cứ.
- Nếu xét vận hành: bản phát hành/cấu hình và bằng chứng thực tế.

Một bộ phiên bản có thể được nhận diện trong công cụ hoặc gói hồ sơ. Không cần các tài sản cùng mang một số phiên bản. Thiết kế D-4 có thể phù hợp quy trình P-2 và quyết định M-3; điều cần biết là quan hệ đó đã được kiểm chứng trong phạm vi nào.

### 3.2. Bảng bộ căn cứ minh họa

| Tài sản giả lập | Phiên bản | Vai trò trong bộ căn cứ | Tình trạng cần ghi |
|---|---|---|---|
| Bộ quy tắc EXP-R | R1 | Căn cứ nghiệp vụ của ví dụ | Theo dữ kiện được cho trong bài |
| Quy trình To-Be EXP-P | P1 | Thứ tự và nhánh | Bản minh họa để đối chiếu |
| Thiết kế EXP-D | D1 | Dữ liệu, màn hình và điểm gọi | Bản minh họa |
| Quyết định chọn cấp EXP-M | M1 | Kết luận theo ngưỡng trong miền dùng | Bảng diễn giải, chưa là DMN thực thi |
| Ca kiểm chứng EXP-C | C1 | Các tình huống và mong đợi | Dựa trên quy tắc nguồn |

Bảng không khẳng định các tài sản đã được một tổ chức chấp thuận. Trong công việc thật, cần liên kết tới nội dung, tình trạng, quyết định và phạm vi thực tế.

### 3.3. Không dùng “mới nhất” cho mọi mục đích

Điểm vào hiện hành hữu ích cho tra cứu hôm nay. Căn cứ nghiệm thu hoặc bản phát hành cũ cần lấy lại đúng phiên bản đã dùng.

Nếu mọi liên kết tự nhảy sang bản mới nhất, sau một lần sửa nhóm không còn tái dựng được mình đã kiểm tra bộ nào. Có thể giữ cả hai loại liên kết, với nhãn rõ về mục đích.

### 3.4. Phạm vi là phần của căn cứ

Hai phiên bản khác nhau có thể hợp lệ cho hai nhóm đối tượng hoặc giai đoạn khác nhau. Đối chiếu phải biết điều kiện áp dụng trước khi kết luận mâu thuẫn.

Bài không cung cấp ngày hiệu lực hay quy tắc chọn theo ngày gửi/tiếp nhận. Không tự đặt. Khi cần xét chuyển đổi, ghi câu hỏi và nguồn xác nhận.

## 4. Các điểm nối cần theo dõi

| Điểm nối | Câu hỏi nhất quán |
|---|---|
| To-Be → thiết kế | Các bước, nhánh và trách nhiệm được hỗ trợ ở đâu? |
| To-Be → quyết định | Quyết định được gọi tại bước nào, sau điều kiện gì? |
| Thiết kế → quyết định | Dữ kiện truyền vào có đúng nghĩa, đơn vị và thời điểm không? |
| Quyết định → thiết kế | Đầu ra được hiểu và chuyển thành hành động đúng không? |
| Thiết kế → dữ liệu | Có giữ được bằng chứng và trạng thái cần thiết không? |
| Bộ mô hình → kiểm thử | Ca kiểm chứng có bao phủ điều kiện và ranh giới không? |
| Bộ căn cứ → triển khai | Môi trường đang thực hiện đúng các phiên bản/phạm vi nào? |
| Triển khai → theo dõi | Báo cáo có cùng nghĩa với sự kiện thực tế không? |

### 4.1. Câu hỏi quyết định cần rõ trước điểm gọi

Một mô hình tên “Phê duyệt” có thể quá rộng. Nó đang trả cấp cần gửi, tính điều kiện hợp lệ hay đưa quyết định cuối? Nếu không rõ, To-Be và thiết kế có thể dùng cùng tên nhưng khác hành vi.

Đặc tả cần nói câu hỏi nghiệp vụ, miền đầu vào, điều kiện tiên quyết, đầu ra và cách dùng. Không để kiểu trả về của phần mềm vô tình định nghĩa ý nghĩa nghiệp vụ.

### 4.2. Dữ kiện phải có cùng nghĩa

Các sai lệch dễ gặp:

- Giao diện dùng đồng, thành phần quyết định hiểu nghìn đồng.
- Một nơi hiểu đầy đủ chứng từ là đã được xác nhận; nơi khác chỉ kiểm tra có tệp.
- Một nơi dùng giá trị hiện tại; nơi khác dùng dữ kiện lúc gửi.
- Một nơi giữ cấp dự kiến; báo cáo tưởng đó là cấp giao thực tế.
- Không có dữ liệu bị đổi thành false hoặc 0 mà chưa có căn cứ.

Theo dõi nhất quán cần tìm và giải thích các ánh xạ, không chỉ kiểm tra tên trường giống nhau.

## 5. Lập sổ theo dõi nhất quán

### 5.1. Một dòng theo dõi phải nói rõ quan hệ

Không nên chỉ có ba ô “thiết kế: xong, To-Be: xong, DMN: xong”. Cần biết chúng đang cùng thực hiện quy tắc nào và bằng chứng nào kết nối chúng.

| Trường | Nội dung nên ghi |
|---|---|
| Mã quan hệ hoặc chủ đề | Định danh để tìm và theo dõi |
| Quy tắc/nhu cầu nguồn | Nội dung và phạm vi làm căn cứ |
| To-Be | Bước, nhánh, vai trò và phiên bản |
| Thiết kế | Màn hình, dịch vụ, dữ liệu hoặc hành động và phiên bản |
| Quyết định | Mô hình, đầu vào/đầu ra, miền dùng và phiên bản |
| Ca kiểm chứng | Dữ kiện, mong đợi và mức kiểm tra |
| Kết quả | Đã kiểm chứng trong phạm vi nào hoặc còn khác biệt gì |
| Thay đổi gần nhất | Điều gì làm quan hệ cần được xem lại |
| Sai lệch/câu hỏi | Liên kết tới nội dung đang mở |
| Trách nhiệm | Bên cung cấp căn cứ, cập nhật và kiểm chứng |
| Bằng chứng | Kết quả đi thử luồng, kiểm thử, đối soát hoặc nguồn liên quan |

Không phải mọi tài sản cần một dòng riêng. Chọn mức đủ để tìm được tác động và giải thích kết quả. Một quan hệ quá rộng như “cả quy trình phê duyệt” có thể che nhiều điều kiện; hàng nghìn liên kết không có người duy trì cũng khó giúp công việc.

### 5.2. Ma trận trạng thái có ý nghĩa

Có thể dùng cách phân biệt sau:

| Tình trạng theo dõi | Nghĩa | Chưa thể suy ra |
|---|---|---|
| Chưa đối chiếu | Chưa có bằng chứng cho bộ phiên bản/phạm vi này | Có sai lệch hoặc chắc chắn đã khớp |
| Đã đối chiếu theo mô hình | Các biểu diễn cho kết quả phù hợp trong tình huống đã xét | Hệ thống thật đã thực thi |
| Có sai lệch | Đã thấy khác biệt có căn cứ | Nguồn nào phải thay đổi nếu chưa xác minh thẩm quyền |
| Chờ làm rõ nguồn | Thiếu căn cứ để kết luận | Có thể tự chọn bản thuận tiện |
| Đã cập nhật, chưa kiểm chứng | Nội dung sửa đã có, bằng chứng còn thiếu | Sai lệch đã được đóng |
| Đã kiểm chứng thực thi trong phạm vi | Có bằng chứng hành vi cho bộ phiên bản/môi trường đã xác định | Mọi môi trường và mọi tình huống đều đúng |
| Cần xem lại sau thay đổi | Bằng chứng cũ chưa bao quát thay đổi mới | Toàn bộ phần cũ chắc chắn sai |

Đây là ý nghĩa gợi ý, không phải bộ nhãn bắt buộc. Nếu công cụ chỉ có ít trạng thái, có thể ghi rõ phạm vi trong trường bổ sung. Không ép mọi loại bằng chứng vào một dấu tích.

### 5.3. Bằng chứng cũng có phiên bản và giới hạn

Một kiểm thử đã qua cho D1/P1/M1 không tự chứng minh D2/P1/M1 nếu D2 đổi điểm gọi. Cần giữ ít nhất:

- Bộ phiên bản hoặc cấu hình đã xét.
- Môi trường và phạm vi nếu có thực thi.
- Dữ kiện đầu vào.
- Kết quả mong đợi theo nguồn.
- Kết quả thực tế và mức mô phỏng.
- Ngày ghi nhận/bên thực hiện khi cần quản lý.
- Giới hạn và các câu hỏi chưa giải.

Ngày chạy kiểm thử không phải ngày hiệu lực nghiệp vụ. Phiên đối chiếu mô hình cũng không tự là quyết định cho phép vận hành.

### 5.4. Ai duy trì quan hệ?

BA có thể điều phối và giữ khả năng truy vết; chủ quy trình, thiết kế, dữ liệu, mô hình quyết định và kiểm thử cung cấp hoặc cập nhật phần mình quản lý. Quyền xác nhận quy tắc và quyết định thay đổi phải theo cơ chế thực tế.

Một người có thể đảm nhiệm nhiều phần. Điều cần tránh là mọi nhóm nghĩ BA tự biết các thay đổi kỹ thuật, hoặc BA nghĩ công cụ tự tìm mọi tác động. Cần thỏa thuận ai thông báo loại thay đổi nào, ai kiểm tra và ai tiếp nhận sai lệch.

## 6. Khi nào cần xem lại tính nhất quán?

### 6.1. Theo thay đổi có tác động, không chỉ theo lịch họp

Các tín hiệu gồm:

- Quy tắc, ranh giới hoặc phạm vi áp dụng đổi.
- To-Be thêm/bỏ bước, nhánh hoặc đổi vai trò.
- Thiết kế đổi điểm gọi, dữ liệu truyền, trạng thái hoặc cách dùng kết quả.
- DMN đổi logic, kiểu đầu vào/đầu ra hoặc cơ chế thực thi liên quan.
- Hợp đồng dữ liệu hoặc nguồn xác nhận đổi.
- Một lỗi, phản hồi người dùng hoặc kết quả đối soát làm lộ khác biệt.
- Bản phát hành/cấu hình mới được đưa vào một môi trường.
- Có gói bàn giao hoặc thay đổi trách nhiệm duy trì.

Nhóm có thể có chu kỳ rà soát riêng. Bài không tự đặt tần suất bắt buộc; theo dõi theo tác động giúp không chờ tới kỳ họp khi một thay đổi quan trọng vừa xảy ra.

### 6.2. Đọc chênh lệch theo nghĩa nghiệp vụ

Một dòng nhãn sửa có thể làm người dùng hiểu “cấp được chọn” thành “đã phê duyệt”. Một cấu hình đổi tên trường có thể không đổi hành vi nếu ánh xạ giữ đúng. Cần xem ý nghĩa, không chỉ số dòng sửa.

Có thể hỏi:

1. Điều kiện nào đổi?
2. Dữ kiện hoặc nguồn nào đổi?
3. Ai hoặc bước nào dùng nội dung đó?
4. Kết quả và tác động nào có thể khác?
5. Bằng chứng nào trước đây dựa vào phần vừa đổi?
6. Phần nào đã xác minh không bị ảnh hưởng?

Kết quả là phạm vi đối chiếu lại, không phải mặc định mọi thay đổi đều kiểm tra lại toàn bộ sản phẩm.

### 6.3. Giữ đề xuất khác với bộ căn cứ đang dùng

Một thiết kế thử nghiệm có thể đi trước To-Be được xác nhận để thảo luận phương án. Điều đó có thể hợp lý nếu bản thử nghiệm được nhận diện là đề xuất và không bị dùng như căn cứ vận hành.

Sổ theo dõi cần phân biệt:

- Bộ đang làm căn cứ cho phần việc hiện tại.
- Bộ ứng viên đang được phân tích.
- Bộ lịch sử dùng cho bản phát hành cũ.
- Bộ thực tế trong môi trường đang xét.

Các bộ có thể khác nhau có chủ đích. Sai lệch cần được đánh giá là có căn cứ, chưa được quyết định hay không phù hợp; không chỉ thấy khác là sửa tất cả cho giống.

## 7. Ví dụ chính: theo dõi thiết kế phê duyệt chi phí

### 7.1. Dữ kiện nghiệp vụ được cho

Tình huống giả lập xác định:

1. Kiểm tra số tiền phải là **số nguyên dương trước tiên**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** **trưởng bộ phận** duyệt.
   - **Từ 20.000.000 đồng**, gồm đúng ngưỡng: **giám đốc** duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, nguồn xác nhận đầy đủ, ánh xạ người nhận, SLA, mục tiêu, ngày hiệu lực hoặc thẩm quyền sửa quy tắc. Nếu công việc cần, phải làm rõ thay vì tự đặt.

### 7.2. Bộ căn cứ minh họa ban đầu

Bộ R1/P1/D1/M1 dùng để trao đổi:

- **R1:** bộ quy tắc trên.
- **P1:** kiểm tra tiền → kiểm tra chứng từ → thiếu thì trả bổ sung; đủ thì chọn cấp.
- **D1:** thiết kế có dữ kiện tiền, tình trạng chứng từ và bước gọi chọn cấp sau khi đủ điều kiện.
- **M1:** chọn trưởng bộ phận hoặc giám đốc theo tiền trong miền phiếu đã đủ điều kiện.
- **C1:** các tình huống biên và thiếu/sai được ghi để đối chiếu.

Đây là bộ mô hình giảng dạy, chưa là bằng chứng triển khai. Nguồn thực tế của chứng từ và cách giao việc vẫn là câu hỏi mở.

### 7.3. Bảng quyết định diễn giải M1

**Điều kiện dùng:** tiền là số nguyên dương và chứng từ đã xác nhận đầy đủ.

| Tiền VND trong miền được dùng | Cấp được chọn |
|---|---|
| Dưới 20.000.000 | Trưởng bộ phận |
| Từ 20.000.000 | Giám đốc |

Bảng là diễn giải nghiệp vụ, chưa phải bảng DMN thực thi hoàn chỉnh. Khi dùng DMN, phải đặc tả biểu thức, kiểu, chính sách khớp và hành vi công cụ phù hợp. Bài không dùng thứ tự dòng để tự giải quyết chồng lấn hoặc dữ kiện ngoài miền.

M1 không chứa cột chứng từ trong phương án phân rã này vì P1/D1 kiểm soát điều kiện trước gọi. Nếu điểm gọi thay đổi, tính đúng riêng của bảng không bảo vệ toàn luồng.

### 7.4. Ba dòng theo dõi minh họa

| Quan hệ | To-Be P1 | Thiết kế D1 | Quyết định M1 | Ca đối chiếu |
|---|---|---|---|---|
| Kiểm tra tiền | Bước đầu trước chứng từ | Không gọi chọn cấp khi giá trị không đạt | Chỉ nhận miền đủ điều kiện | 0; số âm; giá trị số không nguyên |
| Chứng từ trước cấp | Nhánh thiếu trả bổ sung | Điểm gọi chỉ sau xác nhận đầy đủ | Điều kiện dùng được ghi | 20 triệu thiếu chứng từ |
| Ngưỡng cấp | Đi tới chọn cấp sau điều kiện | Truyền tiền VND, hiển thị đúng loại kết quả | Dưới/từ 20 triệu | Ngay dưới, bằng, ngay trên |

Cột ca không có nghĩa đã chạy kiểm thử. Kết quả và bằng chứng cần được ghi riêng. Nếu đang chỉ đi thử mô hình, tình trạng phù hợp là đối chiếu mô hình trong phạm vi đó.

### 7.5. Tình huống đúng ngưỡng

Với **20.000.000 đồng, tiền hợp lệ và chứng từ đủ**:

- P1 đưa qua hai kiểm tra trước bước chọn cấp.
- D1 truyền đúng giá trị/đơn vị.
- M1 kết luận giám đốc.
- D1 phải hiểu đây là cấp được chọn, không tự hiển thị đã phê duyệt.
- Nếu phạm vi có phân công, cần đối chiếu cấp giao thực tế.
- Báo cáo phải dùng cấp giao đầu thực tế khi đánh giá sai cấp lần đầu.

Nếu C1 mong trưởng bộ phận cho tình huống này, kiểm thử đã lệch với nguồn; không đổi quy tắc để làm kiểm thử qua.

### 7.6. Tình huống thiếu chứng từ

Với **20.000.000 đồng, tiền hợp lệ nhưng chứng từ thiếu**:

- P1 trả bổ sung trước chọn cấp.
- D1 chưa gọi M1 cho phân cấp trong phương án phân rã này.
- Chưa có cấp được chọn hoặc phân công trái điều kiện.
- Không đưa tình huống này vào mẫu số sai cấp dành cho phiếu đủ điều kiện.
- Nguồn danh mục và hướng dẫn bổ sung cụ thể còn cần xác nhận.

Một bản mẫu có thể biểu diễn nhánh này để kiểm tra cách hiểu. Nó chưa chứng minh nguồn chứng từ và hành động thực tế đã được triển khai.

## 8. Theo dõi qua ba thay đổi giả lập

### 8.1. Thiết kế D2 gọi chọn cấp sớm

**Đề xuất giả lập:** để phản hồi nhanh hơn, D2 gọi M1 ngay khi người dùng nhập tiền, trước khi xác nhận chứng từ. P1 và R1 chưa đổi.

Phát hiện:

- D2 dùng M1 ngoài điều kiện cho phép của bộ căn cứ.
- Với 20 triệu thiếu chứng từ, D2 có thể tạo/hiển thị kết quả chọn cấp trong khi P1 yêu cầu trả bổ sung trước.
- Hai dòng M1 vẫn đúng cho miền hợp lệ. Sửa ngưỡng không giải quyết lỗi điểm gọi.
- Mục tiêu phản hồi nhanh chưa chứng minh được lợi ích hoặc quyền đổi thứ tự.

Ghi nhận theo dõi có thể là:

> Quan hệ chứng từ–chọn cấp cần xem lại ở D2/P1/M1. D2 là đề xuất chưa khớp R1/P1 tại ca thiếu chứng từ. Cần phân biệt nhu cầu phản hồi sớm với chọn/phân công cấp thực tế; giữ trạng thái đề xuất và làm rõ phương án theo nguồn.

Nếu muốn hiển thị thông tin dự kiến, đó là một nhu cầu/thiết kế cần được phân tích về nghĩa và tác động. Bài không tự cho phép dự đoán cấp hoặc coi đổi nhãn là đủ để bảo toàn quy tắc.

### 8.2. M2 sửa “từ” thành “trên”

**Bản nháp giả lập:** M2 cho giám đốc khi tiền trên 20 triệu; R1 vẫn yêu cầu từ 20 triệu.

Tại 20 triệu đủ chứng từ, bộ mới không giữ kết quả nguồn. Cần kiểm tra nhánh còn lại: nếu trưởng bộ phận vẫn là dưới 20 triệu thì có khoảng trống; nếu trưởng bộ phận là không quá 20 triệu thì kết quả bằng ngưỡng đã đổi.

Không gọi M2 là chính sách mới hoặc quy tắc cũ từng áp dụng nếu chưa có căn cứ. Đây là bản nháp lệch với nguồn hiện có.

Phạm vi xem lại gồm mô hình quyết định, thiết kế dùng đầu ra, nhãn/hướng dẫn chứa ngưỡng, tiêu chí kiểm thử và phép đối soát cấp đúng. Không nhất thiết sửa P1 nếu P1 chỉ ghi bước chọn cấp và dẫn tới đúng bộ quy tắc; vẫn cần kiểm tra liên kết của nó.

### 8.3. D3 đổi nghĩa tình trạng chứng từ

**Giả định bổ sung để luyện tập:** D3 đặt “đầy đủ” khi có ít nhất một tệp đính kèm, chưa có nguồn nghiệp vụ xác nhận tiêu chí đó. P1/M1 dùng nghĩa “đầy đủ đã xác nhận”.

Vấn đề không nằm ở tên trường: D3 cung cấp một dữ kiện khác nghĩa cho điều kiện tiên quyết. Bảng quyết định có thể xử lý đúng giá trị được truyền nhưng toàn luồng chưa có căn cứ đúng.

Cần ghi:

- Nguồn xác định đầy đủ chưa được cung cấp.
- Có tệp là quan sát kỹ thuật, không tự là xác nhận đầy đủ nghiệp vụ.
- Quy trình, thiết kế dữ liệu và ca kiểm chứng đều cần cùng định nghĩa.
- Chưa đủ căn cứ kết luận D3 đáp ứng điều kiện dùng M1.

Không tự điền danh sách chứng từ để đóng phát hiện. Phải tìm nguồn và trách nhiệm xác nhận thực tế.

### 8.4. Giữ phạm vi sai lệch của từng thay đổi

| Thay đổi | Điểm lệch | Bằng chứng cũ nào chưa đủ? | Việc cần làm |
|---|---|---|---|
| D2 gọi sớm | Điều kiện/thứ tự tại điểm gọi | Ca luồng đủ chứng từ không chứng minh nhánh thiếu vẫn đúng | Đối chiếu nhánh thiếu và cách dùng kết quả |
| M2 đổi ranh giới | Logic chọn cấp | Ca 10 triệu/30 triệu bỏ đúng ngưỡng | Kiểm tra bằng ngưỡng và nguồn |
| D3 đổi nghĩa dữ kiện | Nghĩa đầu vào | Tên trường giống không chứng minh cùng điều kiện | Xác nhận nguồn và ánh xạ |

Bảng tập trung vào điều làm bằng chứng chưa đủ. Nó không kết luận toàn bộ D1/P1/M1 sai hoặc mọi ca cần chạy lại.

## 9. Quản lý phát hiện và đóng sai lệch

### 9.1. Phân loại để chọn cách xử lý

| Loại phát hiện | Ví dụ | Hướng xử lý |
|---|---|---|
| Sai biểu diễn theo nguồn đã rõ | M2 dùng “trên” thay “từ” không có căn cứ | Sửa theo nguồn, cập nhật phần ảnh hưởng và kiểm tra lại |
| Đề nghị đổi nghiệp vụ | Muốn bỏ chứng từ trước chọn cấp | Phân tích tác động và trình quyết định phù hợp |
| Thiếu nguồn/định nghĩa | Chưa biết ai xác nhận đầy đủ | Ghi câu hỏi và công việc bị ảnh hưởng |
| Sai ánh xạ thiết kế | Truyền nghìn đồng vào miền VND mà không đổi nghĩa đúng | Xác minh ánh xạ, sửa và kiểm chứng |
| Sai lệch thực thi | Mô hình đúng nhưng phân công thực tế khác | Điều tra ranh giới triển khai/dữ liệu và xử lý |
| Khác phiên bản có chủ đích | Hai phạm vi được xác nhận dùng hai bộ | Ghi điều kiện phân nhóm và bằng chứng |
| Chưa đủ bằng chứng | Chỉ thấy nhãn UI, chưa có sự kiện | Giữ giới hạn, bổ sung nguồn |

BA không nên chọn cùng một hành động “sửa DMN” cho mọi loại. Có thể lỗi ở điểm gọi, nghĩa dữ liệu hoặc nhãn trạng thái.

### 9.2. Một phiếu sai lệch cần đủ để làm lại được phép đối chiếu

- Mã và mô tả ngắn.
- Bộ phiên bản, phạm vi và môi trường nếu có.
- Dữ kiện gây ra khác biệt.
- Kết quả nguồn và kết quả từng biểu diễn/quan sát.
- Căn cứ và mức chắc chắn.
- Hệ quả với người dùng, quy trình hoặc dữ liệu.
- Phần việc và bên cần làm rõ/cập nhật.
- Quyết định xử lý nếu cần.
- Bằng chứng sau sửa.
- Câu hỏi và giới hạn còn mở.

Ví dụ:

> IC-02: bộ R1/P1/D2/M1, ca 20 triệu thiếu chứng từ. R1/P1 yêu cầu trả bổ sung trước chọn cấp; D2 gọi M1 khi chưa kiểm tra chứng từ. M1 có miền dùng là phiếu đủ điều kiện. Cần xem lại điểm gọi và nghĩa phản hồi; chưa có bằng chứng cho phép đổi quy tắc. Kết quả đóng phải chứng minh thiết kế phù hợp với nguồn được xác nhận và không tạo phân công trái điều kiện.

### 9.3. Cập nhật tài sản khác với xác minh đã đúng

Một người sửa vị trí nút không tự chứng minh điểm gọi phía xử lý đã đổi. Một người sửa bảng quyết định chưa tự chứng minh môi trường đã dùng phiên bản mới.

Sau cập nhật, cần ghi mức bằng chứng:

- Chỉ nội dung tài liệu đã sửa.
- Đã đi thử bộ mô hình.
- Đã kiểm thử thành phần.
- Đã kiểm chứng luồng liên quan trong môi trường xác định.
- Đã đối soát hành vi vận hành trong phạm vi có bằng chứng.

Không phải phát hiện nào cần tất cả các mức trên. Mức nào phù hợp phụ thuộc loại kết luận đang cần.

### 9.4. Đóng đúng quan hệ, giữ câu hỏi khác còn mở

Nếu lỗi ranh giới M2 đã sửa và ca đúng 20 triệu đạt, có thể đóng phát hiện ranh giới trong bộ đã kiểm tra. Nguồn chứng từ còn thiếu vẫn phải mở ở phát hiện khác; không cần giữ lỗi ranh giới mở chỉ vì mọi câu hỏi của sản phẩm chưa xong.

Ngược lại, không đóng toàn bộ quan hệ chứng từ–chọn cấp khi mới sửa thông báo mà điểm gọi vẫn chưa xác minh.

### 9.5. Không đồng nhất cập nhật tài liệu với đổi hiệu lực

Có thể sửa một bản mô tả để nó phản ánh đúng quy tắc đã có. Đây không nhất thiết là ngày quy tắc bắt đầu áp dụng. Nếu thực sự thay hành vi, phải biết quyết định, phạm vi và điều kiện chuyển tiếp.

Bài chưa cho căn cứ ngày hiệu lực hoặc cách áp cho hồ sơ đang chạy. Các câu hỏi đó cần được ghi nếu có phạm vi chuyển đổi, không tự đặt cho tiện theo dõi.

## 10. Từ bộ thiết kế tới các môi trường

### 10.1. Biết phiên bản nào đang ở đâu

Một bảng có thể ghi:

| Phạm vi/môi trường | Bộ dự kiến | Bộ đã có bằng chứng | Giới hạn |
|---|---|---|---|
| Bản mẫu | R1/P1/D1/M1 | Mô phỏng theo tài liệu | Chưa kiểm chứng tích hợp |
| Kiểm thử | Bộ được chọn theo kế hoạch thực tế | Cấu hình/bản dựng và ca đã kiểm tra | Chỉ phạm vi dữ liệu/môi trường đã dùng |
| Vận hành | Bộ được phép áp dụng trong phạm vi xác nhận | Bằng chứng phát hành/cấu hình và hành vi | Cần xem nhóm hồ sơ và ngoại lệ |

Bảng là mẫu, không khẳng định dự án có ba môi trường hoặc đã cho phép triển khai. “Bộ dự kiến” khác “bộ đã xác minh thực tế”.

### 10.2. Một phiên bản mô hình có thể được dùng ở nhiều nơi

Cần biết thay đổi sẽ ảnh hưởng nơi nào:

- Một màn hình gọi trực tiếp.
- Một luồng nền hoặc tích hợp khác.
- Một bộ kiểm thử/đối soát.
- Một đơn vị hoặc nhóm giao dịch riêng.
- Một bản sao/cấu hình được xuất từ mô hình.

Nếu cùng mô hình bị sao chép vào nhiều cấu hình, danh sách nơi dùng và phiên bản càng quan trọng. Không mặc định cập nhật kho mô hình tự cập nhật mọi môi trường.

### 10.3. Phân biệt mô hình và thực thi DMN

Một bảng trong tài liệu có thể được chuyển thành DMN hoặc hiện thực theo cách khác. Theo dõi cần biết:

- Mô hình nào là căn cứ.
- Biểu thức và kiểu dữ liệu thực tế.
- Cơ chế khớp và đầu ra.
- Quy trình/thiết kế truyền và nhận dữ liệu thế nào.
- Phiên bản công cụ hoặc cấu hình có ảnh hưởng nào cần kiểm chứng.
- Bằng chứng mô hình và thực thi có cùng kết quả.

Một tệp mở được hoặc qua kiểm tra cấu trúc chưa chứng minh đúng mọi điều kiện nghiệp vụ. Ngược lại, một bảng diễn giải không nên được tuyên bố là DMN thực thi hoàn chỉnh.

### 10.4. Khi phát hiện vận hành lệch

Cần xác minh dữ liệu đầu vào, phiên bản thực tế, điểm gọi, kết quả và hành động. Không chỉ sửa To-Be để giống hành vi đang sai.

Có thể có nguyên nhân ở triển khai, ánh xạ, dữ liệu hoặc nguồn quy tắc chưa rõ. Ghi phát hiện theo bằng chứng, làm rõ trách nhiệm xử lý và giữ đúng phạm vi quyền. Việc khôi phục hoặc hiệu chỉnh dữ liệu thực tế phải theo cơ chế đã được xác nhận, không tự suy từ yêu cầu giữ nhất quán.

## 11. Định nghĩa phép đo cũng phải đi cùng bộ căn cứ

### 11.1. Tỷ lệ sai cấp lần đầu

Trong tình huống này:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sau đó chuyển đúng.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến; báo riêng.
- Mẫu số bằng 0 không phải 0% sai.

Nhất quán cần nối cấp đúng theo phiên bản quy tắc với cấp giao thực tế. Kết quả M1 không tự là bằng chứng phân công. Chỉ lưu cấp cuối cũng chưa đủ cho phép đo lần đầu.

### 11.2. Thời gian chờ

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

| Dữ kiện | Cách báo |
|---|---|
| Hai mốc đã xác minh | Chờ hoàn tất |
| Có mốc giao, xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở |
| Chưa xác minh tình trạng bắt đầu | Chưa xác định; không gán 0, không tự coi đang mở |

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Ví dụ giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18: chờ người nhận đầu là **4 phút**. Từ giao đầu đến đúng cấp bắt đầu là **18 phút**; từ giao lại đến đúng cấp bắt đầu là **8 phút**. Nếu dùng các phép đo khác, đặt tên và định nghĩa riêng.

Không có SLA, mục tiêu hoặc bằng chứng phê duyệt cuối trong dữ kiện. Không suy đạt SLA hay đã duyệt xong.

### 11.3. Thay thiết kế ghi sự kiện có thể đổi nghĩa báo cáo

Nếu D2 ghi “phân công” ngay khi tính dự kiến còn D1 chỉ ghi sau hành động thật, hai báo cáo có thể cùng tên nhưng khác mốc. Theo dõi cần đánh dấu thay đổi nghĩa, không coi số liệu nối tiếp tự nhiên.

Nếu sửa mốc bắt đầu từ “người nhận đầu” sang “đúng cấp”, đó là một phép đo khác. Cần nguồn xác nhận, phiên bản và giới hạn so sánh; không âm thầm thay để che thời gian hoặc lỗi ban đầu.

## 12. Một luồng theo dõi gọn trong cộng tác thiết kế

```mermaid
flowchart TD
    A["Nhận thay đổi hoặc quan sát sai lệch"] --> B["Xác định bộ phiên bản, phạm vi và nguồn"]
    B --> C["Lần theo điểm nối và bằng chứng bị ảnh hưởng"]
    C --> D{"Khác biệt có căn cứ và điều kiện áp dụng rõ?"}
    D -->|"Chưa"| E["Ghi phát hiện; làm rõ nguồn hoặc đề nghị thay đổi"]
    E --> F["Cập nhật tài sản theo quyết định phù hợp"]
    D -->|"Có"| G["Ghi quan hệ và giới hạn của khác biệt hợp lệ"]
    F --> H["Đối chiếu/kiểm chứng lại phần liên quan"]
    G --> H
    H --> I{"Đủ bằng chứng cho kết luận cần có?"}
    I -->|"Chưa"| E
    I -->|"Có"| J["Cập nhật sổ theo dõi và truyền đạt phần sửa"]
```

Luồng là gợi ý thực hành, không tạo một cổng phê duyệt mới cho mọi sửa đổi. Những việc đã nằm trong quyền và cơ chế được xác nhận có thể tiếp tục trong phạm vi đó.

### 12.1. Phân vai theo nội dung và bằng chứng

| Trách nhiệm | Điều cần thống nhất |
|---|---|
| Chủ quy tắc | Nguồn và phạm vi xác nhận logic nghiệp vụ |
| Chủ quy trình | Thứ tự, vai trò, nhánh và chuyển tiếp của To-Be |
| Nhóm thiết kế/thực hiện | Dữ liệu, điểm gọi, hành động, trạng thái và cấu hình |
| Người quản lý mô hình quyết định | Nội dung, phiên bản, miền dùng và liên hệ nguồn |
| Kiểm thử/đối soát | Ca và bằng chứng kết quả trong phạm vi |
| BA/đầu mối điều phối | Kết nối quan hệ, phát hiện và câu hỏi giữa các bên |
| Vận hành | Quan sát hành vi, tiếp nhận câu hỏi và ghi sai lệch thực tế |

Bảng không gán chức danh hoặc thẩm quyền thật. Cần xác định người/nhóm theo bối cảnh. Một bên có thể làm nhiều phần nhưng không nên để mỗi nhóm cho rằng nhóm khác tự giữ tất cả liên kết.

### 12.2. Truyền đạt thay đổi bằng phần chênh lệch có nghĩa

Một thông báo sửa nên giúp người nhận biết:

- Nội dung và bộ phiên bản bị ảnh hưởng.
- Điều kiện hoặc kết quả nào thay đổi/được sửa theo nguồn.
- Ca cụ thể cho thấy khác biệt.
- Tài sản nào đã cập nhật, phần nào còn chờ.
- Hành động người nhận cần thực hiện.
- Giới hạn của kết luận và nguồn hiện hành.

Ví dụ, “M2 đã sửa xong” chưa đủ. “M2 được sửa ranh giới về từ 20 triệu theo R1; ca đúng ngưỡng đã đối chiếu trong mô hình; chưa kiểm chứng cấu hình môi trường” cho thấy tiến độ đúng nghĩa.

### 12.3. Bàn giao không chỉ chuyển tệp

Sau bàn giao, cần biết ai tiếp nhận:

- Nguồn quy tắc và phiên bản.
- Danh mục nơi dùng.
- Sổ theo dõi nhất quán.
- Các sai lệch/câu hỏi còn mở.
- Bằng chứng và giới hạn của phần đã kiểm chứng.
- Hướng tiếp nhận thay đổi hoặc phản hồi vận hành.

Dự án đóng không tự ngừng hiệu lực quy tắc. Bản To-Be còn lưu không tự chứng minh hệ thống vẫn chạy đúng. Người duy trì cần biết cách kiểm tra và liên hệ với phần thực tế.

## 13. Các tình huống độc lập để mở rộng cách theo dõi

### 13.1. Hoàn tiền: giữ đối tượng nghiệp vụ qua thiết kế

Dữ kiện giả lập riêng:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai được gửi trùng.

Kết quả duy nhất: tổng hoàn **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

To-Be cần phân biệt yêu cầu nghiệp vụ và lần truyền lại; thiết kế phải có căn cứ nhận diện và xử lý; mô hình/quy tắc tính tổng không được cộng mỗi lần nhận như khoản mới. Kiểm chứng phải bao phủ lần gửi trùng, không chỉ lần gửi đầu.

Nếu thiết kế thay cơ chế nhận diện hoặc báo cáo đổi từ khoản nghiệp vụ sang dòng tiếp nhận, quan hệ nhất quán phải được xem lại. Dữ kiện chưa cho khóa kỹ thuật của hoàn tiền; không tự điền hay mượn khóa giao hàng.

### 13.2. API giao hàng: thay đổi thứ tự xử lý không được đổi nghĩa

Dữ kiện giả lập riêng: sự kiện API có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Các quan hệ cần theo dõi:

| Thành phần | Điều cần giữ |
|---|---|
| To-Be | Có bước/luồng đối soát và xử lý chênh lệch trong phạm vi được xác nhận |
| Thiết kế | Giữ cặp khóa, bằng chứng tiếp nhận và dữ kiện cần dùng |
| Logic quyết định | Không tự coi sự kiện nhận cuối là trạng thái nghiệp vụ cuối |
| Kiểm chứng | Có trùng, muộn và chưa nhận đủ dữ kiện |
| Báo cáo | Phân biệt chưa quan sát với kết luận không xảy ra |

Cặp mã giúp nhận diện/đối soát sự kiện, không tự chứng minh chuỗi đầy đủ hay dựng lại sự kiện mất. Thứ tự trạng thái, nguồn xác minh thiếu và thời hạn chưa được dữ kiện cung cấp.

Nếu một thiết kế mới chỉ lưu bản tin nhận cuối, cần xem tác động tới khả năng đối soát và bằng chứng. Không coi đó là tối ưu kỹ thuật không ảnh hưởng To-Be hoặc quyết định khi chưa phân tích.

### 13.3. Hai bài lựa chọn giữ riêng bộ căn cứ

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Trong bài nhà cung cấp, mô hình chấm điểm có thể tính toán đúng nhưng vẫn được dùng sai nếu To-Be/thiết kế đưa hồ sơ chưa qua điều kiện vào. Khi đổi giao diện hoặc quy trình, phải giữ quan hệ sàng lọc trước điểm.

Bài CRM cần giữ đúng nhu cầu, bằng chứng và kết quả Fit-Gap của hai phương án. Không nhập ba hồ sơ nhà cung cấp vào cùng bộ chỉ vì cùng có bảng đánh giá. Dữ kiện chưa cho tính năng thật hoặc điều kiện cụ thể; không tự đặt.

Các ca này độc lập với phê duyệt chi phí và độc lập với nhau. Theo dõi nhất quán dùng cùng cách tư duy, không có nghĩa chuyển dữ liệu, khóa hoặc quy tắc giữa các ca.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ rà soát lúc đầu | Thay đổi sau đó không có bằng chứng liên kết | Xem lại theo tác động và tín hiệu phát hiện |
| Mọi tài sản đều ghi “mới nhất” | Không tái dựng bộ đã kiểm tra | Nhận diện phiên bản và mục đích |
| Đúng cú pháp là coi đúng nghiệp vụ | Điểm gọi/dữ liệu có thể sai | Đối chiếu tình huống và nguồn |
| Ép mọi mô hình giống hệt | Nhân bản logic, khó duy trì | Phân vai và giữ điểm nối rõ |
| Điều kiện “đã kiểm tra nơi khác” không có căn cứ | Không ai thực thi hoặc mỗi bên hiểu khác | Ghi nơi, dữ liệu và bằng chứng kiểm soát |
| Cột xong thay mọi loại kết quả | Lẫn cập nhật, kiểm chứng và triển khai | Theo dõi mức bằng chứng và giới hạn |
| Thay nhãn “cấp” thành “đã duyệt” | Người dùng hiểu sai trạng thái | Dùng đúng loại kết luận/hành động |
| Ca dưới/trên ngưỡng thay ca bằng | Bỏ lỗi ranh giới | Kiểm tra đúng 20 triệu |
| Thiết kế có tệp là coi đủ chứng từ | Đổi nghĩa điều kiện nghiệp vụ | Xác nhận nguồn và ánh xạ |
| Sửa To-Be để giống hệ thống sai | Che lỗi hoặc tạo chính sách không có căn cứ | Phân biệt nguồn, mô tả và quan sát |
| Đổi DMN nhưng không biết nơi dùng | Môi trường hoặc bản sao tiếp tục khác | Giữ danh mục quan hệ/cấu hình |
| Chỉ sửa một tài liệu rồi đóng | Sai lệch còn ở điểm thực thi | Kiểm chứng đúng phạm vi cần kết luận |
| Kiểm tra lại toàn bộ máy móc | Tăng công việc không theo tác động | Tập trung phần ảnh hưởng và phụ thuộc |
| Đóng dự án là dừng theo dõi | Quy tắc còn dùng nhưng mất người duy trì | Bàn giao trách nhiệm và câu hỏi còn mở |

## 15. Bài tập tự thực hành

Các bài dùng dữ kiện giả lập. Không tự thêm danh mục chứng từ, SLA, thẩm quyền, thứ tự trạng thái hoặc lịch hiệu lực.

### Bài 1. Lập bộ căn cứ và quan hệ

Nguồn quy tắc:

- Tiền nguyên dương được kiểm tra đầu tiên.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Có To-Be P1, thiết kế D1 và bảng M1 chỉ chọn cấp theo tiền cho phiếu đã đủ điều kiện.

Hãy lập ba dòng theo dõi: kiểm tra tiền, chứng từ trước cấp và ranh giới. Mỗi dòng cần nguồn, điểm dùng, ca kiểm chứng và loại bằng chứng cần có. Nêu thông tin chưa biết trước khi kết luận triển khai sẵn sàng.

### Bài 2. Thiết kế đổi điểm gọi

D2 gọi M1 ngay khi nhập tiền, trước kiểm tra chứng từ. M1 vẫn giữ đúng hai dòng ngưỡng và điều kiện dùng. P1 chưa đổi.

Yêu cầu:

1. Nêu bộ phiên bản cần ghi cho phát hiện.
2. Chọn một tình huống làm lộ sai lệch.
3. Nêu nơi cần phân tích/cập nhật.
4. Giải thích vì sao sửa bảng ngưỡng chưa giải quyết.
5. Viết kết luận có giới hạn khi D2 mới là đề xuất.

### Bài 3. Thay đổi một từ trong mô hình

M2 ghi giám đốc khi “trên 20 triệu”, trong khi R1 là “từ 20 triệu”. Người sửa nói không cần xem lại vì chỉ đổi một từ.

Hãy nêu ranh giới bị ảnh hưởng, ca đối chiếu, các loại tài sản có thể liên quan và cách giữ trạng thái/nguồn trong lúc xử lý. Không tự tạo chính sách cũ hay mới chưa có căn cứ.

### Bài 4. Phân loại bằng chứng

Có bốn ghi nhận:

- A: tài liệu D2 đã sửa điểm gọi.
- B: đi thử P1/D2/M1 cho đúng kết quả với ba ca.
- C: kiểm thử môi trường X cho luồng liên quan đã đạt, có cấu hình và dữ liệu ghi lại.
- D: vận hành có một phiếu hiển thị đúng cấp nhưng chưa biết cấp giao thực tế.

Với từng ghi nhận, nêu kết luận có thể đưa ra và điều chưa được chứng minh. Giải thích vì sao không gộp tất cả thành “đã triển khai đúng toàn bộ”.

### Bài 5. Đối chiếu phép đo

Dữ liệu giả lập:

- Có 4 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu trong nhóm bị giao sai đầu rồi chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu: hai phiếu có chờ hoàn tất 4 và 12 phút; một phiếu xác nhận chưa bắt đầu có tuổi chờ 20 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Tính tỷ lệ sai cấp lần đầu, trung bình chờ hoàn tất và các nhóm báo riêng. Thiết kế mới định dùng cấp cuối và thời điểm nhấn nút làm mốc bắt đầu: hãy nêu việc cần xem lại và giới hạn của kết luận.

### Bài 6. Các ca độc lập

**Hoàn tiền:** đơn 900.000 đồng, hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Thiết kế mới cộng tất cả lần nhận vào tổng hoàn.

**Giao hàng:** sự kiện sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Thiết kế mới chỉ giữ sự kiện nhận cuối.

**Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ riêng. To-Be yêu cầu điều kiện trước điểm nhưng thiết kế cho bên chưa chứng minh đủ điều kiện vào chấm.

Với từng ca, nêu điểm nối lệch, quy tắc/kết quả phải giữ, ca kiểm chứng và phần còn cần làm rõ.

## 16. Gợi ý tự đối chiếu

### Bài 1

Ba quan hệ cần giữ:

| Quan hệ | Điểm dùng | Ca | Bằng chứng cần phù hợp |
|---|---|---|---|
| Tiền nguyên dương trước | P1/D1 kiểm tra trước điểm gọi M1 | 0, số không nguyên | Chưa đi vào chọn cấp khi tiền không đạt |
| Chứng từ trước cấp | Nhánh P1 và điều kiện gọi D1/M1 | 20 triệu thiếu chứng từ | Trả bổ sung trước chọn cấp |
| Ranh giới | M1 và cách D1 dùng kết quả | 19.999.999, 20.000.000, 20.000.001 đủ chứng từ | Trưởng bộ phận, giám đốc, giám đốc |

Bằng chứng đi thử mô hình khác kiểm thử thực thi. Còn cần nguồn xác nhận chứng từ, dữ liệu/đơn vị, phân công thực tế, quyền và cấu hình trong phạm vi nếu muốn kết luận sẵn sàng vận hành.

### Bài 2

Ghi R1/P1/D2/M1 và phạm vi đề xuất. Ca 20 triệu thiếu chứng từ làm lộ việc D2 gọi ngoài miền dùng của M1.

Cần xem điểm gọi, cách phản hồi, hành động tạo phân công nếu có và nhu cầu phản hồi sớm. M1 đúng ngưỡng không giải quyết điều kiện chứng từ bị bỏ. Có thể cần thiết kế khác giữ quy tắc hoặc một đề nghị đổi nghiệp vụ được phân tích riêng.

Kết luận phù hợp: D2 chưa nhất quán với nguồn và P1 tại ca thiếu; chưa có căn cứ coi thiết kế này được chấp thuận hoặc đã triển khai. Không tự kết luận toàn bộ hệ thống vận hành đang sai từ một bản đề xuất.

### Bài 3

Đúng 20 triệu đủ chứng từ bị ảnh hưởng. Cần ca bằng ngưỡng và kiểm tra cả nhánh trưởng bộ phận để biết khoảng trống hay kết quả sai.

Các tài sản liên quan có thể là mô hình quyết định, thiết kế gọi/dùng kết quả, nhãn chứa ngưỡng, tiêu chí kiểm thử, báo cáo cấp đúng và nơi triển khai. P1 có thể chỉ cần giữ dẫn chiếu phù hợp nếu không chứa ngưỡng, nhưng vẫn phải xác minh.

Giữ R1 làm căn cứ theo dữ kiện, M2 là bản nháp sai lệch/đề xuất cần xử lý. Không giữ nhãn chấp thuận của M1 như thể tự bao quát M2, cũng không tạo lịch sử chính sách “trên” đã từng có hiệu lực.

### Bài 4

| Ghi nhận | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| A | Nội dung D2 đã được cập nhật theo ghi nhận | Luồng thực thi và mọi phụ thuộc đúng |
| B | Bộ mô hình cho kết quả phù hợp trong ba ca đã xét | Tích hợp/triển khai thật đã hoạt động |
| C | Có bằng chứng thực thi tại X cho cấu hình/phạm vi đã kiểm tra | Mọi môi trường và mọi dữ liệu đều đúng |
| D | Có một kết quả hiển thị phù hợp | Cấp giao thực tế, lịch sử và toàn bộ luồng đúng |

Cần báo đúng mức, phiên bản và giới hạn. Một dấu tích chung làm mất thông tin quan trọng.

### Bài 5

- Sai cấp lần đầu: **1/4 × 100% = 25%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(4 + 12)/2 = 8 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 cho chưa biết hoặc gộp tuổi chờ mở vào trung bình hoàn tất.

Cấp cuối không giữ nghĩa lỗi đầu. Nhấn nút chưa tự chứng minh người nhận bắt đầu xử lý. Thiết kế mới làm thay đổi nguồn/nghĩa dữ kiện của phép đo, cần đối chiếu định nghĩa, sự kiện, truy vấn và cách diễn giải.

Không có SLA, mục tiêu hoặc bằng chứng duyệt cuối để kết luận các nội dung đó. Trung bình chỉ mô tả hai khoảng hoàn tất trong tập dữ kiện.

### Bài 6

**Hoàn tiền:** thiết kế đếm lần truyền thành khoản nghiệp vụ. Tổng duy nhất phải **500.000 đồng**, còn **400.000 đồng**. Ca truyền lặp thứ hai không tạo khoản thứ ba. Chưa có cơ chế khóa kỹ thuật, cần làm rõ riêng.

**Giao hàng:** lưu nhận cuối có thể mất bằng chứng và dùng sai thứ tự nhận. Giữ đối soát theo cặp mã; kiểm chứng trùng, muộn và chưa đủ dữ kiện. Cần nguồn/quy tắc xác định trạng thái, không tự đặt thứ tự hoặc thời hạn.

**Lựa chọn:** điều kiện tiên quyết của bước chấm bị vi phạm. Bên chưa chứng minh đủ phải loại trước chấm; ca kiểm chứng là hồ sơ đó không được đưa vào kết quả điểm vòng hiện tại. Giữ hai CRM và ba hồ sơ riêng, không trộn tiêu chí hoặc bằng chứng.

## 17. Bảng kiểm theo dõi nhất quán

- Bộ phiên bản làm căn cứ có thể nhận diện và tìm lại.
- To-Be được phân biệt với đề xuất và hành vi đã triển khai.
- Thiết kế có nguồn quy tắc và điểm dùng rõ.
- Mô hình quyết định có câu hỏi, miền đầu vào và nghĩa đầu ra.
- Điều kiện tiên quyết có nơi kiểm soát, không chỉ được nói miệng.
- Dữ liệu giữ cùng nghĩa, đơn vị, thời điểm và phạm vi.
- Đầu ra chọn cấp khác phân công, bắt đầu và phê duyệt cuối.
- Ca biên, thiếu, sai và chưa biết được xem xét theo phạm vi.
- Thay đổi có đánh giá tác động tới quan hệ và bằng chứng cũ.
- Trạng thái cập nhật, đối chiếu mô hình và kiểm chứng thực thi được phân biệt.
- Sai lệch có dữ kiện tái hiện, nguồn, tác động và bên xử lý.
- Đóng sai lệch có bằng chứng đúng mức kết luận.
- Bộ lịch sử không tự nhảy sang mới nhất.
- Phép đo có cùng mẫu số, mốc và cách xử lý dữ liệu chưa biết.
- Trách nhiệm duy trì sau bàn giao có đầu mối thực tế.
- Không tự thêm lịch hiệu lực, thẩm quyền hoặc chính sách để làm tài liệu trông khớp.

Theo dõi nhất quán giữ cho các tài sản cùng phục vụ một hành vi nghiệp vụ qua nhiều lần thay đổi. Giá trị nằm ở khả năng giải thích quan hệ, phát hiện lệch đúng lúc và chứng minh phần đã được xử lý trong đúng phạm vi.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Maintain Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=38): cơ sở về duy trì tính chính xác và nhất quán trong vòng đời.
- [OMG — BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2): nguồn đặc tả ký pháp mô hình quy trình.
- [OMG — DMN 1.5](https://www.omg.org/spec/DMN/1.5): nguồn đặc tả mô hình quyết định.

Các bộ phiên bản, bảng và tình huống trong bài là giả lập. Chúng cần được thay bằng nguồn, cấu hình, trách nhiệm và bằng chứng thực tế trước khi dùng để kết luận về một hệ thống đang vận hành.
