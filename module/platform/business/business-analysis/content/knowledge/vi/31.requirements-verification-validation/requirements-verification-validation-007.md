# Đối chiếu quy trình, dữ liệu, quy tắc và mô hình quyết định

Một sơ đồ quy trình có thể đúng ký pháp, một bảng quyết định có thể phủ kín miền giá trị và một biểu mẫu có thể đủ trường, nhưng khi nối lại, hệ thống vẫn chọn cấp duyệt cho phiếu thiếu chứng từ. Nguyên nhân nằm ở quan hệ giữa các biểu diễn: quy trình gọi quyết định quá sớm, dữ liệu mang nghĩa khác nhau hoặc một điều kiện chỉ có trong văn bản mà không được kiểm soát ở nơi thực thi.

Đối chiếu giúp trả lời: **cùng một tình huống, các tài liệu có dẫn đến cùng một hành vi nghiệp vụ theo nguồn đã xác nhận không?** Mục đích không phải làm mọi mô hình chứa cùng nội dung. Mỗi biểu diễn có vai trò riêng; chúng cần bổ sung cho nhau và có điểm nối rõ ràng.

Bài học dùng dữ liệu giả lập. Các mã, tên trường và phương án phân rã là minh họa để phân tích, chưa phải kiến trúc, hợp đồng API hay chính sách của một tổ chức thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt vai trò của quy trình, mô hình dữ liệu, phát biểu quy tắc và mô hình quyết định.
- Chọn cùng phạm vi, phiên bản và tình huống để đối chiếu.
- Kiểm tra đầu vào, điều kiện tiên quyết, đầu ra và cách dùng kết quả giữa các mô hình.
- Tìm sai lệch về thuật ngữ, đơn vị, miền giá trị, thứ tự, trách nhiệm và lịch sử dữ liệu.
- Phân biệt một nội dung được quản lý ở nơi khác với một nội dung thật sự bị bỏ sót.
- Ghi nhận phát hiện và xác định các tài sản cần cập nhật khi làm rõ hoặc thay đổi.
- Nêu giới hạn của kết luận khi còn thiếu nguồn nghiệp vụ hoặc bằng chứng vận hành.

IIBA mô tả kiến trúc yêu cầu là cách thể hiện quan hệ để các yêu cầu và thiết kế hỗ trợ nhau, tạo thành một tổng thể phục vụ mục tiêu. Đối chiếu các mô hình là một cách thực hành để kiểm tra sự liên kết đó, thay vì chỉ đánh giá từng tài liệu riêng lẻ. [IIBA — Define Requirements Architecture](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=49)

## 2. Bốn góc nhìn, bốn loại câu hỏi

| Góc nhìn | Câu hỏi chính | Ví dụ trong phê duyệt chi phí |
|---|---|---|
| Quy trình | Việc gì diễn ra, theo thứ tự nào, ai làm và điều kiện đi tiếp là gì? | Kiểm tra tiền, xét chứng từ, trả bổ sung hoặc chọn cấp |
| Dữ liệu | Dữ kiện có nghĩa gì, từ đâu, ở thời điểm nào và định danh thế nào? | Số tiền VND, tình trạng chứng từ, cấp giao thực tế |
| Quy tắc nghiệp vụ | Điều kiện, giới hạn hoặc kết quả nào được nguồn có thẩm quyền xác nhận? | Chỉ chọn cấp sau khi tiền hợp lệ và đủ chứng từ |
| Mô hình quyết định | Với các đầu vào trong miền xác định, kết luận nào được đưa ra? | Phiếu đủ điều kiện dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc |

