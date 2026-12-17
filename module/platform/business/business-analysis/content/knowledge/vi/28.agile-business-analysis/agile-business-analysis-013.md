# Duy trì mô hình và truy vết vừa đủ cho quy mô sáng kiến

Một thay đổi nhỏ có thể cần vài dòng quy tắc và ví dụ; một sáng kiến qua nhiều kênh, hệ thống và nhóm có thể cần mô hình quy trình, hợp đồng dữ liệu cùng bằng chứng theo phiên bản. Dùng cùng một bộ tài liệu cho mọi trường hợp dễ tạo hai thái cực: nhiều hồ sơ ít được sử dụng, hoặc quá ít thông tin để biết thay đổi sẽ ảnh hưởng đến đâu.

“Vừa đủ” cần được xác định bằng những câu hỏi nhóm phải trả lời, hậu quả khi hiểu sai và khả năng duy trì thông tin. Mô hình giúp các bên hiểu cấu trúc, hành vi hoặc quyết định. Truy vết giúp đi từ nhu cầu đến phần thực hiện và bằng chứng, rồi đi ngược từ một sai lệch đến căn cứ liên quan.

Trong Business Analysis, hai công việc này hỗ trợ phân tích, phát triển theo từng phần, nghiệm thu và đánh giá sau thay đổi. Bài dùng quy trình duyệt phiếu giả lập. Các mã mô hình, story, quan hệ, phiên bản và dữ liệu bổ sung là thiết kế học tập, không phải kiến trúc hoặc cơ chế quản trị đã được áp dụng trong một tổ chức thật.

## 1. “Vừa đủ” phải trả lời được câu hỏi thực tế

Agile đặt trọng tâm vào kết quả sử dụng được và trao đổi giữa con người, đồng thời vẫn thừa nhận tài liệu có giá trị. Vì vậy, giảm tài liệu không nên làm mất thông tin cần để tạo, kiểm tra và duy trì kết quả. [Manifesto for Agile Software Development](https://agilemanifesto.org/)

Có thể bắt đầu bằng những câu hỏi:

| Câu hỏi cần trả lời | Thông tin có thể cần |
|---|---|
| Vì sao có hạng mục này? | Nhu cầu, kết quả mong muốn và nguồn |
| Điều gì là kết quả đúng? | Quy tắc, dữ kiện, phạm vi và ví dụ |
| Bước nào phải xảy ra trước? | Luồng hoặc mô hình hành vi |
| Hệ thống nào giữ dữ liệu/tạo tác động? | Ranh giới hệ thống, nguồn và ánh xạ |
| Nếu điều này đổi, phần nào cần xem lại? | Quan hệ phụ thuộc, phiên bản và story liên quan |
| Đã kiểm chứng trên cái gì? | Ca, dữ liệu, môi trường, bản triển khai và bằng chứng |
| Vì sao một phiếu lịch sử có kết quả đó? | Dữ kiện, quy tắc đã dùng, cấp đầu và các lần sửa |
| Người tiếp nhận có thể tiếp tục không? | Trạng thái hiện tại, câu hỏi mở và trách nhiệm |

Không cần vẽ mọi loại sơ đồ để trả lời một câu hỏi. Có thể một bảng quyết định kèm ví dụ đã đủ làm rõ ngưỡng. Nếu vấn đề nằm ở thứ tự kiểm tra và tạo công việc, chỉ có bảng ngưỡng lại chưa đủ.

Một liên kết không được sử dụng để trả lời câu hỏi, kiểm tra tác động hoặc bảo vệ nghĩa vụ cần được xem lại. Ngược lại, không nên xóa một liên kết ít được mở nhưng cần thiết khi xử lý sai lệch có hậu quả lớn.

### Ba tiêu chuẩn thực dụng

Một bộ mô hình và truy vết có thể coi là đủ dùng cho bước đang xét khi:

1. Các bên trả lời được những câu hỏi quan trọng của phạm vi mà không phải đoán.
2. Thông tin có thể cập nhật theo thay đổi, với trách nhiệm và nguồn rõ.
3. Giới hạn còn lại được nhìn thấy, không bị trình bày như đã chứng minh.

Đây là hướng đánh giá của bài học, không phải một cổng phê duyệt bắt buộc. Người có quyền xác nhận và yêu cầu hồ sơ thực tế cần được dự án làm rõ.

“Đủ để thử mô hình” khác “đủ để áp dụng thật”. Một bộ đầu vào chuẩn và đáp án có thể phù hợp cho phép thử quy tắc; chưa tự chứng minh nguồn dữ liệu, quyền, tích hợp và công việc vận hành.

## 2. Quy mô sáng kiến không chỉ là số story hoặc số người

Một thay đổi có ít story nhưng tác động đến khoản tiền và nhiều hệ thống vẫn có thể cần truy vết chặt. Một sáng kiến có nhiều chỉnh sửa hình thức nhưng dùng cùng một mẫu ổn định có thể không cần nhiều mô hình riêng.

| Yếu tố | Khi cần chú ý thêm | Hệ quả với mô hình/truy vết |
|---|---|---|
| Hậu quả khi sai | Sai thẩm quyền, mất lịch sử, lặp tác động | Giữ quy tắc, ca và bằng chứng cụ thể tại điểm có tác động |
| Số ranh giới phối hợp | Nhiều kênh, producer/consumer hoặc nhóm duy trì | Làm rõ hợp đồng, ánh xạ và phụ thuộc |
| Mức thay đổi | Quy tắc/cấu hình được cập nhật thường xuyên | Quản lý phiên bản và bằng chứng tương ứng |
| Vòng đời dữ liệu | Phiếu mở qua nhiều lần phát hành, lịch sử phải giải thích được | Giữ dữ kiện tại thời điểm quyết định và quan hệ các lần xử lý |
| Thời gian và nhân sự | Người mới cần tiếp nhận, nguồn chuyên môn không luôn có mặt | Thông tin quan trọng phải truy lại được ngoài ký ức cá nhân |
| Bất định | Chưa rõ nguồn, quyền hoặc hành vi thực tế | Giữ câu hỏi, giả định và giới hạn mô hình |
| Nhu cầu kiểm chứng | Cần chứng minh kết quả đầu-cuối hoặc theo phạm vi cụ thể | Liên kết ca với phiên bản, kênh và tác động |
| Công cụ hiện có | Có hoặc chưa có nơi quản lý quan hệ | Chọn cách thể hiện duy trì được, không tự mua công cụ trước khi biết nhu cầu |

Không tự thêm yêu cầu pháp lý, thời hạn lưu, SLA hoặc tiêu chuẩn chứng minh chưa được cung cấp. Nếu chúng có trong dự án thật, ghi nguồn và dùng để xác định mức đủ tương ứng.

### Ba tình huống minh họa

| Tình huống giả lập | Cách khởi đầu hợp lý | Khi cần mở rộng |
|---|---|---|
| Sửa một thông báo, không đổi nghĩa quy tắc/dữ liệu/tác động | Thẻ nhu cầu, ví dụ nhiệm vụ, phần giao diện đổi và bằng chứng | Phát hiện thông báo làm người dùng hiểu sai điều kiện hoặc ảnh hưởng đường khác |
| Điều chỉnh định tuyến một kênh | Luồng ngắn, danh mục quy tắc, dữ liệu, story và ca tác động | Có nguồn chưa rõ, đường vào bỏ qua kiểm tra hoặc kết quả khác công việc |
| Mở thêm kênh và thay một phần tích hợp | Nguồn chung quy tắc, ranh giới hệ thống, ánh xạ, phiên bản, ma trận áp dụng | Có công việc mở, dữ liệu đến muộn, nhiều phiên bản hoặc trách nhiệm phân tán |

Bảng không đặt định mức “dự án nhỏ cần bao nhiêu tài liệu”. Cách tổ chức phải theo câu hỏi và bằng chứng, không theo một số trang cố định.

## 3. Mô hình là cách nhìn có mục đích, không phải bản sao toàn bộ hệ thống

Mỗi mô hình nên có:

```text
Mã và tên:
Câu hỏi mà mô hình phục vụ:
Phạm vi, mức chi tiết và điều không thể hiện:
Trạng thái: hiện trạng quan sát, đề xuất hay mô hình thực thi.
Nguồn và giả định:
Phiên bản cùng các hạng mục liên quan:
Điểm chưa rõ:
Người/nhóm cần duy trì trong dự án:
```

Tên “quy trình duyệt” chưa cho biết đó là hiện trạng, mục tiêu hay bản đang chạy. Cần giữ trạng thái để không dùng một sơ đồ đề xuất làm bằng chứng hệ thống đã thực hiện đúng.

### Chọn loại mô hình theo câu hỏi

| Cần hiểu | Dạng có thể dùng | Điều chưa tự được chứng minh |
|---|---|---|
| Ai trao đổi với hệ thống nào? | Sơ đồ bối cảnh, bảng ranh giới | Luồng nội bộ và quy tắc đúng |
| Bước nào trước, điểm dừng ở đâu? | Luồng đơn giản hoặc BPMN khi cần ngữ nghĩa tương ứng | Mọi nhánh tích hợp đã chạy |
| Dữ kiện nào dẫn tới kết quả nào? | Bảng quyết định, mô hình DMN khi phù hợp | Dữ kiện nguồn và thứ tự của toàn quy trình |
| Mã/đối tượng liên hệ thế nào? | Mô hình dữ liệu, từ điển và bảng ánh xạ | Dữ liệu thực tế đủ và đúng |
| Trạng thái thay đổi qua sự kiện nào? | Bảng chuyển trạng thái hoặc mô hình trạng thái | Sự kiện không mất/trùng trong vận hành |
| Người dùng hiểu gì trên màn hình? | Phác thảo giao diện kèm nhiệm vụ | Quyền truy cập và tác động phía sau đã đúng |

Có thể dùng bảng hoặc hình đơn giản thay một ký pháp phức tạp khi nó trả lời đủ câu hỏi. Nếu dùng BPMN/DMN chính thức, cần tuân thủ ngữ nghĩa của ký pháp và ghi phần mở rộng có liên quan; không gọi mọi lưu đồ là BPMN hoặc mọi bảng “nếu/thì” là mô hình DMN đã thực thi.

Không duy trì ba sơ đồ cùng một nội dung nếu không có mục đích khác nhau. Có thể một mô hình tổng quan dẫn đến các phần chi tiết thay vì chép lại toàn bộ.


## 4. Truy vết là khả năng đi theo quan hệ có nghĩa

Trong Requirements Engineering, truy vết cho phép lần từ yêu cầu về nguồn, tới thiết kế/thực hiện và kiểm thử liên quan, cũng như tới các yêu cầu phụ thuộc lẫn nhau. Nó dựa vào quan hệ rõ giữa các đối tượng, không chỉ việc chúng nằm cùng thư mục. [IREB — CPRE Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary?first-letter=T&tag=cpre-glossary)

Không cần nối mọi đối tượng với mọi đối tượng. Cần chọn các loại quan hệ phục vụ câu hỏi của sáng kiến.

### Một sơ đồ quan hệ tối thiểu cho bài

```mermaid
flowchart LR
    N[Nhu cầu] -->|được cụ thể hóa bằng| R[Quy tắc và dữ liệu]
    R -->|được biểu diễn trong| M[Mô hình]
    R -->|áp dụng cho| S[Story hoặc hạng mục]
    S -->|được kiểm tra bằng| T[Ca nghiệm thu]
    T -->|có lần chạy tạo| E[Bằng chứng theo phiên bản]
    E -->|ghi nhận| I[Sai lệch hoặc kết quả]
    I -->|làm xem lại| S
```

Đây là sơ đồ tổ chức thông tin, không phải mô hình luồng nghiệp vụ hoặc một ngôn ngữ truy vết bắt buộc. Có thể điều chỉnh theo câu hỏi thật.

Các liên kết đi nhiều chiều về mặt tra cứu. Nếu từ một ca biết nó kiểm tra quy tắc nào, nhóm cũng cần tìm được các ca của quy tắc đó. Không nhất thiết nhập thủ công hai liên kết giống nhau nếu công cụ tạo được hướng ngược đáng tin cậy.

### Gọi đúng quan hệ

| Quan hệ | Câu hỏi trả lời | Điều không được suy ra |
|---|---|---|
| Nhu cầu được cụ thể hóa thành quy tắc | Vì sao cần điều kiện này? | Mọi câu trong tài liệu nguồn đều đã được xác nhận |
| Story áp dụng quy tắc | Phạm vi nào phải giữ nghĩa vụ? | Story đã thực hiện đúng |
| Mô hình biểu diễn quy tắc | Đọc logic ở đâu? | Mô hình đang chạy giống bản đề xuất |
| Ca kiểm tra nghĩa vụ | Kiểm tra cách nào? | Ca đã chạy hoặc đã đạt |
| Lần chạy dùng ca/phiên bản | Kết quả thuộc bối cảnh nào? | Bằng chứng của bản cũ còn đúng với mọi bản mới |
| Sai lệch ảnh hưởng nghĩa vụ/story | Cần xem lại phần nào? | Đã có quyền khắc phục tác động thật |

Một liên kết chung “liên quan” có thể đủ ở bước tìm hiểu đầu. Khi dùng để kết luận bao phủ hoặc phân tích thay đổi, cần biết nó có nghĩa gì.

### Mã ổn định và địa chỉ tìm được

Có thể dùng mã cho quy tắc, mô hình, story và ca để liên kết không phụ thuộc tiêu đề được sửa. Không bắt buộc mã dài hoặc công cụ chuyên dụng.

Ví dụ thẻ ca ghi `BR-04` và `ST-K1`, thay vì “xem bảng phía trên”. Nếu tên story đổi, quan hệ vẫn được giữ. Nếu ca được thay thế, ghi ca mới và trạng thái của ca cũ, không tái dùng mã để nói về một mục khác.

Liên kết mở được chỉ chứng minh địa chỉ còn hoạt động. Cần xem đích còn đúng phiên bản và quan hệ còn đúng nghĩa không. Một đường dẫn đến một bảng đã đổi sang cấp hiện tại có thể vẫn mở nhưng không còn chứng minh chỉ số cấp đầu.

## 5. Ví dụ nguồn chung cho duyệt phiếu

### 5.1. Quy tắc và phần chưa được cung cấp

| Mã học tập | Quy tắc đã xác nhận |
|---|---|
| BR-01 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| BR-02 | Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| BR-03 | Phiếu hợp lệ và đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| BR-04 | Phiếu hợp lệ và đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mục tiêu cải thiện, danh sách chứng từ, cơ chế ủy quyền hoặc thời hạn lưu dữ liệu.

Mã BR chỉ phục vụ ví dụ, không phải mã chính sách doanh nghiệp. Nguồn trong bài là tình huống giả lập được giao; trong dự án thật cần nguồn và vai trò xác nhận tương ứng, không tự điền tên cho đầy hồ sơ.

“Chưa xác minh được chứng từ” khác với “đã xác nhận thiếu”. Cần một câu hỏi còn mở nếu hợp đồng xử lý chưa có. Không gán nó vào nhánh đủ hoặc thiếu chỉ để mọi đường trên mô hình đều có một đáp án.

### 5.2. Mô hình quy trình PM-01

```mermaid
flowchart TD
    A[Nhận phiếu] --> B{Tiền là số nguyên dương?}
    B -- Không --> C[Dừng do tiền không hợp lệ]
    B -- Có --> D{Chứng từ đã xác định đủ hay thiếu?}
    D -- Thiếu --> E[Trả lại bổ sung, chưa chọn cấp]
    D -- Đủ --> F{Tiền dưới 20 triệu?}
    F -- Có --> G[Chọn trưởng bộ phận]
    F -- Không --> H[Chọn giám đốc]
    G --> I[Tạo công việc đúng cấp, giữ bằng chứng]
    H --> I
```

PM-01 là lưu đồ diễn giải quy tắc cho các trạng thái chứng từ đã biết, chưa phải tệp BPMN hoặc bằng chứng engine đã chạy. Nó cố ý không đưa một nhánh mặc định cho trạng thái chưa xác minh.

Nó cho thấy BR-01/BR-02 là điều kiện trước phân cấp. Nếu chỉ giữ bảng ngưỡng, nhóm có thể quên thứ tự. Nếu chỉ giữ hình mà không có danh mục dữ liệu, nhóm có thể đưa sai đơn vị vào nhánh.

### 5.3. Bộ dữ liệu cần thống nhất DD-01

| Khái niệm | Nghĩa tối thiểu cần giữ |
|---|---|
| Số tiền | Giá trị theo đồng, tại lần đánh giá; không tự làm tròn/bỏ phần lẻ |
| Chứng từ | Trạng thái đủ/thiếu đã xác minh, phân biệt với chưa biết |
| Phiếu và lần đánh giá | Có quan hệ rõ, không coi mỗi bản truyền là một phiếu mới |
| Kết quả và công việc | Kết quả thô khác tác động thực tế; có định danh nối được |
| Cấp đầu và cấp hiện tại | Lần sửa không xóa cấp đã giao lần đầu |
| Mốc thời gian | Nghĩa sự kiện, nguồn, ngày/múi giờ; thiếu mốc không tự là 0 |
| Phiên bản | Quy tắc, mô hình và ánh xạ đã dùng khi đánh giá |

DD-01 là một đề xuất tổ chức hợp đồng, không phải schema đã tồn tại. Cần xác định producer, consumer và cách đối soát theo hệ thống thực tế.

Không cần tạo một mô hình dữ liệu lớn nếu bảng này đã đủ cho bước thử. Khi mở thêm nguồn, kênh hoặc lịch sử phức tạp, cần chi tiết hóa các quan hệ có thể làm đổi nghĩa.

### 5.4. Một ma trận truy vết gọn

Giả định ST-K1 định tuyến qua kênh K1, ST-K2 qua K2, ST-TRACE tra một phiếu, ST-METRIC xem tập phiếu. Các story và kênh là học liệu, chưa có bằng chứng triển khai.

| Căn cứ | Mô hình/phần dữ liệu | Story cần xem | Cách kiểm chứng |
|---|---|---|---|
| N-01: xử lý đúng quy tắc | BR-01–BR-04, PM-01 | ST-K1, ST-K2 | Ca tiền, chứng từ, ngưỡng và công việc thực tế theo kênh |
| N-02: đo sai cấp | BR-03/BR-04, cấp đầu, dữ kiện lần đầu | ST-TRACE, ST-METRIC, các nơi tạo/sửa công việc | Phiếu từng sai rồi sửa vẫn giữ căn cứ và tử số |
| N-03: đo chờ | Mốc giao, bắt đầu, nguồn và trạng thái | ST-METRIC, các nơi thu mốc | Tách hoàn tất, mở xác nhận, chưa rõ |
| BR-02: thứ tự trả lại | PM-01, trạng thái chứng từ, công việc | ST-K1, ST-K2 | Không có chọn cấp/tạo việc trước trả thiếu chứng từ |
| DD-01: đơn vị đồng | Ánh xạ từng nguồn vào quyết định | ST-K1, ST-K2; nơi đọc lại tiền | Đối soát giá trị thô/sau chuyển đổi cùng ca ngưỡng |

N-01–N-03 là cách tách nhu cầu học tập từ đề, không phải ba quyết định nghiệp vụ mới. Bảng này có thể nằm cùng danh mục quy tắc và ca nếu sáng kiến nhỏ; không bắt buộc ba tài liệu riêng.

Không cần mỗi story chép lại toàn văn BR-01–BR-04. Cần chỉ ra phiên bản áp dụng, phạm vi và bằng chứng của đường xử lý mà story nhận. Một thành phần quy tắc dùng chung không thay thế kiểm tra ánh xạ K1/K2.


## 6. Duy trì theo sự kiện thay đổi, không đợi cuối sáng kiến

Một mô hình dễ cũ nếu chỉ có người vẽ ban đầu. Một ma trận truy vết dễ thiếu nếu một người phải tìm lại mọi quan hệ sau khi các ca và phần thực hiện đã xong.

Có thể thỏa thuận cập nhật gần nơi công việc phát sinh:

| Khi nào | Việc cập nhật cần xem |
|---|---|
| Làm rõ nhu cầu/quy tắc | Nguồn, trạng thái xác nhận, mô hình, ví dụ và câu hỏi |
| Chia/gộp story | Giữ liên kết nhu cầu; chuyển phạm vi/ca đúng phần, không bỏ nghĩa vụ |
| Chọn cách thực hiện | Thành phần, dữ liệu, phụ thuộc và điểm tạo tác động |
| Tạo/sửa ca | Ca kiểm tra nghĩa vụ nào, đầu vào và đáp án |
| Thực hiện kiểm chứng | Lần chạy, dữ liệu, môi trường, phiên bản và kết quả gốc |
| Phát hiện lỗi | Nghĩa vụ, phạm vi và bằng chứng; liên kết công việc khắc phục |
| Phát hành hoặc thay cấu hình | Tập mô hình/quy tắc/ánh xạ cùng có hiệu lực và bằng chứng áp dụng |
| Chuyển giao/ngừng dùng | Phần còn phải truy lịch sử, trạng thái lưu trữ và đường tra cứu |

Đây là cách cộng tác đề xuất, không phải một chuỗi ký duyệt hay thời hạn cố định. Vai trò thực hiện, người xác nhận và quyền áp dụng cần được dự án làm rõ.

BA có thể tổ chức mô hình thông tin và theo dõi khoảng trống. Người tạo ca biết ca kiểm tra điều gì; người sửa ánh xạ biết phần dữ liệu nào đổi; người thực hiện biết bằng chứng thuộc bản nào. Cần phối hợp để ghi đúng nguồn, không đẩy toàn bộ truy vết sang BA sau cùng.

### Một thỏa thuận gọn cho từng loại thông tin

```text
Loại thông tin/quan hệ:
Ai tạo và cập nhật trong dự án:
Nguồn có quyền xác nhận:
Khi nào phải xem lại:
Cách kiểm tra còn đúng:
Nơi giữ bản có hiệu lực:
Phần lịch sử cần giữ:
Câu hỏi hoặc quyết định đang chờ:
```

Không tự coi người viết mô hình có quyền đổi quy tắc. Một sửa lỗi thể hiện BR-04 không phải quyền đổi ngưỡng duyệt.

### Quản lý phiên bản vừa đủ

Không phải mọi sửa chính tả cần một mốc phê duyệt mới. Những thay đổi làm đổi nghĩa, phạm vi, dữ liệu hoặc kết luận kiểm chứng cần được truy lại.

Có thể ghi riêng:

- Phiên bản mô hình diễn giải.
- Phiên bản quy tắc/hợp đồng được xác nhận.
- Bản triển khai và cấu hình đang thử hoặc đang áp dụng.
- Phiên bản ánh xạ theo kênh.
- Bộ ca và từng lần chạy.

Một mã phiên bản duy nhất có thể đủ nếu thực sự đại diện một bộ nhất quán và có thể tái dựng. Nếu các phần phát hành độc lập, một nhãn “mới nhất” cho tất cả có thể làm mất căn cứ.

Không bắt buộc nhân bản toàn bộ tài liệu mỗi lần. Có thể dùng lịch sử phiên bản hoặc một bản chụp tham chiếu đủ để dựng lại. Cần biết người xem một phiếu cũ phải đọc căn cứ nào, không tự lấy bản hiện tại để thay.

### Phân tích tác động từ hai hướng

Từ một quy tắc hoặc trường thay đổi, tìm story, mô hình, producer/consumer và ca chịu ảnh hưởng. Từ một lỗi quan sát, tìm dữ kiện, phần thực hiện, quy tắc và nguồn để biết cần xem lại gì.

Ví dụ, K2 đưa 20.000.000 đồng thành giá trị 20 trong trường vẫn có nghĩa theo đồng:

1. Lỗi nằm ở nghĩa dữ liệu đầu vào của đường K2 đã quan sát.
2. Cần xem ánh xạ, ca kênh K2 và những nơi sử dụng giá trị đã chuyển.
3. Không tự sửa ngưỡng chung để bù cho K2, vì có thể làm K1 sai.
4. Mô hình nghiệp vụ vẫn giữ BR-04; sơ đồ hiện trạng hoặc bảng ranh giới cần cập nhật nếu đang mô tả sai cách dữ liệu đi qua.
5. Bằng chứng cũ của K1 không tự bị xóa; cần xem có thay phần dùng chung hay không để chọn kiểm tra phù hợp.

Đây là ví dụ giả lập, không phải lỗi đã quan sát trong một hệ thống thật.

## 7. Chọn mức chi tiết của ca và bằng chứng theo hậu quả

Bộ ca minh họa cho N-01:

| Ca | Tiền, đồng | Chứng từ | Kỳ vọng |
|---|---:|---|---|
| TC-01 | -1 | Thiếu | Dừng ở tiền, chưa chọn cấp |
| TC-02 | 0 | Đủ | Dừng ở tiền, chưa chọn cấp |
| TC-03 | 1 | Đủ | Trưởng bộ phận |
| TC-04 | 19.999.999 | Đủ | Trưởng bộ phận |
| TC-05 | 20.000.000 | Đủ | Giám đốc |
| TC-06 | 20.000.001 | Đủ | Giám đốc |
| TC-07 | 20.000.000,5 | Đủ | Dừng vì tiền không nguyên, chưa chọn cấp |
| TC-08 | 19.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |
| TC-09 | 25.000.000 | Thiếu | Trả lại trước chọn cấp/tạo công việc |

Bảng là thiết kế ca, **chưa có lần chạy**. Không ghi “PASS” chỉ vì đã có liên kết từ BR sang TC. Kiểm tra liên kết bao phủ nghĩa vụ và kiểm tra kết quả thực hiện là hai việc khác nhau.

TC-01 kiểm tra thứ tự khi hai vấn đề cùng xuất hiện; TC-05 kiểm tra điểm bằng; TC-07 kiểm tra tính nguyên. Các ca khác nhau không nên bị gộp thành “đã thử tiền nhỏ/lớn”.

Dữ liệu số tự động phải dùng đúng đơn vị và kiểu hợp đồng. Với JSON, số phần lẻ dùng dấu chấm; dấu phân cách hàng nghìn trong bảng chỉ phục vụ đọc.

### Ghi bằng chứng ở mức đủ trả lời nghĩa vụ

Với một ca ngưỡng, cần ít nhất biết đầu vào dùng thật, phiên bản và cấp thực tế. Với ca thứ tự, còn cần chứng minh chưa chọn cấp/tạo công việc trước trả lại.

Không cần mọi công cụ có cùng định dạng nhật ký. Có thể dùng kết quả trung gian, bản ghi công việc, bộ giả lập lời gọi hoặc nguồn tương đương nếu trả lời được cùng câu hỏi.

Một bản ghi lần chạy có thể là:

```text
EV-01:
  Ca: TC-05
  Kênh và phạm vi:
  Dữ liệu/tiền điều kiện:
  Phiên bản quy tắc, mô hình, ánh xạ, bản triển khai:
  Kết quả thô và công việc đối soát:
  Kết luận cùng giới hạn:
  Vị trí bằng chứng:
```

EV-01 ở đây là mẫu, không phải bằng chứng đã tồn tại.

Không đưa dữ liệu nhạy cảm không cần thiết vào mọi story hoặc bản sao báo cáo. Giữ định danh và quyền truy cập phù hợp, chỉ sao chép phần cần để người có trách nhiệm kiểm tra.

## 8. Biết khi nào cần thêm, bớt hoặc lưu trữ mô hình

Có thể thêm chi tiết khi:

- Một quan hệ mới làm nhiều bên hiểu khác nhau về nguồn hoặc quyền.
- Có thêm kênh với cách ánh xạ khác.
- Không xác định được ca nào cần kiểm tra khi đổi một phần chung.
- Không dựng lại được quyết định hoặc chỉ số lịch sử.
- Một mô hình tổng quan không còn cho thấy điểm tạo tác động hoặc câu hỏi đang chặn.

Có thể gộp/bớt khi:

- Hai bảng ghi cùng một quy tắc và dễ lệch phiên bản.
- Một sơ đồ không phục vụ câu hỏi, chưa có ai sử dụng hoặc không có nội dung khác.
- Chi tiết triển khai đã được giữ đáng tin ở nguồn khác và có cách tra phù hợp.
- Quan hệ quá chung không hỗ trợ phân tích hoặc kiểm chứng.

Bớt không có nghĩa xóa dấu vết cần cho lịch sử. Một sơ đồ đề xuất không còn áp dụng có thể được đánh dấu thay thế và giữ đường tới bản mới. Story đóng không đồng nghĩa quy tắc của nó hết hiệu lực.

### Đừng quản lý bằng số lượng liên kết

“100% yêu cầu có đường dẫn đến một ca” chỉ cho biết có quan hệ theo định nghĩa đã chọn. Nó chưa chứng minh ca đúng, đã chạy, đủ phiên bản hoặc tạo tác động phù hợp.

Có thể xem một số dấu hiệu hữu ích:

| Dấu hiệu | Câu hỏi sử dụng |
|---|---|
| Nghĩa vụ chưa có cách kiểm tra | Cần thiết kế ca hay câu hỏi nghiệp vụ nào? |
| Ca chưa có căn cứ | Đáp án dựa trên quy tắc nào, có phải giả định tự đặt không? |
| Bằng chứng không có phiên bản | Có thể dùng nó cho kết luận nào? |
| Mô hình trái nguồn xác nhận | Bản nào cần sửa và những phần nào đã dùng nó? |
| Story không có nguồn giá trị/nghĩa vụ | Vì sao làm và có bị trùng phạm vi không? |
| Liên kết mở nhưng đích đổi nghĩa | Cần sửa quan hệ hoặc giới hạn kết luận ra sao? |

Đây là câu hỏi rà soát, không phải mục tiêu KPI được đề xác nhận. Đo số liên kết có thể hỗ trợ tìm khoảng trống, nhưng không nên tạo động cơ nối mọi thứ với nhau để làm tỷ lệ đẹp.


## 9. Thực hành: mở rộng sáng kiến mà không nhân bản tài liệu

### 9.1. Bối cảnh giả lập và hồ sơ hiện có

Sáng kiến ban đầu chỉ nghiên cứu định tuyến qua K1. Phạm vi đang được đề nghị mở thêm K2, tra một phiếu và báo cáo tập phiếu. Chưa có quyền áp dụng thật, lịch triển khai, SLA hoặc công sức được xác nhận.

Nguồn quy tắc của bài vẫn là BR-01–BR-04. Các thông tin sau là mô phỏng học tập, không phải kết quả chạy thật:

| Hồ sơ | Nội dung hiện có | Giới hạn |
|---|---|---|
| RULE-v1 | BR-01–BR-04 đúng như phần 5 | Chưa có chính sách cho nguồn chứng từ chưa xác minh |
| FLOW-DRAFT | Một lưu đồ bắt đầu bằng “tiền lớn hơn 0”, rồi chọn cấp; không thể hiện kiểm tra tính nguyên/chứng từ | Chỉ là bản nháp, chưa được đối chiếu đầy đủ |
| MAP-K1 | Trường tiền có nghĩa theo đồng | Mới được đối soát trong phạm vi các dữ liệu đã thử |
| MAP-K2-DRAFT | Đề xuất K2 truyền tiền theo triệu đồng; chưa có phép đổi đơn vị đã được xác minh | Chưa được coi là hợp đồng áp dụng |
| EV-A | Một lần thử giả lập K1 với TC-05: tiền 20 triệu, đủ chứng từ, kết quả thô và công việc đều là giám đốc | Chỉ ca đó, kênh đó, phiên bản được ghi trong bản thử |
| EV-B | K1 với TC-09 có phản hồi cuối cần bổ sung | Chưa có bằng chứng chọn cấp/công việc trước trả lại |
| STORY-LINKS | Bốn story đều liên kết RULE-v1 và EV-A | Có đường dẫn, chưa chứng minh quan hệ bằng chứng đủ cho từng story |

Không coi EV-B là lỗi thứ tự đã xác nhận: nó thiếu bằng chứng để kết luận. Cũng không coi nó đạt R2 chỉ từ phản hồi cuối.

Một người đề nghị:

> Vì cả bốn story có liên kết nguồn và một ca đã đạt, chỉ cần sao chép FLOW-DRAFT vào mỗi story, đổi tên K1 thành K2 rồi đánh toàn bộ là đã bao phủ. Story đóng thì có thể xóa sơ đồ và lịch sử cũ.

Đây là đề xuất cố ý có vấn đề trong bài tập, chưa phải quyết định được chấp thuận.

### 9.2. Bộ lịch sử độc lập để kiểm tra tra cứu và chỉ số

Bộ dưới đây là dữ liệu cũ giả lập, **không phải đầu ra của EV-A/EV-B**. Nó có lỗi đã biết để kiểm tra khả năng phản ánh lịch sử, không phải kết quả mà luồng định tuyến mới cần tái tạo.

Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00.

| Phiếu | Tiền nguồn, đồng | Chứng từ | Cấp/hành vi lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận; đã sửa sang giám đốc | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| P04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| P05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| P06 | 25.000.000 | Thiếu | Đã chọn giám đốc/tạo công việc trước trả bổ sung | — | — |
| P07 | 20.000.000,5 | Đủ | Đã chọn giám đốc và tạo công việc | — | — |

Tiền, chứng từ, cấp đầu và những hành vi trong bảng đã được xác minh trong dữ liệu học tập. Cấp đầu P05 đã rõ dù nguồn bắt đầu chưa rõ. Chưa có mốc người nhận đúng cấp bắt đầu sau sửa P02, phê duyệt cuối hoặc SLA. Dấu gạch không phải thời gian chờ bằng 0.

Định nghĩa đo:

```text
Sai cấp lần đầu:
  mẫu số là phiếu có tiền nguyên dương, đủ chứng từ,
  cấp đầu đã xác minh;
  tử số là phiếu trong mẫu số có cấp đầu khác BR-03/BR-04.

Chờ hoàn tất của lần giao đầu:
  lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.

Báo riêng:
  tuổi chờ đang mở đã xác nhận ở mốc chốt;
  nguồn bắt đầu chưa xác minh.
```

Không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi. Phiếu tiền sai/thiếu chứng từ bị phân cấp là vi phạm cần báo riêng, không tùy tiện thêm vào mẫu số.

### 9.3. Nhiệm vụ

1. Chọn mô hình và quan hệ truy vết tối thiểu cần giữ cho K1, rồi nêu phần phải thêm khi có K2/tra cứu/báo cáo.
2. Chỉ ra chỗ mâu thuẫn, bằng chứng thiếu và đề xuất không phù hợp trong các hồ sơ hiện có.
3. Viết lại quan hệ từ RULE-v1 đến story, ca và bằng chứng; phân biệt “kiểm tra bằng” với “đã đạt”.
4. Phân tích ảnh hưởng của đề xuất đơn vị tiền K2; không tự sửa ngưỡng để bù.
5. Thiết kế ca đi từ tạo công việc đến tra cứu lịch sử và chỉ số, với phiên bản rõ.
6. Tính các chỉ số từ bộ P01–P07, nêu dữ kiện phải giữ để dựng lại.
7. Nêu thứ cần cập nhật, gộp hoặc lưu trữ thay vì sao chép/xóa.
8. Viết kết luận đủ căn cứ cho bước tiếp, không tự tạo một cổng phê duyệt hay cam kết lịch.

## 10. Tự đối chiếu: bộ hồ sơ vừa đủ và cách sửa liên kết

### 10.1. Bộ tối thiểu có lý do

Với K1, có thể bắt đầu bằng một nơi chung gồm RULE-v1, luồng đúng thứ tự, nghĩa dữ liệu, thẻ story cùng ca và các bản ghi lần chạy. Nếu một bảng đã chứa được các phần này mà vẫn đọc/duy trì được thì chưa cần công cụ quan hệ riêng.

Lý do giữ từng phần:

- Quy tắc trả lời kết quả đúng.
- Luồng trả lời điều kiện nào trước và nơi tạo tác động.
- Dữ liệu trả lời tiền có nghĩa gì, trạng thái có căn cứ chưa.
- Story trả lời phạm vi nhiệm vụ.
- Ca trả lời cách kiểm tra.
- Lần chạy trả lời đã quan sát gì trên phiên bản nào.

Khi có K2, cần ánh xạ riêng theo kênh và ranh giới producer/consumer. Không cần hai bản quy tắc khác nhau nếu nghiệp vụ chung không đổi.

Khi có tra cứu/báo cáo, cần cấp đầu, lịch sử, mốc, nguồn và quyền tương ứng. Một mô hình dữ liệu hoặc bảng quan hệ có thể làm rõ những phần đó; không phải cứ tăng story là thêm một sơ đồ giống nhau.

Nếu nhiều nhóm cùng thay các phần, cần trách nhiệm cập nhật và cách biết bộ phiên bản đang được áp dụng. Nếu không, liên kết có thể trỏ tới những bản không từng được dùng cùng nhau.

### 10.2. Những kết luận cần sửa

| Điểm | Đối chiếu |
|---|---|
| FLOW-DRAFT chỉ kiểm tra tiền dương | Thiếu tính nguyên, thứ tự chứng từ; phải sửa bản nháp theo RULE-v1 |
| EV-A được gắn cho mọi story | Chỉ hỗ trợ một ca K1, không chứng minh K2 hoặc chức năng lịch sử/chỉ số |
| EV-B chỉ có phản hồi cuối | Chưa đủ kết luận R2; cần bằng chứng thứ tự và tác động |
| MAP-K2-DRAFT theo triệu | Cần hợp đồng chuyển đổi và thử nguồn/sau ánh xạ trước khi áp dụng |
| Sao chép mô hình vào mỗi story | Tăng nguy cơ lệch nghĩa; dùng nguồn chung với liên kết/phạm vi rõ |
| Xóa vì story đã đóng | Story đóng không làm quy tắc hết hiệu lực hoặc dữ kiện lịch sử hết cần thiết |
| Có liên kết nên đã bao phủ/đạt | Phải xem quan hệ đúng nghĩa, ca đủ và kết quả theo phiên bản |

RULE-v1 đã rõ; không cần lấy ý kiến đa số để quyết định 20 triệu thuộc ai. Nếu muốn đổi nghiệp vụ trong thực tế, phải có một yêu cầu và nguồn xác nhận riêng, không xuất hiện trong đề này.

### 10.3. Quan hệ đúng nghĩa

Một cách ghi ngắn:

```text
ST-K1 áp dụng BR-01–BR-04 theo RULE-v1.
TC-05 kiểm tra nhánh tại ngưỡng BR-04
  trong điều kiện tiền hợp lệ và chứng từ đủ.
EV-A là một lần chạy TC-05 qua K1
  trên các phiên bản được ghi trong bằng chứng.

ST-K2 cũng áp dụng RULE-v1,
  nhưng chưa có bằng chứng thực hiện qua MAP-K2.
ST-TRACE cần lịch sử và bối cảnh từng lần.
ST-METRIC cần định nghĩa chỉ số và tập dữ liệu đã xác minh.
```

Cần các ca khác để kiểm tra BR-01, BR-02, dưới/trên ngưỡng và tích hợp. Không phải ca nào cũng cần một hàng ở mọi ma trận; có thể nhóm hợp lý nếu vẫn truy được nghĩa vụ và kết quả cụ thể.

Một dữ liệu nguồn 20.000.000 đồng được đề nghị biểu diễn là 20 triệu ở K2 phải được chuyển rõ thành giá trị đồng trước khi áp dụng hợp đồng DD-01, hoặc dùng một hợp đồng có đơn vị tường minh được xác nhận. Không đưa số 20 vào trường vẫn có nghĩa theo đồng rồi thay ngưỡng chung thành 20.

Khi sửa MAP-K2, xem ca K2 và các nơi dùng dữ kiện đó. Nếu không đổi thành phần chung K1, không tự kết luận mọi bằng chứng K1 mất hiệu lực; vẫn cần căn cứ xác định phạm vi kiểm tra lại.

### 10.4. Bằng chứng xuyên nhiệm vụ

Có thể chọn một phép thử tạo mới với dữ liệu đúng:

```text
Kênh đã xác định nhận tiền 20 triệu, chứng từ đủ
  -> dữ liệu đi vào quyết định vẫn 20000000 đồng
  -> chọn giám đốc
  -> công việc thực tế đúng cấp
  -> tra lại được dữ kiện/phiên bản/cấp đầu
  -> tập báo cáo nhận đúng một phiếu đủ điều kiện.
```

Với một phiếu lịch sử từng sửa như P02:

```text
Nguồn có cấp đầu trưởng bộ phận và cấp hiện tại giám đốc
  -> tra cứu giữ cả hai cùng thời điểm/ngữ cảnh
  -> báo cáo vẫn tính P02 sai cấp lần đầu.
```

Hai phép thử có mục tiêu khác nhau. Không cố tạo một lần giao sai thật để nghiệm thu báo cáo; dùng lịch sử thử đã chuẩn bị trong môi trường phù hợp. Cũng không sửa P02 thành cấp đầu giám đốc chỉ để kết quả quan sát đẹp.

Nơi tạo mới phải đúng quy tắc. Nơi quan sát phải phản ánh đúng cả sai lệch lịch sử và dữ liệu chưa rõ. Một story báo cáo hiển thị lỗi đúng nghĩa không phải vì thế bị lỗi.

### 10.5. Chỉ số của bộ lịch sử

P01–P05 là năm phiếu tiền nguyên dương, chứng từ đủ, cấp đầu đã xác minh. P02 sai ở đúng 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  P01 = 10 phút.
  P02 = 20 phút.
  P03 = 30 phút.
Trung bình = (10 + 20 + 30)/3 = 20 phút.
```

P04 có tuổi chờ mở được xác nhận 40 phút tại 10:00. P05 chưa rõ bắt đầu; không gán 0 hoặc tự coi đang mở 30 phút. P05 vẫn thuộc mẫu số sai cấp vì cấp đầu đã rõ.

P06, P07 không thuộc mẫu số đủ điều kiện. Phải báo riêng P06 vi phạm BR-02, P07 vi phạm BR-01. Không dùng ba sai lệch trên bảy phiếu làm tỷ lệ sai cấp đã định nghĩa.

Khoảng chờ 20 phút của P02 thuộc người nhận lần đầu, không phải đến khi giám đốc bắt đầu sau sửa. Chưa tính được chỉ số sau, phê duyệt cuối, SLA hoặc tiền lợi ích.

Muốn dựng lại kết quả cần giữ: tiền/chứng từ tại lần đánh giá, cấp đầu, lịch sử sửa, mốc giao/bắt đầu, nguồn xác minh, mốc chốt và liên kết phiên bản. Chỉ giữ cấp hiện tại có thể làm tỷ lệ sai thành 0%; đổi trường trống thành 0 có thể làm trung bình thấp giả.

### 10.6. Duy trì và kết luận bước tiếp

Cần cập nhật FLOW-DRAFT về đúng thứ tự và ghi trạng thái; không tạo bốn bản riêng. Ghi rõ MAP-K2 còn là đề xuất, liên kết câu hỏi về đơn vị với ST-K2 và ca ánh xạ. Giới hạn EV-A/EV-B đúng phạm vi; thu bằng chứng còn thiếu chứ không đổi nhãn cho đạt.

Mô hình nháp cũ có thể được đánh dấu đã thay thế, giữ quan hệ tới bản mới khi cần giải thích. Bằng chứng cũ vẫn gắn phiên bản của nó. Không để người đọc hiểu bản cũ đang có hiệu lực; cũng không xóa lịch sử đang cần cho đối soát.

Một kết luận phù hợp:

> Bộ hồ sơ hiện tại chưa chứng minh toàn bộ bốn story. Có thể dùng một nguồn chung quy tắc, luồng, dữ liệu và liên kết thay cho nhiều bản sao; cần thêm ánh xạ K2 cùng quan hệ lịch sử/chỉ số khi phạm vi mở rộng. EV-A mới hỗ trợ TC-05 trên K1, EV-B chưa đủ chứng minh thứ tự. Đề nghị sửa mô hình nháp, xác minh hợp đồng K2 và hoàn thiện bằng chứng theo nghĩa vụ trước kết luận về kết quả đầu-cuối. Chưa có lịch hoặc áp dụng thật được xác nhận.

Kết luận này chỉ đề nghị bước làm rõ và kiểm chứng trong phạm vi học tập.


## 11. Hai ví dụ độc lập để chọn điểm dừng truy vết

### Hoàn tiền và bản gửi lại

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu mỗi yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng.

Một chuỗi truy vết có ích cần phân biệt:

```text
Đơn hàng
  -> yêu cầu hoàn nghiệp vụ
  -> các lần nhận/gọi liên quan
  -> tác động/bút toán thực tế
  -> kết quả đối soát.
```

Chỉ nối story “hoàn tiền” tới phản hồi API chưa đủ để chứng minh không lặp tác động. Ba lần nhận không tự là ba yêu cầu nghiệp vụ hoặc ba khoản hoàn. Không cộng bản gửi lại thành lần hoàn mới để ra 700.000 đồng; cũng không khẳng định đã hoàn thừa chỉ từ số bản nhận.

Khóa yêu cầu và phạm vi nhận diện cần hợp đồng thực tế, không dùng riêng số tiền vì hai yêu cầu độc lập có thể cùng số tiền. Bài không tự đặt chính sách hoàn hoặc quyền hủy/bù.

Nếu sáng kiến chỉ nghiên cứu nguyên nhân trên dữ liệu giả lập, có thể giữ mô hình quan hệ và phép đối soát. Khi nhận trách nhiệm tạo tác động thật, cần bằng chứng ở điểm tạo khoản hoàn và khả năng liên kết những lần gửi lại. Mức truy vết tăng theo nghĩa vụ đã nhận, không chỉ theo số story.

### Sự kiện API giao hàng

Dữ kiện độc lập: sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Một mô hình quan hệ cần giữ cặp khóa cùng nguồn, thời điểm sự kiện/nhận và kết quả áp dụng theo hợp đồng. Cùng mã sự kiện ở vận đơn khác không tự là bản trùng.

Bản nhận sau cùng không tự là sự kiện nghiệp vụ mới nhất. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra. Nếu chỉ lưu trạng thái cuối, nhóm có thể không đủ căn cứ giải thích một lần chuyển trạng thái hoặc thông báo.

Điểm dừng truy vết phụ thuộc kết quả đang cần bảo vệ. Nếu story nhận trách nhiệm không thông báo lặp, phải nối tới tác động thông báo hoặc bằng chứng tương đương, không dừng ở thành phần nhận thông điệp.

Chưa có hợp đồng trạng thái, nguồn đối soát thiếu hoặc thời hạn chờ thì ghi câu hỏi mở. Không tự thêm SLA hoặc chính sách giao hàng để tạo một bộ mô hình trông hoàn chỉnh.

Hai ví dụ này độc lập với duyệt phiếu và với nhau. Không cộng giao dịch hoặc sự kiện vào bộ P01–P07 hay chỉ số của nó.

## 12. Kiểm tra mức đủ bằng một nhiệm vụ truy vết thật

Trước khi thêm biểu mẫu hoặc xóa chi tiết, thử một số nhiệm vụ trong phạm vi:

- Từ một nghĩa vụ, tìm các story/đường xử lý phải giữ nó và cách kiểm tra tương ứng.
- Từ một ca, tìm căn cứ đáp án, lần chạy và phiên bản được quan sát.
- Từ một sai lệch, tìm dữ kiện, mô hình, ánh xạ và phần cần xem lại.
- Từ một phiếu từng sửa, dựng lại cấp đầu và cách nó đi vào chỉ số.
- Từ một thay đổi nguồn dữ liệu, tìm consumer và bằng chứng có thể không còn áp dụng.

Ghi chỗ không tìm được, mâu thuẫn hoặc phải đoán. Đó là căn cứ để thêm một quan hệ hay làm rõ mô hình. Nếu nhiều nơi đều chứa cùng thông tin, xem có thể gộp và giữ đường tham chiếu thay vì duy trì bản sao không.

Có thể chọn một số trường hợp đại diện cho nhiệm vụ cần làm, nhưng phải công bố phạm vi của phép rà. Một lần truy thành công không chứng minh toàn bộ liên kết đều đúng. Đề không đặt chỉ tiêu thời gian truy hoặc tỷ lệ bao phủ để tự dùng làm KPI.

Một bộ thông tin vừa đủ phải giúp người thực hiện, người kiểm chứng và người tiếp nhận trả lời đúng những câu hỏi quan trọng, với công sức duy trì phù hợp. Mô hình giữ nghĩa; truy vết giữ quan hệ và căn cứ; phiên bản cùng bằng chứng giữ cho kết luận không đi xa hơn điều đã được chứng minh.