Quy trình có thể được mô hình hóa bằng BPMN; logic quyết định có thể được mô hình hóa bằng DMN. Đây là các đặc tả ký pháp do OMG công bố. Bài học tập trung vào quan hệ ngữ nghĩa giữa các tài sản, không hướng dẫn đầy đủ cú pháp của hai chuẩn. [OMG — BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2), [OMG — DMN 1.5](https://www.omg.org/spec/DMN/1.5)

### 2.1. Một mô hình không cần lặp mọi chi tiết

Bảng chọn cấp chỉ có cột tiền có thể phù hợp nếu nó được xác định rõ là dùng cho phiếu đã đủ điều kiện, và quy trình thực sự kiểm soát điều kiện trước khi gọi bảng. Không thể kết luận bảng sai chỉ vì không có cột chứng từ.

Ngược lại, câu “quy trình đã kiểm tra rồi” chưa đủ nếu không tìm thấy bước kiểm tra, dữ kiện xác nhận hoặc ràng buộc tại điểm gọi. Điều kiện tiên quyết phải có nơi quản lý và cách thực thi rõ, không chỉ tồn tại trong trí nhớ nhóm.

### 2.2. Cùng tên không chắc cùng nghĩa

“Trạng thái phiếu” có thể chỉ tình trạng chứng từ, tình trạng phân công hoặc kết quả phê duyệt. “Giám đốc” có thể là vai trò được chọn trong quyết định, người nhận thực tế hoặc người đã ký.

Đối chiếu cần hỏi từng trường dùng cho điều gì. Nếu mô hình quyết định trả một vai trò còn hệ thống phân công cần một cá nhân, phải có cách ánh xạ được xác nhận. Dữ kiện bài học không cung cấp danh sách nhân sự hoặc cơ chế ủy quyền; không tự thêm chúng để hoàn thành luồng.

### 2.3. Cùng kết quả hiển thị chưa chắc cùng hành vi

Hai màn hình đều ghi “Giám đốc” nhưng có thể khác nhau:

- Một màn hình chỉ hiển thị kết quả chọn cấp.
- Một màn hình thể hiện công việc đã được giao.
- Một màn hình báo người có thẩm quyền đã bắt đầu xử lý.
- Một màn hình báo phê duyệt cuối.

Các trạng thái này cần bằng chứng riêng. Đối chiếu phải theo dõi ý nghĩa, không chỉ so chuỗi chữ.

## 3. Chuẩn bị phạm vi và nguồn đối chiếu

### 3.1. Chốt câu hỏi trước khi mở các mô hình

Ví dụ câu hỏi:

> Trong phạm vi từ tiếp nhận phiếu đến chọn và giao cấp duyệt, bộ mô hình có bảo toàn kiểm tra tiền, chứng từ và ngưỡng tiền không?

Câu hỏi có điểm đầu, điểm cuối và các điều kiện cần kiểm tra. Nếu muốn kiểm tra toàn bộ vòng đời đến phê duyệt cuối hoặc thanh toán, cần thêm dữ kiện; không tự coi phạm vi hẹp là toàn bộ quy trình.

### 3.2. Lập danh mục tài sản trong phạm vi

| Loại | Cần nhận diện |
|---|---|
| Nguồn nghiệp vụ | Phát biểu đã xác nhận, phạm vi, người/nguồn xác nhận và bằng chứng |
| Quy trình | Mã, phiên bản, điểm đầu/cuối, vai trò và các bước liên quan |
| Dữ liệu | Từ điển, trường, kiểu, đơn vị, nguồn và thời điểm |
| Quyết định | Tên, phiên bản, miền đầu vào, đầu ra, điều kiện dùng |
| Tích hợp/thực thi | Nơi gọi quyết định, dữ liệu truyền, nơi tạo hành động |
| Kiểm chứng | Ví dụ, tiêu chí nghiệm thu, kiểm thử, đối soát |
| Quan sát vận hành | Log, sự kiện, dữ liệu phân công hoặc báo cáo thực tế nếu có |

Không phải mọi dự án đều cần bảy tệp riêng. Cần biết nội dung nằm ở đâu và ai quản lý. Một công cụ có thể chứa nhiều loại tài sản; một tài sản có thể có nhiều cách trình bày.

### 3.3. Phân biệt ba căn cứ

1. **Quy tắc đã xác nhận:** điều nghiệp vụ được yêu cầu.
2. **Tài liệu hiện có:** cách nhóm đang mô tả.
3. **Hành vi quan sát:** điều thực tế đang xảy ra.

Nếu hệ thống làm khác tài liệu, cần xác minh nguồn thay vì tự xem hành vi đó là quy tắc đúng. Nếu hai phiên bản áp dụng cho hai phạm vi khác nhau, có thể không mâu thuẫn; phải biết điều kiện chọn phiên bản.

Ngày sửa tệp không tự xác định hiệu lực nghiệp vụ. Bản xuất mới nhất theo thời gian có thể vẫn chứa nội dung của một nguồn cũ.

## 4. Tạo điểm nối giữa quy trình và quyết định

### 4.1. Hợp đồng dùng quyết định

Trong bài, “hợp đồng dùng quyết định” là mô tả phân tích về cách một bước sử dụng kết luận của mô hình. Nó không bắt buộc phải là hợp đồng API kỹ thuật.

Một mô tả đủ dùng thường cần:

- **Tên và mục đích:** quyết định trả lời câu hỏi nghiệp vụ nào.
- **Điểm gọi:** bước hoặc bên nào dùng.
- **Điều kiện tiên quyết:** điều gì phải được xác nhận trước khi gọi.
- **Đầu vào:** nghĩa, đơn vị, miền giá trị và nguồn.
- **Đầu ra:** nghĩa, miền kết quả và loại thông tin trả về.
- **Cách dùng:** quy trình làm gì với từng kết quả.
- **Trường hợp chưa xác định:** làm gì khi không đủ dữ liệu hoặc có mâu thuẫn.
- **Phiên bản/phạm vi:** căn cứ chọn đúng logic.
- **Bằng chứng:** dữ liệu nào cần giữ để đối chiếu về sau.

Nếu chưa biết một thành phần, ghi rõ câu hỏi và công việc bị ảnh hưởng. Không điền một cách xử lý mặc định rồi trình bày như đã được xác nhận.

### 4.2. Câu hỏi nghiệp vụ và hành động là hai thứ

“Cấp nào phù hợp?” là câu hỏi ra kết luận. “Tạo công việc cho cấp đó” là hành động của quy trình hoặc hệ thống. Kết luận đúng chưa chứng minh hành động đúng.

Cần kiểm tra:

- Kết quả được ánh xạ đúng sang vai trò thực tế không?
- Có dùng nhầm một kết quả dự kiến làm phân công thực tế không?
- Phần mềm có bỏ qua kết quả hoặc áp một quy tắc khác không?
- Có dữ liệu để biết cấp thực tế được giao lần đầu không?
- Nếu dữ kiện thay đổi sau khi ra kết luận, hành vi nào cần được xác nhận?

Câu hỏi cuối không cho phép tự chọn cách tính lại hay chuyển lại hồ sơ. Nó giúp nhận diện quyết định còn cần nguồn nghiệp vụ.

### 4.3. “Không đủ điều kiện” khác “đủ điều kiện nhưng chưa chọn được”

Phiếu thiếu chứng từ không phải trường hợp được phép chọn ngẫu nhiên một cấp để tiếp tục. Nó chưa đạt điều kiện dùng quyết định chọn cấp trong thiết kế tách riêng.

Tương tự, không có dữ liệu xác nhận đầy đủ không tự đồng nghĩa “thiếu chứng từ” hay “đã đầy đủ”. Khi trạng thái chưa xác minh có thể xuất hiện, cần làm rõ cách biểu diễn và xử lý. Bài không quy định nhánh mới cho tình huống này.

## 5. Ví dụ xuyên suốt: bộ mô hình phê duyệt chi phí

### 5.1. Nguồn quy tắc trong tình huống

Dữ kiện giả lập được cho:

1. **Trước tiên, kiểm tra số tiền phải là số nguyên dương.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, bao gồm bằng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Dữ kiện không có danh mục chứng từ, SLA, mục tiêu, lịch hiệu lực, danh sách người duyệt hoặc thẩm quyền thay đổi quy tắc. Khi cần các thông tin này, phải ghi câu hỏi và nguồn cần xác nhận.

### 5.2. Phân rã quy tắc để truy vết

| Mã minh họa | Phát biểu theo nguồn |
|---|---|
| R-AMT | Số tiền phải là số nguyên dương, kiểm tra đầu tiên |
| R-DOC | Với tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước chọn cấp |
| R-LOW | Với phiếu hợp lệ, đủ chứng từ và tiền dưới 20 triệu, chọn trưởng bộ phận |
| R-HIGH | Với phiếu hợp lệ, đủ chứng từ và tiền từ 20 triệu, chọn giám đốc |
| R-OBS | Theo dõi thời gian chờ và tỷ lệ sai cấp bằng định nghĩa được làm rõ |

Các mã chỉ phục vụ bài học. R-LOW và R-HIGH không được thực thi tùy ý ngoài điều kiện R-AMT và R-DOC.

### 5.3. Luồng minh họa

Sơ đồ sau là flowchart diễn giải logic để trao đổi, **không phải một mô hình BPMN chuẩn hóa hoặc tệp thực thi**.

```mermaid
flowchart TD
    A["Tiếp nhận phiếu"] --> B["Kiểm tra số tiền"]
    B --> C{"Là số nguyên dương?"}
    C -->|"Không"| D["Không đạt điều kiện tiền; chưa chọn cấp"]
    C -->|"Có"| E["Kiểm tra tình trạng chứng từ"]
    E --> F{"Đủ chứng từ đã xác nhận?"}
    F -->|"Thiếu theo dữ kiện"| G["Trả bổ sung; chưa chọn cấp"]
    F -->|"Đầy đủ"| H["Chọn cấp theo số tiền"]
    H --> I{"Số tiền"}
    I -->|"Dưới 20.000.000"| J["Trưởng bộ phận"]
    I -->|"Từ 20.000.000"| K["Giám đốc"]
```

Sơ đồ chỉ thể hiện các nhánh có dữ kiện. Nếu có trường hợp chưa xác minh tình trạng chứng từ, cần bổ sung câu hỏi để làm rõ trước khi hoàn thiện mô hình triển khai. Không hiểu nhãn “đủ?” như cho phép mọi giá trị chưa biết tự đi vào nhánh thiếu hoặc đầy đủ.

### 5.4. Từ điển dữ liệu rút gọn

Các tên trường sau là minh họa, không phải schema đã được chốt.

| Dữ kiện | Nghĩa trong bài | Kiểm tra khi nối mô hình |
|---|---|---|
| Mã phiếu | Nhận diện đối tượng đang xét | Các mô hình có đang nói cùng một phiếu không? |
| Số tiền | Giá trị VND cần là số nguyên dương trước khi chọn cấp | Có cùng đơn vị, cách đọc và miền giá trị không? |
| Tình trạng chứng từ | Thiếu hoặc đầy đủ theo dữ kiện đã xác nhận của ví dụ | Nguồn xác nhận thực tế là gì; có nhầm chưa biết với đầy đủ không? |
| Cấp được chọn | Kết luận logic: trưởng bộ phận hoặc giám đốc khi đủ điều kiện | Có bị hiểu thành đã giao hoặc đã phê duyệt không? |
| Cấp giao lần đầu | Cấp thực tế nhận phân công đầu tiên, cần bằng chứng | Có giữ lịch sử hay chỉ cấp cuối? |
| Thời điểm phân công đầu | Mốc thực tế của lần giao đầu | Có bị lấy thời điểm tính dự kiến không? |
| Thời điểm bắt đầu của người nhận đầu | Mốc thực tế bắt đầu xử lý của người nhận lần đầu | Có bị đồng nhất với mở màn hình hoặc phê duyệt cuối không? |

Không dùng việc có cột dữ liệu để kết luận dữ kiện đủ tin cậy. Cần biết cách tạo giá trị, nguồn, thời điểm và giới hạn quan sát.

### 5.5. Bảng chọn cấp có điều kiện tiên quyết

**Phương án mô hình hóa minh họa A:** quy trình kiểm soát tiền và chứng từ; bảng chỉ trả lời “cấp nào?” cho phiếu đã đủ điều kiện.

**Điều kiện dùng:** số tiền là số nguyên dương và chứng từ đã xác nhận đầy đủ.

| Điều kiện về số tiền trong miền được phép dùng | Kết quả chọn cấp |
|---|---|
| Dưới 20.000.000 đồng | Trưởng bộ phận |
| Từ 20.000.000 đồng | Giám đốc |

Đây là bảng nghiệp vụ diễn giải, không phải đặc tả FEEL hay bảng DMN thực thi đầy đủ. Nếu dùng công cụ DMN, cần khai báo kiểu, biểu thức, đầu ra, chính sách khớp và kiểm chứng theo công cụ/phiên bản phù hợp.

Điểm cần đối chiếu là bảng có miền dùng rõ và điểm gọi giữ điều kiện. Hai dòng phủ đủ miền **tiền nguyên dương** theo ngưỡng đã cho. Chúng không có nghĩa mọi giá trị tiền bất kỳ đều được phép gọi.

### 5.6. Mô hình hóa kết quả xử lý tổng hợp

**Phương án minh họa B:** một mô hình tổng hợp mô tả các kết quả như “không đạt tiền”, “trả bổ sung”, “chọn trưởng bộ phận”, “chọn giám đốc”. Khi dùng cách này, phải giữ thứ tự kiểm tra tiền trước chứng từ và chưa chọn cấp khi chưa đủ điều kiện.

| Nhóm dữ kiện | Kết quả theo nguồn |
|---|---|
| Tiền không phải số nguyên dương | Không đạt kiểm tra đầu tiên; chưa chọn cấp |
| Tiền nguyên dương, thiếu chứng từ | Trả bổ sung; chưa chọn cấp |
| Tiền nguyên dương, đủ chứng từ, dưới 20 triệu | Chọn trưởng bộ phận |
| Tiền nguyên dương, đủ chứng từ, từ 20 triệu | Chọn giám đốc |

Hai phương án A và B là hai cách phân chia trách nhiệm mô hình, không phải hai quy tắc nghiệp vụ khác nhau. Khi thực thi, phải xác định phần nào kiểm tra gì và không để bảng tổng hợp vô tình đánh giá chứng từ trước khi kiểm tra tiền.

Cũng không được nối “trả bổ sung” vào cùng nơi tạo công việc cấp duyệt chỉ vì mọi kết quả đều trả về một chuỗi chữ. Quy trình phải hiểu từng loại kết quả.

### 5.7. Hợp đồng dùng cho phương án A

| Thành phần | Nội dung minh họa |
|---|---|
| Câu hỏi | Cấp duyệt nào phù hợp với phiếu đã đủ điều kiện? |
| Điều kiện tiên quyết | Tiền nguyên dương, chứng từ đã xác nhận đầy đủ |
| Đầu vào | Số tiền VND trong miền hợp lệ |
| Đầu ra | Một cấp: trưởng bộ phận hoặc giám đốc |
| Nơi dùng | Bước chọn cấp sau kiểm tra điều kiện |
| Hành động tiếp theo | Cần mô tả và xác nhận cách tạo phân công thực tế |
| Trường hợp ngoài miền | Không được tự áp bảng; cần xử lý theo quy trình và nguồn đã xác nhận |
| Câu hỏi còn mở | Nguồn chứng từ, ánh xạ vai trò sang người nhận, dữ liệu sự kiện |
| Giới hạn | Kết luận cấp không chứng minh đã bắt đầu hoặc phê duyệt xong |

Mẫu này giúp phát hiện phụ thuộc còn thiếu mà không tự bịa giải pháp cho các câu hỏi mở.

## 6. Lần theo cùng tình huống qua mọi biểu diễn

### 6.1. Tình huống đúng ngưỡng

**Dữ kiện:** 20.000.000 đồng, là số nguyên dương, chứng từ được cho là đầy đủ.

| Biểu diễn | Điều cần thấy |
|---|---|
| Quy tắc | R-HIGH bao gồm đúng ngưỡng |
| Quy trình | Đi qua kiểm tra tiền, chứng từ trước chọn cấp |
| Dữ liệu | Giá trị là 20.000.000 VND, không phải 20 đơn vị khác |
| Quyết định | Trả cấp giám đốc trong miền dùng hợp lệ |
| Thực thi | Cần đối chiếu cấp giao thực tế, không chỉ tên hiển thị |
| Kiểm thử | Mong đợi giám đốc; có căn cứ R-HIGH |
| Báo cáo | Nếu giao trưởng bộ phận đầu tiên, đó là sai cấp lần đầu dù sửa sau |

Nếu bất kỳ tài sản nào ghi “trên 20 triệu”, “không quá 20 triệu” cho trưởng bộ phận hoặc đổi đơn vị mà không ánh xạ, phải xem tác động tới đúng trường hợp này.

### 6.2. Tình huống thiếu chứng từ

**Dữ kiện:** 20.000.000 đồng, tiền hợp lệ nhưng chứng từ thiếu.

- Quy tắc yêu cầu trả bổ sung trước chọn cấp.
- Quy trình phải đi tới nhánh trả bổ sung.
- Phương án A không được gọi bảng chọn cấp cho tình huống này.
- Phương án B phải trả kết quả phù hợp mà chưa chọn trưởng bộ phận/giám đốc.
- Dữ liệu không được ghi một kết quả dự kiến thành phân công thực tế.
- Kiểm thử phải quan sát cả kết quả và việc chưa tạo phân công trái điều kiện.
- Báo cáo không đưa phiếu vào mẫu số chọn đúng/sai cấp dành cho phiếu đủ điều kiện.

Bảng tiền có thể trả “giám đốc” nếu bị gọi sai miền; không vì vậy mà kết luận cần đổi ngưỡng. Phải sửa nơi vi phạm điều kiện hoặc cơ chế bảo vệ phù hợp theo thiết kế được xác nhận.

### 6.3. Tình huống tiền không hợp lệ

**Dữ kiện:** 0 đồng hoặc 1,5 đồng.

Bước kiểm tra đầu tiên không đạt. Quy trình chưa đi tới chọn cấp. Bảng chỉ so “dưới 20 triệu” sẽ không tự kiểm soát được tính nguyên dương nếu miền dùng hoặc dữ liệu gọi không được bảo vệ.

Dữ kiện không quy định thông báo, cách lưu nháp hay giao diện sửa. Ghi phần cần làm rõ nếu phục vụ triển khai; không tự điền để sơ đồ có vẻ kín.

### 6.4. Bộ đối chiếu tối thiểu theo mục đích

| Ca giả lập | Kết quả nguồn | Kiểu sai lệch dễ lộ |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | Sai ranh giới dưới |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | Bỏ hoặc chồng lấn tại ngưỡng |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | Sai nhánh trên |
| 20 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp | Gọi quyết định quá sớm |
| 0 đồng | Không đạt kiểm tra tiền | Nhầm miền giá trị |
| 1,5 đồng | Không đạt số nguyên dương | Chỉ kiểm tra dương mà bỏ nguyên |
| Chưa xác minh tình trạng chứng từ | Chưa đủ dữ kiện kết luận nhánh | Tự mặc định chưa biết thành đầy đủ |

Dòng cuối là câu hỏi cần làm rõ, không phải một quy tắc mới của bài. Có thể kết luận mô hình còn thiếu thông tin xử lý trường hợp đó nếu nó thuộc phạm vi triển khai.

## 7. Đối chiếu dữ liệu ở thời điểm quyết định

### 7.1. Dữ kiện dùng để quyết định phải có thời điểm và nguồn

Một phiếu có thể thiếu chứng từ lúc đầu, được bổ sung sau và cuối cùng đủ. Nếu chỉ xem trạng thái hiện tại, không thể suy ra trạng thái lúc cấp được chọn.

Cần phân biệt:

- Dữ kiện tại thời điểm kiểm tra.
- Dữ kiện được truyền vào mô hình quyết định.
- Kết quả đã trả về.
- Hành động thực tế sau kết quả.
- Giá trị hiện tại sau các lần cập nhật.

Không phải mọi hệ thống phải lưu một cấu trúc lịch sử giống nhau. Tuy nhiên, nếu yêu cầu là giải thích hoặc đối soát quyết định quá khứ, phải có bằng chứng phù hợp; không tự dùng giá trị mới nhất thay cho giá trị khi ra quyết định.

### 7.2. Đơn vị và miền giá trị

Các lỗi ánh xạ thường gặp:

| Sai lệch giả lập | Hệ quả có thể có |
|---|---|
| Giao diện dùng đồng, bảng nhận nghìn đồng nhưng không quy đổi | Chọn nhánh sai ngưỡng |
| Dữ liệu cho phép số dương thập phân, kiểm thử chỉ dùng số nguyên | Không bảo toàn điều kiện nguyên dương |
| Ký tự phân cách số bị đọc sai giữa các thành phần | Giá trị khác với số tiền người dùng nhập |
| Không có giá trị bị chuyển thành 0 mà không có căn cứ | Mất phân biệt thiếu với giá trị thực |
| “Đủ chứng từ” là số tệp đính kèm ở một nơi, xác nhận nghiệp vụ ở nơi khác | Cùng tên nhưng không cùng điều kiện |
| Cấp được chọn ghi vào trường cấp giao thực tế | Báo cáo tưởng đã có phân công |

Đây là các rủi ro giả lập để đặt câu hỏi, không phải lỗi đã quan sát ở một hệ thống thật. Việc kiểm tra phải tìm bằng chứng tại ranh giới dữ liệu thay vì chỉ nhìn nhãn giao diện.

### 7.3. Dữ liệu dẫn xuất cần có đường về nguồn

Nếu một trường là kết quả tính từ dữ liệu khác, cần biết công thức, điều kiện và thời điểm tính. “Tiền hợp lệ = true” có thể hữu ích, nhưng khi đối chiếu cần biết nó có kiểm tra cả nguyên và dương hay không.

Tương tự, “đã đủ điều kiện” có thể gộp nhiều kết quả. Nếu không biết nó được tạo thế nào, các nhóm có thể tưởng mọi kiểm tra đã xong trong khi mỗi bên chỉ kiểm tra một phần.

Không cần nhân đôi mọi dữ kiện trong mọi mô hình. Cần một đường truy vết đủ rõ tới nghĩa và nguồn của giá trị.

### 7.4. Vai trò nghiệp vụ và người nhận

Quy tắc cho hai cấp là trưởng bộ phận và giám đốc. Để tạo công việc thực tế, có thể cần thông tin về đơn vị, người giữ vai trò hoặc cơ chế đại diện. Những nội dung này chưa có trong dữ kiện bài.

Đối chiếu cần ghi:

- Quyết định trả về loại đối tượng nào.
- Thành phần nào chịu trách nhiệm ánh xạ.
- Dữ liệu ánh xạ đến từ đâu.
- Khi chưa xác định được người nhận, luồng xử lý nào cần được xác nhận.
- Bằng chứng nào cho biết cấp giao thực tế.

Không tự thêm cơ chế ủy quyền hoặc cho phép một cấp khác thay thế. Đó là câu hỏi nghiệp vụ cần căn cứ.

## 8. Kiểm tra quy tắc và mô hình quyết định

### 8.1. Mỗi quy tắc phải có biểu diễn hoặc ràng buộc phù hợp

Một quy tắc có thể được thể hiện ở nhánh quy trình, miền dữ liệu, bảng quyết định, điều kiện thực thi hoặc tổ hợp các nơi. Hãy hỏi:

- Nó được quản lý và xác nhận ở đâu?
- Nó được dùng ở bước nào?
- Nó được kiểm soát bằng dữ kiện nào?
- Ai chịu trách nhiệm khi có thay đổi?
- Ca nào chứng minh điều kiện được bảo toàn?

Nếu một quy tắc nằm ở nhiều nơi, cần kiểm soát sự nhất quán. Nếu chỉ nằm ở một nơi, cần bảo đảm các bên biết tham chiếu và không tự tạo bản khác.

### 8.2. Bỏ sót, chồng lấn và đầu ra không đúng loại

Trong cùng miền dùng:

- “Dưới 20 triệu” và “trên 20 triệu” bỏ sót bằng 20 triệu.
- “Không quá 20 triệu” và “từ 20 triệu” cùng khớp bằng 20 triệu.
- Một bảng trả “giám đốc đã duyệt” làm rộng nghĩa hơn kết luận chọn cấp.
- Một dòng mặc định trả trưởng bộ phận cho mọi dữ liệu không khớp có thể che đầu vào không hợp lệ.

Cần kiểm tra điều kiện và cách xử lý nhiều/không có dòng khớp theo mô hình thực tế. Không dùng thứ tự dòng hoặc một cơ chế mặc định chưa được xác nhận để tự giải quyết mâu thuẫn nghiệp vụ.

Với bài toán chỉ chọn một cấp cho phiếu đủ điều kiện, mỗi ca trong miền được phép phải dẫn tới một cấp đúng theo nguồn. Nếu công cụ dùng một chính sách khớp cụ thể, chính sách đó cũng cần được đối chiếu với ý nghĩa nghiệp vụ; nó không tự sửa một miền điều kiện viết sai.

### 8.3. Mô hình quyết định tổng hợp không thay thế toàn bộ quy trình

Một mô hình có thể xác định “trả bổ sung”, nhưng quy trình vẫn cần thực hiện hành động đó đúng nơi. Một bảng có thể xác định cấp, nhưng công việc còn cần được tạo đúng bên.

Ngược lại, quy trình có một bước “ra quyết định” chưa chứng minh logic bên trong đã rõ. Cần biết đầu vào, quy tắc và đầu ra chứ không chỉ tên bước.

Hai mô hình cần cùng hỗ trợ kết quả nhưng không phải cùng mô tả mọi chi tiết. Việc lặp toàn bộ logic trong nhãn luồng và trong bảng có thể khiến thay đổi sau này khó giữ nhất quán.

## 9. Ma trận truy vết để đối chiếu có mục tiêu

### 9.1. Dùng liên kết có ý nghĩa

Ma trận có thể nối:

**Nguồn quy tắc → bước quy trình → dữ kiện → quyết định → hành động → ca kiểm chứng.**

| Nguồn minh họa | Quy trình | Dữ liệu | Quyết định/điều kiện | Kiểm chứng |
|---|---|---|---|---|
| R-AMT | Bước kiểm tra tiền trước các bước khác | Tiền VND, nguyên, dương | Miền được phép đi tiếp | 0, số âm, số không nguyên |
| R-DOC | Nhánh trả bổ sung trước chọn cấp | Tình trạng chứng từ đã xác nhận | Điều kiện tiên quyết hoặc kết quả xử lý tổng hợp | Tiền hợp lệ, chứng từ thiếu |
| R-LOW | Nhánh sau đủ điều kiện | Tiền dưới 20 triệu | Trưởng bộ phận | 19.999.999 đồng, đủ |
| R-HIGH | Nhánh sau đủ điều kiện | Tiền từ 20 triệu | Giám đốc | Đúng và trên ngưỡng, đủ |
| R-OBS | Ghi sự kiện và đối soát | Cấp đầu, mốc giao, mốc bắt đầu | Quy tắc tính và phân nhóm | Sai rồi sửa, đang mở, chưa biết |

Bảng là công cụ tìm quan hệ, không tự chứng minh mỗi liên kết đúng. Một ô có mã tài liệu nhưng trỏ tới phiên bản sai vẫn có thể làm kết luận sai.

### 9.2. Hai chiều kiểm tra

**Từ nguồn đi tới thực thi:** với R-DOC, tìm bước trả bổ sung, dữ kiện chứng từ, nơi chặn chọn cấp và ca kiểm chứng.

**Từ thực thi quay về nguồn:** với một bước tự động chọn trưởng bộ phận khi thiếu dữ liệu, hỏi nguồn nào cho phép hành vi đó. Nếu không có căn cứ, đó là phát hiện cần làm rõ.

Kiểm tra hai chiều giúp tìm cả yêu cầu bị bỏ sót lẫn hành vi được thêm vào mà chưa có nguồn.

### 9.3. Khi không tìm thấy liên kết

Không có liên kết trong kho có thể nghĩa là tài sản chưa được ghi quan hệ, nội dung bị bỏ sót hoặc hai tài liệu thực sự không phụ thuộc. Cần kiểm tra, không tự kết luận một trong ba khả năng.

Kết quả phù hợp có thể là “chưa xác định được nơi kiểm soát R-DOC tại điểm gọi”, thay vì khẳng định chắc chắn phần mềm không kiểm tra khi chưa có bằng chứng.

## 10. Đối chiếu phép đo với quy trình và dữ liệu

### 10.1. Tỷ lệ sai cấp lần đầu

Định nghĩa cụ thể dùng trong bài:

- **Mẫu số:** phiếu có số tiền là số nguyên dương, chứng từ đã xác nhận đầy đủ và cấp thực tế được giao lần đầu đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- Giữ lỗi lần đầu dù chuyển lại đúng sau đó.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số 0 không phải 0% sai.

Đối chiếu cần xem quy trình ghi sự kiện tại đâu, dữ liệu nào cho biết cấp **thực tế**, và mô hình nào cho biết cấp **đúng theo căn cứ áp dụng**. Không dùng một cột cấp cuối để thay cả hai khái niệm.

### 10.2. Thời gian chờ

Trong bài:

**Chờ hoàn tất = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu.**

Phân biệt:

| Bằng chứng | Nhóm báo cáo |
|---|---|
| Có cả hai mốc đã xác minh | Chờ hoàn tất |
| Có mốc giao và xác nhận chưa bắt đầu tại thời điểm chốt | Tuổi chờ đang mở |
| Chưa xác minh có bắt đầu hay chưa | Chưa xác định |

Không gán 0 cho mốc thiếu. Không tự xếp hồ sơ chưa xác minh thành đang mở. Người nhận sai cấp bắt đầu xử lý vẫn là mốc của người nhận lần đầu; mốc đúng cấp bắt đầu sau đó là mốc khác.

Ví dụ giả lập: giao đầu 09:00, người nhận sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**; từ giao đầu đến đúng cấp bắt đầu là **18 phút**; từ giao lại đến đúng cấp bắt đầu là **8 phút**. Mỗi giá trị trả lời câu hỏi khác nhau.

Không có SLA, mục tiêu hoặc bằng chứng phê duyệt cuối trong dữ kiện; không suy ra đạt SLA hay đã hoàn tất phê duyệt.

### 10.3. Quy tắc áp dụng và lịch sử

Nếu có nhiều phiên bản quy tắc, muốn đánh giá sai cấp cho giao dịch quá khứ cần biết phiên bản nào áp dụng. Không tự dùng bảng hiện hành để phán tất cả dữ liệu lịch sử.

Cách chọn phiên bản theo ngày gửi, ngày tiếp nhận hay điều kiện khác chưa được tình huống cung cấp. Đây là thông tin cần xác nhận khi phạm vi có thay đổi theo thời gian.

Một báo cáo đối soát cần đủ nghĩa nghiệp vụ trước khi viết SQL. Truy vấn có thể chạy và trả số nhưng vẫn sai nếu nối nhầm hồ sơ, dùng trạng thái cuối hoặc mặc định thiếu thành 0.

## 11. Các tình huống đối chiếu độc lập

Những tình huống sau là giả lập và độc lập với phê duyệt chi phí cũng như độc lập với nhau. Không cộng số tiền hoặc chuyển khóa, ngưỡng và kết quả giữa các ca.

### 11.1. Hoàn tiền: quy trình nhận lặp không tạo nghiệp vụ mới

Dữ kiện:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu hoàn thứ hai được gửi trùng.

Kết quả duy nhất là **500.000 đồng** đã hoàn, còn **400.000 đồng**. Truyền lại yêu cầu thứ hai không tạo khoản hoàn thứ ba.

| Biểu diễn | Điều cần đối chiếu |
|---|---|
| Quy trình | Nhận một lần truyền lại không mặc nhiên tạo khoản hoàn mới |
| Dữ liệu | Phân biệt nhận diện khoản nghiệp vụ với lần truyền |
| Quy tắc | Không cộng trùng khoản 200.000 do gửi lại |
| Quyết định | Cần xác định cách nhận biết đã xử lý và kết quả tương ứng |
| Báo cáo/đối soát | Tổng duy nhất 500.000, không phải 700.000 |
| Kiểm chứng | Sau lần gửi lặp, vẫn hai khoản nghiệp vụ duy nhất |

Dữ kiện chưa cho cơ chế nhận diện trùng hoặc tên khóa kỹ thuật. Phải làm rõ nguồn nhận diện, trạng thái và trách nhiệm trước khi kết luận mô hình triển khai đầy đủ. Không tự dùng cặp mã vận đơn + mã sự kiện của ca giao hàng cho hoàn tiền.

Nếu báo cáo cộng số dòng tiếp nhận, nó có thể đúng về số lần truyền nhưng sai nếu được gắn nhãn tổng hoàn nghiệp vụ. Vấn đề là nghĩa của đối tượng đếm và cách sử dụng dữ liệu.

### 11.2. Giao hàng: đối chiếu nhận diện và thứ tự

Dữ kiện: sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát bằng **mã vận đơn + mã sự kiện**.

| Biểu diễn | Câu hỏi đối chiếu |
|---|---|
| Quy trình tiếp nhận | Có giả định mọi sự kiện đến theo thứ tự hay chỉ nhận và chuyển xử lý? |
| Dữ liệu | Có giữ cặp mã để đối soát cùng sự kiện và biết thời điểm nhận không? |
| Quy tắc | Quy tắc nào xác định trạng thái nghiệp vụ khi có sự kiện muộn? |
| Mô hình quyết định | Có dùng nhầm “nhận cuối” làm “nghiệp vụ cuối” không? |
| Đối soát | Nguồn nào giúp xác minh thiếu và giới hạn nào còn tồn tại? |
| Kiểm chứng | Có ca trùng, sai thứ tự và chưa nhận đủ dữ kiện không? |

Cặp mã hỗ trợ nhận diện/đối soát, không tự chứng minh tập sự kiện đầy đủ hoặc dựng lại sự kiện bị mất. Không thấy trong dữ liệu nhận không tự chứng minh sự kiện chưa xảy ra.

Bài chưa cung cấp thứ tự trạng thái, nguồn đối chiếu cụ thể hoặc thời hạn xác định thất lạc. Các phần đó phải được làm rõ; không tự thêm SLA hay một quy tắc trạng thái để làm bảng quyết định kín.

### 11.3. Fit-Gap và lựa chọn nhà cung cấp

Hai bộ dữ kiện riêng:

- **Fit-Gap:** so sánh **hai phương án CRM**.
- **Lựa chọn nhà cung cấp:** dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Khi đối chiếu một quy trình đánh giá, bảng dữ liệu và mô hình quyết định, cần kiểm tra:

- Có đúng bộ hồ sơ và số lượng trong từng bài không?
- Nhu cầu/tiêu chí có cùng phiên bản và cùng nghĩa không?
- “Chưa có bằng chứng” có bị chuyển thành “đã đạt” không?
- Bước chấm điểm có nhận hồ sơ chưa qua điều kiện bắt buộc không?
- Điểm tốt có bị dùng để bù điều kiện bắt buộc không?

Một mô hình chấm điểm có thể tính toán đúng nhưng vẫn được gọi sai nếu quy trình đưa hồ sơ chưa đủ điều kiện vào. Đây là cùng loại vấn đề về điều kiện tiên quyết, nhưng không được áp quy tắc tiền hay dữ liệu của các ca khác sang bài nhà cung cấp.

## 12. Tổ chức một lượt đối chiếu trong công việc BA

### 12.1. Đi từ tình huống, không chỉ đi từ tên tài liệu

Một cách thực hiện:

1. Xác định mục đích, phạm vi, phiên bản và nguồn.
2. Chọn vài tình huống đủ lộ điều kiện và ranh giới quan trọng.
3. Nhờ đại diện từng góc nhìn giải thích dữ liệu, bước và kết quả.
4. Lần theo các điểm nối giữa mô hình.
5. Ghi nơi cùng dữ kiện nhưng khác cách hiểu hoặc không đủ căn cứ.
6. Phân biệt lỗi biểu diễn, thiếu nguồn, vấn đề dữ liệu và đề nghị thay đổi.
7. Làm rõ với nguồn và thẩm quyền phù hợp.
8. Cập nhật tài sản bị ảnh hưởng và kiểm tra lại phần liên quan.
9. Kết luận theo phạm vi, bằng chứng và câu hỏi còn mở.

Không phải mọi trường hợp cần một cuộc họp riêng. Có thể đối chiếu trong lúc viết, kiểm thử hoặc đi thử luồng, miễn phát hiện và kết quả được ghi đúng.

### 12.2. Mẫu ghi nhận sai lệch

| Trường | Nội dung |
|---|---|
| Mã sai lệch | Định danh để theo dõi |
| Phạm vi | Tình huống, phiên bản và tài sản liên quan |
| Quan sát | Hai biểu diễn khác nhau ở đâu hoặc điểm nối thiếu gì |
| Căn cứ | Nguồn quy tắc và dữ kiện dùng để so |
| Hệ quả | Hành vi, dữ liệu hoặc báo cáo nào có thể sai |
| Phân loại | Lỗi diễn đạt, sai logic, thiếu dữ liệu, chưa rõ nguồn hoặc đề nghị đổi |
| Việc cần làm | Câu hỏi hoặc cập nhật có thể kiểm chứng |
| Nguồn xác nhận | Bên cần làm rõ theo trách nhiệm thực tế |
| Bằng chứng xử lý | Nội dung xác nhận, phiên bản cập nhật và kết quả đối chiếu lại |
| Còn mở | Phần chưa đủ căn cứ hoặc ngoài phạm vi |

Ví dụ:

> D-03: quy trình P bản nháp chọn cấp trước kiểm tra chứng từ; nguồn R-DOC yêu cầu phiếu tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp. Ca 20 triệu thiếu chứng từ cho kết quả khác nhau giữa P và nguồn. Cần làm rõ và cập nhật điểm gọi/bước kiểm soát theo thiết kế được xác nhận, đồng thời đối chiếu bảng, kiểm thử và báo cáo liên quan.

Không chỉ ghi “sửa BPMN”. Ghi hành vi sai và căn cứ giúp bên xử lý chọn cách cập nhật phù hợp.

### 12.3. Khi nguồn chưa rõ

Một nhóm có thể nói văn bản mới nhất đúng, nhóm khác nói hệ thống lâu nay làm khác. BA cần xác định phạm vi và bằng chứng thay vì tự bỏ phiếu chọn quy tắc.

Có thể tạm kết luận:

> Chưa xác định được nguồn có thẩm quyền cho phần khác biệt; không đủ căn cứ để coi một trong hai biểu diễn là chuẩn. Các tác động và bên cần xác nhận đã được ghi.

Trong thời gian làm rõ, ghi đúng trạng thái thực tế. Không tự ban hành một quy tắc mới để kết thúc tranh luận.

### 12.4. Khi đóng sai lệch

“Đã trao đổi” hoặc “đã sửa một tài liệu” chưa đủ nếu các biểu diễn khác vẫn lệch. Cần kiểm tra:

- Nội dung được xác nhận là gì và cho phạm vi nào.
- Phiên bản nào đã được cập nhật.
- Điểm nối và dữ liệu còn giữ đúng nghĩa không.
- Tình huống từng gây sai lệch hiện cho kết quả phù hợp chưa.
- Có phát sinh ảnh hưởng tới kiểm thử, tích hợp và báo cáo không.
- Những điều chưa biết đã được giữ rõ chưa.

Không cần kiểm tra lại mọi tài sản nếu phát hiện chỉ ảnh hưởng một phạm vi hẹp và đã xác minh. Chọn phần liên quan theo quan hệ và tác động.

## 13. Những lỗi thường gặp khi đối chiếu

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra từng mô hình đúng ký pháp | Điểm nối vẫn có thể sai | Đi cùng tình huống qua toàn bộ phạm vi |
| Đòi mọi bảng lặp mọi điều kiện | Tạo dư thừa và khó duy trì | Xác định nơi quản lý, miền dùng và kiểm soát |
| Bỏ điều kiện vì “đã kiểm tra ở đâu đó” | Có thể không ai kiểm tra | Tìm bước, nguồn và bằng chứng cụ thể |
| Dùng cùng tên để kết luận cùng nghĩa | Lẫn trạng thái, vai trò và hành động | Đối chiếu định nghĩa và loại đầu ra |
| Dùng dữ liệu cuối thay dữ liệu lúc quyết định | Lịch sử bị diễn giải sai | Giữ hoặc truy xuất bằng chứng theo thời điểm |
| Tự chuyển chưa biết thành false/0 | Mất thông tin và định tuyến sai | Ghi chưa xác định, làm rõ cách xử lý |
| Thêm dòng mặc định để bảng luôn có kết quả | Có thể che đầu vào ngoài miền | Xác định điều kiện dùng và xử lý chưa đủ dữ kiện |
| Chỉ có ca dưới và trên ngưỡng | Bỏ lỗi đúng ngưỡng | Kiểm tra bằng ranh giới |
| Xem kết luận cấp là đã phân công/đã duyệt | Báo cáo và luồng hiểu sai | Tách sự kiện và bằng chứng |
| Sửa duy nhất tài liệu vừa phát hiện lỗi | Các bản dùng ở nơi khác vẫn lệch | Truy vết phần liên quan và cập nhật có kiểm soát |
| Xem điểm số tốt bù điều kiện bắt buộc | Đưa phương án không đủ điều kiện vào chọn | Sàng lọc trước chấm |
| Kết luận toàn bộ nhất quán từ vài ca | Vượt phạm vi bằng chứng | Nêu miền, phiên bản, tình huống và giới hạn |

## 14. Bài tập tự thực hành

Các bài dưới đây tự chứa dữ kiện giả lập. Phần tự đối chiếu nằm ở mục sau.

### Bài 1. Bảng đúng nhưng điểm gọi sai

Nguồn:

- Kiểm tra tiền nguyên dương đầu tiên.
- Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Bảng chọn cấp có đúng hai dòng dưới/từ 20 triệu, được ghi rõ chỉ dùng cho phiếu đủ điều kiện. Quy trình bản nháp lại gọi bảng ngay sau khi nhập tiền rồi mới kiểm tra chứng từ.

Yêu cầu:

1. Nêu sai lệch của bộ mô hình.
2. Giải thích vì sao không thể chỉ sửa ngưỡng của bảng.
3. Viết hợp đồng dùng rút gọn.
4. Nêu hai tình huống kiểm chứng và kết quả.

### Bài 2. Nghĩa dữ liệu không khớp

Trong một mô hình dữ liệu giả lập:

- “Đủ chứng từ” được suy từ việc có ít nhất một tệp, chưa có nguồn xác nhận đây là tiêu chí nghiệp vụ.
- “Cấp giao đầu tiên” được ghi từ kết quả chọn cấp dự kiến.
- Hệ thống chỉ lưu cấp cuối cùng, không rõ có lịch sử.
- Báo cáo dùng dữ liệu đó để tính sai cấp lần đầu.

Hãy ghi ba phát hiện, phân biệt điều đã thấy với điều cần xác minh. Không tự đặt danh sách chứng từ hoặc cơ chế lưu lịch sử.

### Bài 3. Chồng lấn và bỏ sót

Hai bản bảng nháp:

- Bảng A: trưởng bộ phận khi không quá 20 triệu; giám đốc khi từ 20 triệu.
- Bảng B: trưởng bộ phận khi dưới 20 triệu; giám đốc khi trên 20 triệu.

Cả hai chỉ dùng cho phiếu hợp lệ, đủ chứng từ.

Yêu cầu: nêu vấn đề tại ranh giới, viết lại theo nguồn của Bài 1 và giải thích vì sao không nên tự dùng thứ tự dòng để sửa nghĩa nghiệp vụ.

### Bài 4. Đối chiếu báo cáo với sự kiện

Dữ kiện:

- Có 4 phiếu tiền nguyên dương, chứng từ đầy đủ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu bị giao sai lần đầu, sau đó chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu, hai phiếu có chờ hoàn tất 6 và 10 phút; một phiếu xác nhận chưa bắt đầu với tuổi chờ 30 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Hãy tính tỷ lệ sai cấp lần đầu, trung bình chờ nhóm hoàn tất và liệt kê các nhóm cần báo riêng. Nêu những trường dữ liệu hoặc sự kiện phải đối chiếu; không suy SLA hoặc kết quả phê duyệt cuối.

### Bài 5. Các ca độc lập

**Hoàn tiền:** đơn 900.000 đồng, hai khoản 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Bảng báo cáo cộng tất cả dòng tiếp nhận.

**Giao hàng:** có sự kiện sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Mô hình quyết định lấy sự kiện nhận cuối làm trạng thái cuối.

**Lựa chọn:** Fit-Gap có hai CRM. Bài nhà cung cấp có ba hồ sơ độc lập, một bên chưa chứng minh đủ điều kiện nhưng vẫn được chấm vì giá tốt.

Với từng ca, nêu sai lệch ở điểm nối, kết quả/quy tắc phải giữ và thông tin còn cần làm rõ. Không chuyển khóa, số lượng hoặc quy tắc giữa các ca.

## 15. Gợi ý tự đối chiếu

### Bài 1

Bảng có miền dùng hợp lệ nhưng quy trình gọi ngoài miền: chưa kiểm tra tiền và chứng từ theo thứ tự. Bộ mô hình vì thế không nhất quán dù hai dòng ngưỡng đúng.

Đổi ngưỡng không giải quyết việc chọn cấp khi thiếu chứng từ. Cần xác định điểm kiểm soát điều kiện và nơi gọi phù hợp trong thiết kế, theo nguồn đã cho.

Hợp đồng rút gọn:

- Câu hỏi: cấp nào cho phiếu đã đủ điều kiện?
- Tiên quyết: tiền nguyên dương, chứng từ đã xác nhận đầy đủ.
- Đầu vào: tiền VND trong miền hợp lệ.
- Đầu ra: trưởng bộ phận dưới 20 triệu; giám đốc từ 20 triệu.
- Cách dùng: quy trình sử dụng kết quả để thực hiện phần việc tiếp theo đã xác nhận.
- Giới hạn: không tự là phân công thực tế hay phê duyệt cuối.

Ca kiểm chứng: đúng 20 triệu đủ chứng từ → giám đốc; đúng 20 triệu thiếu chứng từ → trả bổ sung trước chọn cấp. Có thể thêm 0 hoặc số không nguyên để kiểm tra điều kiện tiền.

### Bài 2

1. Có tệp không tự chứng minh đủ chứng từ nghiệp vụ. Cần nguồn xác nhận tiêu chí và nghĩa của trường; không tự điền danh mục.
2. Kết quả dự kiến không phải cấp giao thực tế. Cần phân biệt trường và bằng chứng hành động.
3. Chỉ thấy cấp cuối chưa đủ tính sai cấp lần đầu; cần xác minh lịch sử hoặc nguồn khác. Chưa thể kết luận lịch sử chắc chắn không tồn tại nếu mới chỉ kiểm tra một bảng.

Báo cáo có thể chạy nhưng chưa đủ căn cứ đúng nghĩa. Phải đối chiếu dữ liệu với quy tắc đo, không dùng nhãn trường làm bằng chứng duy nhất.

### Bài 3

Bảng A chồng lấn đúng 20 triệu; Bảng B bỏ sót đúng 20 triệu. Theo nguồn: dưới 20 triệu là trưởng bộ phận, từ 20 triệu là giám đốc, trong miền phiếu đủ điều kiện.

Thứ tự dòng không được dùng để tự tạo một ưu tiên chưa có nguồn. Cần sửa điều kiện theo căn cứ và kiểm tra cách mô hình thực thi xử lý kết quả khớp.

### Bài 4

- Sai cấp lần đầu: **1/4 × 100% = 25%**.
- Sửa đúng sau đó không xóa lỗi lần đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(6 + 10)/2 = 8 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 30 phút và một phiếu chưa xác định.
- Không gán 0 cho phiếu chưa xác minh và không đưa tuổi chờ mở vào trung bình hoàn tất.

Cần đối chiếu mã phiếu, tiền/đơn vị, bằng chứng chứng từ, cấp đúng theo căn cứ, cấp giao đầu thực tế, mốc phân công đầu, mốc bắt đầu của người nhận đầu và bằng chứng chưa bắt đầu tại mốc chốt. Nếu có nhiều phiên bản, cần xác định phiên bản áp dụng bằng nguồn phù hợp.

Dữ kiện không cho SLA, mục tiêu hoặc kết quả duyệt cuối; không kết luận các nội dung đó.

### Bài 5

**Hoàn tiền:** các dòng tiếp nhận có thể biểu thị lần truyền, không phải khoản nghiệp vụ duy nhất. Tổng hoàn phải **500.000 đồng**, còn **400.000 đồng**; không cộng lặp khoản 200.000. Cần làm rõ nhận diện trùng của ca hoàn tiền, không tự áp khóa giao hàng.

**Giao hàng:** thứ tự nhận không tự là thứ tự nghiệp vụ. Cần giữ đối soát bằng mã vận đơn + mã sự kiện, làm rõ quy tắc trạng thái và nguồn xác minh thiếu. Khóa không tự chứng minh đầy đủ hoặc tạo lại sự kiện mất.

**Lựa chọn:** giữ đúng hai CRM và ba hồ sơ nhà cung cấp độc lập. Bên chưa chứng minh đủ điều kiện phải loại trước chấm, giá tốt không bù. Cần căn cứ điều kiện, bằng chứng và phiên bản tiêu chí riêng cho từng bộ, không nhập chung vào một mô hình chọn.

## 16. Bảng kiểm đối chiếu trước khi kết luận

- Mục đích, phạm vi, nguồn và phiên bản được xác định.
- Cùng tình huống đang được lần qua các biểu diễn.
- Thuật ngữ, đơn vị, kiểu và miền giá trị có cùng nghĩa.
- Điều kiện tiên quyết có nơi quản lý và kiểm soát rõ.
- Điểm gọi quyết định không vượt miền được phép.
- Đầu ra quyết định khác với hành động và trạng thái thực tế.
- Mỗi kết quả được quy trình sử dụng đúng loại và đúng phạm vi.
- Dữ liệu tại thời điểm quyết định không bị thay bằng trạng thái cuối.
- Trách nhiệm cung cấp, xác nhận, quyết định và thực thi không bị bỏ trống hoặc hiểu khác nhau.
- Ca biên, thiếu, không hợp lệ và chưa biết được xem xét phù hợp.
- Chỉ số có cùng mẫu số, tử số, mốc thời gian và cách xử lý thiếu.
- Truy vết có thể lần từ nguồn tới kiểm chứng và quay lại.
- Phát hiện có căn cứ, hệ quả, việc cần làm và bằng chứng xử lý.
- Kết luận nêu giới hạn; chưa có bằng chứng không bị biến thành đã đạt.

Đối chiếu thành công khi các mô hình giữ được cùng một ý nghĩa nghiệp vụ tại những điểm nối. Một tài liệu riêng lẻ có vẻ đúng chưa đủ; cần biết nó nhận dữ kiện nào, được dùng khi nào và kết quả được chuyển thành hành động ra sao.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Define Requirements Architecture](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=49): cơ sở về quan hệ giữa yêu cầu và thiết kế trong một tổng thể.
- [OMG — Business Process Model and Notation 2.0.2](https://www.omg.org/spec/BPMN/2.0.2): nguồn đặc tả BPMN để tra cứu ký pháp quy trình.
- [OMG — Decision Model and Notation 1.5](https://www.omg.org/spec/DMN/1.5): nguồn đặc tả DMN để tra cứu mô hình quyết định.

Sơ đồ và bảng trong bài là diễn giải phục vụ học tập, không phải tệp BPMN/DMN thực thi đã được kiểm chứng. Khi triển khai, cần dùng nguồn nghiệp vụ, phiên bản công cụ và điều kiện thực tế của bối cảnh.
